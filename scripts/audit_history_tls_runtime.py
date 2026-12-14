#!/usr/bin/env python3
"""Read-only replay of retained loopback evidence; imports neither new producer.

Only absent, literal historical fixture paths under /home/jaguir26 are briefly
restored for the existing absolute-path auditors. No credentials, private TLS
keys, source queries or child execution are restored.
"""
from __future__ import annotations
import base64
import csv
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import sys
import zlib

import audit_nldas_monthly_campaign as monthly
import audit_nldas_coalesced_attempt as attempt
import prepare_verification_gauge as gauge

MIB = 1024**2


def need(ok):
    if not ok:
        raise ValueError('INDEPENDENT_HISTORY_TLS_REPLAY_REFUSED')


def identity(p, ref):
    raw=Path(p).read_bytes()
    need(len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'])
    return raw


def expanded(raw):
    d=zlib.decompressobj(31)
    out=d.decompress(raw, 5*MIB+1)
    need(len(out)<=5*MIB and d.eof and not d.unconsumed_tail and not d.unused_data)
    return out


def verify(path):
    path=Path(path)
    need(path.stat().st_size<=2*MIB)
    raw=path.read_bytes(); report=json.loads(raw)
    need(report['kind']=='history_loopback_tls_actual_qualification_v1' and report['status']=='PASS'
         and report['provider_requests']==0 and report['real_credentials_read'] is False
         and report['source_adopted'] is report['production_service_qualified'] is
             report['fitting_authorized'] is False and report['model_fits_started']==0)
    view=json.loads(identity(report['actual_source_view']['path'],report['actual_source_view']))
    need(view['kind']=='scoped_source_evidence_view_v1')
    need(len(report['held_source_canaries'])==2)
    for c in report['held_source_canaries']:
        need(c['status']=='HOLD' and c['failure_category']=='HOLD_SOURCE_QUALIFICATION'
             and c['spawned'] is False and c['child'] is None and c['held_profiles'])
    base=Path(report['temporary_root'])
    need(base.parent==Path('/home/jaguir26') and re.fullmatch('history_tls_qualification_[a-z0-9_]+',base.name)
         and not base.exists() and not base.is_symlink())
    for ref in report['producer_sources']:
        need(Path(ref['path']).resolve()==Path(ref['path']) and ref['bytes']<=MIB)
        identity(ref['path'],ref)
    expected=[('nldas','normal'),('gauge','normal'),('nldas','auth_failure'),
              ('nldas','truncated'),('gauge','pagination'),('nldas','stall'),('nldas','parent_termination')]
    need([(x['component'],x['scenario']) for x in report['scenarios']]==expected)
    files=total=0; accounting={k:0 for k in ('attempts','body','header','uncertain_body','uncertain_header')}
    outcomes=[]; paths=set()
    base.mkdir(mode=0o700)
    try:
        for case in report['scenarios']:
            prefix=case['component']+'_'+case['scenario']
            for a in case['artifacts']:
                relative=Path(a['relative_path'])
                need(not relative.is_absolute() and '..' not in relative.parts and relative.parts[0]==prefix
                     and str(relative) not in paths and relative.name not in ('fictional.netrc','tls.key'))
                paths.add(str(relative)); data=base64.b64decode(a['base64'],validate=True)
                need(len(data)==a['bytes']<=5*MIB and hashlib.sha256(data).hexdigest()==a['sha256'])
                check=data+expanded(data) if relative.suffix=='.gz' else data
                need(not any(v in check for v in (b'FICTIONAL_TLS_READER',b'FICTIONAL_TLS_PASSWORD',b'FICTIONAL_TLS_TOKEN')))
                total+=len(data); files+=1; need(total<=2*MIB and files<=256)
                p=base/relative; p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
                with p.open('xb') as f:f.write(data)
        for case in report['scenarios']:
            root=base/(case['component']+'_'+case['scenario'])/'output'
            supervisor=json.loads((root/'supervisor.result.json').read_bytes())
            need(supervisor==case['supervisor'] and supervisor['spawned'] and supervisor['cleanup_proven']
                 and supervisor['child_scientific_output_qualified'] is False)
            child=supervisor['child']; stat_path=Path('/proc')/str(child['pid'])/'stat'
            if stat_path.exists():
                s=stat_path.read_text(); fields=s[s.rfind(')')+2:].split()
                need(int(fields[19])!=child['start_ticks'])
            if case['scenario']=='normal':
                need(supervisor['status']=='CHILD_COMPLETED_REQUIRES_INDEPENDENT_REPLAY')
            req=json.loads((root/'worker.request.json').read_bytes()); c=req['spec']
            need(c['mode']=='loopback_tls' and c['component']==case['component'] and c['selection'] in ([0],[1]))
            source=json.loads(identity(c['source_view']['path'],c['source_view']))
            need(source['fixture_only'] is True)
            case_costs={k:0 for k in accounting}
            if case['component']=='nldas':
                for role, j in zip(monthly.ROLES, range(3)):
                    p=root/'batch/session/month=1993-02'/role/'attempt.jsonl'
                    if not p.exists():continue
                    a=attempt.reconcile(p.read_bytes(),monthly.expected_request(3+j),request_started=True)
                    for k in accounting: case_costs[k]+=a['costs'][k]
                if case['scenario']=='normal':
                    child_result=json.loads((root/'child.result.json').read_bytes())['result']
                    out=monthly.verify_receipt(child_result['session']['campaign_receipt'],root/'batch/session',selected_months=(1,))
                    need(out['status']=='PASS' and out['completed_months']==1 and out['attempts']==3)
                elif case['scenario'] in ('stall','parent_termination'):
                    need(not (root/'child.result.json').exists() and case_costs['attempts']==1
                         and case_costs['body']==case_costs['uncertain_body']==16384
                         and case_costs['header']==case_costs['uncertain_header']==16384)
                else:
                    out=json.loads((root/'child.result.json').read_bytes())['result']
                    need(out['status']=='HOLD' and case_costs['attempts']==1)
            else:
                prep=json.loads(identity(c['preparation']['path'],c['preparation']))
                item=prep['gauge']['requests'][0]
                out=json.loads((root/'child.result.json').read_bytes())['result']
                row=out['results'][0]
                ledger=gauge.pilot.reconcile(root/'batch/window=0000/requests.jsonl',item,True)
                need(ledger['within_limits'] and not ledger['unsettled_or_ambiguous'])
                case_costs=ledger['costs']
                archive=row['archive']; native=expanded(identity(archive['gzip']['path'],archive['gzip']))
                need(len(native)==archive['uncompressed_bytes'] and
                     hashlib.sha256(native).hexdigest()==archive['uncompressed_sha256'])
                payload=json.loads(native)
                if case['scenario']=='normal':
                    need(out['complete'] and len(payload['features'])==28*24+1)
                    rows=list(csv.DictReader(io.StringIO(identity(row['daily']['path'],row['daily']).decode())))
                    need(len(rows)==28)
                    for i,x in enumerate(rows):
                        # Preserve the repository's explicitly rounded native
                        # conversion, rather than silently changing old inputs.
                        need(abs(float(x['mean_discharge_cms'])-(24*i+13)*0.0283168466)<1e-11)
                else:
                    need(not out['complete'] and row['status']=='HOLD' and
                         any(x['rel']=='next' for x in payload['links']))
            for k in accounting: accounting[k]+=case_costs[k]
            need(case_costs['attempts']==case['actual_loopback_requests'])
            outcomes.append(dict(component=case['component'],scenario=case['scenario'],costs=case_costs))
    finally:
        shutil.rmtree(base)
    need(len(outcomes)==report['actual_owned_children']==7 and accounting['attempts']==9)
    return dict(kind='history_tls_independent_readback_v1',status='PASS',actual_owned_children=7,
        restored_public_files=files,restored_public_bytes=total,accounting=accounting,scenarios=outcomes,
        qualification=dict(path=str(path.resolve()),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()),
        temporary_root_removed=not base.exists(),provider_requests=0,credentials_read=False,model_fits_started=0)


if __name__=='__main__':
    need(len(sys.argv)==2)
    print(json.dumps(verify(sys.argv[1]),indent=2,sort_keys=True))
