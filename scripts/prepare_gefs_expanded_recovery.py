#!/usr/bin/env python3
"""Offline immutable handoff after the expanded GEFS storage-reserve HOLD.

Original sources, failed namespaces, spent queries and receipts are read-only.
This producer replays the complete inherited ancestry and every retained new
metadata record. A separately reviewed resource admission must precede invoking
it in the new runtime. It has no network, process-launch or fitting interface.
"""
from __future__ import annotations
import argparse
from collections import Counter
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
OLD_ROOT = BASE/'gefs_expanded_preparation_20261212_r01'
NEW_ROOT = BASE/'gefs_expanded_recovery_20261212_r01'
DEFAULT_OUTPUT = NEW_ROOT/'handoff'
MIB = 1024**2
MAX_JSON = 32*MIB
MAX_EVIDENCE = 256*MIB
MANIFEST_LIMIT = 15*MIB
COMPLETION_LIMIT = MIB
OUTPUT_LIMIT = 16*MIB
COST_KEYS = ('requests','settled','body_bytes','header_bytes','uncertain_body_bytes','uncertain_header_bytes','unsettled_requests')
FLAGS = dict(source_adopted=False, input_release_promoted=False, fitting_authorized=False,
    model_fits_started=0, native_GRIB_GETs=0, native_acquisition_authorized=False,
    old_allowances_reset=False, article_changed=False, historical_publication_proven=False,
    source_editions_qualified=False)
EXPECTED_COSTS = dict(requests=5727,settled=5727,body_bytes=15773382,header_bytes=2293066,
    uncertain_body_bytes=0,uncertain_header_bytes=0,unsettled_requests=0)

class Hold(ValueError):
    pass

def need(ok, message='EXPANDED_RECOVERY_HANDOFF_REFUSED'):
    if not ok:
        raise Hold(message)

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def identity(path, maximum=MAX_EVIDENCE):
    p=Path(path); a=p.lstat()
    need(p.is_absolute() and p.resolve()==p and p.is_file() and not p.is_symlink()
         and a.st_nlink==1 and a.st_size<=maximum, 'Bound canonical finite regular evidence required')
    h=hashlib.sha256()
    with p.open('rb') as stream:
        for block in iter(lambda:stream.read(MIB),b''):h.update(block)
        z=os.fstat(stream.fileno())
    stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    need(stamp(a)==stamp(z)==stamp(p.lstat()), 'Evidence changed while hashing')
    return dict(path=str(p),bytes=a.st_size,sha256=h.hexdigest())

def checked(ref):
    need(type(ref) is dict and set(ref)=={'path','bytes','sha256'} and identity(ref['path'])==ref,
         'Bound evidence identity changed')
    return Path(ref['path'])

def read(path):
    p=Path(path); identity(p,MAX_JSON)
    def pairs(items):
        result={}
        for k,v in items:need(k not in result,'Duplicate JSON key');result[k]=v
        return result
    return json.loads(p.read_bytes().rstrip(b'\0'),object_pairs_hook=pairs,
        parse_constant=lambda _:need(False,'Nonfinite JSON value'))

def write_new(path,value):
    raw=canonical(value);need(len(raw)<=MAX_JSON,'Finite handoff size exceeded')
    with Path(path).open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    return identity(path)

def check_output_bound(manifest_raw,completion_raw):
    """Admit both actual serialized outputs before creating their namespace."""
    need(type(manifest_raw) is bytes and type(completion_raw) is bytes,
         'Canonical byte payloads required for output admission')
    need(len(manifest_raw)<=MANIFEST_LIMIT and len(completion_raw)<=COMPLETION_LIMIT
         and len(manifest_raw)+len(completion_raw)<=OUTPUT_LIMIT,
         'Admitted recovery preparation output bound exceeded')
    return len(manifest_raw)+len(completion_raw)

def module(ref,name):
    path=checked(ref);sys.path.insert(0,str(path.parent));old_bytecode=sys.dont_write_bytecode
    sys.dont_write_bytecode=True
    try:
        spec=importlib.util.spec_from_file_location(name,path);obj=importlib.util.module_from_spec(spec)
        sys.modules[name]=obj;spec.loader.exec_module(obj);return obj
    finally:sys.path.pop(0);sys.dont_write_bytecode=old_bytecode

def strict_flags(value):
    need(all(type(value.get(k)) is type(v) and value.get(k)==v for k,v in FLAGS.items()),
         'Source, fitting, preservation or technical-qualification flags changed')

def add_costs(reports):
    result=dict.fromkeys(COST_KEYS,0)
    for value in reports:
        need(set(value)==set(COST_KEYS),'Complete metadata cost schema required')
        for key in COST_KEYS:
            need(type(value[key]) is int and value[key]>=0,'Exact nonnegative metadata costs required')
            result[key]+=value[key]
    need(result['requests']==result['settled'] and result['uncertain_body_bytes']==result['uncertain_header_bytes']
         ==result['unsettled_requests']==0,'Unsettled or uncertain old metadata needs separate review')
    return result

def exact(method,url,start=None,end=None):
    return json.dumps([method,url,start,end],separators=(',',':'))

def counts_digest(counts):
    h=hashlib.sha256()
    for key in sorted(counts):h.update(key.encode()+b'\0'+str(counts[key]).encode()+b'\0')
    return h.hexdigest()

def closed_process(record):
    need(type(record['pid']) is int and record['pid']>0 and type(record['start_ticks']) is int,
         'Exact original process witness required')
    path=Path('/proc')/str(record['pid'])/'stat'
    try:values=path.read_text().rsplit(')',1)[1].split()
    except FileNotFoundError:return dict(expected=record,original_process_closed=True,observed_exists=False)
    need(len(values)>19,'Malformed process identity')
    ticks=int(values[19]);state=values[0]
    need(ticks!=record['start_ticks'] or state in ('Z','X'),'Original metadata process remains alive')
    return dict(expected=record,original_process_closed=True,observed_exists=True,
                observed_start_ticks=ticks,observed_state=state)

def orphan_head(raw, request_id, task, ledger_ref, old_source):
    """Virtual generation from one fully settled HEAD, never an old parent file."""
    selected=[]
    for line in raw.splitlines():
        value=json.loads(line)
        if value.get('request_id')==request_id:selected.append(value)
    requests=[v for v in selected if v['event']=='metadata_request']
    responses=[v for v in selected if v['event']=='metadata_response']
    settlements=[v for v in selected if v['event']=='metadata_settled']
    need(len(requests)==len(responses)==len(settlements)==1,'One exact settled orphan HEAD required')
    request,response=requests[0],responses[0]
    need(request['method']=='HEAD' and request['url']==task['url'] and request['body_reservation']==0
         and request['header_reservation']==16384 and response['status']==200,'Orphan query/response differs')
    charges=[v for v in selected if v['event'] in ('metadata_body_charge','metadata_header_charge')]
    need(all(type(v['observed_bytes']) is int and v['observed_bytes']>=0
             and type(v['uncertain_bytes']) is int and v['uncertain_bytes']==0 for v in charges),
         'Uncertain orphan HEAD exposure')
    body=sum(v['observed_bytes'] for v in charges if v['event']=='metadata_body_charge')
    header=sum(v['observed_bytes'] for v in charges if v['event']=='metadata_header_charge')
    need(body==0 and 0<header<=16384 and selected[0]==request and selected[-1]==settlements[0],
         'Orphan HEAD must remain body-free and exactly closed')
    headers=response['headers'];length=headers['Content-Length']
    need(type(length) is str and length.isdecimal() and int(length)>0
         and type(headers['ETag']) is str and 0<len(headers['ETag'])<=256
         and headers.get('Location') is None and headers.get('Transfer-Encoding') is None
         and headers.get('Content-Encoding') in (None,'','identity'),'Orphan generation headers differ')
    need(parsedate_to_datetime(headers['Last-Modified']).tzinfo is not None,'Dated orphan generation required')
    generation=dict(size=int(length),etag=headers['ETag'],last_modified=headers['Last-Modified'])
    return dict(kind='QUALIFIED_VIRTUAL_DERIVATION_FROM_CLOSED_HEAD',generation=generation,
        ledger=ledger_ref,request_id=request_id,request=request,response=response,
        settlement=settlements[0],source=old_source,body_bytes=body,header_bytes=header,
        original_parent_record_exists=False,index_GET_already_spent=False)

def complement(plan, completed, spent, counts, head=None):
    """Pure exact residual domain; an already spent HEAD is reuse, never a retry."""
    rows=[];queries=[];complete=set(completed)
    original={r['parent_key']:r for r in plan['rows']}
    need(len(original)==len(plan['rows'])==5208 and len(complete)==2863 and complete<=set(original),
         'Exact completed-parent partition differs')
    all_queries=[(q['method'],q['url']) for q in plan['requests']]
    need(len(all_queries)==len(set(all_queries))==10416 and len(spent)==5727 and spent<=set(all_queries),
         'Exact old spent-query set differs')
    head_seen=0
    for old in plan['rows']:
        key=old['parent_key'];task=old['task']
        if key in complete:
            need(('HEAD',task['url']) in spent and ('GET',task['url']+'.idx') in spent,
                 'A complete parent lacks both settled requests')
            continue
        known=head if head is not None and head['request']['url']==task['url'] else None
        methods=['GET'] if known else ['HEAD','GET']
        if known:
            need(('HEAD',task['url']) in spent and ('GET',task['url']+'.idx') not in spent,
                 'Qualified HEAD reuse has inconsistent spending');head_seen+=1
        else:
            need(('HEAD',task['url']) not in spent and ('GET',task['url']+'.idx') not in spent,
                 'Unqualified partial spending cannot become a fresh request')
        row=dict(parent_key=key,task=task,needed_methods=methods,head_reuse=known)
        rows.append(row)
        for method in methods:
            url=task['url']+('.idx' if method=='GET' else '')
            need((method,url) not in spent and counts[exact(method,url)]==0,
                 'A proposed query was already attempted; retry forbidden')
            queries.append(dict(method=method,url=url,ancestral_exact_attempts=0))
    need(len(rows)==2345 and len(queries)==4689 and head_seen==1 and rows[0]['head_reuse'] is not None,
         'Exact successor parent/query/HEAD-reuse count differs')
    need([(q['method'],q['url']) for q in queries]==[q for q in all_queries if q not in spent],
         'Successor query order is not the original exact complement')
    groups={}
    for i,row in enumerate(rows):
        target=row['task']['historical_targets'];need(len(target)==1,'One target per rolling parent required')
        groups.setdefault(target[0][:7],[]).append(i)
    grouped=[dict(name=name,row_indices=indices) for name,indices in sorted(groups.items())]
    need(len(grouped)==11 and grouped[0]['name']=='2022-02' and grouped[-1]['name']=='2022-12',
         'Eleven remaining source-calendar month groups required')
    return rows,queries,grouped

def prepare(output=DEFAULT_OUTPUT, *, dry_run=False):
    need(type(dry_run) is bool, 'Explicit dry-run boolean required')
    output=Path(output);need(output.is_absolute() and output.resolve()==output and not output.is_symlink(),
         'Canonical new handoff namespace required')
    need(output==NEW_ROOT/'handoff' and OLD_ROOT not in output.parents,
         'Exact separate recovery handoff namespace required')
    need(not output.exists() or (output.is_dir() and not any(output.iterdir())),
         'A populated handoff namespace cannot be resumed or overwritten')
    controls={};indexes={};records={};accepted=[];evidence=[];processes=[];reports=[];spent=set()
    def get(path=None,ref=None):
        reference=identity(Path(path)) if ref is None else ref
        value=read(checked(reference));controls[reference['path']]=reference
        return value,reference
    old_authority,old_authority_ref=get(OLD_ROOT/'remaining.authority.json')
    old_final,old_final_ref=get(OLD_ROOT/'remaining.final.json')
    watch,watch_ref=get(OLD_ROOT/'remaining.watch.final.json')
    need(old_final['status']=='HOLD' and old_final['reason']=='Expanded disjoint-union free-space reserve does not fit'
         and watch['status']=='HOLD' and watch['process_closed'] is True and watch['signals']==[],
         'Physically closed original storage-reserve HOLD required')
    strict_flags(old_authority);strict_flags(old_final);strict_flags(watch)
    old_source=old_authority['source'];engine=module(old_source,'_recovery_original_frozen_metadata')
    for ref in old_authority['sources']:checked(ref);controls[ref['path']]=ref
    plan,plan_ref=get(ref=old_authority['plan']);scope,scope_ref=get(ref=plan['scope'])
    baseline_parser=module(scope['source'],'_recovery_original_scope_parser')
    controls[scope['source']['path']]=scope['source']
    native_manifest,_=get(ref=scope['current_native_manifest'])
    ancestor=module(native_manifest['native_ancestry_replay_source'],'_recovery_frozen_ancestry')
    controls[native_manifest['native_ancestry_replay_source']['path']]=native_manifest['native_ancestry_replay_source']
    # Replay, do not merely assert, the complete216932-attempt predecessor.
    old_rows=scope['original_ancestry_ledgers']
    need(all(x['prefix'] is False for x in old_rows),'Closed whole old ledgers required')
    counts=ancestor.ancestry_counts(old_rows)
    for entry in old_rows:controls[entry['identity']['path']]=entry['identity']
    for ref in scope['metadata_ledger_refs']:
        checked(ref);controls[ref['path']]=ref
        delta,_=baseline_parser.metadata_ledger(Path(ref['path']).read_bytes());counts.update(delta)
    ref=scope['supplemental_future_ledger'];checked(ref);controls[ref['path']]=ref
    counts.update(ancestor.request_events(Path(ref['path']).read_bytes()))
    for ref in scope['current_native_ledgers']:
        checked(ref);controls[ref['path']]=ref
        delta,_=baseline_parser.native_ledger(Path(ref['path']).read_bytes());counts.update(delta)
    old_counts=dict(attempts=sum(counts.values()),distinct_keys=len(counts),counts_sha256=counts_digest(counts))
    need(old_counts==scope['full_replayed_ancestry'] and old_counts['attempts']==216932,
         'Complete predecessor lifetime ancestry changed')
    partial_group=None
    for phase in ('pilot','remaining'):
        authority,authority_ref=get(OLD_ROOT/(phase+'.authority.json'))
        final,final_ref=get(OLD_ROOT/(phase+'.final.json'))
        launch,launch_ref=get(OLD_ROOT/(phase+'.launch.json'))
        watch_launch,watch_launch_ref=get(OLD_ROOT/(phase+'.watch.launch.json'))
        need(authority['plan']==plan_ref and authority['source']==old_source and launch['authority']==authority_ref,
             'Old phase source, plan or actual-launch chain differs')
        strict_flags(final)
        processes.extend([closed_process(launch['worker']),closed_process(watch_launch['watcher'])])
        for item in final['chunks']:
            receipt,receipt_ref=get(ref=item['receipt']);acceptance,acceptance_ref=get(ref=item['acceptance'])
            group=next(g for g in authority['groups'] if g['name']==item['name'])
            rows=[plan['rows'][i] for i in group['row_indices']]
            need(engine.audit_chunk(authority,item['name'],rows,receipt)==acceptance,
                 'Old accepted chunk differs from fresh frozen replay')
            accepted.append(acceptance_ref);reports.append(receipt['costs'])
            ref=receipt['ledger'];checked(ref);controls[ref['path']]=ref
            replay=engine.replay_ledger(Path(ref['path']),engine.query_order(rows))
            need(not spent.intersection(replay['order']),'Copied/repeated new-metadata ledger prefix')
            for method,url in replay['order']:
                need(counts[exact(method,url)]==0,'New-metadata request was not an original first attempt')
                counts[exact(method,url)]+=1
            spent.update(replay['order'])
            for row,ref in zip(rows,receipt['parent_results']):
                need(row['parent_key'] not in records,'Duplicate completed parent')
                records[row['parent_key']]=ref;v=read(checked(ref));indexes[v['index_payload']['path']]=v['index_payload']
            evidence.append(dict(name=item['name'],phase=phase,receipt=receipt_ref,acceptance=acceptance_ref,
                                 ledger=receipt['ledger'],parents=len(rows),selected_native_bytes=acceptance['selected_native_bytes']))
        if phase=='remaining':
            need(len(final['chunks'])==13,'Thirteen completed monthly chunks required')
            partial_group=authority['groups'][len(final['chunks'])]
    need(len(accepted)==14 and len(records)==2776 and partial_group['name']=='2022-02',
         'Retained accepted pilot/month partition differs')
    partial_root=OLD_ROOT/'metadata/chunk=2022-02';ledger_ref=identity(partial_root/'requests.jsonl')
    controls[ledger_ref['path']]=ledger_ref
    partial_rows=[plan['rows'][i] for i in partial_group['row_indices']]
    allowed=engine.query_order(partial_rows);partial=engine.replay_ledger(checked(ledger_ref),allowed)
    need(partial['costs']==old_final['partial_costs'] and partial['order']==allowed[:175]
         and len(partial['order'])==175,'Exact interrupted query prefix or costs changed')
    reports.append(partial['costs'])
    need(not spent.intersection(partial['order']),'Partial ledger repeats an accepted query')
    for method,url in partial['order']:
        need(counts[exact(method,url)]==0,'Partial query was already attempted')
        counts[exact(method,url)]+=1
    spent.update(partial['order'])
    partial_refs=[];partial_quote=0
    for i,row in enumerate(partial_rows[:87]):
        key=hashlib.sha256(row['parent_key'].encode()).hexdigest()
        ref=identity(partial_root/'parents'/(key+'.json'));v=read(checked(ref));strict_flags(v)
        head=partial['responses'][str(2*i+1)];idx=partial['responses'][str(2*i+2)]
        need(v['task']==row['task'] and v['source']==old_source and v['plan']==plan_ref
             and head['status']==idx['status']==200,'Interrupted complete parent source/task/status differs')
        h=head['headers'];generation=dict(size=int(h['Content-Length']),etag=h['ETag'],last_modified=h['Last-Modified'])
        need(v['parent']==generation,'Interrupted parent generation differs')
        raw=checked(v['index_payload']).read_bytes()
        need(v['index_payload']['path']==str(partial_root/'indexes'/(key+'.idx'))
             and len(raw)==int(idx['headers']['Content-Length']),'Interrupted raw index identity differs')
        selected=engine.selected_ranges(row['task'],raw,generation['size'])
        price=sum(r['end']-r['start']+1 for r in selected)
        need(v['ranges']==selected and v['selected_native_bytes']==price,'Interrupted literal ranges differ')
        need(row['parent_key'] not in records,'Interrupted parent duplicates accepted evidence')
        records[row['parent_key']]=ref;indexes[v['index_payload']['path']]=v['index_payload']
        partial_refs.append(ref);partial_quote+=price
    need(len(list((partial_root/'parents').glob('*.json')))==len(list((partial_root/'indexes').glob('*.idx')))==87,
         'Unaccounted interrupted parent/index files')
    need(not (partial_root/'receipt.json').exists() and not (partial_root/'accepted.json').exists(),
         'Original partial namespace cannot be reclassified as accepted')
    head=orphan_head(checked(ledger_ref).read_bytes(),'175',partial_rows[87]['task'],ledger_ref,old_source)
    need(partial['order'][-1]==('HEAD',head['request']['url']),'Qualified orphan is not the final request')
    costs=add_costs(reports);need(costs==EXPECTED_COSTS,'Inherited response costs differ')
    full_counts=dict(attempts=sum(counts.values()),distinct_keys=len(counts),counts_sha256=counts_digest(counts))
    need(full_counts['attempts']==222659 and full_counts['distinct_keys']==220556,'Full lifetime ancestry differs')
    rows,requests,groups=complement(plan,records,spent,counts,head)
    complete=[records[row['parent_key']] for row in plan['rows'] if row['parent_key'] in records]
    known_quote=sum(item['selected_native_bytes'] for item in evidence)+partial_quote
    need(known_quote==537377461 and partial_quote==15910724,'Inherited partial native-byte quote differs')
    value=dict(kind='gefs_expanded_recovery_manifest_v1',status='OFFLINE_HANDOFF_PASS_NOT_AUTHORIZED',
        scope_plan=plan_ref,rows=rows,requests=requests,groups=groups,completed_parent_records=complete,
        prior_costs=costs,inherited_attempts=222659,inherited_distinct_keys=220556,
        full_replayed_ancestry=full_counts,predecessor_ancestry_reproduced=old_counts,
        old_source=old_source,old_authority=old_authority_ref,old_final=old_final_ref,
        old_watcher_final=watch_ref,old_scope=scope_ref,accepted_chunks=accepted,
        accepted_chunk_evidence=evidence,partial_complete_parent_records=partial_refs,
        partial_ledger=ledger_ref,qualified_orphan_HEAD=head,old_process_closure=processes,
        source=identity(Path(__file__).resolve()),known_native_byte_quote=known_quote,
        complete_parent_count=2863,complete_field_ranges=5726,unpriced_field_ranges=4690,
        missing_native_bytes=None,native_quote_is_metadata_only=True,
        exact_new_HEADs=2344,exact_new_index_GETs=2345,exact_new_requests=4689,
        query_order_sha256=digest([[q['method'],q['url']] for q in requests]),
        completed_parent_record_order_sha256=digest(complete),
        predecessor_global_unresolved_requests=scope['original_global_unresolved_requests'],
        proof_references=list(controls.values()),old_HOLD_preserved=True,
        new_HTTP_requests=0,old_namespace_modified=False,**FLAGS)
    # Rehash all explicitly consumed records/indexes/controls after analysis.
    for ref in [*controls.values(),*complete,*indexes.values()]:checked(ref)
    raw=canonical(value)
    predicted_manifest_ref=dict(path=str(output/'manifest.json'),bytes=len(raw),
        sha256=hashlib.sha256(raw).hexdigest())
    done=dict(kind='gefs_expanded_recovery_preparation_completion_v1',status='PASS',
        manifest=predicted_manifest_ref,source=value['source'],scope_plan=plan_ref,completed_parents=2863,
        successor_parents=2345,successor_requests=4689,successor_HEADs=2344,successor_index_GETs=2345,
        months=11,retained_records_rehashed=2863,retained_indexes_rehashed=2863,
        prior_costs=costs,full_replayed_ancestry=full_counts,
        orphan_HEAD_reuse_qualified=True,all_new_queries_have_zero_ancestral_attempts=True,
        original_HOLD_preserved=True,old_namespace_modified=False,new_HTTP_requests=0,
        created_utc=datetime.now(timezone.utc).isoformat(),**FLAGS)
    completion_raw=canonical(done);output_bytes=check_output_bound(raw,completion_raw)
    if dry_run:
        return dict(kind='gefs_expanded_recovery_input_check_v1',status='PASS',
            source=value['source'],manifest_preview_bytes=len(raw),
            manifest_preview_sha256=hashlib.sha256(raw).hexdigest(),
            completion_preview_bytes=len(completion_raw),total_preview_bytes=output_bytes,
            admitted_output_bytes=OUTPUT_LIMIT,
            completed_parents=2863,successor_parents=len(rows),successor_requests=len(requests),
            successor_HEADs=2344,successor_index_GETs=2345,months=len(groups),
            prior_costs=costs,full_replayed_ancestry=full_counts,
            first_request=requests[0],query_order_sha256=value['query_order_sha256'],
            all_new_queries_have_zero_ancestral_attempts=True,
            namespace_created=False,files_written=0,new_HTTP_requests=0,**FLAGS)
    output.mkdir(parents=True,exist_ok=True)
    manifest_ref=write_new(output/'manifest.json',value)
    need(manifest_ref==predicted_manifest_ref,'Manifest differs from admitted canonical payload')
    completion_ref=write_new(output/'completion.json',done)
    return dict(manifest=manifest_ref,completion=completion_ref)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,default=DEFAULT_OUTPUT)
    parser.add_argument('--check',action='store_true',help='Replay all production evidence without creating or writing a namespace')
    args=parser.parse_args()
    print(json.dumps(prepare(args.output,dry_run=args.check),sort_keys=True))
