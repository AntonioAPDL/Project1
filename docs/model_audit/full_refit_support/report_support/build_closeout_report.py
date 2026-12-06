#!/usr/bin/env python3
"""Read completed campaign evidence and write a compact, hash-linked closeout.

This program never fits models, changes caches, imports articles or promotes Git.
It refuses incomplete campaigns and writes only to the explicit output directory.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,math,re,subprocess
from datetime import datetime,timezone
from pathlib import Path
import yaml

def require(ok,message):
    if not ok:raise ValueError(message)
def read(path):return json.loads(Path(path).read_text())
def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()
def rows(path):
    with Path(path).open(newline='') as f:return list(csv.DictReader(f))
def flatten_numbers(value):
    if isinstance(value,dict):return [z for v in value.values() for z in flatten_numbers(v)]
    if isinstance(value,list):return [z for v in value for z in flatten_numbers(v)]
    return [float(value)] if isinstance(value,(int,float)) and not isinstance(value,bool) else []
def seconds(stage):
    parse=lambda x:datetime.fromisoformat(x.replace('Z','+00:00'))
    return (parse(stage['finished_at_utc'])-parse(stage['started_at_utc'])).total_seconds()
def table_record(values):return '| '+' | '.join(str(x) for x in values)+' |'

# This pins the captured historical inventory; current article text is expected
# to change and is never compared with the previous article's text hashes.
HISTORICAL_INVENTORY_SHA256 = "5c9e55a797a710873c5ed03f0dd1586227196e642373557d1ec450495ad150d9"

def verify_historical_runs(inventory_path, old_lookup, planned):
    require(sha(inventory_path)==HISTORICAL_INVENTORY_SHA256,
            'Captured historical inventory changed')
    historical=read(inventory_path)
    entries=historical['previous_gaussian_runs']
    expected={(case['cutoff'],case['family']) for case in planned}
    identities={(entry['cutoff'],entry['family']) for entry in entries}
    require(len(entries)==15 and len(identities)==15 and identities==expected,
            'Historical inventory does not cover the fifteen previous Gaussian runs')
    details=[]
    for entry in entries:
        identity=(entry['cutoff'],entry['family'])
        old_row=old_lookup[identity]
        previous_root=Path(old_row.get('artifact_run_root') or old_row['run_root']).resolve()
        root=Path(entry['run_root']).resolve()
        require(root==previous_root and root.is_dir(),
                'Historical run identity/path changed: '+str(root))
        recorded=entry['files']
        expected_paths={item['path'] for item in recorded}
        require(len(expected_paths)==len(recorded),
                'Duplicate historical file inventory entries: '+str(root))
        current_paths={str(path.relative_to(root)) for path in root.rglob('*') if path.is_file()}
        require(current_paths==expected_paths,
                'Historical run file inventory changed: '+str(root))
        total_bytes=0
        for item in recorded:
            relative=Path(item['path'])
            require(not relative.is_absolute() and '..' not in relative.parts,
                    'Historical inventory contains a nonrelative path')
            path=root/relative
            require(path.is_file() and path.stat().st_size==item['bytes'],
                    'Historical file missing or size changed: '+str(path))
            require(sha(path)==item['sha256'],
                    'Historical file SHA-256 changed: '+str(path))
            total_bytes+=item['bytes']
        details.append(dict(cutoff=identity[0],family=identity[1],run_root=str(root),
                            files_verified=len(recorded),bytes_verified=total_bytes))
    return dict(passed=True,inventory_path=str(Path(inventory_path).resolve()),
                inventory_sha256=HISTORICAL_INVENTORY_SHA256,previous_runs_verified=15,
                files_verified=sum(x['files_verified'] for x in details),
                bytes_verified=sum(x['bytes_verified'] for x in details),runs=details,
                interpretation='All recorded historical files retain their paths, sizes and SHA-256 hashes.')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--campaign-root',type=Path,required=True)
    ap.add_argument('--article-root',type=Path,required=True)
    ap.add_argument('--output-dir',type=Path,required=True)
    ap.add_argument('--article-tests-receipt',type=Path,help='Final full-suite receipt, not the sum of preparatory test runs')
    args=ap.parse_args();campaign_root=args.campaign_root.resolve();control=campaign_root/'control';article=args.article_root.resolve()
    evidence={}
    def record(path,role):
        p=Path(path).resolve();require(p.is_file(),'Missing '+role+': '+str(p))
        item={'role':role,'path':str(p),'sha256':sha(p),'bytes':p.stat().st_size};evidence[str(p)]=item;return item
    plan=read(control/'campaign.json');state=read(control/'status.json');freeze=read(control/'source_freeze.json')
    planned=plan['cases'];ids={x['run_id'] for x in planned}
    require(len(planned)==15 and len(ids)==15 and state.get('state')=='complete' and state.get('accepted')==15 and all(state['cases'][rid].get('status')=='accepted' for rid in ids),'All fifteen accepted fits must be complete')
    require(sha(control/'campaign.json')==freeze['campaign_sha256'],'Campaign differs from frozen plan')
    model_root=Path(plan['repo_root']);require(subprocess.check_output(['git','rev-parse','HEAD'],cwd=model_root,text=True).strip()==freeze['source']['commit'],'Fitting source commit changed')
    require(all(sha(model_root/name)==h for name,h in freeze['source']['files'].items()),'Frozen fitting source changed')
    gate=read(freeze['input_equivalence_gate']);require(gate.get('passed') is True and sha(freeze['input_equivalence_gate'])==freeze['input_equivalence_sha256'],'Input-equivalence evidence changed')
    require(sha(freeze['config_preflight_path'])==freeze['config_preflight_sha256'],'Configuration preflight evidence changed')
    old_path=control/'previous_publication_manifest.csv';old=rows(old_path);require(len(old)==45,'Expected original 45-row authority')
    old_lookup={(x['cutoff'],x['family']):x for x in old}
    follow=read(control/'mc/followup_status.json');mc=read(control/'mc/all_accepted.json');actual=read(control/'mc/all_accepted.actual_cache.json');portable=read(control/'portable_forecasts/status.json')
    require(follow.get('state')=='complete' and mc.get('completed') is True and mc.get('successful_cases')==15 and actual.get('completed') is True and set(mc['cases'])==set(actual['cases'])==ids,'Monte Carlo assessment is incomplete')
    require(portable.get('state')=='complete' and portable.get('accepted')==portable.get('exported_verified')==15 and portable.get('all_exact_regeneration_without_full_fit') is True,'Portable distributions are incomplete')
    article_follow=read(control/'article_followup/status.json');require(article_follow.get('article_verified') is True and article_follow.get('archive_verified') is True,'Archive and article verification must finish first')
    archive_proof=read(control/'article_followup/archive_acceptance.json');require(archive_proof.get('passed') is True,'Full-fit archive proof failed')
    archive_path=Path(archive_proof['manifest']);archive=read(archive_path);require(sha(archive_path)==archive_proof['manifest_sha256'] and set(archive['fits'])==ids,'Archive index is incomplete or changed')
    authority=read(article/'config/publication_authority.json');require(authority.get('kind')=='gaussian_correctness_refit','Article has not imported corrected Gaussian authority')
    bundle=article/authority['bundle'];bundle_manifest=read(bundle/'manifest.json');require(sha(bundle/'manifest.json')==authority['manifest_sha256'] and bundle_manifest.get('status')=='validated','Article bundle is unverified')
    require(all(sha(bundle/rel)==h for rel,h in bundle_manifest['files'].items()),'An imported article evidence file changed')
    article_source=read(bundle/'source_manifest.json');require({x['run_id'] for x in article_source['sources']}==ids,'Article uses different corrected runs')
    claims=read(bundle/'claims.json');new_rows=rows(bundle/'publication_manifest.csv');new_lookup={(x['cutoff'],x['family']):x for x in new_rows};require(len(new_rows)==45,'Corrected authority must retain all 45 rows')
    build_path=control/'article_followup/build/package_build_summary.json';build=read(build_path);require(build.get('passed') is True,'Final article compilation failed')
    receipt=args.article_tests_receipt or control/'article_followup/logs/03-tests.log';test_text=receipt.read_text();matches=re.findall(r'Ran (\d+) tests? in ([0-9.]+)s',test_text)
    require(matches and re.search(r'^OK\b',test_text,re.M) and not re.search(r'^FAILED\b',test_text,re.M),'No passing final article full-suite receipt')
    article_tests={'count':int(matches[-1][0]),'wall_seconds':float(matches[-1][1]),'receipt':record(receipt,'final article full-suite tests'),'interpretation':'Latest final full-suite receipt only; earlier per-commit runs are not added.'}
    previous_path=model_root/'docs/model_audit/execution_summary.json';previous=read(previous_path)
    historical_counts=previous['tests']['counts_on_tested_implementation'];require(historical_counts['passed']==659 and all(historical_counts[x]==0 for x in ['failed','error','warning','skipped']),'Prior audit receipt differs')
    prelaunch_path=control/'prelaunch_checks/forecast_sampling_tests.json';prelaunch=read(prelaunch_path);require(prelaunch.get('passed') is True and prelaunch['assertions_passed']==151,'Forecast prelaunch tests did not pass')
    crps_log=control/'prelaunch_checks/crps_regression.log';match=re.search(r'failed\s+error\s+warning\s+skipped\s+passed\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)',crps_log.read_text())
    require(match and all(int(x)==0 for x in match.groups()[:4]) and int(match.group(5))==64,'CRPS prelaunch regression receipt differs')
    # The expensive historical-file hash pass is intentionally deferred until
    # all fit, MC, archive and article completion gates above have passed.
    historical_path=control/'historical_evidence.json'
    historical_preservation=verify_historical_runs(historical_path,old_lookup,planned)
    record(historical_path,'captured historical run-file inventory')
    previous_tex=[]
    historical_article_hashes=read(historical_path)['article_files']
    for original_name in ('wileyNJD-APA.tex','appendices.tex'):
        previous_tex_path=bundle/('previous_'+original_name)
        require(previous_tex_path.is_file() and sha(previous_tex_path)==historical_article_hashes[original_name],
                'Retained previous article text differs from the historical snapshot: '+original_name)
        previous_tex.append(record(previous_tex_path,'retained previous article text'))
    historical_preservation['previous_article_text_snapshots_verified']=previous_tex
    checks={'historical_gaussian_runs_preserved':True,'fifteen_full_history_fits_accepted':True,'frozen_model_source_matches':True,'common_input_equivalence_passed':True,'monte_carlo_stability_passed':True,'exact_cache_and_portable_replay_passed':True,'full_fit_archive_hashes_verified':True,'article_import_verified':True,'article_full_suite_passed':True,'article_compilation_passed':True}
    output_rows=[];per_case_evidence={}
    for case in sorted(planned,key=lambda x:(x['cutoff'],x['manuscript_label'])):
        rid=case['run_id'];accept_path=control/'acceptance'/(rid+'.json');a=read(accept_path);prediction_path=control/'predictions'/(rid+'.json');prediction=read(prediction_path)
        require(a.get('passed') is True and a.get('numerical_complete') is True and a.get('input_equivalence_verified') is True and all(a['checks'].values()),'Fit acceptance failed: '+rid)
        require(sha(case['config_path'])==case['config_sha256'],'Fit configuration changed: '+rid)
        require(a['effective_start']=='1987-05-29' and a['expected_T']==gate['cutoffs'][case['cutoff']]['historical_rows'] and a['effective_end']==case['expected_end'],'Historical window differs: '+rid)
        f,m=mc['cases'][rid],actual['cases'][rid];require(f.get('primary_change_at_most_one_percent') is True and m.get('actual_primary_change_at_most_one_percent') is True and m.get('exact_regeneration_identical') is True,'Monte Carlo stability failed: '+rid)
        require(m['actual_seed']==prediction['seed'] and m['actual_cache_sha256']==prediction['prediction_sha256']==sha(prediction['prediction_path']),'Prediction identity changed: '+rid)
        meta_path=control/'portable_forecasts'/(rid+'.json');meta=read(meta_path);require(meta.get('verification_status')=='passed' and meta.get('exact_production_cache_regeneration_identical') is True and meta.get('full_fit_loaded_for_regeneration') is False and meta.get('historical_arrays_included') is False,'Portable forecast verification failed: '+rid)
        require(sha(meta['portable_path'])==meta['portable_sha256'] and meta['production_seed']==prediction['seed'] and meta['production_draws']==4096,'Portable identity changed: '+rid)
        archived=archive['fits'][rid];require(archived['sha256']==a['fit_sha256']==sha(archived['archived_copy']) and Path(a['fit_path']).is_file() and archived.get('original_retained') is True,'Full fit was not archived and retained: '+rid)
        score=a['score_summary'];score=score if isinstance(score,list) else [score];score=[x for x in score if int(x['horizon_days'])==28];require(len(score)==1 and score[0]['score_scale']=='log_cms_plus1','Expected one 28-day log1p score')
        new_score=float(score[0]['mean_crps']);old_row=old_lookup[case['cutoff'],case['family']];current=new_lookup[case['cutoff'],case['family']];require(math.isclose(float(current['crps_exact']),new_score,rel_tol=1e-11,abs_tol=1e-12),'Article score differs: '+rid)
        residuals=flatten_numbers(a['factor_update_residual']);max_residual=max(residuals) if residuals else None
        if case['family']!='ndlm_univar_keep':require(len(residuals)==2 and max_residual<=a['residual_threshold'],'Variational residual failed: '+rid)
        manifest_path=Path(case['run_root'])/'run_manifest.yaml';manifest=yaml.safe_load(manifest_path.read_text());fit_seconds=seconds(manifest['stages']['fit'])
        resource_path=control/'logs'/(rid+'.resources.txt');resource_text=resource_path.read_text();rss=re.search(r'Maximum resident set size \(kbytes\):\s*(\d+)',resource_text);require(rss,'Missing process memory measurement: '+rid)
        old_score=float(old_row['crps_exact']);delta=new_score-old_score
        row={'cutoff':case['cutoff'],'model':case['manuscript_label'],'historical_N':a['expected_T'],'history_start':a['effective_start'],'history_end':a['effective_end'],'iterations':int(a['convergence']['iterations_completed']),'fit_stage_seconds':fit_seconds,'pipeline_wall_seconds':float(state['cases'][rid]['wall_seconds']),'peak_process_resident_GiB':int(rss.group(1))/1048576,'maximum_factor_update_relative_residual':max_residual,'old_28day_log1p_CRPS':old_score,'corrected_28day_log1p_CRPS':new_score,'new_minus_old_CRPS':delta,'actual_predictive_seed':prediction['seed'],'forecast_draws':prediction['draws'],'previous_run_id':old_row['run_id'],'run_id':rid,'fit_sha256':a['fit_sha256'],'prediction_sha256':prediction['prediction_sha256'],'portable_sha256':meta['portable_sha256'],'archive_sha256':archived['sha256']}
        output_rows.append(row)
        paths=[(accept_path,'fit acceptance'),(prediction_path,'predictive metadata'),(case['config_path'],'generated fit configuration'),(manifest_path,'run manifest'),(resource_path,'pipeline process resources'),(meta_path,'portable metadata'),(meta['portable_path'],'portable distribution'),(archived['archived_copy'],'full-fit archive')]
        per_case_evidence[rid]=[record(p,role) for p,role in paths]
    for path,role in [(control/'campaign.json','campaign plan'),(control/'source_freeze.json','fitting source freeze'),(old_path,'previous publication authority'),(freeze['input_equivalence_gate'],'actual input-constructor comparison'),(freeze['config_preflight_path'],'configuration/truth preflight'),(control/'mc/all_accepted.json','independent Monte Carlo report'),(control/'mc/all_accepted.actual_cache.json','actual-cache Monte Carlo report'),(control/'portable_forecasts/status.json','portable forecast gate'),(archive_path,'full-fit archive index'),(control/'article_followup/archive_acceptance.json','archive acceptance'),(bundle/'source_manifest.json','article source evidence'),(bundle/'claims.json','data-derived article claims'),(bundle/'manifest.json','article bundle manifest'),(article/'config/publication_authority.json','active article authority'),(build_path,'final article compilation'),(previous_path,'prior bounded audit'),(prelaunch_path,'forecast prelaunch assertions'),(crps_log,'CRPS prelaunch assertions')]:record(path,role)
    out=args.output_dir.resolve();require(out!=article and not out.is_relative_to(article) and out!=model_root and not out.is_relative_to(model_root),'Report output must be outside article and frozen source trees');out.mkdir(parents=True,exist_ok=True)
    require(not (out/'closeout.json').exists() and not (out/'closeout.md').exists(),'Existing closeout evidence is preserved; choose a new output directory')
    portability_fixtures=[]
    for fixture in sorted((control/'independent_review').glob('portable_mc_fixture_*/replay_result.json')):
        z=read(fixture);portability_fixtures.append({'scope':'Two actual distribution types repeated under fifteen explicit test identities; not fifteen additional fitted models.','reported_fixture_cases':z.get('verified_cases'),'reported_mc_streams':z.get('monte_carlo_sample_streams_verified'),'evidence':record(fixture,'independent portability fixture')})
    corrections=['Restore all seasonal-harmonic observation loadings in the univariate Gaussian model.','Repeat each complete forecast-member observation loading in the multivariate Gaussian models.','Correct covariance sampling and inverse-gamma moments; refresh returned state factors and verify their numerical consistency.','Preserve integrated Student-t prediction for Gaussian U-T1 and explicit log1p discharge units.','Use complete gauge projections and cross-covariances, independent observation innovations, and valid forecast-cache regeneration.','Generate 4,096 forecast-only draws without expanding the retained historical state draws.']
    report={'schema_version':1,'completed_utc':datetime.now(timezone.utc).isoformat(),'campaign_root':str(campaign_root),'article_root':str(article),'fitting_source_commit':freeze['source']['commit'],'article_commit_at_report':subprocess.check_output(['git','rev-parse','HEAD'],cwd=article,text=True).strip(),'checks':checks,'historical_preservation':historical_preservation,'rows':output_rows,'corrections':corrections,'verification_counts':{'prior_bounded_audit_assertions':659,'current_targeted_prelaunch_assertions':215,'current_prelaunch_components':[151,64],'article_final_full_suite':article_tests,'publication_full_history_fits':15,'prior_subset_fits':3,'portability_fixtures':portability_fixtures,'interpretation':'Prior and current assertion totals overlap and are not added. Article receipts are per final suite, not cumulative. Portability fixtures are not model fits.'},'article_claims':claims,'cost_definitions':{'fit_stage_seconds':'Elapsed fit-stage wall time, including fitting and its output construction.','pipeline_wall_seconds':'Supervisor-observed elapsed time for the full fit/post/validate/report pipeline.','peak_process_resident_GiB':'GNU time maximum resident set size; not summed memory across concurrent jobs.'},'limitations':['Corrections restore the intended Gaussian models; score improvement is an observed result and is not an acceptance criterion.','Numerical consistency, predictive Monte Carlo stability and exact replay do not validate approximation accuracy against a full-model posterior.','Reported simulations, bounded real-data diagnostics, full-history fits and repeated portability fixtures are distinct evidence categories.'],'per_case_evidence':per_case_evidence,'evidence':list(evidence.values()),'generator':{'path':str(Path(__file__).resolve()),'sha256':sha(__file__)}}
    (out/'closeout.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    lines=['The fifteen Gaussian full-history refits, predictive checks, retained archives and corrected article verification are complete.','','All histories begin on 1987-05-29 and use the same origin-specific inputs as the quantile models. Lower CRPS is better; the difference column is corrected minus previous. Scores are the 28-day quantile-grid approximation on log1p discharge.','',table_record(['Origin','Model','N','Iter.','Fit min','Total min','Peak GiB','Max residual','Old CRPS','New CRPS','Difference']),table_record(['---']*11)]
    for r in output_rows:lines.append(table_record([r['cutoff'],r['model'],f"{r['historical_N']:,}",r['iterations'],f"{r['fit_stage_seconds']/60:.2f}",f"{r['pipeline_wall_seconds']/60:.2f}",f"{r['peak_process_resident_GiB']:.2f}",'conjugate' if r['maximum_factor_update_relative_residual'] is None else f"{r['maximum_factor_update_relative_residual']:.2g}",f"{r['old_28day_log1p_CRPS']:.6f}",f"{r['corrected_28day_log1p_CRPS']:.6f}",f"{r['new_minus_old_CRPS']:+.6f}"]))
    lines+=['','Fit and total times have different scopes; peak RAM is the GNU time process measurement. Exact definitions, per-run paths and SHA-256 hashes are in [closeout.json](closeout.json).','','Corrections restored the intended Gaussian observation loadings, covariance calculations, variance moments and predictive distributions. All fifteen actual 4,096-draw caches have passed independent Monte Carlo sensitivity checks and exact portable-distribution replay. Full fits remain retained alongside hash-verified archive copies. The '+str(historical_preservation['files_verified'])+' recorded files in all fifteen previous Gaussian run directories also retain their original paths, sizes and SHA-256 hashes.','','Evidence categories remain separate: 659 assertions belong to the prior bounded audit; 215 targeted assertions support this refit preparation. These partly overlap and are not added. The latest final article suite reports '+str(article_tests['count'])+' tests. The three earlier subset fits and repeated portability fixtures are not additional publication refits.','','These repairs do not guarantee improved scores or establish accuracy against a full-model posterior. Main-branch or remote publication status is not inferred from completed scientific verification.','','Key evidence (full hashes):','']
    for path in [control/'source_freeze.json',control/'mc/all_accepted.actual_cache.json',control/'portable_forecasts/status.json',archive_path,bundle/'source_manifest.json',bundle/'claims.json',receipt,build_path]:lines.append('- ['+path.name+']('+str(path)+') — `'+sha(path)+'`')
    (out/'closeout.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({'completed':True,'cases':15,'output_json':str(out/'closeout.json'),'output_markdown':str(out/'closeout.md'),'generator_sha256':sha(__file__)},indent=2))
if __name__=='__main__':main()
