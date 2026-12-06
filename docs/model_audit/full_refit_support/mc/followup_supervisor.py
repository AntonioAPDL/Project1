import pathlib,json,time,subprocess,os,datetime,sys
repo=pathlib.Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/model_audit_20261205')
control=pathlib.Path(__file__).resolve().parents[1];mc=control/'mc'
env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def execute(output,cmd,timeout=1200):
 log=output.with_suffix('.log')
 with log.open('w') as f: proc=subprocess.run(cmd,cwd=repo,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=timeout)
 result=json.loads(output.read_text()) if output.exists() else {}
 passed=proc.returncode==0 and result.get('completed') is True
 with (mc/'followup_events.jsonl').open('a') as f:f.write(json.dumps(dict(time=now(),command=cmd,returncode=proc.returncode,passed=passed,output=str(output),log=str(log)))+'\n')
 print(json.dumps(dict(time=now(),passed=passed,output=str(output),log=str(log))),flush=True)
 if not passed:raise RuntimeError('Monte Carlo execution failed; retained output/log require review')
def analyze(rid=None):
 name=rid or 'all_accepted'
 output=mc/(name+'.json')
 if not output.exists():
  cmd=['Rscript','--vanilla','scripts/check_gaussian_refit_monte_carlo.R',str(control/'campaign.json'),str(output)]
  if rid:cmd.append(rid)
  execute(output,cmd)
 elif json.loads(output.read_text()).get('completed') is not True:raise RuntimeError('Existing incomplete MC evidence is preserved: '+str(output))
 actual=mc/(name+'.actual_cache.json')
 if not actual.exists():execute(actual,['Rscript','--vanilla',str(mc/'check_actual_cache_monte_carlo.R'),str(repo),str(control/'campaign.json'),str(output),str(actual)])
 elif json.loads(actual.read_text()).get('completed') is not True:raise RuntimeError('Existing incomplete actual-cache evidence is preserved: '+str(actual))
statusfile=mc/'followup_status.json'
try:
 while True:
  state=json.loads((control/'status.json').read_text());accepted=[k for k,v in state['cases'].items() if v.get('status')=='accepted'];pilots=[k for k in accepted if '_20221225_' in k]
  for rid in pilots:analyze(rid)
  record=dict(time=now(),state='monitoring',accepted=len(accepted),pilot_accepted=len(pilots),campaign_state=state.get('state'));statusfile.write_text(json.dumps(record,indent=2)+'\n')
  if len(accepted)==15:
   analyze();statusfile.write_text(json.dumps(dict(time=now(),state='complete',accepted=15,all_frozen_mc_and_actual_cache_checks_completed=True),indent=2)+'\n');break
  if state.get('state') in ('needs_review','interrupted_retained'):
   statusfile.write_text(json.dumps(dict(time=now(),state='stopped_for_campaign_review',accepted=len(accepted),campaign_state=state['state']),indent=2)+'\n');print('CAMPAIGN_REQUIRES_REVIEW',state['state'],flush=True);break
  time.sleep(15)
except Exception as exc:
 statusfile.write_text(json.dumps(dict(time=now(),state='needs_review',error=str(exc)),indent=2)+'\n');print('MC_NEEDS_REVIEW',str(exc),flush=True);raise
