"""Concrete-entry negative gates with public fictional references only."""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import socket
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import run_gefs_partial_continuation as q

ORIGINAL_POPEN = q.subprocess.Popen


@pytest.fixture(autouse=True)
def no_live_work(monkeypatch):
    def denied(*args, **kwargs): raise AssertionError('No provider/process work in entry gate fixtures')
    monkeypatch.setattr(socket, 'socket', denied)
    monkeypatch.setattr(socket, 'create_connection', denied)
    monkeypatch.setattr(socket, 'getaddrinfo', denied)
    monkeypatch.setattr(q.subprocess, 'Popen', denied)
    monkeypatch.setattr(q.signal, 'signal', lambda *args: None)
    monkeypatch.setattr(q.signal, 'alarm', lambda *args: None)


def ref(path, text='PUBLIC_FIXTURE'):
    raw = text.encode()
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


@pytest.mark.parametrize('arguments', [[], ['--parent'], ['--authority', '/fictional'],
    ['--authority', '/fictional', '--parent', '--qualify'],
    ['--authority', '/fictional', '--child', '0'],
    ['--authority', '/fictional', '--child', '-1'],
    ['--authority', '/fictional', '--child', '4']])
def test_invalid_or_missing_modes_cannot_read_authority_or_set_limits(monkeypatch, arguments):
    calls = []
    monkeypatch.setattr(q, 'Context', lambda *args: pytest.fail('Invalid CLI cannot read an authority'))
    monkeypatch.setattr(q.resource, 'setrlimit', lambda *args: calls.append(args))
    try:
        code = q.main(arguments)
    except SystemExit as error:
        code = error.code
    assert code == 2 and calls == []


def test_wrong_authority_path_is_rejected_before_any_resource_read(monkeypatch):
    monkeypatch.setattr(q.resources, 'identity', lambda *args: pytest.fail('Wrong authority path cannot be opened'))
    with pytest.raises(ValueError): q.Context('/fictional/unapproved.authority.json')


def test_explicit_child_one_dispatches_child_and_uses_integer_os_limits(monkeypatch):
    limits = []
    context = object()
    monkeypatch.setattr(q.resource, 'setrlimit', lambda kind, values: limits.append((kind, values)))
    monkeypatch.setattr(q, 'Context', lambda path: context)
    monkeypatch.setattr(q, 'child', lambda current, number: 17 if current is context and number == 1 else pytest.fail('Wrong dispatch'))
    monkeypatch.setattr(q, 'watcher', lambda *args: pytest.fail('Explicit child cannot become watcher'))
    assert q.main(['--authority', str(q.AUTHORITY), '--child', '1']) == 17
    assert limits and all(type(value) is int for _, values in limits for value in values)


def test_early_context_failure_is_nonprivate_and_cannot_publish(monkeypatch, capsys):
    monkeypatch.setattr(q.resource, 'setrlimit', lambda *args: None)
    monkeypatch.setattr(q, 'Context', lambda *args: (_ for _ in ()).throw(RuntimeError('PRIVATE_CONTEXT_CANARY')))
    assert q.main(['--authority', str(q.AUTHORITY), '--parent']) == 2
    captured = capsys.readouterr()
    assert 'PRIVATE_CONTEXT_CANARY' not in captured.out + captured.err


def grant_fixture(monkeypatch):
    source = ref('/fictional/entry.py')
    authority = ref('/fictional/resource.authority.json')
    qualification_ref = ref(q.ROOT / 'qualification.json')
    exit_ref = ref(q.ROOT / 'qualification.exit.json')
    context = SimpleNamespace(authority_ref=authority, source=source, handoff_hash='b' * 64,
        spec=dict(review_utc='2026-12-12T20:00:00+00:00', expires_utc='2026-12-12T21:00:00+00:00'))
    qualification = dict(kind='gefs_partial_owned_offline_qualification_v1',
        status='PASS_OWNED_OFFLINE_CAPTURE', authority=authority, source=source,
        rows=2, simulated_requests=3, simulated_uncertainty_bytes=0,
        new_HTTP_requests=0, scientific_evidence=False,
        independent_audit=dict(status='PASS', parents=2, requests=3),
        session=dict(fresh_full_inventory_every_guard=True,
                     actual_new_source_and_original_FLOCKs_each_guard=True),
        derivative_HEAD_provenance_preserved=True, actual_metadata_spending_unchanged=True,
        **q.FLAGS)
    grant = dict(kind='gefs_partial_production_grant_v1', root_review_approved=True,
        metadata_queries_authorized=755, authority=authority, source=source,
        qualification=qualification_ref, qualification_exit=exit_ref, handoff_sha256=context.handoff_hash,
        review_utc=context.spec['review_utc'], expires_utc=context.spec['expires_utc'], **q.FLAGS)
    launch = dict(process=dict(pid=99999999, start_ticks=1, argv=['FICTIONAL_ONLY'], source=deepcopy(source)),
                  authority=deepcopy(authority), network_prohibited=True)
    observed = dict(kind='gefs_partial_qualification_observed_exit_v1', exit_code=0,
                    process_closed=True, launch=deepcopy(launch))
    context.fixture_observed = observed
    context.fixture_launch = launch
    objects = {'qualification.json': qualification, 'production.grant.json': grant,
               'qualification.exit.json': observed, 'qualification.launch.json': launch}
    monkeypatch.setattr(q, 'control', lambda path: objects[Path(path).name])
    monkeypatch.setattr(q.resources, 'identity', lambda path, *args: {
        'qualification.json': qualification_ref, 'qualification.exit.json': exit_ref}[Path(path).name])
    monkeypatch.setattr(q.supervision, 'live', lambda process: False)
    return context, grant, qualification


@pytest.mark.parametrize('change', ['authority', 'source', 'promoted', 'rows', 'requests', 'audit'])
def test_production_grant_requires_matching_actual_offline_proof(monkeypatch, change):
    context, grant, qualification = grant_fixture(monkeypatch)
    if change == 'authority': qualification['authority'] = ref('/fictional/OTHER.authority.json')
    elif change == 'source': qualification['source'] = ref('/fictional/OTHER.entry.py')
    elif change == 'promoted': qualification['source_adopted'] = True
    elif change == 'rows': qualification['rows'] = 3
    elif change == 'requests': qualification['simulated_requests'] = 4
    else: qualification['independent_audit']['status'] = 'HOLD'
    with pytest.raises(ValueError): q.production_grant(context)


def test_production_proof_fixture_requires_successful_and_closed_owned_qualification(monkeypatch):
    context, grant, qualification = grant_fixture(monkeypatch)
    assert q.production_grant(context) == grant


@pytest.mark.parametrize('change', ['nonzero_exit', 'bool_exit', 'closure_unproven',
                                  'still_live', 'launch_mismatch', 'network_not_prohibited'])
def test_offline_result_cannot_substitute_for_observed_owned_process_closure(monkeypatch, change):
    context, _, _ = grant_fixture(monkeypatch)
    observed = context.fixture_observed
    if change == 'nonzero_exit': observed['exit_code'] = 1
    elif change == 'bool_exit': observed['exit_code'] = False
    elif change == 'closure_unproven': observed['process_closed'] = False
    elif change == 'still_live': monkeypatch.setattr(q.supervision, 'live', lambda process: True)
    elif change == 'launch_mismatch': observed['launch']['process']['start_ticks'] = 2
    else:
        observed['launch']['network_prohibited'] = context.fixture_launch['network_prohibited'] = False
    with pytest.raises(ValueError): q.production_grant(context)


def context_fixture(monkeypatch):
    authority_ref = ref(q.AUTHORITY)
    source = ref(Path(q.__file__).resolve())
    handoff = dict(kind='gefs_partial_metadata_handoff_v1',
        residual_requests=[['GET', 'https://noaa-gefs-pds.s3.amazonaws.com/fixture.%04d.idx' % i] for i in range(755)],
        original_plan=ref('/fictional/original_plan.json'))
    handoff_raw = q.resources.canonical(handoff)
    original_handoff = dict(path='/fictional/original_handoff.json', bytes=len(handoff_raw),
                            sha256=hashlib.sha256(handoff_raw).hexdigest())
    projection_rows = [dict(method=m, url=u, historical_count=i % 2) for i, (m, u) in enumerate(handoff['residual_requests'])]
    projection = dict(status='PROJECTED_NOT_AUTHORIZED', handoff=original_handoff,
        full_ancestry_replayed=True, projection_queries=755, projection=projection_rows,
        projection_sha256=hashlib.sha256(q.resources.canonical(projection_rows)).hexdigest(), immutable_stat_witnesses={})
    copies = [ref('/fictional/handoff.json'), ref('/fictional/projection.json')]
    authority = dict(slots={}, child_source=source, source_copies=copies)
    spec = dict(handoff_ref=original_handoff, source_bindings=[],
        interpreter_ref=ref(Path(sys.executable).resolve()),
        review_utc='2026-12-12T20:00:00+00:00', expires_utc='2026-12-12T21:00:00+00:00')
    def identity(path, *args): return authority_ref if Path(path) == q.AUTHORITY else source
    def bound(reference, *args):
        if Path(reference['path']).name == 'handoff.json': return deepcopy(handoff)
        if Path(reference['path']).name == 'projection.json': return deepcopy(projection)
        return {}
    monkeypatch.setattr(q.resources, 'identity', identity)
    monkeypatch.setattr(q.resources, '_authority', lambda path: (authority, spec))
    monkeypatch.setattr(q.resources, 'checked', lambda *args: None)
    monkeypatch.setattr(q.resources, 'bound', bound)
    monkeypatch.setattr(q.supervision, 'ReservedPublisher', lambda *args: None)
    monkeypatch.setattr(q, '_stamp', lambda path: (1, 2, 3, 4, 5, 6, 1))
    return authority, spec, handoff, projection


@pytest.mark.parametrize('change', ['wrong_self_source', 'wrong_copied_handoff', 'duplicate_projection',
                                  'bool_projection', 'exhausted_projection', 'wrong_projection_digest'])
def test_context_requires_exact_import_and_handoff_projection_provenance(monkeypatch, change):
    authority, spec, handoff, projection = context_fixture(monkeypatch)
    if change == 'wrong_self_source': authority['child_source'] = ref('/fictional/OTHER.entry.py')
    elif change == 'wrong_copied_handoff': spec['handoff_ref']['sha256'] = '0' * 64
    elif change == 'duplicate_projection': projection['projection'].append(deepcopy(projection['projection'][0]))
    elif change in ('bool_projection', 'exhausted_projection'):
        projection['projection'][0]['historical_count'] = True if change == 'bool_projection' else 2
        projection['projection_sha256'] = hashlib.sha256(q.resources.canonical(projection['projection'])).hexdigest()
    else: projection['projection_sha256'] = '0' * 64
    with pytest.raises(ValueError): q.Context(q.AUTHORITY)


def test_populated_cleanup_reserve_cannot_qualify_sidewritten_normal_receipt(tmp_path, monkeypatch):
    output = tmp_path / 'output'
    output.mkdir()
    (output / 'cleanup.reserve').write_bytes(b'FAILED_PUBLICATION' + b'\0' * (32768 - 18))
    assert (output / 'cleanup.reserve').stat().st_size == 32768
    launch = dict(process=dict(pid=123, start_ticks=456))
    exit_value = dict(exit_code=0, launch=launch)
    context = SimpleNamespace(modules=lambda: (None, None, None, None, None, None),
        check=lambda **kwargs: True, spec=dict(output_roots=[str(output)]))
    monkeypatch.setattr(q.supervision, 'live', lambda *args: False)
    # Failure must be detected at the reserve, before opening receipt.json or
    # invoking the historical auditor, even when the OS exit status was zero.
    with pytest.raises(ValueError): q.closed_batch(context, 1, launch, exit_value)


def test_prior_accepted_proof_requires_current_entry_authority(monkeypatch):
    context = object.__new__(q.Context)
    context.source = ref('/fictional/current_entry.py')
    context.authority_ref = ref('/fictional/current_authority.json')
    context.handoff_hash = 'b' * 64
    proof = dict(status='PASS', batch_number=1, source=ref('/fictional/OTHER_entry.py'),
                 authority=context.authority_ref, receipt=ref('/fictional/receipt.json'))
    monkeypatch.setattr(q, 'control', lambda *args: proof)
    monkeypatch.setattr(q.resources, 'bound', lambda *args: pytest.fail('Wrong-source accepted proof cannot load a receipt'))
    with pytest.raises(ValueError): context.prior(2)


def test_parent_setup_alarm_hands_off_before_first_long_batch(monkeypatch):
    events = []
    source = ref('/fictional/current_entry.py')
    context = SimpleNamespace(source=source, authority_ref=ref('/fictional/authority.json'),
        spec=dict(review_utc='2026-12-12T20:00:00+00:00', expires_utc='2026-12-12T21:00:00+00:00'),
        publish=lambda name, value: events.append(('publish', name)))
    def check(**kwargs):
        events.append(('check', kwargs.get('observer', False)))
        return True
    context.check = check
    monkeypatch.setattr(q, 'production_grant', lambda current: True)
    monkeypatch.setattr(q.resources, 'check_admission', lambda *args: True)
    monkeypatch.setattr(q.supervision.pinned, 'process_identity', lambda pid: dict(
        alive=True, pid=pid, start_ticks=42, argv=['fictional_parent.py']))
    monkeypatch.setattr(q.subprocess, 'Popen', lambda *args, **kwargs: SimpleNamespace(poll=lambda: None))
    monkeypatch.setattr(q.supervision, 'record', lambda process, argv, current: dict(
        pid=123456, start_ticks=43, argv=argv, source=current))
    monkeypatch.setattr(q, 'control', lambda path: dict(status='OBSERVING'))
    monkeypatch.setattr(q.signal, 'alarm', lambda seconds: events.append(('alarm', seconds)))
    def run_supervisor(*args, **kwargs):
        assert ('alarm', 0) in events
        assert events.index(('check', True)) < events.index(('alarm', 0))
        events.append(('first_batch_allowed', True))
        return dict(status='HOLD')
    monkeypatch.setattr(q.supervision, 'run', run_supervisor)
    assert q.parent(context) == 2
    assert events.index(('alarm', 0)) < events.index(('first_batch_allowed', True))


@pytest.mark.parametrize('mode', ['--parent', '--watchdog'])
def test_nonchild_soft_limits_preserve_hard_capacity_for_owned_children(monkeypatch, mode):
    limits = {}
    monkeypatch.setattr(q.resource, 'setrlimit', lambda kind, values: limits.update({kind: values}))
    monkeypatch.setattr(q, 'Context', lambda path: object())
    monkeypatch.setattr(q, 'parent', lambda context: 17)
    monkeypatch.setattr(q, 'watcher', lambda context: 17)
    assert q.main(['--authority', str(q.AUTHORITY), mode]) == 17
    assert limits[q.resource.RLIMIT_AS] == (512 * q.MIB, 2048 * q.MIB)
    assert limits[q.resource.RLIMIT_CPU] == (600, 7200)
    assert limits[q.resource.RLIMIT_FSIZE] == (64 * q.MIB, 64 * q.MIB)


def owned_limit_probe(monkeypatch, *, as_hard, cpu_hard, target_cpu, fsize_hard=64*q.MIB):
    """Two new, reaped fixture processes; no provider or repository reads.

    The invoking test process must retain >=2 GiB/7200/64 MiB hard capacity.
    Its soft bounds can remain 512 MiB/120 CPU seconds and its outer wall
    timeout remains independent of these inherited kernel-limit maxima.
    """
    monkeypatch.setattr(q.subprocess, 'Popen', ORIGINAL_POPEN)
    child_code = '''import json,resource,sys
try:
 resource.setrlimit(resource.RLIMIT_FSIZE,(64*1024**2,)*2)
 resource.setrlimit(resource.RLIMIT_AS,(2048*1024**2,)*2)
 target=int(sys.argv[1]);resource.setrlimit(resource.RLIMIT_CPU,(target,)*2)
 print(json.dumps({"status":"PASS","AS":resource.getrlimit(resource.RLIMIT_AS),"CPU":resource.getrlimit(resource.RLIMIT_CPU),"FSIZE":resource.getrlimit(resource.RLIMIT_FSIZE)}))
except ValueError:
 print(json.dumps({"status":"REQUIRED_LIMIT_INSTALLATION_REFUSED"}));sys.exit(7)
'''
    parent_code = '''import json,os,resource,subprocess,sys
resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,int(sys.argv[1])))
resource.setrlimit(resource.RLIMIT_CPU,(600,int(sys.argv[2])))
resource.setrlimit(resource.RLIMIT_FSIZE,(1024**2,int(sys.argv[4])))
before={"AS":resource.getrlimit(resource.RLIMIT_AS),"CPU":resource.getrlimit(resource.RLIMIT_CPU),"FSIZE":resource.getrlimit(resource.RLIMIT_FSIZE)}
child=subprocess.run([sys.executable,"-B","-c",sys.argv[5],sys.argv[3]],env=dict(os.environ),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=5)
after={"AS":resource.getrlimit(resource.RLIMIT_AS),"CPU":resource.getrlimit(resource.RLIMIT_CPU),"FSIZE":resource.getrlimit(resource.RLIMIT_FSIZE)}
print(json.dumps({"parent_before":before,"parent_after":after,"child_exit_code":child.returncode,"child_stdout":child.stdout.decode(),"child_stderr":child.stderr.decode()}))
'''
    result = q.subprocess.run([sys.executable, '-B', '-c', parent_code,
        str(as_hard), str(cpu_hard), str(target_cpu), str(fsize_hard), child_code],
        env=q.minimal_environment(), stdin=q.subprocess.DEVNULL,
        stdout=q.subprocess.PIPE, stderr=q.subprocess.PIPE, timeout=10)
    assert result.returncode == 0 and result.stderr == b''
    parsed = json.loads(result.stdout)
    assert parsed['parent_before'] == parsed['parent_after']
    assert parsed['parent_before'] == dict(AS=[512 * q.MIB, as_hard], CPU=[600, cpu_hard],
                                         FSIZE=[q.MIB, fsize_hard])
    assert parsed['child_stderr'] == ''
    return parsed, json.loads(parsed['child_stdout'])


@pytest.mark.parametrize('target_cpu', [1800, 7200])
def test_actual_minimal_environment_two_level_limits_permit_required_child(monkeypatch, target_cpu):
    result, child = owned_limit_probe(monkeypatch, as_hard=2048 * q.MIB,
                                      cpu_hard=7200, target_cpu=target_cpu)
    assert result['child_exit_code'] == 0 and child['status'] == 'PASS'
    assert child['AS'] == [2048 * q.MIB] * 2 and child['CPU'] == [target_cpu] * 2
    assert child['FSIZE'] == [64 * q.MIB] * 2


@pytest.mark.parametrize('old_cap', ['address_space', 'cpu', 'file_size'])
def test_actual_old_parent_hard_caps_refuse_required_child_limit_installation(monkeypatch, old_cap):
    result, child = owned_limit_probe(monkeypatch,
        as_hard=512 * q.MIB if old_cap == 'address_space' else 2048 * q.MIB,
        cpu_hard=600 if old_cap == 'cpu' else 7200, target_cpu=7200,
        fsize_hard=q.MIB if old_cap == 'file_size' else 64*q.MIB)
    assert result['child_exit_code'] == 7 and child['status'] == 'REQUIRED_LIMIT_INSTALLATION_REFUSED'
