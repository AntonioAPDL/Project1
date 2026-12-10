"""Offline fixtures; one small R comparator test reads no weather or network."""
import importlib.util
import json
import shutil
from pathlib import Path
import subprocess
import sys

import pytest

SOURCE = Path(__file__).resolve().parents[2] / 'scripts/qualify_current_weather_reader.py'
spec = importlib.util.spec_from_file_location('current_reader_under_test', SOURCE)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))
    return m.identity(path)


@pytest.fixture
def f(tmp_path):
    repo = tmp_path / 'repository'
    names = ['scripts/assess_mean_weather_release.py', 'R/calibration/shared_inputs_v2.R']
    names += ['scripts/fixture%02d.R' % i for i in range(25)]
    for n in names:
        p = repo / n
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('fixture only\n')
    (repo / names[0]).write_text('CODE_FILES = ' + repr(tuple(names)))
    completion = write(tmp_path / 'completion.json', dict(origin='2021-01-23'))
    manifest = write(tmp_path / 'manifest.json', {})
    fixed = write(tmp_path / 'fixed.json', {})
    weather = tmp_path / 'weather.rds'
    weather.write_bytes(b'fixture only; no R read')
    validation = write(tmp_path / 'validation.json', dict(fixed_point=fixed))
    env = write(tmp_path / 'environment.json', dict(kind='versioned_weather_r_environment',
                R_version='Fixture R only', packages=dict(digest='fixture', jsonlite='fixture')))
    rscript = tmp_path / 'Rscript'
    rscript.write_bytes(b'not executable; never invoked')
    consumer = write(tmp_path / 'consumer.json', dict(inherited_conversions=[dict(completion=completion,
                manifest=manifest, fixed_point=fixed, validation_receipt=validation, weather_summary=m.identity(weather))],
                r_environment=env, rscript_path=str(rscript), producer_qualification=write(tmp_path / 'qualification.json', {})))
    out = tmp_path / 'current_reader_r01'
    plan = m.make_plan(repo, out, consumer['path'])
    plan_path = tmp_path / 'plan.json'
    plan_ref = write(plan_path, plan)
    assessment = write(tmp_path / 'assessment.json', dict(status='PASS', numerical_terminal_accepted=True,
                 actual_replay=dict(status='passed'), compact_outputs=dict(prepared=[dict(origin=plan['origin'], completion=completion)])))
    terminal = write(tmp_path / 'terminal.json', dict(kind='gefs_mean_terminal_audit_completion', status='PASS',
               numerical_terminal_accepted=True, assessment=assessment, registered_scope_complete=False,
               network_requests=0, model_fits_started=0, source_adopted=False, fitting_authorized=False))
    auth_path = tmp_path / 'authorization.json'
    auth = dict(kind=m.AUTH_KIND, root_review_approved=True, plan=plan_ref, executor=m.identity(SOURCE),
                maximum_retained_bytes=m.CAP, maximum_r_children=1, network_requests=0, model_fits_started=0,
                terminal_completion=terminal, expires_utc='2099-12-11T20:00:00+00:00')
    write(auth_path, auth)
    calls = []
    def runner(plan_path, p, check):
        calls.append('R fixture; not an execution')
        check()
        converted = Path(p['output']) / 'converted'
        converted.mkdir()
        ref = write(converted / 'validation_receipt.json', dict(status='prepared_unqualified'))
        env_value = m.read(p['retained']['r_environment']['path'])
        value = dict(kind='current_weather_reader_readback_v1', status='PASS', origin=p['origin'],
                     daily_rows=28, physical_mean_values=56, conditional_numerical_bound_values=56,
                     daily_columns=17, native_field_rows=448, network_requests=0, model_fits_started=0,
                     exact_typed_object_equal=True, exact_daily_columns_equal=True, exact_native_provenance_equal=True,
                     exact_fixed_point_equal=True, producer_ancestry_equal=True,
                     current_validator=p['code']['R/calibration/shared_inputs_v2.R'],
                     actual_r_environment={k: env_value[k] for k in ('R_version', 'packages')},
                     conversion_receipt=ref, model_mapping_executed=False, **{k: False for k in m.FALSE_FLAGS})
        write(Path(p['output']) / 'readback.json', value)
    return dict(root=tmp_path, repo=repo, out=out, plan=plan, plan_path=plan_path,
                auth=auth, auth_path=auth_path, runner=runner, calls=calls)


def run(f, **kwargs):
    return m.execute(f['plan_path'], f['auth_path'], guard=kwargs.get('guard', lambda incoming: None),
                     runner=kwargs.get('runner', f['runner']))


def test_bound_27_file_scope_and_fixture_success(f):
    assert len(f['plan']['code']) == 27
    result = run(f)
    report = m.read(result['receipt']['path'])
    assert result['status'] == 'PASS_DIAGNOSTIC_ONLY'
    assert report['source_adopted'] is report['all_nine_model_consumers_qualified'] is False
    assert len(f['calls']) == 1
    assert sum(p.stat().st_size for p in f['out'].rglob('*') if p.is_file()) < m.CAP


def test_repeated_execution_never_starts_second_child(f):
    run(f)
    with pytest.raises(m.Hold, match='One-shot new output'):
        run(f)
    assert len(f['calls']) == 1


def test_guard_failure_precedes_marker_and_child(f):
    def guard(incoming):
        assert incoming == m.CAP
        raise m.Hold('Shared capacity unavailable')
    with pytest.raises(m.Hold, match='Shared capacity'):
        run(f, guard=guard)
    assert not f['out'].exists() and not f['calls']
    assert not (f['root'] / 'current_reader_r01.used.json').exists()


def test_actual_code_drift_is_not_hash_substituted(f):
    (f['repo'] / 'R/calibration/shared_inputs_v2.R').write_text('changed reader')
    with pytest.raises(m.Hold, match='Current code closure changed'):
        run(f)
    assert not f['calls']


def test_terminal_hold_and_wrong_pilot_refuse_before_child(f):
    terminal_path = Path(f['auth']['terminal_completion']['path'])
    value = m.read(terminal_path)
    value['status'] = 'HOLD'
    f['auth']['terminal_completion'] = write(terminal_path, value)
    write(f['auth_path'], f['auth'])
    with pytest.raises(m.Hold, match='passed numerical terminal'):
        run(f)
    assert not f['calls']


def test_actual_replay_is_required(f):
    terminal_path = Path(f['auth']['terminal_completion']['path'])
    terminal = m.read(terminal_path)
    assessment_path = Path(terminal['assessment']['path'])
    value = m.read(assessment_path)
    value.pop('actual_replay')
    terminal['assessment'] = write(assessment_path, value)
    f['auth']['terminal_completion'] = write(terminal_path, terminal)
    write(f['auth_path'], f['auth'])
    with pytest.raises(m.Hold, match='Actual native replay'):
        run(f)
    assert not f['calls']


def test_exact_retained_pilot_must_be_accepted(f):
    terminal_path = Path(f['auth']['terminal_completion']['path'])
    terminal = m.read(terminal_path)
    ap = Path(terminal['assessment']['path']); a = m.read(ap)
    a['compact_outputs']['prepared'][0]['origin'] = '2021-02-07'
    terminal['assessment'] = write(ap, a)
    f['auth']['terminal_completion'] = write(terminal_path, terminal)
    write(f['auth_path'], f['auth'])
    with pytest.raises(m.Hold, match='exact retained pilot'):
        run(f)


@pytest.mark.parametrize('bad', ['current_validator', 'physical_mean_values', 'source_adopted', 'producer_ancestry_equal'])
def test_changed_numeric_identity_or_authority_cannot_pass(f, bad):
    def runner(path, plan, check):
        f['runner'](path, plan, check)
        target = f['out'] / 'readback.json'; value = m.read(target)
        value[bad] = True if bad == 'source_adopted' else (0 if bad == 'physical_mean_values' else {})
        target.write_text(json.dumps(value))
    result = run(f, runner=runner)
    assert result['status'] == 'HOLD' and len(f['calls']) == 1
    assert m.read(result['receipt']['path'])['source_adopted'] is False


def test_expired_authority_never_starts_r(f):
    f['auth']['expires_utc'] = '2020-01-01T00:00:00+00:00'
    write(f['auth_path'], f['auth'])
    with pytest.raises(m.Hold, match='deadline'):
        run(f)
    assert not f['calls']


def test_failed_child_is_recorded_without_retry(f):
    def runner(*_):
        f['calls'].append('failed')
        raise m.Hold('Actual R guard failed')
    result = run(f, runner=runner)
    assert result['status'] == 'HOLD' and f['calls'] == ['failed']
    assert 'Actual R guard failed' in m.read(result['receipt']['path'])['reason']['message']


def test_duplicate_json_keys_refused(tmp_path):
    p = tmp_path / 'duplicate.json'; p.write_text('{"a":1,"a":2}')
    with pytest.raises(m.Hold, match='Duplicate'):
        m.read(p)


def test_child_log_is_strongly_bounded_before_disk_write(f, monkeypatch):
    f['out'].mkdir()
    native_popen = subprocess.Popen
    children = []
    def fixture_child(command, **kwargs):
        # Deliberately execute Python, never the R command supplied by the worker.
        child = native_popen([sys.executable, '-c', 'import sys;sys.stdout.write("x"*5000)'], **kwargs)
        children.append(child)
        return child
    monkeypatch.setattr(m.subprocess, 'Popen', fixture_child)
    with pytest.raises(m.Hold, match='excess never retained'):
        m.run_r(f['plan_path'], f['plan'], lambda: None)
    assert (f['out'] / 'r.stderr.log').stat().st_size == m.LOG_CAP
    assert children[0].poll() is not None and children[0].stdout.closed


def test_child_timeout_closes_actual_python_fixture(f, monkeypatch):
    f['out'].mkdir()
    native_popen = subprocess.Popen
    children = []
    def fixture_child(command, **kwargs):
        child = native_popen([sys.executable, '-c', 'import time;time.sleep(10)'], **kwargs)
        children.append(child)
        return child
    monkeypatch.setattr(m.subprocess, 'Popen', fixture_child)
    monkeypatch.setattr(m, 'TIMEOUT', .001)
    with pytest.raises(m.Hold, match='exceeded180s'):
        m.run_r(f['plan_path'], f['plan'], lambda: None)
    assert children[0].poll() is not None and children[0].stdout.closed


def test_code_change_during_child_is_preserved_as_hold(f):
    def runner(path, plan, check):
        f['runner'](path, plan, check)
        (f['repo'] / 'R/calibration/shared_inputs_v2.R').write_text('changed during child')
    result = run(f, runner=runner)
    assert result['status'] == 'HOLD' and len(f['calls']) == 1
    assert 'closure changed' in m.read(result['receipt']['path'])['reason']['message']


def test_symlink_evidence_is_refused(f):
    target = f['root'] / 'evidence-link.json'
    target.symlink_to(f['plan_path'])
    with pytest.raises(m.Hold, match='regular file'):
        m.identity(target)


def test_slow_final_guard_crossing_expiry_starts_no_child(f, monkeypatch):
    original_stamp = m.stamp
    current = original_stamp('2099-12-11T19:59:59+00:00')
    calls = []
    def clock(value=None):
        return current if value is None else original_stamp(value)
    def guard(incoming):
        nonlocal current
        calls.append(incoming)
        if len(calls) == 2:
            current = original_stamp('2099-12-11T20:00:01+00:00')
    monkeypatch.setattr(m, 'stamp', clock)
    # Closure remains writable under the test's report-only fake guard.
    result = run(f, guard=guard)
    assert result['status'] == 'HOLD'
    assert f['calls'] == []
    assert 'deadline reached' in m.read(result['receipt']['path'])['reason']['message']


def test_real_r_hash_reference_integer_double_order_and_malformed_cases():
    rscript = shutil.which('Rscript')
    if rscript is None:
        pytest.skip('Rscript unavailable for isolated hash-reference comparator fixture')
    start = m.R_READBACK.index('valid_ref <- function')
    end = m.R_READBACK.index('\ncheck <- function', start)
    helper = m.R_READBACK[start:end]
    tests = r'''
    a <- list(path="/tmp/bound",bytes=12L,sha256=paste(rep("a",64),collapse=""))
    b <- list(sha256=a$sha256,bytes=12,path=a$path)
    stopifnot(!identical(a,b),same_ref(a,b))
    stopifnot(identical(typeof(a$bytes),"integer"),identical(typeof(b$bytes),"double"))
    for (bytes in list(13,12.5,-1,Inf,NaN,2^53,TRUE,12+0i)) {
      wrong <- b; wrong$bytes <- bytes; stopifnot(!same_ref(a,wrong))
    }
    wrong <- b; wrong$path <- "/tmp/other"; stopifnot(!same_ref(a,wrong))
    wrong <- b; wrong$sha256 <- paste(rep("b",64),collapse=""); stopifnot(!same_ref(a,wrong))
    stopifnot(!same_ref(a,c(b,list(extra=1))),!same_ref(a,b[c("path","bytes")]),
      !same_ref(a,list(path=a$path,bytes=12,bytes=12,sha256=a$sha256)))
    cat("STRICT_REFERENCE_FIXTURE_PASS\n")
    '''
    result = subprocess.run([rscript,'--vanilla','-e',helper+'\n'+tests],capture_output=True,text=True,timeout=15,
                            env=dict(__import__('os').environ,R_ENVIRON_USER='/dev/null',R_PROFILE_USER='/dev/null'))
    assert result.returncode == 0, result.stderr
    assert result.stdout == 'STRICT_REFERENCE_FIXTURE_PASS\n'
