import pathlib,json,time,subprocess,os,datetime,hashlib
repo=pathlib.Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/model_audit_20261205');out=pathlib.Path(__file__).resolve().parent;control=out.parent
env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def sha(path):return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
def execute(cmd,log):
 with log.open('a') as f:p=subprocess.run(cmd,cwd=repo,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=300)
 with (out/'events.jsonl').open('a') as f:f.write(json.dumps(dict(time=now(),command=cmd,returncode=p.returncode,log=str(log)))+'\n')
 if p.returncode:raise RuntimeError('Portable export/verification failed: '+str(log))
try:
 while True:
  state=json.loads((control/'status.json').read_text());accepted=[k for k,v in state['cases'].items() if v.get('status')=='accepted'];verified=[]
  for rid in accepted:
   meta=out/(rid+'.json');log=out/(rid+'.log')
   if not meta.exists():execute(['Rscript','--vanilla',str(out/'export_distribution.R'),str(repo),str(control/'campaign.json'),rid,str(out)],log)
   record=json.loads(meta.read_text())
   if record.get('verification_status')!='passed':
    execute(['Rscript','--vanilla',str(out/'verify_distribution.R'),str(repo),str(meta)],log)
    record=json.loads(meta.read_text())
   if not(record.get('verification_status')=='passed' and record.get('exact_production_cache_regeneration_identical') is True and record.get('full_fit_loaded_for_regeneration') is False and record.get('historical_arrays_included') is False and sha(record['portable_path'])==record['portable_sha256']):raise RuntimeError('Portable evidence does not pass: '+rid)
   verified.append(dict(run_id=rid,metadata_path=str(meta),metadata_sha256=sha(meta),portable_path=record['portable_path'],portable_sha256=record['portable_sha256'],portable_bytes=record['portable_bytes']))
  report=dict(time=now(),state='complete' if len(verified)==15 else 'monitoring',accepted=len(accepted),exported_verified=len(verified),cases=verified,sample_dependence='marginal_per_lead',historical_arrays_included=False,all_exact_regeneration_without_full_fit=len(verified)==15)
  (out/'status.json').write_text(json.dumps(report,indent=2)+'\n')
  if len(verified)==15:print('ALL_15_PORTABLE_DISTRIBUTIONS_EXACTLY_VERIFIED',flush=True);break
  if state.get('state') in ('needs_review','interrupted_retained'):
   report['state']='stopped_for_campaign_review';(out/'status.json').write_text(json.dumps(report,indent=2)+'\n');print('CAMPAIGN_REQUIRES_REVIEW',state['state'],flush=True);break
  time.sleep(20)
except Exception as exc:
 (out/'status.json').write_text(json.dumps(dict(time=now(),state='needs_review',error=str(exc)),indent=2)+'\n');print(str(exc),flush=True);raise
