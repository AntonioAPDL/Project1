#!/usr/bin/env python3
"""Read-only exact NLDAS/gauge residual specifications; no acquisition authority."""
from __future__ import annotations
from datetime import date,timedelta
import hashlib
import json
from pathlib import Path
import sys
from urllib.parse import urlparse,parse_qs

import prepare_historical_acquisition_readiness as readiness
import prepare_nldas_retained_reuse as nldas
import prepare_verification_gauge as gauge

pricing=readiness.pricing
BASE=readiness.BASE
SAVED_NLDAS=Path(__file__).resolve().parents[1]/'docs/model_audit/nldas_retained_reuse_20261212.json'
GAUGE_PACKET=BASE/'physical_input_readiness_20261210_r01/gauge/verification_r01/receipt.json'
need=pricing.require
FLAGS=dict(network_requests=0,credentials_read=False,acquisition_authorized=False,
           source_adopted=False,training_use_permitted=False,fitting_authorized=False,
           model_fits_started=0,article_changed=False)


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\n'


def dates(first,end):
    a,b=date.fromisoformat(first),date.fromisoformat(end)
    need(a<b,'Ordered nonempty UTC range required')
    return [(a+timedelta(days=k)).isoformat() for k in range((b-a).days)]


def missing_windows(first,end,retained):
    """Partition only missing dates; keep query endpoints outside the target set."""
    expected=set(dates(first,end));held=set()
    for start,stop in retained:
        values=set(dates(start,stop))
        need(values<=expected and not values.intersection(held),'Retained range outside calendar or overlapping')
        held.update(values)
    missing=sorted(expected-held);chunks=[]
    for day in missing:
        if chunks and chunks[-1]['month']==day[:7].replace('-','') and chunks[-1]['end_exclusive']==day:
            chunks[-1]['end_exclusive']=(date.fromisoformat(day)+timedelta(days=1)).isoformat()
            chunks[-1]['days']+=1
        else:chunks.append(dict(month=day[:7].replace('-',''),start_day=day,
            end_exclusive=(date.fromisoformat(day)+timedelta(days=1)).isoformat(),days=1))
    need(sum(c['days'] for c in chunks)+len(held)==len(expected),'Calendar partition changed')
    return chunks,dict(calendar_days=len(expected),retained_query_dates=len(held),missing_query_dates=len(missing))


def gauge_record(evidence,reference,*,diagnostic=False,task=None,summary=None,summary_reference=None):
    v=evidence.checked(reference)
    need(v['source_adopted'] is False and v['fitting_authorized'] is False,
         'Retained gauge capture must not authorize training')
    if not diagnostic:
        need(v['status']=='VERIFICATION_NATIVE_DIAGNOSTIC_CAPTURED'
             and v['training_use_permitted'] is False and v['verification_only'] is True,
             'Expected immutable verification-only month')
    task=task or v['task'];start=task['start_day'];end=task['end_exclusive']
    chunk=dict(month=start[:7].replace('-',''),start_day=start,end_exclusive=end,days=len(dates(start,end)))
    expected=gauge.task(chunk)
    actual_url,expected_url=urlparse(task['url']),urlparse(expected['url'])
    need(task['method']=='GET' and actual_url.scheme==expected_url.scheme
         and actual_url.netloc==expected_url.netloc and actual_url.path==expected_url.path
         and not actual_url.fragment
         and parse_qs(actual_url.query,strict_parsing=True)==parse_qs(expected_url.query,strict_parsing=True)
         and type(task['max_body_bytes']) is int and 0<task['max_body_bytes']<=8*1024**2,
         'Exact retained gauge scientific query differs')
    account=v['accounting'];cost=account['costs']
    need(account['within_limits'] is True and account['unsettled_or_ambiguous'] is False
         and type(cost['attempts']) is int and cost['attempts']==1
         and all(type(cost[k]) is int and cost[k]==0 for k in ('uncertain_body','uncertain_header')),
         'Gauge capture must retain settled one-attempt accounting')
    archive=v['native_archive'] if diagnostic else v['archive']
    evidence.raw(archive['gzip']['path'],archive['gzip'])
    need(0<archive['gzip']['bytes']<=archive['uncompressed_bytes']<=task['max_body_bytes'],
         'Gauge compressed native identity or bound differs')
    return dict(receipt=reference,task=task,native_archive=archive,
        query_days=chunk['days'],numerical_days=(summary or v['summary'])['numerically_complete_days'],
        reconciled_summary=summary_reference,
        prior_costs=cost,training_reuse_authorized=False,native_reparsed_here=False)


def build():
    evidence=pricing.Evidence()
    saved,proposal_ref=evidence.document(SAVED_NLDAS)
    fresh=nldas.build()
    need(saved['kind']==fresh['kind'] and saved['status']==fresh['status']
         and all(saved[k]==fresh[k] for k in ('conditional_reuse','conditional_residual',
             'historical_spending','source_evidence')),'Retained NLDAS proof changed')
    need(all(saved[k] is False for k in ('acquisition_authorized','reuse_authorized','source_adopted',
         'historical_publication_proven','fitting_authorized')),'Historical NLDAS gate changed')
    # Reuse the established summary/series/ancestry checks before preparing queries.
    loaded={k:evidence.document(v) for k,v in readiness.PATHS.items()}
    documents={k:x[0] for k,x in loaded.items()};refs={k:x[1] for k,x in loaded.items()}
    readiness.checked_envelope(documents['envelope'],evidence)
    readiness.gauge_samples(documents,refs,evidence)
    verification=readiness.verification_scope(documents['verification_policy'],documents['verification_replay'],
                                             refs['verification_policy'])
    packet,packet_ref=evidence.document(GAUGE_PACKET)
    need(packet['training_use_permitted'] is False and packet['verification_only'] is True
         and len(packet['monthly_receipts'])==24,'Exact retained verification packet required')
    early_plan=evidence.checked(documents['january1993']['plan'])
    reuse=[gauge_record(evidence,refs['january1993'],diagnostic=True,task=early_plan['task']),
           gauge_record(evidence,refs['january2010_original'],diagnostic=True,
               summary=documents['january2010_reconciliation']['summary'],
               summary_reference=refs['january2010_reconciliation']),
           gauge_record(evidence,refs['december2022'],diagnostic=True)]
    reuse.extend(gauge_record(evidence,ref) for ref in packet['monthly_receipts'])
    need(len({x['native_archive']['gzip']['path'] for x in reuse})==27,'Duplicate gauge native object')
    chunks,counts=missing_windows('1993-01-01','2023-01-23',
        [(x['task']['start_day'],x['task']['end_exclusive']) for x in reuse])
    need(counts==dict(calendar_days=10979,retained_query_dates=791,missing_query_dates=10188)
         and len(chunks)==335,'Reviewed gauge calendar changed')
    queries=[gauge.task(chunk) for chunk in chunks]
    costs={k:sum(row['prior_costs'][k] for row in reuse) for k in
        ('attempts','body','header','uncertain_body','uncertain_header')}
    residual=fresh['conditional_residual']
    result=dict(kind='remaining_history_preparation_v1',status='EXACT_REQUEST_PREPARATION_COMPLETE_SCIENCE_HELD',
        nldas=dict(proposal=proposal_ref,retained_proof_recomputed=True,
            retained_fields=4,retained_months=2,retained_target_dates=56,
            historical_spending=fresh['historical_spending'],residual_month_indices=residual['month_indices'],
            request_count=residual['request_count'],auth_requests=residual['auth_requests'],
            science_requests=residual['public_science_requests'],target_dates=residual['target_dates'],
            requests_sha256=residual['requests_sha256'],fresh_reservation_caps=residual['fresh_reservation_caps'],
            exact_requests_location='conditional_residual.requests in the hash-bound proposal',
            owned_worker_month_indices_compatible=True,live_contract_created=False,
            source_evidence=fresh['source_evidence']),
        gauge=dict(start='1993-01-01',end_exclusive='2023-01-23',**counts,
            query_coverage_is_not_numerical_or_quality_completeness=True,
            retained_objects=reuse,retained_verification_packet=packet_ref,
            spent_scope='ONLY_THE_27_RETAINED_CAPTURE_REQUESTS_NOT_PROJECT_LIFETIME',spent_costs=costs,
            requests=queries,request_count=len(queries),requests_sha256=hashlib.sha256(canonical(queries)).hexdigest(),
            prospective_no_retry_body_ceiling=sum(x['max_body_bytes'] for x in queries),
            prospective_no_retry_header_ceiling=len(queries)*16384,
            unexpected_next_link='HOLD_NO_AUTOMATIC_PAGINATION',
            native_hashes_checked=True,native_archives_decompressed_here=0,
            first_origin_training_last_target='2021-01-22',
            verification_quality_summary=verification,training_edition_and_quality_still_require_qualification=True),
        storage=dict(native='One immutable lossless compressed object per exact response',
            derived='One shared UTC physical/log1p table with source, availability and quality masks',
            origin_model_storage='References only; no duplicate histories',
            prospective_full_history_retention_ceiling=None,prospective_full_history_peak_disk_ceiling=None,
            fresh_joint_physical_admission_required=True),
        next_gates=['Historical numerical edition and publication evidence',
            'Separate gauge training quality and historical edition decision',
            'Source-bound live worker contract and retained-reuse adapter qualification',
            'Cadence/pagination, resource, failure and closeout qualification',
            'First complete physical bundle, nine no-fit mappings, then boundary/season expansion'],**FLAGS)
    for ref in list(evidence.refs.values()):evidence.raw(ref['path'],ref)
    result['bound_inputs']=list(evidence.refs.values())
    result['producer_sources']=[evidence.raw(Path(m.__file__).resolve())[1] for m in
        (readiness,nldas,gauge,pricing)]
    result['producer_sources'].append(evidence.raw(Path(__file__).resolve())[1])
    need(len(canonical(result))<=1024**2,'Compact history preparation report exceeded')
    return result


def main():
    def offline(event,args):
        if event.startswith(('socket.','subprocess.','os.system','os.exec','os.posix_spawn')):
            raise RuntimeError('READ_ONLY_HISTORY_PREPARATION_REFUSED')
        if event=='open' and isinstance(args[0],(str,bytes)):
            name,mode,flags=args
            import os
            if '.netrc' in os.fsdecode(name) or (isinstance(mode,str) and any(c in mode for c in 'wax+'))\
               or isinstance(flags,int) and flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
                raise RuntimeError('READ_ONLY_HISTORY_PREPARATION_REFUSED')
    sys.dont_write_bytecode=True;sys.addaudithook(offline)
    print(json.dumps(build(),sort_keys=True,indent=2,allow_nan=False))


if __name__=='__main__':main()
