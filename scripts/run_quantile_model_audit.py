#!/usr/bin/env python3
"""Bounded AL/exAL audit: immutable inventory, durable attempts, no publication writes."""
from __future__ import annotations
import argparse
import csv
import ctypes
import datetime as dt
import fcntl
import hashlib
import json
import os
import resource
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
ARTICLE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd/Evironmetrics----Corrected-3')
PROBS = [.05, .20, .35, .50, .65, .80, .95]

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda: f.read(1024*1024), b''): h.update(b)
    return h.hexdigest()

def write(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f'.tmp.{os.getpid()}')
    with tmp.open('w') as f:
        json.dump(value, f, indent=2, sort_keys=True, allow_nan=False); f.write('\n')
        f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)

def save_csv(path, rows):
    if not rows: raise ValueError('Refusing empty register')
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with Path(path).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)

def protected():
    names = ['wileyNJD-APA.tex', 'appendices.tex', 'wileyNJD-APA.pdf',
             'artifacts/gaussian_refit_revision/publication_manifest.csv',
             'artifacts/he2_publication_freeze/he2_bayesian_publication_manifest.csv']
    return {str(ARTICLE / n):sha(ARTICLE / n) for n in names if (ARTICLE/n).is_file()}

def sources(argv=None):
    patterns = ['OptimalModelSLexAL.r','DISC_Optimal_Synth_Ranges_W*.r','*kalman*.cpp',
                'sampling*.cpp','R/disc_w/*.R','R/model_audit/*.R',
                'R/unified/families/ndlm_main/*','R/unified/families/ndlm_univar/*',
                'scripts/run_quantile*audit*','R/environmetrics/02_helpers_core.R',
                'R/unified/stages/stage_fit.R']
    if argv:
        command=' '.join(argv)
        common=['scripts/run_quantile_model_audit.py']
        if 'run_all_model_gaussian_benchmark.R' in command:
            patterns=common+['scripts/run_all_model_gaussian_benchmark.R',
                'R/model_audit/all_model*.R','R/model_audit/gaussian_reference.R',
                'R/unified/families/ndlm_main/*','R/unified/families/ndlm_univar/*',
                'R/unified/families/shared_input_helpers.R','R/unified/utils_scale.R',
                'R/unified/univar_legacy_scale_contract.R']
        elif 'run_all_model_quantile_benchmark.R' in command:
            patterns=common+['scripts/run_all_model_quantile_benchmark.R','scripts/run_quantile_audit_integration.R',
                'R/model_audit/quantile*.R','R/model_audit/all_model_optimization_guards.R','R/model_audit/all_model_gaussian_benchmark.R',
                'OptimalModelSLexAL.r','DISC_Optimal_Synth_Ranges_W*.r','*kalman*.cpp','sampling*.cpp',
                'R/disc_w/*.R','R/unified/families/shared_input_helpers.R',
                'R/unified/families/exdqlm_multivar_structure.R','R/unified/utils_scale.R',
                'R/unified/univar_legacy_scale_contract.R']
        elif 'run_quantile_optimization_components.R' in command:
            patterns=common+['scripts/run_quantile_optimization_components.R',
                'R/model_audit/quantile_optimization_components.R','R/model_audit/quantile_structured_candidate.R',
                'R/model_audit/quantile_stable_moments.R','R/model_audit/quantile_factor_engine.R',
                'scripts/run_quantile_factor_engine_checks.R']
        elif 'check_all_model_optimization_outputs.R' in command:
            patterns=common+['scripts/check_all_model_optimization_outputs.R',
                'R/model_audit/all_model_optimization_guards.R','scripts/all_model_optimization_evidence.py']
        elif 'diagnose_quantile_optimization_pair.R' in command:
            patterns=common+['scripts/diagnose_quantile_optimization_pair.R']
        elif 'prepare_all_model_optimization_comparison_contracts.R' in command:
            patterns=common+['scripts/prepare_all_model_optimization_comparison_contracts.R',
                'scripts/check_all_model_optimization_outputs.R','R/model_audit/all_model_optimization_guards.R',
                'scripts/all_model_optimization_evidence.py']
        elif 'run_quantile_optimization_equivalence.R' in command:
            patterns=common+['scripts/run_quantile_optimization_equivalence.R',
                'R/model_audit/quantile_optimization_components.R','R/model_audit/quantile_structured_candidate.R',
                'R/model_audit/quantile_stable_moments.R','R/model_audit/quantile_factor_engine.R',
                'scripts/run_quantile_factor_engine_checks.R']
        elif 'run_gaussian_g1_components.R' in command:
            patterns=common+['scripts/run_gaussian_g1_components.R',
                'R/model_audit/all_model_optimization_guards.R','R/model_audit/all_model_gaussian_benchmark.R',
                'R/model_audit/gaussian_reference.R',
                'R/unified/families/ndlm_main/*','R/unified/families/shared_input_helpers.R',
                'scripts/prepare_quantile_audit_fixtures.py']
        elif 'run_all_model_optimization_regressions.R' in command:
            patterns=common+['scripts/run_all_model_optimization_regressions.R',
                'scripts/check_all_model_optimization_outputs.R','scripts/run_quantile_optimization_equivalence.R',
                'scripts/run_gaussian_g1_components.R','R/model_audit/*.R','tests/testthat/*.R',
                'R/unified/**/*.R','R/unified/**/*.cpp','R/environmetrics/*.R','R/disc_w/*.R',
                'repro/audits/run_exdqlm_keep_kalman_fixture.R']
        elif 'test_all_model_optimization' in command:
            patterns=common+['scripts/*all_model*optimization*.py','scripts/run_all_model_optimization*.R',
                'R/model_audit/all_model*.R','tests/python/test_all_model_optimization*.py',
                'tests/testthat/test_all_model_optimization*.R']
        elif 'prepare_quantile_audit_fixtures.py' in command:
            patterns=common+['scripts/prepare_quantile_audit_fixtures.py']
        elif 'run_quantile_cran_distribution_checks.R' in command:
            patterns=common+['scripts/run_quantile_cran_distribution_checks.R']
        elif 'run_quantile_stable_moments' in command:
            patterns=common+['R/model_audit/quantile_stable_moments.R','scripts/run_quantile_stable_moments*.R']
        elif 'run_quantile_factor_engine_checks.R' in command:
            patterns=common+['R/model_audit/quantile_factor_engine.R','R/model_audit/quantile_stable_moments.R',
                'R/model_audit/quantile_structured_candidate.R','scripts/run_quantile_factor_engine_checks.R']
        elif 'check_quantile_preparation_outputs.R' in command:
            patterns=common+['scripts/check_quantile_preparation_outputs.R',
                'OptimalModelSLexAL.r','DISC_Optimal_Synth_Ranges_W*.r']
        elif 'run_quantile_driver_hook_checks.R' in command:
            patterns=common+['scripts/run_quantile_driver_hook_checks.R','R/model_audit/quantile*.R']
        elif 'test_quantile_replacement_preparation.py' in command:
            patterns=common+['scripts/prepare_quantile_replacement.py','tests/python/test_quantile_replacement_preparation.py',
                'scripts/execute_quantile_preparation_checks.py','tests/python/test_execute_quantile_preparation_checks.py',
                'config/quantile_replacement_preparation.json']
        elif 'prepare_quantile_replacement.py' in command:
            patterns=common+['scripts/prepare_quantile_replacement.py','config/quantile_replacement_preparation.json',
                'scripts/current_publication_authority.py','R/model_audit/*.R',
                'OptimalModelSLexAL.r','DISC_Optimal_Synth_Ranges_W*.r','scripts/run_quantile_audit_integration.R']
        elif 'check_quantile_audit_runner.py' in command or any(Path(a).name=='dummy_child.py' for a in argv):
            patterns=common+['scripts/check_quantile_audit_runner.py']
        elif 'check_quantile_audit_reporting.py' in command:
            patterns=common+['scripts/check_quantile_audit_reporting.py',
                'scripts/summarize_quantile_model_audit.py','scripts/execute_quantile_model_audit.py']
        elif 'compile_quantile_audit_theory.py' in command:
            patterns=common+['scripts/compile_quantile_audit_theory.py','docs/model_audit/quantile_theory.tex']
        elif 'run_quantile_audit_regressions.R' in command:
            patterns=common+['scripts/run_quantile_audit_regressions.R','tests/testthat/test_*quantile*.R',
                'tests/testthat/test_disc_w*.R','tests/testthat/test_univar_legacy_scale_contract.R',
                'tests/testthat/test_exdqlm_keep_kalman_fixture.R','repro/audits/run_exdqlm_keep_kalman_fixture.R',
                'tests/testthat/test_covariate_feature_engineering.R','tests/testthat/test_univar_featurecov_design_contract.R',
                'tests/testthat/test_exdqlm_multivar_structure_contract.R','R/unified/families/exdqlm_multivar_structure.R',
                'R/model_audit/*.R','R/environmetrics/*.R','R/disc_w/*.R','R/unified/*.R',
                'R/unified/families/exdqlm_univar/*.R','OptimalModelSLexAL.r','DISC_Optimal_Synth_Ranges_W*.r',
                '*kalman*.cpp','sampling*.cpp']
        elif 'run_quantile_audit_source.R' in command:
            patterns=common+['OptimalModelSLexAL.r','DISC_Optimal_Synth_Ranges_W*.r',
                             'R/model_audit/quantile_source_contracts.R','scripts/run_quantile_audit_source.R','R/unified/stages/stage_fit.R']
        elif 'run_quantile_audit_native.R' in command:
            patterns=common+['*kalman*.cpp','R/model_audit/quantile_native_v3.R',
                             'R/model_audit/gaussian_reference.R','scripts/run_quantile_audit_native.R']
        elif 'run_quantile_audit_math.R' in command:
            patterns=common+['OptimalModelSLexAL.r','DISC_Optimal_Synth_Ranges_W*.r','R/disc_w/*.R',
                             'R/model_audit/quantile_math_v3.R','R/model_audit/quantile_reference.R','scripts/run_quantile_audit_math.R']
        elif 'run_quantile_audit_preflight.R' in command:
            patterns=common+['scripts/run_quantile_audit_preflight.R']
        elif 'run_quantile_audit_sampling.R' in command:
            patterns=common+['sampling*.cpp','scripts/run_quantile_audit_sampling.R',
                             'R/model_audit/quantile_math_v3.R','R/model_audit/quantile_reference.R']
        elif 'run_quantile_audit_fit_checks.R' in command:
            patterns=common+['OptimalModelSLexAL.r','DISC_Optimal_Synth_Ranges_W*.r',
                             '*kalman*.cpp','R/disc_w/*.R','R/model_audit/quantile_math_v3.R',
                             'scripts/run_quantile_audit_fit_checks.R']
        elif 'run_quantile_audit_prediction.R' in command:
            patterns=common+['R/environmetrics/*.R','scripts/run_quantile_audit_prediction.R']
        elif 'run_quantile_audit_policies.R' in command:
            patterns=common+['OptimalModelSLexAL.r','DISC_Optimal_Synth_Ranges_W*.r','R/disc_w/*.R',
                             'R/unified/stages/stage_fit.R','R/unified/config.R','scripts/run_quantile_audit_policies.R']
        elif 'run_quantile_audit_post.R' in command:
            patterns=common+['R/environmetrics/*.R','scripts/run_environmetrics_figures.R',
                             'R/unified/*.R','scripts/run_quantile_audit_post.R']
        elif 'run_quantile_audit_integration.R' in command:
            k=next(i for i,a in enumerate(argv) if a.endswith('run_quantile_audit_integration.R'))
            route=argv[k+1]
            script,kernel={'U':('OptimalModelSLexAL.r','kalman.cpp'),
                           'drop':('DISC_Optimal_Synth_Ranges_W.r','DISC_kalman_synth.cpp'),
                           'keep':('DISC_Optimal_Synth_Ranges_W_transfer_forecast.r','DISC_kalman_synth_transfer_forecast.cpp')}[route]
            patterns=common+[script,kernel,'sampling*.cpp','R/unified/families/shared_input_helpers.R',
                             'R/unified/univar_legacy_scale_contract.R','R/unified/utils_scale.R','scripts/run_quantile_audit_integration.R']
            if route!='U': patterns+=['R/disc_w/*.R','R/unified/families/exdqlm_multivar_structure.R']
            patterns+=['R/model_audit/quantile_driver_hooks.R','R/model_audit/quantile_factor_engine.R',
                       'R/model_audit/quantile_stable_moments.R','R/model_audit/quantile_structured_candidate.R',
                       'R/model_audit/quantile_factor_initialization.R']
    paths = set(p for pat in patterns for p in ROOT.glob(pat) if p.is_file())
    if argv:
        source_roots=[]
        for option in ('--source-root','--baseline-root','--candidate-root'):
            if option in argv:
                source_roots.append(Path(argv[argv.index(option)+1]))
        for i,a in enumerate(argv):
            if Path(a).name in ('run_all_model_gaussian_benchmark.R','run_all_model_quantile_benchmark.R') and len(argv)>i+1:
                source_roots.append(Path(argv[i+1]))
        for root in source_roots:
            for pat in patterns:
                paths.update(p for p in root.glob(pat) if p.is_file())
    return {str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p):sha(p) for p in sorted(paths)}

def inventory(out):
    import yaml
    out = Path(out); inv = out/'inventory'; inv.mkdir(exist_ok=True)
    manifest = ARTICLE/'artifacts/gaussian_refit_revision/publication_manifest.csv'
    rows = list(csv.DictReader(manifest.open()))
    models = []; slots = []; configs = {}; retained = []
    for r in rows:
        if r['manuscript_label'].startswith('N-'): continue
        cfgpath = Path(r['resolved_config_path']); cfg = yaml.safe_load(cfgpath.read_text())
        probs = cfg['fit']['quantiles']; assert list(map(float, probs)) == PROBS
        root = Path(r['artifact_run_root']); logs = sorted(root.glob('*manifest*'))
        post = root/'post'; fit = root/'fit'
        fits = [p for p in fit.rglob('*') if p.is_file() and p.suffix.lower() in ('.rds','.rda','.rdata')] if fit.exists() else []
        cache = [p for p in post.rglob('*.rds')] if post.exists() else []
        model = r['manuscript_label']; family = r['family']
        route = 'U' if '-U-' in model else ('keep' if model.endswith('T1') else 'drop')
        code = {'U':'OptimalModelSLexAL.r','drop':'DISC_Optimal_Synth_Ranges_W.r','keep':'DISC_Optimal_Synth_Ranges_W_transfer_forecast.r'}[route]
        models.append({'model':model,'cutoff':r['cutoff'],'route':route,'family':family,
                       'run_id':r['run_id'],'artifact_run_root':str(root),'config':str(cfgpath),
                       'config_sha256':sha(cfgpath),'implementation_mode':r['implementation_mode'],
                       'current_source':code,'fit_objects_count':len(fits),'post_rds_count':len(cache),
                       'historical_source_status':'manifest_inspection_required'})
        # Inspect only small manifests; never deserialize heavy objects here.
        manifests=[]
        for p in logs:
            if p.is_file() and p.stat().st_size < 2*1024*1024:
                manifests.append({'path':str(p),'sha256':sha(p)})
        fitcfg=cfg['fit']['exdqlm_univar' if route=='U' else 'exdqlm_multivar']
        configs[r['run_id']]={'config_sha256':sha(cfgpath),'fit_config':fitcfg,'manifests':manifests}
        for prob in probs:
            slots.append({'slot_id':f"{model}/{r['cutoff']}/q{round(prob*100):02d}",
                          'model':model,'cutoff':r['cutoff'],'probability':prob,'route':route,
                          'inference_run_root':str(root),'configuration_sha256':sha(cfgpath),
                          'inference_source_identity':'unresolved_until_run_manifest_checked',
                          'factor_draw_source':str(post),'synthesis_source':'installed_namespace_unverified',
                          'score_source':r['score_source'],'status':'pending_evidence_mapping'})
        for p in cache+fits:
            retained.append({'model':model,'cutoff':r['cutoff'],'path':str(p),
                             'bytes':p.stat().st_size,'capability':'unverified_filename_inventory'})
    assert len(models)==30 and len(slots)==210
    save_csv(inv/'model_register.csv',models); save_csv(inv/'quantile_slot_register.csv',slots)
    save_csv(inv/'retained_artifacts.csv',retained); write(inv/'effective_configs.json',configs)
    initial={'created_utc':now(),'worktree':str(ROOT),
             'git_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
             'sources':sources(),'protected':protected(),'model_rows':len(models),'slots':len(slots)}
    target=out/'source_manifest.initial.json'
    if target.exists(): raise RuntimeError('Initial inventory is immutable; use a new directory')
    write(target, initial)
    return {'model_rows':len(models),'slots':len(slots),'retained_files':len(retained)}

def proc_record(pid):
    """One /proc identity; group/session changes do not change PID ownership."""
    try:
        txt=Path(f'/proc/{pid}/stat').read_text(); fields=txt[txt.rfind(')')+2:].split()
        return {'pid':int(pid),'start_ticks':fields[19],'pgid':int(fields[2]),
                'ppid':int(fields[1]),'state':fields[0]}
    except (OSError, ValueError, IndexError): return None

def proc_identity(pid):
    record=proc_record(pid)
    return {k:record[k] for k in ('pid','start_ticks','pgid')} if record else None

def process_snapshot():
    records={}
    for p in Path('/proc').iterdir():
        if p.name.isdigit():
            record=proc_record(int(p.name))
            if record: records[record['pid']]=record
    return records

def subreaper(enabled=None):
    """Linux adoption keeps escaped/orphaned descendants attached to supervisor."""
    libc=ctypes.CDLL(None,use_errno=True)
    previous=ctypes.c_int()
    if libc.prctl(37,ctypes.byref(previous),0,0,0)!=0:
        raise OSError(ctypes.get_errno(),'PR_GET_CHILD_SUBREAPER failed')
    if enabled is not None and libc.prctl(36,int(enabled),0,0,0)!=0:
        raise OSError(ctypes.get_errno(),'PR_SET_CHILD_SUBREAPER failed')
    return previous.value

class OwnedProcessTree:
    """Track only this launch, using ancestry/adoption and PID start identities."""
    def __init__(self):
        self.supervisor=os.getpid(); self.root_pid=None; self.owned={}; self.actions=[]
        before=process_snapshot()
        # Existing supervisor children and their descendants are outside this job.
        excluded={p for p,r in before.items() if r['ppid']==self.supervisor}
        changed=True
        while changed:
            added={p for p,r in before.items() if r['ppid'] in excluded}-excluded
            changed=bool(added); excluded.update(added)
        self.excluded={(p,before[p]['start_ticks']) for p in excluded}
        self.previous_subreaper=subreaper(True)
        self.started_ticks=None

    @staticmethod
    def key(record): return (record['pid'],record['start_ticks'])

    def attach(self,pid):
        self.root_pid=pid; record=proc_record(pid)
        if not record: raise RuntimeError('Could not establish launched process identity')
        self.started_ticks=int(record['start_ticks']); self.owned[self.key(record)]=record

    def refresh(self):
        snapshot=process_snapshot()
        excluded_live={p for p,r in snapshot.items() if self.key(r) in self.excluded}
        changed=True
        while changed:
            added={p for p,r in snapshot.items() if r['ppid'] in excluded_live}-excluded_live
            changed=bool(added); excluded_live.update(added)
        self.excluded.update(self.key(snapshot[p]) for p in excluded_live)
        live={p for p,r in snapshot.items() if self.key(r) in self.owned}
        # The runner supervises one command. New direct children adopted by its
        # subreaper are escaped descendants, excluding pre-existing child trees.
        if self.started_ticks is not None:
            live.update(p for p,r in snapshot.items() if r['ppid']==self.supervisor and
                        self.key(r) not in self.excluded and int(r['start_ticks'])>=self.started_ticks)
        changed=True
        while changed:
            added={p for p,r in snapshot.items() if r['ppid'] in live and
                   self.key(r) not in self.excluded}-live
            changed=bool(added); live.update(added)
        for pid in live: self.owned[self.key(snapshot[pid])]=snapshot[pid]
        return snapshot,{p:snapshot[p] for p in live if snapshot[p]['state']!='Z'}

    def rss(self):
        snapshot,live=self.refresh(); total=0
        for pid,record in live.items():
            try:
                rss=int(Path(f'/proc/{pid}/statm').read_text().split()[1])*os.sysconf('SC_PAGE_SIZE')
                current=proc_record(pid)
                if current and self.key(current)==self.key(record): total+=rss
            except (OSError, ValueError, IndexError): pass
        return total,live

    def signal(self,sig):
        snapshot,live=self.refresh(); groups={r['pgid'] for r in live.values()}
        for pgid in groups:
            members=[r for r in snapshot.values() if r['pgid']==pgid and r['state']!='Z']
            owned=[r for r in live.values() if r['pgid']==pgid]
            anchor=next((r for r in owned if (lambda current: current and self.key(current)==self.key(r) and current['pgid']==pgid)(proc_record(r['pid']))),None)
            if not anchor: continue
            try:
                if pgid!=os.getpgrp() and all(self.key(r) in self.owned for r in members):
                    os.killpg(pgid,sig)
                    self.actions.append({'signal':sig,'pgid':pgid,'scope':'verified_owned_group'})
                else:
                    for record in owned:
                        current=proc_record(record['pid'])
                        if not current or self.key(current)!=self.key(record): continue
                        # pidfd prevents a PID-reuse race on individual fallback.
                        if hasattr(os,'pidfd_open') and hasattr(signal,'pidfd_send_signal'):
                            fd=os.pidfd_open(record['pid'])
                            try:
                                current=proc_record(record['pid'])
                                if current and self.key(current)==self.key(record): signal.pidfd_send_signal(fd,sig)
                            finally: os.close(fd)
                        else: os.kill(record['pid'],sig)
                        self.actions.append({'signal':sig,'pid':record['pid'],'start_ticks':record['start_ticks'],'scope':'verified_owned_pid'})
            except ProcessLookupError: pass

    def reap_adopted(self):
        snapshot,_=self.refresh()
        for record in snapshot.values():
            if record['pid']!=self.root_pid and record['ppid']==self.supervisor and self.key(record) in self.owned:
                try: os.waitpid(record['pid'],os.WNOHANG)
                except ChildProcessError: pass

    def terminate(self,proc):
        self.signal(signal.SIGTERM); deadline=time.monotonic()+2
        while time.monotonic()<deadline:
            proc.poll(); self.reap_adopted()
            if not self.refresh()[1]: return []
            time.sleep(.05)
        self.signal(signal.SIGKILL); deadline=time.monotonic()+2
        while time.monotonic()<deadline:
            proc.poll(); self.reap_adopted()
            if not self.refresh()[1]: return []
            time.sleep(.05)
        return list(self.refresh()[1].values())

    def close(self):
        self.reap_adopted(); subreaper(self.previous_subreaper)

def run(out, case, argv, seconds=90, tier='A', expected=None, env_extra=None, memory_bytes=4*2**30):
    out=Path(out); ctl=out/'control'; ctl.mkdir(exist_ok=True)
    memory_limit=min(int(memory_bytes),4*2**30)
    if memory_limit<=0: raise ValueError('Memory limit must be positive')
    if not case or any(part in ('','..') for part in case.split('/')) or case.startswith('/'):
        raise ValueError('Invalid case label')
    with (ctl/'launch.lock').open('a+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        receipts=sorted((out/'attempts').glob('*/receipt.json'))
        old=[json.loads(p.read_text()) for p in receipts]
        if any(r['status']=='running' for r in old):
            raise RuntimeError('Unfinished attempt requires explicit reconciliation before launch')
        charged=sum(r.get('charged_seconds',0) for r in old)
        tiercharged=sum(r.get('charged_seconds',0) for r in old if r.get('tier')==tier)
        cap=4500; tiercap={'A':2700,'B':1800}[tier]
        limit=min(float(seconds),cap-charged,tiercap-tiercharged)
        if limit<=0: raise RuntimeError('Cumulative numerical budget exhausted')
        if expected and Path(expected).exists(): raise RuntimeError('Expected evidence already exists; use a new output path')
        if shutil.disk_usage(out).free<20*2**30: raise RuntimeError('Less than 20 GiB free disk')
        idx=len(old)+1; attempt=out/'attempts'/f'{idx:04d}_{case.replace("/","_")}'
        attempt.mkdir(parents=True,exist_ok=False)
        env=os.environ.copy()
        for k in list(env):
            if k.startswith(('DISC_','UNIV_','UNIFIED_','MODEL_AUDIT_','QUANTILE_','NDLM_')): del env[k]
        env.update({'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1',
                    'VECLIB_MAXIMUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1','TZ':'UTC','LC_ALL':'C',
                    'TMPDIR':str(attempt/'tmp'),'R_PROFILE_USER':'/dev/null','R_ENVIRON_USER':'/dev/null'})
        (attempt/'tmp').mkdir()
        if env_extra: env.update({str(k):str(v) for k,v in env_extra.items()})
        relevant={k:v for k,v in env.items() if k.startswith(('R_','DISC_','UNIV_','UNIFIED_','NDLM_','OMP_','OPENBLAS_','MKL_','MODEL_AUDIT_','QUANTILE_')) or k in ('TZ','LC_ALL','LD_LIBRARY_PATH')}
        before=sources(argv); initial=json.loads((out/'source_manifest.initial.json').read_text())
        explicit_files={}
        for arg in argv:
            p=Path(arg)
            if not p.is_absolute(): p=ROOT/p
            if p.is_file(): explicit_files[str(p.resolve())]=sha(p)
            elif p.is_dir() and (p/'fixture_manifest.json').is_file():
                for q in sorted(p.iterdir()):
                    if q.is_file(): explicit_files[str(q.resolve())]=sha(q)
        fp={'sources':before,'command':argv,'explicit_files':explicit_files,
            'environment':relevant,'expected':str(expected) if expected else None,
            'supervision_limits':{'memory_bytes':memory_limit,'process_tree':'linux_subreaper_proc_start_ticks_v1'}}
        fingerprint=hashlib.sha256(json.dumps(fp,sort_keys=True).encode()).hexdigest()
        receipt={'attempt':idx,'case':case,'tier':tier,'status':'running','started_utc':now(),
                 'command':argv,'cwd':str(ROOT),'reserved_seconds':limit,'charged_seconds':limit,
                 'fingerprint':fingerprint,'dependencies':fp,'process':None}
        write(attempt/'receipt.json',receipt)
        started=time.monotonic(); proc=None; tree=None; peak=0; stop=None; code=None; remaining=[]
        receipt.update({'rss_scope':'tracked_descendants_across_process_groups','memory_limit_bytes':memory_limit,
                        'descendant_tracking':'linux_subreaper_proc_start_ticks_v1'})
        try:
            tree=OwnedProcessTree()
            with (attempt/'command.log').open('w') as log:
                def limits():
                    resource.setrlimit(resource.RLIMIT_AS,(8*2**30,8*2**30))
                proc=subprocess.Popen(argv,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,
                                      start_new_session=True,preexec_fn=limits)
                tree.attach(proc.pid)
                receipt['process']=proc_identity(proc.pid); write(attempt/'receipt.json',receipt)
                while True:
                    code=proc.poll(); elapsed=time.monotonic()-started
                    rss,live=tree.rss(); peak=max(peak,rss); tree.reap_adopted()
                    write(ctl/'live.json',{'case':case,'pid':proc.pid,'elapsed_seconds':round(elapsed,2),
                                         'rss_mib':round(rss/2**20,2),'rss_scope':receipt['rss_scope'],
                                         'owned_live_processes':list(live.values()),'charged_before_seconds':charged})
                    if code is not None and not live: break
                    if code is not None and code!=0:
                        remaining=tree.terminate(proc); break
                    if elapsed>=limit: stop='time_limit_incomplete'
                    if rss>memory_limit: stop='memory_limit_incomplete'
                    if stop:
                        remaining=tree.terminate(proc); break
                    time.sleep(.2)
                try: code=proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    remaining=list(tree.refresh()[1].values()); stop=stop or 'descendant_cleanup_failed'
            receipt['status']=stop or ('process_completed' if code==0 else 'process_failed')
            receipt['stop_reason']=stop
            receipt['returncode']=code
            if expected:
                p=Path(expected); receipt['expected_artifact']=str(p)
                receipt['artifact_valid']=p.is_file() and p.stat().st_size>0
                if receipt['artifact_valid']:
                    evidence=json.loads(p.read_text()); receipt['artifact_sha256']=sha(p)
                    rows=evidence.get('rows',[]) if isinstance(evidence,dict) else evidence
                    receipt['evidence_counts']={s:sum(str(r.get('status','')).lower()==s for r in rows) for s in ['pass','fail','inconclusive','not_run']}
                    if not rows and receipt['status']=='process_completed': receipt['status']='empty_evidence_incomplete'
                elif receipt['status']=='process_completed': receipt['status']='missing_artifact_incomplete'
        except BaseException as e:
            if proc and tree:
                remaining=tree.terminate(proc)
                try: proc.wait(timeout=2)
                except subprocess.TimeoutExpired: pass
            receipt['status']='supervisor_error'; receipt['error']=repr(e)
        finally:
            if tree:
                if proc and tree.refresh()[1]: remaining=tree.terminate(proc)
                receipt['owned_processes']=list(tree.owned.values())
                receipt['termination_actions']=tree.actions
                receipt['owned_processes_remaining']=remaining
                tree.close()
            if remaining: receipt['status']='descendant_cleanup_failed'
            receipt['peak_owned_rss_mib']=peak/2**20
            receipt.update({'finished_utc':now(),'charged_seconds':time.monotonic()-started,
                            'peak_group_rss_mib':peak/2**20,'sources_unchanged':sources(argv)==before,
                            'protected_unchanged':protected()==initial['protected']})
            if not receipt['sources_unchanged'] and receipt['status']=='process_completed': receipt['status']='source_changed_incomplete'
            if not receipt['protected_unchanged']: receipt['status']='preservation_failed'
            receipt['log_sha256']=sha(attempt/'command.log') if (attempt/'command.log').exists() else None
            write(attempt/'receipt.json',receipt)
            write(ctl/'live.json',{'status':receipt['status'],'case':case,'finished_utc':now(),
                                   'total_charged_seconds':charged+receipt['charged_seconds']})
        return receipt

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--action',choices=['inventory','run','status'],required=True)
    ap.add_argument('--case'); ap.add_argument('--seconds',type=float,default=90)
    ap.add_argument('--tier',choices=['A','B'],default='A'); ap.add_argument('--expected',type=Path)
    ap.add_argument('command',nargs=argparse.REMAINDER); a=ap.parse_args()
    if a.action=='inventory': print(json.dumps(inventory(a.output))); return
    if a.action=='status':
        rs=[json.loads(p.read_text()) for p in sorted((a.output/'attempts').glob('*/receipt.json'))]
        print(json.dumps({'attempts':[{k:r.get(k) for k in ['attempt','case','status','charged_seconds','evidence_counts','sources_unchanged','protected_unchanged']} for r in rs], 'total_charged_seconds':sum(r.get('charged_seconds',0) for r in rs)},indent=2)); return
    cmd=a.command[1:] if a.command[:1]==['--'] else a.command
    if not cmd: ap.error('A command is required')
    r=run(a.output,a.case,cmd,a.seconds,a.tier,a.expected)
    print(json.dumps({k:r.get(k) for k in ['case','status','charged_seconds','evidence_counts','peak_group_rss_mib','sources_unchanged','protected_unchanged']}))
    if r['status']!='process_completed': sys.exit(1)

if __name__=='__main__': main()
