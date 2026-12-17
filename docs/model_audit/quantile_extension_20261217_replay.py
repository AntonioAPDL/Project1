#!/usr/bin/env python3
"""Verify the immutable December 17 capture and its six restart receipts; no fit."""
import json
from pathlib import Path
import sys

REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO/'scripts'))
import qualify_quantile_extension as e

def replay():
    x=e.q.read(REPO/'docs/model_audit/quantile_extension_execution_20261217.json')
    for key in ('campaign','source_snapshot','fixture_proof','health_capture','restart_review','covariance_review'):
        e.q.checked(x[key])
    for ref in x['trace_captures']:e.q.checked(ref)
    c=e.q.read(x['campaign']['path']);e.scope(c)
    snapshot=e.q.read(x['source_snapshot']['path'])
    for ref in snapshot['files']:e.q.checked(ref)
    for ref in e.q.read(x['fixture_proof']['path'])['receipts']:
        e.q.checked(ref)
        for code in e.q.read(ref['path'])['diagnostic_code']:
            rel=Path(code['path']).relative_to(snapshot['repository'])
            frozen=e.q.ref(Path(c['snapshot']['path']).parent/'source'/rel)
            e.q.need(frozen['sha256']==code['sha256'],'PREFLIGHT_FROZEN_CODE_DIFFERS')
    prefixes={}
    for ref in x['trace_captures']:
        ident=Path(ref['path']).name[:-6]
        rows=e.trace_rows(Path(ref['path']));old=e.trace_rows(Path(c['prior_evidence'][ident][0]['path']))[:300]
        e.q.need(rows[:300]==old[:min(300,len(rows))],'CAPTURE_PREFIX_DIFFERS')
        prefixes[ident]=len(rows)
    review=e.q.read(x['restart_review']['path'])
    e.q.need(review['status']=='PASS_ALL_SIX_SYNTHETIC_RESTARTS' and review['qualified_fixtures']==6,
             'RESTART_REVIEW_DIFFERS')
    for item in review['rows']:
        e.q.checked(item['receipt']);e.q.checked(item['checkpoint'])
    e.q.need(e.q.read(x['covariance_review']['path'])['inference_changed'] is False,'OBJECTIVE_REVIEW_SCOPE')
    return dict(status='PASS_FROZEN_EXECUTION_REPLAY',captured_sweeps=prefixes,
        qualified_restart_fixtures=6,calibration_agreed=False,reference_replacement=False,
        note='Dated capture; use the live checker for current progress.')

if __name__=='__main__':print(json.dumps(replay(),indent=2))
