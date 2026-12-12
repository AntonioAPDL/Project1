#!/usr/bin/env python3
"""Exercise owned child processes with fictional credentials and HTTP only."""
from __future__ import annotations

import base64
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import sys
import tempfile
import time

import nldas_owned_worker as worker
import nldas_monthly_campaign as campaign
import nldas_monthly_native as native
import nldas_monthly_session as session
import audit_nldas_monthly_campaign as independent
import qualify_nldas_session_offline as fixtures

SELECTED = (0, 37, 332)
USERNAME = 'FICTITIOUS_MONTHLY_USERNAME'
PASSWORD = 'FICTITIOUS_MONTHLY_PASSWORD'
SOURCE_VIEW = fixtures.SOURCE_VIEW
MAX_TEMP_BYTES = 3 * 1024**2


def retained_bytes(base):
    paths = list(base.rglob('*'))
    assert len(paths) <= 256
    return sum(path.stat().st_size for path in paths if path.is_file())


def temporary_admission(base, context):
    keys = ('maximum_request_bytes', 'maximum_supervisor_receipt_bytes',
        'maximum_derived_bytes', 'maximum_native_bytes', 'maximum_header_bytes',
        'maximum_metadata_bytes', 'maximum_fixed_control_bytes')
    return retained_bytes(base) + sum(context.get(key, 0) for key in keys) <= MAX_TEMP_BYTES


def private_canaries():
    values = [USERNAME.encode(), PASSWORD.encode(), b'FICTITIOUS_DIAGNOSTIC_TOKEN',
        base64.b64encode((USERNAME + ':' + PASSWORD).encode())]
    return values + [('FICTITIOUS_TOKEN_' + value).encode()
                     for value in ('199301', '199602', '202009')]


def identity(path):
    path = Path(path).resolve()
    initial = path.stat()
    assert initial.st_size <= 32 * 1024**2
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        while True:
            raw = stream.read(65536)
            if not raw:
                break
            digest.update(raw)
    stamp = lambda value: (value.st_dev, value.st_ino, value.st_size,
                           value.st_mtime_ns, value.st_ctime_ns)
    assert stamp(path.stat()) == stamp(initial)
    return dict(path=str(path), bytes=initial.st_size, sha256=digest.hexdigest())


def observed_limits():
    return {name: list(resource.getrlimit(value)) for name, value in (
        ('address_space_bytes', resource.RLIMIT_AS),
        ('cpu_seconds', resource.RLIMIT_CPU),
        ('file_size_bytes', resource.RLIMIT_FSIZE))}


def offline_guard(event, args):
    if event in ('socket.connect', 'socket.connect_ex', 'socket.getaddrinfo',
                 'socket.gethostbyname', 'socket.__new__', 'os.system'):
        raise RuntimeError('OFFLINE_NETWORK_REFUSED')
    if event == 'subprocess.Popen':
        # Only the parent owns new workers. A fixture worker cannot create more.
        if '--owned-child' in sys.argv:
            raise RuntimeError('OFFLINE_DESCENDANT_REFUSED')
    if event == 'open' and isinstance(args[0], (str, bytes)):
        name = os.fsdecode(args[0])
        if 'project1_ucsc_phd_runtime' in name and name != str(SOURCE_VIEW):
            raise RuntimeError('UNLISTED_RUNTIME_READ_REFUSED')
        if Path(name).name == '.netrc':
            raise RuntimeError('REAL_CREDENTIAL_READ_REFUSED')


def _hang(root, phase):
    native.save_new(root / 'child.phase.json', campaign.canonical(dict(phase=phase)), 1024)
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    while True:
        time.sleep(0.02)


def child(request_path):
    """Only the identity-bound bootstrap invokes this fictional entry point."""
    sys.addaudithook(offline_guard)
    path = Path(request_path)
    assert path.stat().st_size <= 16 * 1024
    request = fixtures.strict_json(path.read_bytes())
    assert request['kind'] == 'nldas_owned_offline_child_request_v1'
    payload = request['payload']
    assert payload['kind'] == 'nldas_owned_offline_child_fixture_v1'
    assert payload['selected_month_indices'] == request['selected_month_indices'] == list(SELECTED)
    root = path.parent
    assert Path(payload['output_root']) == root / 'session'
    assert Path(payload['credential_path']) == root / 'fake.netrc'
    scenario = payload['scenario']
    assert scenario in ('normal', 'hang_credentials', 'hang_closeout', 'noisy_failure')
    if scenario == 'noisy_failure':
        # An actual arbitrary private diagnostic must not enter supervisor files.
        os.write(1, (USERNAME + ':' + PASSWORD).encode())
        os.write(2, b'FICTITIOUS_DIAGNOSTIC_TOKEN')
        raise RuntimeError(PASSWORD)

    fixture = fixtures.HTTPFixture(Path(payload['output_root']))
    credential_reads = 0

    def credentials():
        nonlocal credential_reads
        if scenario == 'hang_credentials':
            _hang(root, 'BLOCKED_SESSION_CREDENTIAL_CALLBACK')
        pair = worker.load_credentials(Path(payload['credential_path']), environ=os.environ)
        credential_reads += 1
        fixture.credential_calls += 1
        fixture.private_values.extend(pair)
        return pair

    def guard(phase, context):
        if scenario == 'hang_closeout' and phase == 'BEFORE_SESSION_PUBLICATION':
            _hang(root, 'BLOCKED_SESSION_CLOSEOUT_CALLBACK')
        return fixture.guard(phase, context) and temporary_admission(root.parent, context)

    started = time.monotonic()
    active = session.Session(artifact_root=fixture.root, selected_months=SELECTED,
        fixed_control_bytes=0, qualification_gate=lambda *args: True,
        resource_guard=guard, publisher=fixture.publish, credential_loader=credentials,
        connection_factory=fixture.factory, monotonic=time.monotonic,
        review_deadline=min(started + 60, request['review_deadline_real']),
        closeout_deadline=min(started + 90, request['closeout_deadline_real']))
    active.run()
    safe = active.report()
    replay = independent.verify_receipt(safe['campaign_receipt'], fixture.root,
                                        selected_months=SELECTED)
    assert replay['status'] == 'PASS'
    assert replay['attempts'] == 9 and replay['completed_months'] == 3
    assert credential_reads == fixture.credential_calls == 3
    assert len(fixture.authorization_checks) == len(fixture.connections) == 9
    assert all(c.closed and c.stream.closed for c in fixture.connections)
    assert safe['private_state_present'] is False and safe['closed'] is True
    limits = observed_limits()
    for name in limits:
        assert limits[name] == [request['limits'][name]] * 2
    report = dict(kind='nldas_owned_offline_child_summary_v1', scenario=scenario,
        selected_month_indices=list(SELECTED), observed_limits=limits,
        session=safe, independent_replay=replay,
        fictional_credential_reads=credential_reads,
        fake_HTTP_attempts=len(fixture.connections),
        authorization_checks=fixture.authorization_checks,
        all_fixture_connections_and_streams_closed=True,
        private_state_present=False, real_network_requests=0,
        real_credentials_read=False, model_fits_started=0, source_adopted=False)
    raw = campaign.canonical(report)
    assert retained_bytes(root.parent) + len(raw) <= MAX_TEMP_BYTES
    native.save_new(root / 'child.summary.json', raw, 128 * 1024)


def source_bindings():
    names = [Path(row['path']).name for row in fixtures.source_bindings()]
    return [identity(Path(__file__).with_name(name)) for name in
            ['nldas_owned_worker.py'] + names]


def contract(root, scenario, interpreter, sources):
    now = time.monotonic()
    return dict(kind='nldas_owned_offline_worker_contract_v1', artifact_root=str(root),
        interpreter=interpreter, entry=identity(__file__), sources=sources,
        selected_months=list(SELECTED),
        child_payload=dict(kind='nldas_owned_offline_child_fixture_v1',
            scenario=scenario, credential_path=str(root / 'fake.netrc'),
            selected_month_indices=list(SELECTED), output_root=str(root / 'session')),
        review_deadline=now + 100, closeout_deadline=now + 110,
        limits=dict(address_space_bytes=512 * 1024**2, cpu_seconds=30,
            file_size_bytes=256 * 1024,
            wall_seconds=45 if scenario == 'normal' else 2 if scenario == 'noisy_failure' else 5,
            term_seconds=0.2, kill_seconds=1))


def _fake_file(root):
    root.mkdir(mode=0o700)
    fd = os.open(root / 'fake.netrc', os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.write(fd, ('machine urs.earthdata.nasa.gov login ' + USERNAME +
                      ' password ' + PASSWORD + '\n').encode())
    finally:
        os.close(fd)


def _read_artifacts(root):
    artifacts = []
    canaries = private_canaries()
    # Small owned fixture only; never inventory runtime or another collector.
    for path in sorted(root.rglob('*')):
        if not path.is_file() or path.name == 'fake.netrc':
            continue
        assert not path.is_symlink() and path.stat().st_size <= 256 * 1024
        raw = path.read_bytes()
        assert not any(value in raw for value in canaries)
        if path.suffix == '.gz':
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
                decoded = stream.read(65537)
            assert len(decoded) <= 65536
            assert not any(value in decoded for value in canaries)
        artifacts.append(dict(relative_path=str(path.relative_to(root)),
            bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
            raw_base64=base64.b64encode(raw).decode()))
    return artifacts


def replay_published_attempts(root):
    """Reconcile surviving intents; absent evidence never supplies a zero total."""
    rows = []
    for month in SELECTED:
        for role_index, role in enumerate(campaign.ROLES):
            folder = root / 'session' / ('month=' + campaign.calendar()[month][0]) / role
            if not (folder / 'intent.json').exists():
                continue
            path = folder / 'attempt.jsonl'
            assert not path.exists() or path.stat().st_size <= campaign.audit.MAX_BYTES
            raw = path.read_bytes() if path.exists() else None
            result = campaign.audit.reconcile(raw, campaign.expected_request(month * 3 + role_index),
                                              request_started=None)
            rows.append(result)
    costs = {key: sum(row['costs'][key] for row in rows) for key in
             ('attempts', 'body', 'header', 'uncertain_body', 'uncertain_header')}
    return dict(published_intents_reconciled=len(rows), observed_intent_costs=costs,
        complete_selected_scope_costs=costs if len(rows) == len(SELECTED) * 3 else None,
        absent_evidence_proves_no_start=False, attempts=rows)


def build():
    sys.addaudithook(offline_guard)
    source = fixtures.held_source()
    interpreter = identity(sys.executable)
    sources = source_bindings()
    outcomes = []
    with tempfile.TemporaryDirectory(prefix='nldas_owned_worker_fixture_') as temporary:
        base = Path(temporary)
        for scenario in ('normal', 'hang_credentials', 'hang_closeout', 'noisy_failure'):
            root = base / scenario
            _fake_file(root)
            spec = contract(root, scenario, interpreter, sources)
            result = worker.run_owned(contract=spec,
                qualification_gate=lambda *args: True,
                resource_guard=lambda phase, context: temporary_admission(base, context))
            assert result['spawned'] is True and result['cleanup_proven'] is True
            if scenario == 'normal':
                assert result['status'] == 'CHILD_COMPLETED'
                summary = fixtures.strict_json((root / 'child.summary.json').read_bytes())
                replay = independent.verify_receipt(summary['session']['campaign_receipt'],
                                                    root / 'session', selected_months=SELECTED)
                assert replay == summary['independent_replay']
                hourly = 0
                for month in SELECTED:
                    path = root / 'session' / ('month=' + campaign.calendar()[month][0]) / 'manifest.json'
                    for row in fixtures.strict_json(path.read_bytes())['attempts']:
                        daily = row['daily']
                        if daily is not None:
                            hourly += daily['service_rows']
                            value = '12.0' if daily['variable'] == 'precipitation' else '0.2'
                            assert all(day['physical_value'] == value for day in daily['daily'])
                assert hourly == 4065 and replay['daily_partitions_checked'] == 170
            else:
                assert result['status'] == 'HOLD'
                summary = None
                if scenario.startswith('hang_'):
                    assert (root / 'child.phase.json').is_file()
                    assert result['child']['termination'] is not None
            artifacts = _read_artifacts(root)
            journal_replay = replay_published_attempts(root)
            if scenario in ('normal', 'hang_closeout'):
                assert journal_replay['published_intents_reconciled'] == 9
                assert all(row['status'] == 'SETTLED' for row in journal_replay['attempts'])
            outcomes.append(dict(scenario=scenario, contract=spec, supervisor=result,
                child_summary=summary, artifacts=artifacts,
                independent_published_attempt_replay=journal_replay,
                public_artifact_content_bytes=sum(row['bytes'] for row in artifacts)))
        held_root = base / 'held_source_must_not_exist'
        calls = dict(qualification=0, resource=0)
        def held_gate(*args):
            calls['qualification'] += 1
            return all(row['numerical_edition_status'] == row['publication_status'] == 'QUALIFIED'
                       for row in source['profiles'].values())
        def no_resource(*args):
            calls['resource'] += 1
            raise AssertionError('Held source reached resource callback')
        held = worker.run_owned(contract=contract(held_root, 'normal', interpreter, sources),
            qualification_gate=held_gate, resource_guard=no_resource)
        assert held['status'] == 'HOLD' and held['spawned'] is False
        assert calls['qualification'] >= 1 and calls['resource'] == 0
        assert not held_root.exists()
        assert fixtures.held_source() == source
        total = retained_bytes(base)
        assert total <= MAX_TEMP_BYTES
        report = dict(kind='nldas_owned_worker_actual_offline_qualification_v1', status='PASS',
            temporary_artifact_root=str(base), temporary_artifacts_removed=True,
            scenarios=outcomes, actual_owned_children=len(outcomes),
            actual_held_source_canary=dict(source=source, supervisor=held,
                callbacks=calls, worker_artifacts_created=0, real_credential_reads=0),
            interpreter=interpreter, source_bindings=[identity(__file__)] + sources,
            fixture_content_bytes_including_fake_credentials=total,
            fixture_retention_cap_bytes=MAX_TEMP_BYTES, real_network_requests=0,
            real_credentials_read=False, project_runtime_files_written=0,
            source_adopted=False, production_executor_ready=False,
            full_prefix_native_history_qualified=False, model_fits_started=0)
    encoded = campaign.canonical(report)
    assert len(encoded) <= 1024**2
    assert not any(value in encoded for value in private_canaries())
    return report


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--owned-child':
        child(sys.argv[2])
    else:
        assert len(sys.argv) == 1, 'Offline qualification accepts no live options'
        print(json.dumps(build(), sort_keys=True, separators=(',', ':'), allow_nan=False))
