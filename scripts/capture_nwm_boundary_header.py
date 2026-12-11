#!/usr/bin/env python3
"""Separately authorized two-request NWM boundary-header pilot; no array reads."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import resource
import time

import prepare_nwm_targeted_evidence_packet as proposal

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT = BASE/'source_evidence_resolution_20261210_r01'
OUTPUT = ROOT/'nwm/boundary_r01'
OLD = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/source_evidence_resolution_20261210/scripts')
TRANSPORT = OLD/'resolve_nwm_native_attribution.py'
TRANSPORT_SHA = 'bd1d04c78bd5347be2abd486b3929c16471e33326bc76253b58aee19265c1ad5'
RESOURCES = OLD/'source_resolution_resources.py'
RESOURCE_SHA = '2b66b5840a10ba0a7bb9136d67a6f96c9414d2d4d23c7c42d73498e3125b243d'
WIRE = BASE/'common_input_release_20261209_r01/source_correspondence_20261209_r01/gauge_sources.r01/expand_usgs_utc_coverage.py'
WIRE_SHA = '23bc31fc7b116392639e6f6b3d51f27c052f84998f6510d1d1b17320f10b1a39'
LIMITS = proposal.BOUNDARY_LIMITS
EXPIRY = datetime(2026,12,11,20,tzinfo=timezone.utc)
CLOSURE = 32768


def require(ok, message):
    if not ok: raise ValueError(message)


def load(path, sha, name):
    require(proposal.identity(path)['sha256'] == sha, 'Frozen source differs')
    spec = importlib.util.spec_from_file_location(name,path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def sources():
    refs = dict(producer=proposal.identity(__file__), proposal_builder=proposal.identity(proposal.__file__),
        transport=proposal.identity(TRANSPORT), resource_helper=proposal.identity(RESOURCES), wire=proposal.identity(WIRE))
    require(refs['transport']['sha256'] == TRANSPORT_SHA and refs['resource_helper']['sha256'] == RESOURCE_SHA
        and refs['wire']['sha256'] == WIRE_SHA, 'Frozen capture dependency changed')
    return refs


def make_plan(proposal_path):
    packet, packet_ref = proposal.document(proposal_path)
    require(packet.get('kind') == 'nwm_targeted_next_evidence_packet_v1'
        and packet.get('boundary_capture_proposal') == proposal.boundary_proposal()
        and all(packet.get(k) == v for k,v in proposal.FLAGS.items()),
        'Exact held offline proposal required')
    for ref in packet['inputs'].values(): proposal.checked(ref)
    return dict(kind='nwm_boundary_header_capture_plan_v1', proposal=packet_ref,
        sources=sources(), boundary=proposal.boundary_proposal(), output=str(OUTPUT), limits=LIMITS,
        selected=dict(issue='2022-06-02',cycle_utc=12,member=1,lead_hours=12,url=proposal.URL),
        prior_authorities_reused=False, **proposal.FLAGS)


def make_authority(plan_path):
    plan, plan_ref = proposal.document(plan_path)
    require(plan == make_plan(plan['proposal']['path']), 'Exact reviewed boundary plan required')
    transport = load(TRANSPORT,TRANSPORT_SHA,'_boundary_environment')
    return dict(kind='nwm_boundary_header_capture_authority_v1',root_review_approved=True,
        plan=plan_ref,sources=sources(),limits=LIMITS,output=str(OUTPUT),
        resource_authority=proposal.identity(ROOT/'resource.authorization.json'),
        environment=transport.environment(),expires_utc=EXPIRY.isoformat(),
        scientific_requests_authorized=2,full_history_acquisition_authorized=False,
        fitting_authorized=False,provider_messages_authorized=0)


class PrefixFile(io.RawIOBase):
    """Expose actual retained bytes only; no zero padding or additional GET."""
    def __init__(self, body, length): self.body,self.length,self.position=body,length,0
    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.position
    def seek(self, offset, whence=0):
        position=offset if whence==0 else self.position+offset if whence==1 else self.length+offset
        require(whence in (0,1,2) and 0 <= position <= self.length,'Invalid retained-prefix seek')
        self.position=position; return position
    def read(self,count=-1):
        count=self.length-self.position if count is None or count<0 else min(count,self.length-self.position)
        require(0 <= count <= 65536 and self.position+count <= len(self.body),
            'Required native bytes lie outside the one retained prefix; no fallback')
        value=self.body[self.position:self.position+count]; self.position+=count; return value
    def readinto(self,target):
        value=self.read(len(target));target[:len(value)]=value;return len(value)


def decode_root(body,length):
    import h5py
    import numpy as np
    fields=proposal.boundary_proposal()['target_fields']
    values={}
    with h5py.File(PrefixFile(body,length),'r',rdcc_nbytes=1024*1024) as native:
        for key in fields:
            item=np.asarray(native.attrs[key]);require(item.size==1,'Scalar root attributes required')
            value=item.item();value=value.decode('utf-8') if isinstance(value,bytes) else value
            if key=='ensemble_member_number' and type(value) is int:
                value=str(value)
            require(isinstance(value,str) and 0 < len(value.encode()) <= 4096,'Bounded native text required')
            values[key]=value
    require(re.fullmatch(r'v\d+\.\d+(?:\.\d+)?',values['NWM_version_number']) is not None,
        'Explicit native numerical version required')
    require(values['model_configuration']=='medium_range' and values['model_output_type']=='channel_rt'
        and values['ensemble_member_number']=='1','Boundary native configuration differs')
    for key, expected in (('model_initialization_time','2022-06-02T12:00:00+00:00'),
                          ('model_output_valid_time','2022-06-03T00:00:00+00:00')):
        stamp=datetime.fromisoformat(values[key].replace('_','T').replace('Z','+00:00').replace(' UTC','+00:00'))
        stamp=stamp.replace(tzinfo=timezone.utc) if stamp.tzinfo is None else stamp.astimezone(timezone.utc)
        require(stamp.isoformat()==expected,'Boundary native issue or valid time differs')
    return values


def execute(plan_path,authority_path,transport_override=None):
    started=time.monotonic()
    plan,plan_ref=proposal.document(plan_path);authority,_=proposal.document(authority_path)
    require(plan == make_plan(plan['proposal']['path']) and authority == make_authority(plan_path),
        'Separate exact root-reviewed boundary authority required')
    require(datetime.now(timezone.utc) < EXPIRY-timedelta(seconds=20),'Boundary authority expired')
    require(not OUTPUT.exists() and not OUTPUT.is_symlink(),'Single-use boundary output already exists')
    old=load(TRANSPORT,TRANSPORT_SHA,'_boundary_transport')
    shared=load(RESOURCES,RESOURCE_SHA,'_boundary_shared_resources')
    send=transport_override or old.fetch
    with shared.packet_lock():
        admission=shared.guard(LIMITS['retained_bytes'],packet='nwm')
        admitted_usage=shared.measure(ROOT)['logical_bytes']
        OUTPUT.mkdir(parents=True)
        request_deadline=min(started+LIMITS['seconds'],time.monotonic()+
            (EXPIRY-datetime.now(timezone.utc)).total_seconds()-20)
        cleanup_deadline=request_deadline+LIMITS['cleanup_seconds']
        cleanup_errors=[]
        def guard(incoming=0):
            require(type(incoming) is int and incoming>=0 and time.monotonic()<request_deadline
                and datetime.now(timezone.utc)<EXPIRY-timedelta(seconds=20),'Boundary request deadline reached')
            require(shared.measure(OUTPUT)['logical_bytes']+incoming+CLOSURE <= LIMITS['retained_bytes'],
                'Boundary retained packet ceiling exceeded')
            added=max(0,shared.measure(ROOT)['logical_bytes']-admitted_usage)
            disk=os.statvfs(ROOT)
            require(disk.f_bavail*disk.f_frsize >= max(0,admission['free_required']-added),
                'Inherited free-space reservation violated')
            require(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024<=LIMITS['ram_bytes'],
                'Boundary RSS ceiling exceeded')
        def persist_guard(incoming=0):
            try: guard(incoming);return
            except Exception as exc:
                if not cleanup_errors:cleanup_errors.append(type(exc).__name__+': '+str(exc)[:250])
            require(time.monotonic()<cleanup_deadline and datetime.now(timezone.utc)<EXPIRY
                and shared.measure(OUTPUT)['logical_bytes']+incoming+CLOSURE<=LIMITS['retained_bytes'],
                'Pre-reserved boundary persistence window exhausted')
        old.put_raw(OUTPUT,'started.json',old.encoded(dict(plan=plan_ref,
            authority=proposal.identity(authority_path),started_utc=old.now())),guard)
        budget=old.Budget(OUTPUT,'metadata',request_deadline,guard,persist_guard)
        budget.limits=LIMITS
        rows=[];parent=None;attrs=None;error=None
        try:
            head=send(dict(method='HEAD',url=proposal.URL),budget);rows.append(head)
            require(head['complete'],'Boundary HEAD failed: '+str(head.get('error')))
            metadata=old.validate_metadata_headers(head['headers'])
            require(metadata['object_bytes']>=65536,'Parent shorter than fixed 64KiB probe')
            parent=dict(selected=plan['selected'],**metadata,native_ranges=[])
            budget.phase='native'
            task=dict(method='GET',url=proposal.URL+'?generation='+metadata['generation'],
                range='bytes=0-65535',start=0,end=65535,**metadata)
            block=send(task,budget);rows.append(block)
            require(block['complete'],'Boundary native block failed: '+str(block.get('error')))
            parent['native_ranges'].append(block)
            body=old.checked(block['body']).read_bytes()
            attrs=decode_root(body,metadata['object_bytes'])
            guard()
        except Exception as exc:error=dict(type=type(exc).__name__,message=str(exc)[:400])
        report=dict(kind='nwm_boundary_header_capture_receipt_v1',
            status='HOLD' if error or cleanup_errors else 'ROOT_ATTRIBUTES_CAPTURED_SOURCE_HELD',
            plan=plan_ref,authority=proposal.identity(authority_path),sources=plan['sources'],
            environment=old.environment(),limits=LIMITS,costs=budget.costs,
            ledger=old.identity(OUTPUT/'requests.jsonl') if (OUTPUT/'requests.jsonl').exists() else None,
            parent=parent,requests=rows,native_root_attributes=attrs,error=error,
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            persistence_errors=cleanup_errors,finished_utc=old.now(),
            conclusion_scope='ONLY_THIS_PARENT_GENERATION_NOT_COHORT_OR_GAUGE_ASSOCIATION',
            actual_feature_arrays_read=0,**proposal.FLAGS)
        report['scientific_requests_started']=budget.costs['attempts']
        report['scientific_requests_authorized']=authority['scientific_requests_authorized']
        if report['ledger']:
            try:old.replay_accounting(report);report['accounting_status']='SETTLED_LEDGER_REPLAYED'
            except Exception as exc:
                report.update(status='HOLD',accounting_status='REQUIRES_OFFLINE_ASSESSMENT',
                    accounting_error=str(exc)[:250])
        try:shared.guard(CLOSURE,packet='nwm')
        except Exception as exc:report.update(status='HOLD',closeout_resource_error=str(exc)[:250])
        raw=old.encoded(report)
        require(len(raw)<=CLOSURE,'Bounded boundary receipt required')
        def closure_guard(incoming=0):
            require(0<=incoming<=CLOSURE and shared.measure(OUTPUT)['logical_bytes']+incoming<=LIMITS['retained_bytes'],
                'Pre-reserved receipt retention exceeded')
        old.put_raw(OUTPUT,'receipt.json',raw,closure_guard)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',type=Path,required=True);parser.add_argument('--authority',type=Path,required=True)
    args=parser.parse_args();report=execute(args.plan,args.authority)
    print(json.dumps(dict(status=report['status'],costs=report['costs'],output=str(OUTPUT/'receipt.json'))))


if __name__=='__main__':main()
