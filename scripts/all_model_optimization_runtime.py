"""Bounded all-model campaign receipts; no full-data execution interface."""
from __future__ import annotations
import hashlib,importlib.util,json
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
ALLOWED_SCRIPTS.update({'run_quantile_optimization_equivalence.R','run_gaussian_g1_components.R',
    'prepare_all_model_optimization_comparison_contracts.R','diagnose_quantile_optimization_pair.R'})

_spec=importlib.util.spec_from_file_location('all_model_closed_evidence',ROOT/'scripts/all_model_optimization_evidence.py')
_evidence=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(_evidence)

def _entrypoint(argv):
    """Return the one actual script position, not an arbitrary argument basename."""
    for index,arg in enumerate(argv[1:],1):
        if arg.lower().endswith(('.py','.r')):
            return index,Path(arg).name
    return None,None

def _pytest_command(argv):
    if len(argv)<4 or argv[1:3]!=['-m','pytest']:
        return False
    allowed_options={'-q','-v','-vv','-x','--disable-warnings','--maxfail=1',
                     '--tb=short','--tb=line','--tb=no','--strict-markers'}
    targets=[]
    for arg in argv[3:]:
        if arg in allowed_options:
            continue
        path=Path(arg.split('::',1)[0])
        resolved=(path if path.is_absolute() else ROOT/path).resolve()
        if resolved.parent!=(ROOT/'tests/python').resolve() or not resolved.name.startswith('test_') or resolved.suffix!='.py':
            return False
        targets.append(resolved)
    return bool(targets)

def validate_command(command):
    argv=list(map(str,command))
    if not argv or any(x.split('=',1)[0] in ('--full-data','--approve-all','--promote','--execute-production') for x in argv):
        raise ValueError('Full-data execution and promotion are unavailable')
    interpreter=Path(argv[0]).name
    if _pytest_command(argv):
        if not interpreter.startswith('python'):
            raise ValueError('Pytest requires the declared Python interpreter')
        return argv
    position,script=_entrypoint(argv)
    if position is None or script not in ALLOWED_SCRIPTS:
        raise ValueError('Only declared bounded optimization/checking entrypoints are admitted')
    actual=Path(argv[position]);actual=(actual if actual.is_absolute() else ROOT/actual).resolve()
    if actual!=(ROOT/'scripts'/script).resolve():
        raise ValueError('Entrypoint must belong to this checked-out scripts directory')
    prefix=argv[1:position]
    if script.endswith('.R'):
        if interpreter!='Rscript' or prefix not in ([],['--vanilla']):
            raise ValueError('Rscript admits only an optional --vanilla before its script')
    elif not interpreter.startswith('python') or prefix:
        raise ValueError('Python admits only the declared script entrypoint')
    if script=='prepare_quantile_replacement.py' and 'verify' not in argv[position+1:]:
        raise ValueError('Metadata preparation must be separately frozen after qualification')
    return argv

def required_cases(command,required_ids=None):
    """Compute expectations from the launch contract, never the resulting rows."""
    argv=validate_command(command);position,script=_entrypoint(argv)
    expected=None
    if script=='run_all_model_quantile_benchmark.R':
        expected=('adapter.qualification','factor.initialization_identity',
                  'factor.committed_consumption','factor.sampling_identity','route.sample',
                  'route.save_reload','factor.actual_save_reload_identity')
    elif script=='run_all_model_gaussian_benchmark.R':
        args=argv[position+1:]
        if len(args) not in (7,8):
            raise ValueError('Gaussian evidence requires the complete bounded CLI')
        repeats=int(args[7]) if len(args)==8 else 1
        if not 1<=repeats<=7:
            raise ValueError('Gaussian repeats must remain in 1..7')
        expected=['gaussian.guard','gaussian.call_path']
        for rep in range(1,repeats+1):
            expected.extend(f'{name}.repeat_{rep}' for name in
                            ('gaussian.route','gaussian.save_reload','gaussian.rng_capture'))
        expected.extend(('gaussian.native_ownership','gaussian.source_unchanged','gaussian.warnings'))
    elif script=='run_quantile_optimization_components.R':
        args=argv[position+1:];phase='w1'
        if '--phase' in args:
            index=args.index('--phase')
            if index+1>=len(args):raise ValueError('Missing component phase')
            phase=args[index+1]
        if phase not in ('w1','w2','all'):raise ValueError('Unknown component phase')
        expected=['manifest']
        for p in (5,20,35,50,65,80,95):
            tag=f'p{p:02d}'
            if phase in ('w1','all'):
                expected.extend((f'neutrality_{tag}_al',f'neutrality_{tag}_exal',f'independent_kernel_{tag}'))
            if phase in ('w2','all'):
                expected.extend(f'timing_{tag}_{component}' for component in
                                ('terms_validation','prior_support_rules','quadrature_complete','factor_hash','frozen_draw64'))
                expected.append(f'counts_profile_{tag}')
        if phase in ('w2','all'):
            expected.extend(f'large_conditional_N{n}' for n in (48,1000,13000))
        expected.append('source_preservation')
    if expected is None:
        if required_ids is None:
            raise ValueError('This evidence entrypoint requires caller-declared required_ids')
        expected=required_ids
    result=_evidence._identifiers(expected,'required case IDs')
    if not result:raise ValueError('Required cases must not be empty')
    if required_ids is not None:
        explicit=_evidence._identifiers(required_ids,'caller required case IDs')
        if set(explicit)!=set(result):
            raise ValueError('Caller case IDs disagree with the fixed entrypoint contract')
    return result

def validate_artifact(path,command,required_ids=None,required_metrics=None,auxiliary_ids=()):
    """Project only declared legacy schemas into the closed evidence contract."""
    argv=validate_command(command);_,script=_entrypoint(argv)
    expected=required_cases(argv,required_ids)
    raw=_evidence.load_evidence(path)
    _evidence._finite_json(raw,'raw evidence')
    if not isinstance(raw,dict):raise ValueError('Evidence must be an object')
    metadata=raw.get('metadata',{})
    if not isinstance(metadata,dict):raise ValueError('Evidence metadata must be an object')
    if raw.get('warnings') or metadata.get('warnings'):
        raise ValueError('Unclassified evidence warnings prevent qualification')
    if 'complete' in raw and raw['complete'] is not True:
        raise ValueError('Evidence explicitly records incomplete execution')
    if script=='run_quantile_optimization_components.R' and raw.get('w1_complete') is not True:
        raise ValueError('Component W1 prerequisite did not pass')
    if script=='run_all_model_gaussian_benchmark.R':
        document=raw
    else:
        allowed_top={
            'run_all_model_quantile_benchmark.R':{'rows','warnings'},
            'run_quantile_optimization_components.R':{'schema_version','configuration','source_sha256','required_case_ids','counts','warnings','rows','complete','w1_complete','scope'},
            'run_quantile_factor_engine_checks.R':{'configuration','rows','warnings'},
            'run_quantile_stable_moments_audit.R':{'scope','counts','rows','helper_md5','R_version','complete'},
            'run_all_model_optimization_regressions.R':{'schema_version','kind','rows'},
            'run_quantile_audit_regressions.R':{'rows'},
            'check_quantile_audit_reporting.py':{'rows'},
            'check_quantile_audit_runner.py':{'schema_version','kind','rows','runner','nested_runtime','nested_charged_seconds','interpretation'},
            'check_quantile_preparation_outputs.R':{'rows','input_files','inputs_unchanged'},
            'run_quantile_driver_hook_checks.R':{'rows'},
            'run_quantile_optimization_equivalence.R':{'schema_version','configuration','expected_case_ids',
                'baseline_source_sha256','candidate_source_sha256','counts','warnings','rows','complete','scope'},
        }.get(script)
        if allowed_top is None:
            # Other declared checks must already supply canonical closed evidence.
            document=raw
        else:
            if not set(raw)<=allowed_top:raise ValueError('Unknown legacy evidence fields')
            if 'inputs_unchanged' in raw and raw['inputs_unchanged'] is not True:
                raise ValueError('Saved-output input files changed')
            rows=[]
            for row in raw.get('rows',[]):
                if not isinstance(row,dict) or not set(row)<=_evidence.ROW_FIELDS|{'metric'}:
                    raise ValueError('Unknown legacy evidence row fields')
                if 'metric' in row and 'metrics' in row:raise ValueError('Ambiguous metric fields')
                status=row.get('status')
                if script=='run_quantile_stable_moments_audit.R':
                    status={'PASS':'pass','FAIL':'fail','INCONCLUSIVE':'inconclusive'}.get(status,status)
                metrics=row.get('metrics',row.get('metric',{}))
                if metrics is None:metrics={}
                elif not isinstance(metrics,dict):metrics={'value':metrics}
                for key in ('failed','error','skipped','warning'):
                    value=metrics.get(key,0)
                    if isinstance(value,list) and len(value)==1:value=value[0]
                    if value:raise ValueError(f'Unresolved regression diagnostic: {key}')
                projected={key:value for key,value in row.items() if key not in ('metric','metrics','status','scope','reference_error')}
                projected.update(status=status,scope=row.get('scope') or f'bounded {script}',metrics=metrics)
                if row.get('reference_error') is not None:projected['reference_error']=row['reference_error']
                rows.append(projected)
            document={'schema_version':1,'kind':f'qualified_{script}','rows':rows,'metadata':{'projection':'declared legacy schema'}}
    return _evidence.validate_evidence(document,expected,required_metrics,auxiliary_ids)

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

def run_case(output,name,command,seconds=90,tier='A',evidence=None,env=None,
             required_ids=None,required_metrics=None,auxiliary_ids=()):
    """Run one bounded child and require its complete, closed evidence contract."""
    command=validate_command(command)
    _,script=_entrypoint(command)
    if evidence is None and script!='prepare_quantile_audit_fixtures.py' and not _pytest_command(command):
        raise ValueError('This entrypoint requires an explicit scientific evidence artifact')
    if evidence is not None:
        required_cases(command,required_ids) # Fail before launch if no independent contract exists.
    runner=supervisor(output)
    receipt=runner.run(Path(output),name,command,seconds,tier,
                       Path(evidence) if evidence else None,
                       env_extra={'PYTHONDONTWRITEBYTECODE':'1',**(env or {})})
    fields=('case','status','charged_seconds','evidence_counts','sources_unchanged','protected_unchanged')
    print(json.dumps({k:receipt.get(k) for k in fields}),flush=True)
    if receipt['status']!='process_completed' or not receipt.get('sources_unchanged') or not receipt.get('protected_unchanged'):
        raise RuntimeError('Bounded job did not qualify: '+name)
    try:
        if evidence:
            before=hashlib.sha256(Path(evidence).read_bytes()).hexdigest()
            if before!=receipt.get('artifact_sha256'):
                raise ValueError('Evidence bytes differ from the supervised artifact')
            gate=validate_artifact(evidence,command,required_ids,required_metrics,auxiliary_ids)
            if hashlib.sha256(Path(evidence).read_bytes()).hexdigest()!=before:
                raise ValueError('Evidence bytes changed during closed validation')
            gate['artifact_sha256']=before
        else:
            gate={'status':'pass','scope':'fixture generation or explicit pytest process only'}
    except (ValueError,TypeError,OSError) as error:
        receipt['qualification']={'status':'fail','detail':str(error)}
        runner.write(Path(output)/'attempts'/f"{receipt['attempt']:04d}_{name.replace('/','_')}"/'receipt.json',receipt)
        raise RuntimeError('Closed evidence did not qualify: '+name) from error
    receipt['qualification']=gate
    runner.write(Path(output)/'attempts'/f"{receipt['attempt']:04d}_{name.replace('/','_')}"/'receipt.json',receipt)
    return receipt
