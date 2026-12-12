import copy
from contextlib import contextmanager
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest


SOURCE = Path(__file__).resolve().parents[2]/'scripts/publish_gefs_metadata_handoff.py'
spec = importlib.util.spec_from_file_location('_test_handoff_publication', SOURCE)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
UTC = timezone.utc


@pytest.fixture
def packet(tmp_path, monkeypatch):
    control = tmp_path/'monitor'/'bounded_metadata_r02'
    control.mkdir(parents=True)
    plan = tmp_path/'postclosure_plan.md'
    plan.write_text('The immutable prospective publication plan.\n')
    handoff_source = tmp_path/'frozen_handoff.py'
    handoff_source.write_text('# Frozen fixture handoff source\n')
    helper_source = tmp_path/'frozen_resources.py'
    helper_source.write_text('# Frozen fixture resource source\n')
    certificate = control/'bounded_metadata_clock.acceptance.json'
    certificate.write_text('{"verifier_process":{"pid":51}}\n')
    (control/'production.parent.exit.json').write_text('{"exit_code":2}\n')
    state = dict(producers=[True, True, True], acceptor_closed=True,
        observer_alive=False, observer_ticks=m.HANDOFF_OBSERVER['start_ticks'],
        observer_argv=m.HANDOFF_OBSERVER['argv'], now=datetime(2026, 12, 11, 23, tzinfo=UTC),
        hook=lambda: None, locked=False, events=[], prepares=0, required=0, cap_failure=False,
        target_override=None)
    monkeypatch.setattr(m, 'ROOT_PLAN', plan)
    monkeypatch.setattr(m, 'CONTROL', control)
    monkeypatch.setattr(m, 'TARGET', control/'closed_metadata_handoff.json')
    monkeypatch.setattr(m, 'HANDOFF_SOURCE', m.identity(handoff_source))
    monkeypatch.setattr(m, 'now', lambda: state['now'])

    class Helper:
        __file__ = str(helper_source)
        BASE = tmp_path
        EXPIRES = '2026-12-12T02:00:00+00:00'

        @contextmanager
        def packet_lock(self):
            assert not state['locked']
            state['locked'] = True
            state['events'].append('lock')
            try:
                yield
            finally:
                state['events'].append('unlock')
                state['locked'] = False

        def target(self, path, packet):
            assert state['locked'] and packet == 'monitor'
            state['events'].append('target')
            return state['target_override'] or path

        def guard(self, incoming, packet):
            assert state['locked'] and packet == 'monitor'
            state['events'].append(('guard', incoming))
            if state['cap_failure']:
                raise ValueError('Original monitor cap or inherited free reserve refused')
            state['hook']()
            return dict(status='ALLOW', free_required=state['required'])

    helper = Helper()
    c = SimpleNamespace(resources=lambda p: helper,
        REVIEW=datetime(2026, 12, 12, 1, 30, tzinfo=UTC),
        EXPIRY=datetime(2026, 12, 12, 2, tzinfo=UTC),
        process_identity=lambda pid: dict(alive=state['observer_alive'],
            start_ticks=state['observer_ticks'], argv=state['observer_argv']))
    a = SimpleNamespace(CONTROL=control, CERTIFICATE=certificate,
        closed_producers=lambda p: dict(all_closed=all(state['producers'])))
    ctx = SimpleNamespace(a=a, c=c, auth=dict(kind='acceptance'), plan=dict(kind='production'),
        grant=dict(review_utc=c.REVIEW.isoformat(), expires_utc=c.EXPIRY.isoformat()),
        producer=dict(sources=dict(resources=m.identity(helper_source))))
    handoff_flags = dict(execution_authorized=False, network_requests=0, native_GRIB_GETs=0,
        model_fits_started=0, source_adopted=False, input_release_promoted=False,
        article_changed=False, reference_fits_modified=False, old_allowances_reset=False,
        original_receipts_changed=False)
    value = dict(kind='gefs_closed_metadata_handoff_v1', status='PREPARED_NOT_AUTHORIZED',
        source=m.HANDOFF_SOURCE, acceptance=m.identity(certificate), total_verified_parents=137,
        inherited_costs=dict(attempts=254, body=651795, header=100265),
        remaining=dict(remaining_parents=823, remaining_queries=1642), **handoff_flags)

    def prepare(context):
        assert context is ctx
        state['prepares'] += 1
        state['events'].append('prepare')
        return copy.deepcopy(value)

    frozen = SimpleNamespace(context=lambda: ctx, prepare=prepare, FLAGS=handoff_flags,
        certificate_writer_closed=lambda context, cert: state['acceptor_closed'])
    monkeypatch.setattr(m, '_HANDOFF', frozen)
    return SimpleNamespace(state=state, helper=helper, ctx=ctx, value=value, plan=plan,
        ref=m.identity(plan), source=handoff_source, helper_source=helper_source,
        certificate=certificate, control=control, frozen=frozen)


def test_pure_prepare_does_not_lock_guard_or_write(packet):
    before = set(packet.control.iterdir())
    assert m.prepare(packet.ref) == packet.value
    assert set(packet.control.iterdir()) == before and packet.state['events'] == ['prepare']


def test_successful_write_is_exact_original_payload_counted_exclusive_and_fsynced(packet, monkeypatch):
    before = {p: p.read_bytes() for p in packet.control.iterdir()}
    original_fsync = os.fsync
    calls = []

    def fsync(fd):
        assert packet.state['locked']
        calls.append(fd)
        original_fsync(fd)

    monkeypatch.setattr(m.os, 'fsync', fsync)
    result = m.publish(packet.ref)
    assert calls and m.TARGET.read_bytes() == m.serialize(packet.value)
    assert json.loads(m.TARGET.read_bytes()) == packet.value
    assert stat_mode(m.TARGET) == 0o600
    assert packet.state['prepares'] == 2
    assert packet.state['events'] == ['prepare', 'lock', 'target',
        ('guard', len(m.serialize(packet.value))), 'prepare', 'unlock']
    assert result['target'] == m.identity(m.TARGET) and result['plan'] == packet.ref
    assert result['source'] == m.identity(SOURCE) and result['handoff_source'] == m.HANDOFF_SOURCE
    assert result['payload_unchanged'] is True and result['execution_authorized'] is False
    assert {p: p.read_bytes() for p in before} == before
    assert set(packet.control.iterdir()) == set(before) | {m.TARGET}
    saved = m.TARGET.read_bytes()
    with pytest.raises(ValueError, match='already exists'):
        m.publish(packet.ref)
    assert m.TARGET.read_bytes() == saved


def stat_mode(path):
    return path.stat().st_mode & 0o777


@pytest.mark.parametrize('which', ['parent', 'child', 'outer_observer', 'acceptor', 'handoff_observer'])
def test_no_preparation_or_write_while_any_bound_owner_is_active(packet, which):
    if which in ('parent', 'child', 'outer_observer'):
        packet.state['producers'][['parent', 'child', 'outer_observer'].index(which)] = False
    elif which == 'acceptor':
        packet.state['acceptor_closed'] = False
    else:
        packet.state['observer_alive'] = True
    with pytest.raises(ValueError, match='active'):
        m.publish(packet.ref)
    assert packet.state['prepares'] == 0 and not m.TARGET.exists()
    assert 'lock' not in packet.state['events']


def test_live_observer_with_changed_argv_refuses_and_reused_pid_is_closed(packet):
    packet.state.update(observer_alive=True, observer_argv=['unrelated'])
    with pytest.raises(ValueError, match='argv'):
        m.prepare(packet.ref)
    packet.state['observer_ticks'] += 1
    assert m.prepare(packet.ref) == packet.value


@pytest.mark.parametrize('change', ['plan', 'handoff_source', 'helper_source', 'publisher_source',
    'certificate', 'outer_exit', 'handoff', 'permission_type', 'context', 'owner', 'acceptor', 'observer'])
def test_postguard_changes_refuse_without_creating_target(packet, monkeypatch, change):
    original_identity = m.identity
    changed = {'publisher': False}

    def identity(path, maximum=m.MAXIMUM):
        ref = original_identity(path, maximum)
        if changed['publisher'] and Path(path) == SOURCE:
            ref['sha256'] = '0'*64
        return ref

    monkeypatch.setattr(m, 'identity', identity)

    def mutate():
        if change == 'plan':
            packet.plan.write_text('A different prospective plan.\n')
        elif change == 'handoff_source':
            packet.source.write_text('# A changed source\n')
        elif change == 'helper_source':
            packet.helper_source.write_text('# A changed helper\n')
        elif change == 'publisher_source':
            changed['publisher'] = True
        elif change == 'certificate':
            packet.certificate.write_text('{"verifier_process":{"pid":52}}\n')
        elif change == 'outer_exit':
            (packet.control/'production.parent.exit.json').write_text('{"exit_code":0}\n')
        elif change == 'handoff':
            packet.value['inherited_costs']['attempts'] = 253
        elif change == 'permission_type':
            packet.value['execution_authorized'] = 0
        elif change == 'context':
            packet.ctx.producer['scope'] = 'different'
        elif change == 'owner':
            packet.state['producers'][0] = False
        elif change == 'acceptor':
            packet.state['acceptor_closed'] = False
        else:
            packet.state['observer_alive'] = True

    packet.state['hook'] = mutate
    with pytest.raises(ValueError):
        m.publish(packet.ref)
    assert not m.TARGET.exists() and packet.state['locked'] is False


@pytest.mark.parametrize('change', ['review', 'resource_expiry', 'free_reserve', 'cap', 'target'])
def test_original_live_resource_and_clock_refusals_never_write(packet, change):
    def hook():
        if change == 'review':
            packet.state['now'] = packet.ctx.c.REVIEW
        elif change == 'resource_expiry':
            packet.helper.EXPIRES = packet.state['now'].isoformat()
        elif change == 'free_reserve':
            packet.state['required'] = 2**80
    packet.state['hook'] = hook
    if change == 'cap':
        packet.state['cap_failure'] = True
    if change == 'target':
        packet.state['target_override'] = packet.control/'another.json'
    with pytest.raises(ValueError):
        m.publish(packet.ref)
    assert not m.TARGET.exists()


def test_target_symlink_and_preexisting_file_are_never_overwritten(packet):
    other = packet.control/'original_receipt.json'
    other.write_text('Original HOLD\n')
    m.TARGET.symlink_to(other)
    with pytest.raises(ValueError, match='already exists'):
        m.publish(packet.ref)
    assert other.read_text() == 'Original HOLD\n'


def test_oversized_handoff_rejected_before_counted_admission(packet):
    packet.value['oversized'] = 'x'*(m.MAXIMUM+1)
    with pytest.raises(ValueError, match='128 KiB'):
        m.publish(packet.ref)
    assert not m.TARGET.exists() and 'lock' not in packet.state['events']


@pytest.mark.parametrize('change', ['path', 'bytes', 'sha', 'hardlink'])
def test_exact_external_plan_binding_is_required(packet, tmp_path, change):
    ref = dict(packet.ref)
    if change == 'path':
        ref['path'] = str(tmp_path/'another.md')
    elif change == 'bytes':
        ref['bytes'] += 1
    elif change == 'sha':
        ref['sha256'] = 'f'*64
    else:
        os.link(packet.plan, tmp_path/'aliased.md')
    with pytest.raises(ValueError):
        m.prepare(ref)
    assert not m.TARGET.exists()


@pytest.mark.parametrize('raw', ['{"path":1,"path":2}', '{"value":NaN}'])
def test_cli_reference_parser_rejects_duplicate_and_nonfinite_json(raw):
    with pytest.raises(ValueError):
        m.parse(raw)


def test_network_hook_refuses_dns_and_connection_before_wire():
    code = '''import importlib.util,socket,sys
s=importlib.util.spec_from_file_location('p',sys.argv[1]);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
m.forbid_network()
for f in (lambda:socket.getaddrinfo('example.invalid',443),lambda:socket.socket().connect(('127.0.0.1',9))):
 try:f()
 except RuntimeError:continue
 raise AssertionError('Network was not refused')
'''
    result = subprocess.run([sys.executable, '-B', '-c', code, str(SOURCE)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_actual_frozen_handoff_source_pin_and_original_target_are_exact():
    assert m.checked(m.HANDOFF_SOURCE).name == 'prepare_gefs_metadata_handoff.py'
    assert m.TARGET == m.CONTROL/'closed_metadata_handoff.json'
