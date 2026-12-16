#!/usr/bin/env python3
"""Capture a read-only health review, or replay its frozen numerical traces."""
import argparse
import csv
import datetime as dt
import json
from pathlib import Path
import shutil
import subprocess
import sys
from zoneinfo import ZoneInfo

REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO/'scripts'))
import qualify_quantile_iteration as q
from check_quantile_iteration_diagnostic import health


def vector(x): return x if isinstance(x,list) else [x]


def summarize(rows,tolerances):
    def metrics(row):
        m=row['metrics'];b=[x for x in m.values() if isinstance(x,dict) and 'mean_sd_rms' in x]
        return dict(mean_sd_rms=max(x['mean_sd_rms'] for x in b),
            mean_sd_max=max(x['mean_sd_max'] for x in b),
            covariance_relative_max=max(x['covariance_relative_max'] for x in b),
            sigma_relative=max(vector(m['sigma_relative_by_source'])),
            gamma_scaled=max(vector(m['gamma_scaled_by_source'])),
            consumed_factor_moments=m['consumed_factor_moment_max'],
            latent_relative=max(x['maximum'] for x in m['latent'].values()))
    q.need([x['iteration'] for x in rows]==list(range(1,len(rows)+1)), 'NONCONTIGUOUS_TRACE')
    last=metrics(rows[-1]);past=metrics(rows[max(1,len(rows)-26)])
    ratios={k:v/tolerances[k] for k,v in last.items()}
    return dict(iterations=len(rows),latest=last,threshold_ratios=ratios,
        change_over_last_25={k:last[k]/past[k] if past[k] else None for k in last},
        largest_threshold_excesses=sorted(ratios,key=ratios.get,reverse=True)[:3],
        total_passing_sweeps=sum(x['scaled_map_screen'] for x in rows),
        latest_pass=rows[-1]['scaled_map_screen'],source_counts=vector(rows[-1]['source_counts']),
        legacy_current=rows[-1]['legacy_current'])


def replay(out):
    manifest=q.read(out/'manifest.json')
    q.checked(manifest['source'])
    for item in manifest['files']: q.checked(item)
    for item in manifest['immutable_references']: q.checked(item)
    c=q.read(out/'campaign.json');h=q.read(out/'health.json');state=q.read(out/'state.json')
    results={}
    for path in sorted((out/'traces').glob('*.jsonl')):
        rows=[json.loads(x) for x in path.read_text().splitlines()]
        x=summarize(rows,q.read(out/'iteration_policy.json')['tolerances'])
        expected=[4014] if '-U-' in path.stem else [4014,5469,4097]
        q.need(all(vector(r['source_counts'])==expected for r in rows),'OBSERVED_COUNTS_CHANGED')
        csv_path=out/'traces'/(path.stem+'.csv')
        if csv_path.exists():
            data=list(csv.DictReader(csv_path.open()))
            data=[r for r in data if int(r['iter'])<=x['iterations']]
            x['health_flags']=dict(inverse_moment_flagged_sweeps=sum(r['flag_e_inv_u_extreme']=='TRUE' for r in data),
                nonfinite_state_sweeps=sum(r['flag_nonfinite_state']=='TRUE' for r in data),
                latest_frozen=data[-1]['frozen'],maximum_inverse_moment=max(float(r['max_E_inv_u']) for r in data),
                last_history_nonfinite_slots=int(data[-1]['hist_E_u_nonfinite_n']))
        if path.stem in h['active']:
            started=dt.datetime.fromisoformat(h['active'][path.stem]['started_utc'])
            sampled=dt.datetime.fromisoformat(h['checked_pacific'])
            elapsed=(sampled-started).total_seconds();per_sweep=elapsed/x['iterations']
            estimate=sampled+dt.timedelta(seconds=max(0,300-x['iterations'])*per_sweep)
            x['timing']=dict(elapsed_seconds=elapsed,mean_seconds_per_sweep_including_setup=per_sweep,
                estimated_300_sweep_time_pacific=estimate.astimezone(ZoneInfo('America/Los_Angeles')).isoformat(),
                meaning='Extrapolation to iteration cap, not a convergence prediction')
        else:
            x['timing']=dict(elapsed_seconds=state['completed'][path.stem]['execution']['elapsed_seconds'],
                meaning='Completed worker wall time; no refit')
        results[path.stem]=x
    return dict(checked_pacific=h['checked_pacific'],status=h['status'],
        quantile_returned=h['quantile_returned'],quantile_remaining=h['quantile_remaining'],
        active=len(h['active']),queued=h['quantile_remaining']-len(h['active']),
        gaussian_reused=h['gaussian_reused'],trace_reviews=results,
        checkpoint_parity=q.read(out/'checkpoint_parity.json'),
        completed_quantile_reviews=q.read(out/'completed_review.json'),
        campaign_bytes_verified=True,posterior_accuracy_assessed=False,
        calibration_agreed=False,verification_read=False)


def capture(out):
    q.need(not out.exists(),'PRESERVE_EXISTING_HEALTH_REVIEW');out.mkdir(parents=True)
    pointer=q.read(REPO/'config/current_quantile_iteration_diagnostic.json')
    r=Path(pointer['runtime'])
    for _ in range(3):
        h=health(pointer);s=q.read(r/'state.json')
        if set(h['active'])==set(s['active']) and h['quantile_returned']==sum(
                not k.startswith('N-') for k in s['completed']):break
    else:raise ValueError('RETRY_CAPTURE_AFTER_STATE_TRANSITION')
    for item in s['input_files']:q.checked(item)
    for item in s['completed'].values():
        q.checked(item['receipt']);q.checked(q.read(item['receipt']['path'])['forecast'])
    q.write(out/'health.json',h,exclusive=True)
    q.write(out/'state.json',s,exclusive=True)
    for name in ('campaign.json','iteration_policy.json'):shutil.copyfile(r/name,out/name)
    traces=out/'traces';traces.mkdir()
    for ident in set(h['active'])|{k for k in s['completed'] if not k.startswith('N-')}:
        path=r/'drivers'/ident/'iteration_metrics.jsonl'
        lines=[x for x in path.read_text().splitlines(keepends=True) if x.endswith('\n')]
        n=h['active'][ident]['completed_sweeps'] if ident in h['active'] else q.read(
            s['completed'][ident]['receipt']['path'])['iterations']
        (traces/(ident+'.jsonl')).write_text(''.join(lines[:n]))
        path=r/'drivers'/ident/'diagnostics/vb_iteration/fit_iteration_health_summary.csv'
        if path.exists():
            lines=[x for x in path.read_text().splitlines(keepends=True) if x.endswith('\n')]
            (traces/(ident+'.csv')).write_text(''.join(lines))
    command=r'''args<-commandArgs(TRUE);r<-args[1];out<-args[2];answer<-list()
      old<-dirname(r)
      for(id in c('AL-M-T1.q05','exAL-U-T1.q05','exAL-M-T1.q05')){
        p<-file.path(r,'drivers',id,'prediction_0150.rds');if(!file.exists(p))next
        a<-readRDS(p);b<-readRDS(file.path(old,'real_data_diagnostic_20261215_r01','jobs',id,'forecast.rds'))
        answer[[id]]<-list(iteration=a$iteration,all_finite=all(is.finite(a$forecast_log1p)),
          exact_forecast_parity=identical(a$forecast_log1p,b$forecast_log1p),
          maximum_absolute_difference=max(abs(a$forecast_log1p-b$forecast_log1p)))
        stopifnot(answer[[id]]$exact_forecast_parity)
      }
      jsonlite::write_json(answer,file.path(out,'checkpoint_parity.json'),auto_unbox=TRUE,pretty=TRUE)
      source(file.path(r,'source/R/calibration/real_diagnostic.R'))
      source(file.path(r,'source/R/calibration/real_diagnostic_report.R'))
      state<-qd_read(file.path(out,'state.json'));campaign<-qd_read(file.path(r,'campaign.json'))
      answer<-list()
      for(id in setdiff(names(state$completed),c('N-U-T1','N-M-T0','N-M-T1'))){
        receipt<-qd_read(qd_checked(state$completed[[id]]$receipt))
        fit<-readRDS(qd_checked(receipt$forecast))
        answer[[id]]<-list(iterations=fit$iterations,numerical_status=fit$numerical_status,
          legacy_current_satisfied=fit$legacy_current_satisfied,
          checks=qd_review_result(fit,receipt,campaign))
      }
      jsonlite::write_json(answer,file.path(out,'completed_review.json'),auto_unbox=TRUE,pretty=TRUE)'''
    (out/'checkpoint_review.R').write_text(command)
    subprocess.run(['Rscript','--vanilla',str(out/'checkpoint_review.R'),str(r),str(out)],check=True,timeout=60)
    immutable=[]
    for ident in q.read(out/'checkpoint_parity.json'):
        immutable.extend([q.ref(r/'drivers'/ident/'prediction_0150.rds'),
            q.ref(r.parent/'real_data_diagnostic_20261215_r01/jobs'/ident/'forecast.rds')])
    for ident in q.read(out/'completed_review.json'):
        item=s['completed'][ident]['receipt'];receipt=q.read(item['path'])
        immutable.extend([item,receipt['forecast']])
    q.write(out/'manifest.json',dict(kind='quantile_iteration_read_only_health_snapshot_v1',
        runtime=str(r),created_utc=q.timestamp(),source=q.ref(Path(__file__)),
        files=[q.ref(p) for p in sorted(out.rglob('*')) if p.is_file()],
        immutable_references=immutable,
        no_fitting_or_controller_change=True),exclusive=True)
    result=replay(out);q.write(out/'review.json',result,exclusive=True);return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['capture','replay']);p.add_argument('--audit',type=Path,required=True)
    a=p.parse_args();result=capture(a.audit) if a.action=='capture' else replay(a.audit)
    if a.action=='replay':
        q.need(result==q.read(a.audit/'review.json'),'FROZEN_REVIEW_NOT_REPRODUCIBLE')
    print(json.dumps(result,indent=2))
