"""Bounded all-model campaign receipts; no full-data execution interface."""
from __future__ import annotations
import importlib.util,json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

ALLOWED_SCRIPTS={
    'prepare_quantile_audit_fixtures.py','run_all_model_gaussian_benchmark.R',
    'run_all_model_quantile_benchmark.R','run_quantile_optimization_components.R',
    'run_quantile_factor_engine_checks.R','run_quantile_stable_moments_audit.R',
    'check_quantile_audit_runner.py','check_quantile_audit_reporting.py',
    'run_quantile_audit_regressions.R','run_all_model_optimization_regressions.R',
    'check_quantile_preparation_outputs.R','run_quantile_driver_hook_checks.R',
    'check_all_model_optimization_outputs.R','prepare_quantile_replacement.py'}

def validate_command(command):
    argv=list(map(str,command))
    if any(x in argv for x in ('--full-data','--approve-all','--promote','--execute-production')):
        raise ValueError('Full-data execution and promotion are unavailable')
    scripts=[Path(x).name for x in argv[1:] if x.lower().endswith(('.py','.r'))]
    tests=len(argv)>3 and argv[1:3]==['-m','pytest'] and all(
        x.startswith('tests/python/test_') for x in argv[3:] if x.endswith('.py'))
    if not tests and (len(scripts)!=1 or scripts[0] not in ALLOWED_SCRIPTS):
        raise ValueError('Only declared bounded optimization/checking entrypoints are admitted')
    if scripts and scripts[0]=='prepare_quantile_replacement.py' and 'verify' not in argv:
        raise ValueError('Metadata preparation must be separately frozen after qualification')
    return argv

def supervisor(output):
    output=Path(output).resolve()
    spec=importlib.util.spec_from_file_location('all_model_bounded_supervisor',ROOT/'scripts/run_quantile_model_audit.py')
    runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)
    protected_file=output/'protected_files.json'
    expected=json.loads(protected_file.read_text())
    def protected():
        return {p:runner.sha(p) if Path(p).is_file() else 'MISSING' for p in expected}
    runner.protected=protected
    if protected()!=expected:raise RuntimeError('Protected reference/input/package evidence changed')
    return runner

def run_case(output,name,command,seconds=90,tier='A',evidence=None,env=None):
    """Run one declared bounded child; require caller's closed evidence gates too."""
    command=validate_command(command)
    runner=supervisor(output)
    receipt=runner.run(Path(output),name,command,seconds,tier,
                       Path(evidence) if evidence else None,
                       env_extra={'PYTHONDONTWRITEBYTECODE':'1',**(env or {})})
    fields=('case','status','charged_seconds','evidence_counts','sources_unchanged','protected_unchanged')
    print(json.dumps({k:receipt.get(k) for k in fields}),flush=True)
    if receipt['status']!='process_completed' or not receipt.get('sources_unchanged') or not receipt.get('protected_unchanged'):
        raise RuntimeError('Bounded job did not qualify: '+name)
    counts=receipt.get('evidence_counts') or {}
    if any(counts.get(k,0) for k in ('fail','inconclusive','not_run')):
        raise RuntimeError('Required evidence did not pass: '+name)
    return receipt
