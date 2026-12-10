#!/usr/bin/env python3
"""Run one source-bound, serial preparation packet after the corrected audit.

This runner never starts a fit or restarts an existing collector. Every child
has its own immutable plan, single-use marker, ledger and finite timeout.
"""
import argparse
from datetime import datetime, timezone
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import sys

BASE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT=BASE/'terminal_reconciliation_20261210_r01'
OLD=BASE/'overnight_input_preparation_20261210_r01'
FINAL='2026-12-11T20:00:00+00:00'
TASKS={'nwm':(128*1024,145),'usgs':(512*1024,205),
       'glofas':(128*1024,315),'reader':(256*1024,210)}
SUCCESS={'nwm':'HEAD_PACKET_COMPLETE_SOURCE_QUALIFICATION_HELD',
         'usgs':'DIAGNOSTIC_MONTH_CAPTURED',
         'glofas':'NATIVE_FIXED_REGION_VERIFIED_PHYSICAL_CORRESPONDENCE_REQUIRES_REVIEW',
         'reader':'PASS_DIAGNOSTIC_ONLY'}
FLAGS=dict(model_fits_started=0,source_adopted=False,fitting_authorized=False,
           input_release_promoted=False,article_changed=False,reference_fits_modified=False,
           existing_collectors_signalled=0,automatic_restarts=0)
_CACHE={}


def require(value,message):
    if not value:raise ValueError(message)


def load(path,name):
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s)
    sys.modules[name]=m;s.loader.exec_module(m);return m


def identity(path):
    import hashlib
    p=Path(path);require(p.is_file()and not p.is_symlink(),'Regular source/evidence required')
    h=hashlib.sha256();count=0
    with p.open('rb')as f:
        for b in iter(lambda:f.read(65536),b''):count+=len(b);h.update(b)
    return dict(path=str(p.resolve()),bytes=count,sha256=h.hexdigest())


def checked(ref):
    require(identity(ref['path'])==ref,'Bound packet evidence changed');return Path(ref['path'])


def read(path):return json.loads(Path(path).read_bytes())


def aware(value):
    d=datetime.fromisoformat(value.replace('Z','+00:00'))
    require(d.tzinfo is not None,'Aware deadline required');return d.astimezone(timezone.utc)


def validate(path):
    a=read(path)
    require(a['kind']=='terminal_reconciliation_packets_authorization_v1'and a['root_review_approved']is True,'Root reviewed packet authority required')
    require(a['source']==identity(__file__)and a['runtime']==str(ROOT),'Exact runner source/runtime required')
    require(a['python_executable']==sys.executable,'Bound interpreter required')
    require(a['expires_utc']==FINAL and datetime.now(timezone.utc)<aware(FINAL),'Finite original preparation deadline required')
    require(all(a.get(k)==v for k,v in FLAGS.items()),'Preparation authority widened')
    require(set(a['tasks'])==set(TASKS),'Exact four-packet scope required')
    for key,(cap,seconds)in TASKS.items():
        t=a['tasks'][key]
        require(t['retained_cap']==cap and t['seconds']==seconds,'Fixed packet limits required')
        for field in('source','plan','authorization'):checked(t[field])
        child_auth=read(t['authorization']['path']);child_plan=read(t['plan']['path'])
        output=child_plan['output']if key=='reader'else child_auth['output']
        require(Path(t['receipt'])==Path(output)/'receipt.json','Receipt must belong to the exact authorized packet output')
    for field in('bridge_source','bridge_certificate','supervisor_handoff','invoke_source'):checked(a[field])
    handoff=read(a['supervisor_handoff']['path'])
    require(handoff['kind']=='overnight_supervisor_zero_acquisition_handoff_v1'and handoff['stopped_process']['alive']is False and handoff['new_attempt_allowance']is False,'Stopped zero-acquisition predecessor required')
    return a


def save(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    require(len(raw)<=16384,'Compact packet report exceeded16KiB')
    with Path(path).open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return identity(path)


def resources(a):
    key=a['bridge_source']['sha256']
    if key not in _CACHE:
        b=load(checked(a['bridge_source']),'_reconciliation_bridge')
        _CACHE[key]=(b,b.resource_adapter(a['bridge_certificate']))
    b,m=_CACHE[key];b.validate_certificate(a['bridge_certificate'])
    return m


def guard(a,incoming=0):
    require(type(incoming)is int and incoming>=0,'Finite incoming retention required')
    require(datetime.now(timezone.utc)<aware(a['expires_utc']),'Packet authority expired')
    checked(a['source']);checked(a['supervisor_handoff'])
    m=resources(a);s=m.resource_snapshot(ROOT,force_deep=True);decision=m.admit_follow_on(s,incoming)
    require(decision['allowed'],'Shared admission refused: '+str(decision.get('reasons',decision)))
    return decision


def resource_guard(incoming=0):return guard(validate(ROOT/'packets.authorization.json'),incoming)


def child(a,name):
    require(name in TASKS,'Unknown packet task')
    t=a['tasks'][name];m=load(checked(t['source']),'_qualified_packet_'+name)
    result=m.execute(checked(t['plan']),checked(t['authorization']),guard=lambda incoming=0:guard(a,incoming))
    # Reuse the exact unchanged archived replay for the two old packets.
    if name in('nwm','usgs'):
        if name=='nwm':save(ROOT/'nwm.closed_replay.json',m.replay(OLD/'nwm_headers_r01/receipt.json'))
        elif result.get('native_archive'):
            import gzip,hashlib,csv,io
            archive=result['native_archive'];raw=gzip.decompress(checked(archive['gzip']).read_bytes())
            require(len(raw)==archive['uncompressed_bytes']and hashlib.sha256(raw).hexdigest()==archive['uncompressed_sha256'],'Archived gauge identity differs')
            days,summary=m.analyze(json.loads(raw),read(t['plan']['path']))
            b=io.StringIO(newline='');w=csv.DictWriter(b,fieldnames=list(days[0]));w.writeheader();w.writerows(days)
            require(b.getvalue().encode()==checked(result['daily_table']).read_bytes()and summary==result['summary'],'Gauge archived readback differs')
            save(ROOT/'usgs.closed_replay.json',dict(status='ARCHIVE_AND_BOUND_ANALYZER_REPLAY_PASS',daily_rows=len(days),independent_scientific_qualification=False,**FLAGS))
    return result


def run(a,name):
    require(name in TASKS,'Unknown packet task')
    t=a['tasks'][name]
    with(ROOT/'.packet.owner.lock').open('a+b')as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        require(not(ROOT/(name+'.started.json')).exists(),'Each packet is single-use')
        guard(a,t['retained_cap']+32768)
        save(ROOT/(name+'.started.json'),dict(task=name,plan=t['plan'],authorization=t['authorization'],started_utc=datetime.now(timezone.utc).isoformat(),**FLAGS))
        helper=load(checked(a['invoke_source']),'_qualified_packet_supervision')
        outcome=helper.invoke([sys.executable,'-B',str(Path(__file__).resolve()),'--child',name,'--authorization',str(ROOT/'packets.authorization.json')],ROOT/(name+'.child.log'),seconds=t['seconds'])
        path=Path(t['receipt']);receipt=read(path)if path.exists()else None
        if receipt is not None:
            require(receipt.get('plan')==t['plan']and receipt.get('authorization')==t['authorization'],
                    'Closed receipt does not bind the executed packet')
            require(receipt.get('source_adopted')is False and receipt.get('model_fits_started')==0,
                    'Closed packet exceeds preparation-only authority')
        success=outcome['returncode']==0 and receipt is not None and receipt.get('status')==SUCCESS[name]
        result=dict(kind='terminal_reconciliation_packet_outcome_v1',task=name,
                    status='COMPLETED_SCOPED_PREPARATION'if success else'HOLD_PACKET_RESULT',
                    execution_closed=outcome['returncode']==0 and receipt is not None,scientific_source_accepted=False,
                    receipt=identity(path)if receipt is not None else None,
                    packet_status=receipt.get('status')if receipt else None,
                    finished_utc=datetime.now(timezone.utc).isoformat(),**outcome,**FLAGS)
        save(ROOT/(name+'.outcome.json'),result)
        return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--authorization',type=Path,required=True)
    group=p.add_mutually_exclusive_group(required=True);group.add_argument('--task',choices=TASKS);group.add_argument('--child',choices=TASKS)
    args=p.parse_args();a=validate(args.authorization);r=child(a,args.child)if args.child else run(a,args.task)
    print(json.dumps(dict(status=r.get('status'),model_fits_started=0,source_adopted=False)))
if __name__=='__main__':main()
