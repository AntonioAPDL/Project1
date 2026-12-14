"""Exact residual plans connected to existing Session and gauge transport APIs.

No transport/credential/custody defaults or launch CLI are provided. Real source
eligibility and a qualified owned live child remain caller requirements. The
current qualification invokes these APIs only inside an offline owned child.
"""
from __future__ import annotations
import gzip
import hashlib
import json
import os
from pathlib import Path
import time
from urllib.parse import urlparse,parse_qs

import audit_nldas_monthly_campaign as independent
import nldas_monthly_campaign as campaign
import nldas_monthly_session as session
from shared_gefs_weather import Evidence,canonical,digest,need

FLAGS=dict(source_adopted=False,training_use_permitted=False,fitting_authorized=False,
           model_fits_started=0,article_changed=False,live_contract_created=False)


def validate_preparation(p):
    need(p['kind']=='remaining_history_preparation_v1'
         and p['status']=='EXACT_REQUEST_PREPARATION_COMPLETE_SCIENCE_HELD', 'Exact held history preparation required')
    need(all(p[k] is False for k in ('source_adopted','training_use_permitted','fitting_authorized',
        'acquisition_authorized','credentials_read')) and type(p['network_requests']) is int
        and p['network_requests']==0,'Preparation cannot authorize acquisition')
    n=p['nldas'];g=p['gauge']
    need(n['residual_month_indices']==list(range(1,332)) and n['request_count']==993
         and n['retained_fields']==4 and n['retained_months']==2,'Exact NLDAS residual required')
    need(g['request_count']==len(g['requests'])==335 and
         hashlib.sha256(canonical(g['requests'])).hexdigest()==g['requests_sha256'], 'Gauge request domain changed')
    for task in g['requests']:
        url=urlparse(task['url'])
        need(task['method']=='GET' and task['name']==task['start_day'][:7].replace('-','')
             and task['max_body_bytes']==4*1024**2 and url.scheme=='https'
             and url.netloc=='api.waterdata.usgs.gov' and url.path=='/ogcapi/v1/collections/continuous/items'
             and not url.fragment and parse_qs(url.query,strict_parsing=True)==dict(f=['json'],
                 time_series_id=['81fdf73e98614040959b5c3b2dcc7423'],limit=['10000'],
                 datetime=[task['start_day']+'T00:00:00Z/'+task['end_exclusive']+'T00:00:00Z']),
             'Gauge scientific query differs')
    return p


def batch_plan(p,component,selection):
    validate_preparation(p)
    return _batch_plan(p,component,selection,digest(p))


def _batch_plan(p,component,selection,preparation_digest):
    need(type(selection) in (list,tuple) and 1<=len(selection)<=2 and
         all(type(x) is int for x in selection) and list(selection)==sorted(set(selection)),
         'One or two explicit ordered units required')
    if component=='nldas':
        need(set(selection)<=set(p['nldas']['residual_month_indices']),'Retained NLDAS boundaries must not be downloaded')
        requests=[dict(month_index=i,canonical_index=3*i+j,**campaign.expected_request(3*i+j))
                  for i in selection for j in range(3)]
        prior=p['nldas']['historical_spending']
    else:
        need(component=='gauge' and set(selection)<=set(range(335)),'Unassigned gauge unit')
        requests=[p['gauge']['requests'][i] for i in selection];prior=p['gauge']['spent_costs']
    return dict(kind='prepared_history_batch_v1',component=component,selection=list(selection),requests=requests,
        request_count=len(requests),requests_sha256=digest(requests),preparation_sha256=preparation_digest,
        preserved_prior_spending=prior,automatic_retries=0,automatic_pagination=False,**FLAGS)


def schedules(p):
    validate_preparation(p)
    bound=digest(p)
    return {name:[_batch_plan(p,name,units[i:i+2],bound) for i in range(0,len(units),2)] for name,units in
        [('nldas',p['nldas']['residual_month_indices']),('gauge',list(range(335)))]}


def admit(plan,phase,qualification_gate,resource_guard,owned_gate,deadline,clock=time.monotonic):
    need(all(callable(x) for x in (qualification_gate,resource_guard,owned_gate,clock)), 'Explicit admission callbacks required')
    need(clock()<deadline,'History batch expired')
    context=json.loads(canonical(dict(component=plan['component'],selection=plan['selection'],
        requests_sha256=plan['requests_sha256'],maximum_requests=plan['request_count'])))
    need(qualification_gate(phase,context) is True,'HOLD_SOURCE_QUALIFICATION')
    need(clock()<deadline and owned_gate(phase,context) is True,'HOLD_OWNED_EXECUTION')
    need(resource_guard(phase,context) is True and clock()<deadline,'HOLD_RESOURCE_OR_DEADLINE')
    need(qualification_gate(phase,context) is True,'HOLD_SOURCE_QUALIFICATION')


def claim(root,plan):
    root=Path(root)
    need(root.is_dir() and root.resolve()==root and root.stat().st_uid==os.geteuid()
         and root.stat().st_mode&0o777==0o700,'Caller-owned private batch directory required')
    raw=canonical(dict(kind='prepared_history_batch_claim_v1',plan_sha256=digest(plan),**FLAGS))
    with (root/'batch.claim.json').open('xb') as out:out.write(raw);out.flush();os.fsync(out.fileno())
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def run_nldas(p,plan,root,*,qualification_gate,resource_guard,owned_gate,session_options,clock=time.monotonic):
    need(plan==batch_plan(p,'nldas',plan['selection']),'Changed NLDAS batch plan')
    need(set(session_options)=={'publisher','credential_loader','connection_factory','fixed_control_bytes',
         'review_deadline','closeout_deadline'},'Explicit existing Session options required')
    deadline=session_options['review_deadline']
    admit(plan,'INITIAL',qualification_gate,resource_guard,owned_gate,deadline,clock)
    claim(root,plan);payload=Path(root)/'session';payload.mkdir(mode=0o700)
    def qualification(phase,context):
        admit(plan,phase,qualification_gate,resource_guard,owned_gate,deadline,clock)
        return True
    # Existing Session invokes the caller guard separately on closeout as well.
    s=session.Session(artifact_root=payload,selected_months=tuple(plan['selection']),
        qualification_gate=qualification,resource_guard=resource_guard,monotonic=clock,**session_options)
    report=s.run()
    replay=None;replay_error=None
    if report['campaign_receipt'] is not None:
        try:replay=independent.verify_receipt(report['campaign_receipt'],payload,selected_months=tuple(plan['selection']))
        except Exception as error:replay_error=type(error).__name__
    need(report['campaign_receipt'] is None or report['campaign_receipt']['state']['attempts']<=plan['request_count'],
         'Residual request ceiling exceeded')
    return dict(kind='prepared_nldas_batch_result_v1',status='TECHNICAL_BATCH_COMPLETE' if
        report['status']=='OFFLINE_SELECTED_SCOPE_COMPLETE' and replay is not None and replay_error is None else 'HOLD',
        session=report,independent_replay=replay,independent_failure_type=replay_error,
        retained_boundary_fields_reused_by_reference=4,preserved_prior_spending=plan['preserved_prior_spending'],
        new_scope_does_not_reset_prior_costs=True,**FLAGS)


def capture_gauge_window(task,directory,context,*,transport,guard,deadline):
    """Use the existing wire reader/UTC operator; archive before interpreting flags."""
    import prepare_verification_gauge as gauge
    directory=Path(directory);directory.mkdir(mode=0o700)
    ledger=directory/'requests.jsonl'
    def event(name,**fields):
        if name=='wire_charge':return
        raw=canonical(dict(event=name,**fields))
        need(len(raw)<=32768 and (ledger.stat().st_size if ledger.exists() else 0)+len(raw)<=65536,
             'Gauge ledger exceeded bound')
        guard('BEFORE_GAUGE_LEDGER',dict(event=name,incoming_bytes=len(raw)))
        with ledger.open('ab') as out:out.write(raw);out.flush();os.fsync(out.fileno())
    b=dict(task=task,allowed_tasks=[task],attempts=0,body=0,header=0,uncertain_body=0,uncertain_header=0,
        deadline=deadline,event=event)
    report=dict(task=task,status='HOLD',**FLAGS)
    try:
        raw,_=transport(task,b);packed=gzip.compress(raw,compresslevel=9,mtime=0)
        need(gzip.decompress(packed)==raw,'Gauge native compression changed content')
        guard('BEFORE_GAUGE_NATIVE',dict(incoming_bytes=len(packed)))
        report['archive']=dict(gzip=gauge.pilot.modern.save_raw(directory/'native.response.json.gz',packed),
            uncompressed_bytes=len(raw),uncompressed_sha256=hashlib.sha256(raw).hexdigest())
        rows,summary,encoding,boundaries=gauge.analyze(raw,context,task)
        report.update(status='GAUGE_HISTORY_CANDIDATE_CAPTURED',summary=summary,
            qualifier_encoding=encoding,boundaries=boundaries)
        report['daily']=gauge.pilot.modern.save_raw(directory/'daily.candidate.csv',gauge.table_bytes(rows))
    except Exception as error:
        report['failure_type']=type(error).__name__
    report['accounting']=gauge.pilot.reconcile(ledger,task,b['attempts']>0) if ledger.exists() else dict(
        costs=dict(attempts=0,body=0,header=0,uncertain_body=0,uncertain_header=0),within_limits=True,
        unsettled_or_ambiguous=False)
    guard('BEFORE_GAUGE_RECEIPT',dict(incoming_bytes=32768))
    raw=canonical(report);need(len(raw)<=32768,'Gauge receipt exceeded bound')
    gauge.pilot.modern.save_raw(directory/'receipt.json',raw)
    return report


def run_gauge(p,plan,root,*,qualification_gate,resource_guard,owned_gate,analysis_context,
              transport,deadline,closeout_deadline,clock=time.monotonic):
    need(plan==batch_plan(p,'gauge',plan['selection']),'Changed gauge batch plan')
    need(deadline<closeout_deadline,'Separate gauge closeout deadline required')
    admit(plan,'INITIAL',qualification_gate,resource_guard,owned_gate,deadline,clock)
    claim(root,plan);results=[]
    def guard(phase,context):
        closeout=phase in ('BEFORE_GAUGE_NATIVE','BEFORE_GAUGE_RECEIPT') or\
            phase=='BEFORE_GAUGE_LEDGER' and context['event']!='request'
        if closeout:
            need(clock()<closeout_deadline and owned_gate(phase,context) is True,'HOLD_CLOSEOUT_CUSTODY_OR_CLOCK')
        else:admit(plan,phase,qualification_gate,resource_guard,owned_gate,deadline,clock)
        need(resource_guard(phase,context) is True,'HOLD_RESOURCE_GAUGE_WRITE')
    for index,task in zip(plan['selection'],plan['requests']):
        directory=Path(root)/('window=%04d'%index)
        try:
            guard('BEFORE_GAUGE_WINDOW',dict(incoming_bytes=2*task['max_body_bytes']+98304))
            report=capture_gauge_window(task,directory,analysis_context,
                transport=transport,guard=guard,deadline=deadline)
        except Exception as error:
            report=dict(task=task,status='HOLD',failure_type=type(error).__name__,**FLAGS)
            ledger=directory/'requests.jsonl'
            if ledger.exists():
                import prepare_verification_gauge as gauge
                report['accounting']=gauge.pilot.reconcile(ledger,task,True)
            else:report['request_not_started']=True
        results.append(report)
        if report['status']!='GAUGE_HISTORY_CANDIDATE_CAPTURED':break
    return dict(kind='prepared_gauge_batch_result_v1',results=results,
        complete=len(results)==plan['request_count'] and all(x['status']=='GAUGE_HISTORY_CANDIDATE_CAPTURED' for x in results),
        preserved_prior_spending=plan['preserved_prior_spending'],**FLAGS)
