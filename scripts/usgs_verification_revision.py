#!/usr/bin/env python3
"""Version finalized calibration targets and hand off saved-forecast scoring; no refits."""
import argparse,copy,csv,datetime as dt,gzip,hashlib,json,os,signal,subprocess,sys,time
from pathlib import Path
from decimal import Decimal
import discount_screen as ds
from qualify_precalibration import checked,need,read,ref,write,timestamp
from gauge_boundary_candidate import integrate,clipped_segment_reference
REPO=Path(__file__).resolve().parents[1]
ROOT=ds.ROOT/'usgs_verification_revision_20261221_r01'
SOURCE=ds.ROOT/'discount_continuation_execution_20261221_r01'
GAUGE=Path('/home/jaguir26/project1_ucsc_phd_input_acceptance_20261214_r01/observations/gauge_utc.csv')
OCT=ds.ROOT/'physical_input_readiness_20261210_r01/gauge/verification_r01/202110/native.response.json.gz'
DEC=ds.ROOT/'physical_input_readiness_20261210_r01/gauge/verification_r01/202112/native.response.json.gz'
SERIES='81fdf73e98614040959b5c3b2dcc7423'

def accepted_quality(signature):
    q=json.loads(signature)
    return q['approval_status']=='Approved' and set(q.get('qualifier') or [])<={'REVISED'}

def points(document,legacy=False):
    result={}
    if legacy:
        series=document.get('value',{}).get('timeSeries',[])
        # The same gauge discharge series only; no stage-to-flow conversion.
        rows=[]
        for s in series:
            if s['variable']['variableCode'][0]['value']!='00060':continue
            need(s['sourceInfo']['siteCode'][0]['value']=='11160500','LEGACY_GAUGE_CHANGED')
            for values in s['values']:
                for r in values['value']:
                    flags=r.get('qualifiers',[])
                    rows.append(dict(time=r['dateTime'],value=r['value'],unit_of_measure='ft^3/s',
                      approval_status='Approved' if 'A' in flags else 'Provisional',
                      qualifier=[{'e':'ESTIMATED','R':'REVISED'}.get(f,f) for f in flags if f!='A']))
    else:
        need(document['type']=='FeatureCollection' and not any(x.get('rel')=='next' for x in document.get('links',[])), 'INCOMPLETE_NATIVE_PAGE')
        rows=[]
        for f in document['features']:
            r=f['properties'];need(r['time_series_id']==SERIES and r['monitoring_location_id']=='USGS-11160500' and r['parameter_code']=='00060','NATIVE_SERIES_CHANGED')
            rows.append(r)
    for r in rows:
        t=dt.datetime.fromisoformat(r['time'].replace('Z','+00:00')).astimezone(dt.timezone.utc)
        need(r['unit_of_measure'] in ('ft^3/s','m^3/s','m3/s'),'UNKNOWN_UNITS')
        try:
            v=Decimal(r['value']);v=v if v.is_finite() and v>=0 else None
        except Exception:v=None
        if v is not None and r['unit_of_measure']=='ft^3/s':v*=Decimal('0.0283168466')
        q=json.dumps(dict(approval_status=r['approval_status'],qualifier=r.get('qualifier')),sort_keys=True)
        need(t not in result or result[t]==(v,q),'CONFLICTING_NATIVE_TIMESTAMPS')
        result[t]=(v,q)
    return result

def day_review(p,day):
    v=integrate(p,day);independent=clipped_segment_reference(p,day)
    need(v['candidate_complete']==(independent is not None),'INDEPENDENT_UTC_COVERAGE_DISAGREEMENT')
    if independent is not None:
        import math
        need(math.isclose(float(v['mean_discharge_cms']),independent,rel_tol=5e-14,abs_tol=1e-12),'INDEPENDENT_UTC_VALUE_DISAGREEMENT')
    v['all_samples_approved_unflagged_or_revised']=v['candidate_complete'] and all(accepted_quality(q) for q in v['native_quality_signatures'])
    return v

def build():
    need(not (ROOT/'release.json').exists(),'PRESERVE_VERIFICATION_RELEASE')
    oldplan=read(SOURCE/'03_pairs/scoring/plan.json');release=read(checked(oldplan['source_release'])['path'])
    origins=sorted(x['origin'] for x in release['origins'] if x['primary_input_eligible'] and x['planned_role']=='calibration')
    need(len(origins)==21,'CALIBRATION_SCOPE')
    wanted={str(dt.date.fromisoformat(o)+dt.timedelta(days=k)) for o in origins for k in range(1,29)}
    dec=points(json.loads(gzip.open(DEC,'rt').read()));october=points(json.loads(gzip.open(OCT,'rt').read()))
    reviews={'2021-12-13':{'retained':day_review(dec,'2021-12-13')}}
    for day in ['2021-10-19','2021-10-20']:
        reviews[day]={'retained':day_review(october,day)}
        for name in ['continuous','legacy_iv']:
            path=ROOT/(name+'.response.json')
            if path.exists():
                try:reviews[day][name]=day_review(points(read(path),legacy=name=='legacy_iv'),day)
                except Exception as e:reviews[day][name]={'review_error':str(e)}
    candidate=reviews['2021-12-13']['retained'];need(candidate['all_samples_approved_unflagged_or_revised'],'REVISED_DAY_NOT_ELIGIBLE')
    rows=[];changes=[]
    with GAUGE.open() as f:
        for row in csv.DictReader(f):
            if row['date']>max(wanted):break
            if row['date'] not in wanted:continue
            row.update(approved_revised_used_samples='FALSE',revision_note='',verification_release_id='approved_finalized_utc_calibration_v2')
            if row['date']=='2021-12-13':
                need(row['gauge_observed']=='FALSE' and row['unavailable_reason']=='APPROVAL_OR_QUALIFIER','UNEXPECTED_PREDECESSOR_MASK')
                changes.append(dict(date=row['date'],old_observed=False,new_observed=True,new_cms=candidate['mean_discharge_cms'],basis='Approved readings; REVISED-only qualifiers accepted for finalized verification'))
                row.update(gauge_cms=candidate['mean_discharge_cms'],gauge_log1p_cms=str(candidate['log1p_discharge']),gauge_observed='TRUE',approved_revised_used_samples='TRUE',unavailable_reason='',revision_note='USGS revised discharge on July 7, 2022 based on stage-discharge rating changes.')
            rows.append(row)
    need(len(rows)==len(wanted) and len(changes)==1,'BOUNDED_VERIFICATION_OVERLAY_SCOPE')
    for day in ['2021-10-19','2021-10-20']:
        # No automatic expansion of the UTC operator or differing daily target.
        need(not any(x.get('all_samples_approved_unflagged_or_revised',False) for x in reviews[day].values()),'NEW_RECOVERABLE_GAP_REQUIRES_REVIEW')
    gauge=ROOT/'gauge_finalized_calibration.csv'
    with gauge.open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    observation_review=read('/home/jaguir26/project1_ucsc_phd_input_acceptance_20261214_r01/observation.review.json')
    revised_total=observation_review['native_qualifier_counts']['["REVISED"]']
    revised_here=sum(n for signature,n in candidate['native_quality_signatures'].items() if json.loads(signature).get('qualifier')==['REVISED'])
    need(revised_total==revised_here==38,'OTHER_REVISED_HISTORY_REQUIRES_REVIEW')
    write(ROOT/'training_impact.json',dict(last_calibration_origin=max(origins),revised_day='2021-12-13',
        total_revised_native_samples=revised_total,revised_samples_on_this_day=revised_here,
        current_calibration_histories_changed=0,reason='All revision-flagged samples occur after the last calibration origin; estimated and incomplete history rules unchanged',
        source=ref('/home/jaguir26/project1_ucsc_phd_input_acceptance_20261214_r01/observation.review.json')),exclusive=True)
    write(ROOT/'native_day_reviews.json',reviews,exclusive=True)
    verification_cases=[dict(origin=o,target_date=str(dt.date.fromisoformat(o)+dt.timedelta(days=k)),lead=k,
       eligible=next(r for r in rows if r['date']==str(dt.date.fromisoformat(o)+dt.timedelta(days=k)))['gauge_observed']=='TRUE')for o in origins for k in range(1,29)]
    write(ROOT/'verification_cases.json',verification_cases,exclusive=True)
    result=dict(kind='approved_finalized_utc_calibration_verification_v2',created_utc=timestamp(),origins=origins,
        gauge=ref(gauge),predecessor_gauge=ref(GAUGE),changed_dates=changes,
        qualification='Approved with qualifiers absent or REVISED-only; Estimated, unknown and Provisional not adopted',
        utc_operator_changed=False,maximum_internal_gap_seconds=3600,training_inputs_changed=False,
        assessment_outcomes_read=False,forecast_regenerations=0,model_fits_started=0,
        requested_cases=len(verification_cases),eligible_cases=sum(x['eligible'] for x in verification_cases),
        training_impact=ref(ROOT/'training_impact.json'),gap_review=ref(ROOT/'native_day_reviews.json'),native_sources=[ref(OCT),ref(DEC)],
        provider_documentation='https://api.waterdata.usgs.gov/download/',
        producer=ref(Path(__file__)),owner_authority='December 21 explicit instruction to implement approved revised USGS verification and saved-forecast rescoring')
    write(ROOT/'release.json',result,exclusive=True)
    return ref(ROOT/'release.json')

def rescore(source_plan,output,approval):
    a,p=ds.validate(approval);need('verification_revision' in p,'VERIFICATION_REVISION_REQUIRED')
    old=read(source_plan);plan=copy.deepcopy(old);v=p['verification_revision']
    plan.update(kind='bounded_discount_scoring_plan_v1',repo=str(REPO),approval=ref(approval),policy=a['policy'],code=p['code'],
       gauge=v['gauge'],verification_release=v['release'],new_fits_authorized=False,assessment_scoring_authorized=False,forecast_regeneration_authorized=False)
    plan['protocol']['verification_mask']='approved_finalized_utc_with_documented_revision_v2'
    plan['expected_cases']=len(read(old['closeout_report']['path']).get('cases',[])) if 'expected_cases' not in old else old['expected_cases']
    if not plan['expected_cases']:
        # Registry cardinality is checked independently by the R scorer.
        plan['expected_cases']=read(old['closeout_report']['path'])['qualified_cases']
    output.mkdir();write(output/'plan.json',plan,exclusive=True)
    ds.old.scoring.extract_observations(plan,output)
    ds.run_r('scripts/score_discount_screen.R',[output,ref(output/'plan.json')['sha256']],output/'scoring.log',3600)
    result=read(output/'results/report.json');need(result['cases_scored']==plan['expected_cases'] and result['forecast_files_unchanged'],'RESCORE_SCOPE')
    scores={r['candidate']:float(r['objective']) for r in ds.old.read_csv(output/'results/candidate_summary.csv')}
    write(output/'stage_receipt.json',dict(phase='COMPLETE_SCORED',new_fits=0,reused=result['cases_scored'],scores=scores,report=ref(output/'results/report.json')),exclusive=True)
    return scores

def prepare(policyroot):
    need(not policyroot.exists(),'PRESERVE_REVISION_POLICY');policyroot.mkdir()
    predecessor=read(SOURCE/'coordinator.json');olda=read(checked(predecessor['approval'])['path']);p=read(checked(olda['policy'])['path'])
    p['git_revision']=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip()
    # Replace source references by this frozen implementation while preserving scientific fields.
    p['code']=ds.old.runner.code_refs()+[ref(REPO/f) for f in ['scripts/discount_screen.py','scripts/run_discount_screen_case.R','scripts/close_discount_screen.R','scripts/score_discount_screen.R','scripts/overnight_calibration.py','scripts/score_gaussian_screen.py','scripts/close_discount_resolved_source.R','scripts/close_discount_joint_source.R','scripts/usgs_verification_revision.py','scripts/compare_finalized_baselines.R']]
    # Resolution references contain the checkout path of an unchanged diagnosis script.
    p['resolution']=ds.resolution_inventory();p['continuation']=ds.continuation_inventory()
    p['verification_revision']=dict(release=ref(ROOT/'release.json'),gauge=read(ROOT/'release.json')['gauge'],
       source_runtime=str(SOURCE),calendar_manifest=ref(SOURCE/'04_calendar/manifest.json'),joint_manifest=ref(SOURCE/'03_pairs/manifest.json'),
       predecessor_policy=olda['policy'],maximum_additional_fits=66,prior_attempts=184,
       training_inputs_changed=False,original_fitting_settings_unchanged=True)
    write(policyroot/'policy.json',p,exclusive=True)
    a=dict(olda,policy=ref(policyroot/'policy.json'),verification_revision_authorized=True,maximum_verification_followup_fits=66,
       approval_source='Owner December 21 explicit request to implement the revised observation plan and schedule unchanged bounded fitting stages',approved_utc=timestamp())
    write(policyroot/'owner_approval.json',a,exclusive=True);ds.validate(policyroot/'owner_approval.json')
    return ref(policyroot/'owner_approval.json')

def load_stage_catalogue(stage,catalogue):
    m=read(stage/'manifest.json');registry=ref(stage/'closeout/forecast_registry.rds')
    for row in m['jobs']:
        if row['action']=='reuse_completed':item=copy.deepcopy(row)
        else:
            path=Path(row['runtime']);review=read(path/'results/review.json')
            need(review['numerically_qualified'] and all(review['checks'].values()),'REUSE_NUMERICAL_HOLD')
            item=dict(row,saved=dict(candidate=row['candidate'],origin=row['origin'],run_id=row['case_id'],record_dir=str(path/'results/compact')),
                forecast=ref(path/'results/compact/forecast.rds'),review=ref(path/'results/review.json'),preflight=ref(path/'preflight.json'),receipt=ref(path/'execution_receipt.json'),registry=registry)
        catalogue[(row['profile'],row['lambda'],row['origin'])]=item

def watch(root):
    import fcntl
    with (root/'coordinator.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:
            approval=Path(read(root/'coordinator.json')['approval']['path']);_,p=ds.validate(approval)
            while not (SOURCE/'04_calendar/execution_receipt.json').exists():
                launch=read(SOURCE/'04_calendar/launch.json');pid=launch['controller_pid']
                need(str(SOURCE/'04_calendar').encode() in (Path('/proc')/str(pid)/'cmdline').read_bytes(),'SOURCE_SUPERVISOR_NOT_ALIVE')
                current=read(SOURCE/'04_calendar/status.json')
                write(root/'status.json',dict(phase='DRAINING_AFTER_NUMERICAL_HOLD' if current.get('hold_reason') else 'WAITING_FOR_EXISTING_CALENDAR_FITS',hold_reason=current.get('hold_reason'),updated_utc=timestamp(),
                    active_jobs=current['active_jobs'],qualified_new=current['qualified_new'],queued_new=current['queued_new'],held_or_failed=current['held_or_failed'],source_runtime=str(SOURCE)))
                time.sleep(20)
            need(read(SOURCE/'04_calendar/execution_receipt.json')['phase']==ds.old.runner.SUCCESS,'SOURCE_CALENDAR_NUMERICAL_HOLD')
            # Finish readback from the already approved fit batch, without fitting again.
            directory=root/'calendar_saved_readback';directory.mkdir()
            cp=dict(batch_manifest=ref(SOURCE/'04_calendar/manifest.json'),code=p['code'],output=str(directory/'closeout'))
            write(directory/'plan.json',cp,exclusive=True)
            ds.run_r('scripts/close_discount_screen.R',[REPO,directory/'plan.json'],directory/'readback.log')
            template=read(SOURCE/'03_pairs/scoring/plan.json')
            template.update(registry=ref(directory/'closeout/forecast_registry.rds'),closeout_report=ref(directory/'closeout/report.json'),origins=p['origins'],expected_cases=63)
            m=read(SOURCE/'04_calendar/manifest.json');candidates=list(dict.fromkeys(x['candidate'] for x in m['jobs']))
            template['protocol']['tie_preference']=candidates
            write(directory/'scoring_source_plan.json',template,exclusive=True)
            calendar=rescore(directory/'scoring_source_plan.json',root/'04_calendar_scoring',approval)
            # The corrected six-origin review must preserve the two profiles already being confirmed.
            score=read(root/'corrected_screen_scores.json');base=('BASE',.99,ds.BASE)
            catalogue=ds.initial_catalogue('PI');load_stage_catalogue(SOURCE/'03_pairs',catalogue)
            # New calendar records use the newly verified registry.
            for row in m['jobs']:
                key=(row['profile'],row['lambda'],row['origin'])
                if row['action']=='reuse_completed':continue
                path=Path(row['runtime']);catalogue[key]=dict(row,saved=dict(candidate=row['candidate'],origin=row['origin'],run_id=row['case_id'],record_dir=str(path/'results/compact')),
                    forecast=ref(path/'results/compact/forecast.rds'),review=ref(path/'results/review.json'),preflight=ref(path/'preflight.json'),receipt=ref(path/'execution_receipt.json'),registry=ref(directory/'closeout/forecast_registry.rds'))
            specs=[base]+[(row['profile'],row['lambda'],row['discounts']) for row in m['jobs'] if row['origin']==p['origins'][0] and row['profile']!='BASE']
            original_specs={}
            for row in read(SOURCE/'03_pairs/manifest.json')['jobs']:
                if row['profile']!='BASE':original_specs[(row['profile'],row['lambda'])]=(row['profile'],row['lambda'],row['discounts'])
            nominees=[ds.candidate_id(x[0],x[1]) for x in ds.ordered(list(original_specs.values()),score)[:2]]
            need(set(nominees)==set(candidates)-{ds.candidate_id('BASE',.99)},'CORRECTED_SCREEN_NOMINEES_CHANGED_REVIEW_REQUIRED')
            best=ds.ordered(specs,calendar)[0];finalists=[base] if best[0]=='BASE' else [base,best]
            ls=[(s[0],lam,s[2]) for s in finalists for lam in p['lambda_grid']]
            ls=[base]+[s for s in ls if not(s[0]=='BASE' and s[1]==.99)]
            scores=ds.stage(root,approval,'PI','05_lambda',ls,ds.SCREEN,catalogue)
            controls=[s for s in ls if s[1]==.99];threshold=min(scores[ds.candidate_id(s[0],s[1])] for s in controls)
            serious=[s for s in ls if s[1]!=.99 and scores[ds.candidate_id(s[0],s[1])]<threshold]
            top=ds.ordered(serious,scores)[:2]
            if top:ds.stage(root,approval,'PI','06_lambda_calendar',controls+top,p['origins'],catalogue)
            ds.complete(root,'Finite calibration follow-up scored consistently with approved finalized USGS verification v2.',catalogue)
        except Exception as e:
            write(root/'status.json',dict(phase='HOLD_REQUIRES_REVIEW',reason=str(e),updated_utc=timestamp()));raise

def launch(root,approval):
    ds.validate(approval);need(not root.exists(),'PRESERVE_VERIFICATION_HANDOFF');root.mkdir()
    write(root/'coordinator.json',dict(approval=ref(approval),created_utc=timestamp()),exclusive=True)
    # Rescore finished comparisons now, before any future model-selection decision.
    ds.healthy_resources(root)
    scores=rescore(SOURCE/'03_pairs/scoring/plan.json',root/'03_pairs_scoring',approval)
    write(root/'corrected_screen_scores.json',scores,exclusive=True)
    parent=ds.PARENT/'comparison/scoring/plan.json'
    rescore(parent,root/'specification_scoring',approval)
    baseline=root/'baseline_scoring';baseline.mkdir()
    import shutil
    shutil.copyfile(ds.ROOT/'raw_baseline_comparison_20261219_r01/persistence_values.csv',baseline/'persistence_values.csv')
    ds.run_r('scripts/compare_finalized_baselines.R',[REPO,baseline,root/'specification_scoring'],baseline/'scoring.log',1800)
    parentrows=ds.old.read_csv(root/'specification_scoring/results/candidate_summary.csv')
    need(min(parentrows,key=lambda r:float(r['objective']))['candidate']=='N-M-T1-PI-L99','CORRECTED_STRUCTURE_CHANGED_REVIEW_REQUIRED')
    pid=read(SOURCE/'launch.json')['pid'];cmd=(Path('/proc')/str(pid)/'cmdline').read_bytes()
    need(str(SOURCE).encode() in cmd and b'coordinate' in cmd,'EXACT_PREDECESSOR_COORDINATOR_REQUIRED')
    need(read(SOURCE/'status.json')['stage']=='04_calendar' and not (SOURCE/'04_calendar/execution_receipt.json').exists(),'HANDOFF_BOUNDARY_CHANGED')
    supervisor=read(SOURCE/'04_calendar/launch.json')['controller_pid']
    need((Path('/proc')/str(supervisor)/'cmdline').exists(),'PRESERVE_RUNNING_FIT_SUPERVISOR')
    write(root/'predecessor_status_at_handoff.json',read(SOURCE/'status.json'),exclusive=True)
    os.kill(pid,signal.SIGTERM) # Only coordinator; independently detached fit supervisor remains running.
    write(SOURCE/'status.json',dict(phase='DELEGATED_TO_FINALIZED_VERIFICATION_CONTINUATION',updated_utc=timestamp(),runtime=str(root),fit_supervisor_pid=supervisor))
    with (root/'coordinator.log').open('x') as f:
        child=subprocess.Popen([sys.executable,'-B',str(Path(__file__)),'watch','--runtime',str(root)],cwd=REPO,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
    write(root/'launch.json',dict(pid=child.pid,started_utc=timestamp(),preserved_fit_supervisor=supervisor),exclusive=True)
    return dict(pid=child.pid,runtime=str(root),preserved_existing_calendar_workers=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['build','prepare','launch','watch']);parser.add_argument('--runtime',type=Path);parser.add_argument('--approval',type=Path);a=parser.parse_args()
    if a.action=='build':print(build())
    elif a.action=='prepare':print(prepare(a.runtime))
    elif a.action=='launch':print(launch(a.runtime,a.approval))
    else:watch(a.runtime)
