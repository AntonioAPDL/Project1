"""Offline diagnosis cannot authorize metadata or call a real resource guard."""
from contextlib import contextmanager
import importlib.util
import json
import math
from pathlib import Path
import socket
from types import SimpleNamespace

import pytest

SOURCE = Path(__file__).resolve().parents[2]/'scripts/qualify_gefs_metadata_timing.py'
spec = importlib.util.spec_from_file_location('qualify_metadata_timing_test', SOURCE)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_actual_frozen_transport_plan_and_selector_trace_without_network(monkeypatch):
    def refused(*args, **kwargs):
        pytest.fail('Offline timing diagnosis must never connect to network')
    monkeypatch.setattr(socket.socket, 'connect', refused)
    monkeypatch.setattr(socket, 'create_connection', refused)
    result = m.run()
    pilot, inventory = result['traces']['pilot'], result['traces']['inventory']
    assert (pilot['parents'], pilot['simulated_wire_attempts'], pilot['guard_calls']) == (1, 2, 7)
    assert (inventory['parents'], inventory['simulated_wire_attempts'], inventory['guard_calls']) == (8, 8, 23)
    assert pilot['methods'] == {'GET': 1, 'HEAD': 1}
    assert inventory['methods'] == {'GET': 4, 'HEAD': 4}
    assert result['temporary_fixture_bytes'] < 65536 and result['temporary_fixtures_removed']
    for trace in result['traces'].values():
        assert trace['unsettled_requests'] == 0
        assert trace['fixture_timing_is_real_guard_timing'] is False
        assert trace['synthetic_response_values_are_scientific_evidence'] is False
    assert result['assessment']['status'] == 'HOLD_METADATA_TIMING_QUALIFICATION'
    assert result['assessment']['automatic_metadata_release_permitted'] is False
    assert all(result[key] == value for key, value in m.FLAGS.items())


def test_measured_component_projection_still_does_not_release():
    result = m.assess({'pilot': {'guard_calls': 7, 'parents': 1},
        'inventory': {'guard_calls': 23, 'parents': 8}}, {'minimum_seconds': 19.36})
    assert result['phases']['pilot']['measured_component_projection_seconds'] == pytest.approx(135.52)
    assert not result['phases']['pilot']['component_projection_exceeds_outer']
    assert result['phases']['inventory']['measured_component_projection_seconds'] == pytest.approx(445.28)
    assert result['metadata_execution_qualified'] is False
    assert result['real_guard_latency_measured'] is False
    assert result['automatic_metadata_release_permitted'] is False


@pytest.mark.parametrize('seconds', [-1, math.nan, math.inf, True, '19'])
def test_nonfinite_or_nonphysical_timing_measurement_refused(seconds):
    with pytest.raises(ValueError, match='Finite measured'):
        m.assess({'pilot': {'guard_calls': 7, 'parents': 1}}, {'minimum_seconds': seconds})


def test_component_alone_can_demonstrate_outer_window_exposure():
    result = m.assess({'pilot': {'guard_calls': 7, 'parents': 1}}, {'minimum_seconds': 22})
    assert result['phases']['pilot']['component_projection_exceeds_outer'] is True
    assert result['metadata_execution_qualified'] is False


@pytest.mark.parametrize('text', ['{"a":1,"a":2}', '{"a":NaN}', '{"a":Infinity}'])
def test_bad_evidence_json_refused(tmp_path, text):
    path = tmp_path/'evidence.json'; path.write_text(text)
    with pytest.raises(ValueError): m.read(path)


def test_changed_bound_file_and_symlink_refused(tmp_path):
    path = tmp_path/'source.py'; path.write_text('# real\n'); ref = m.identity(path)
    path.write_text('# changed\n')
    with pytest.raises(ValueError, match='binding changed'): m.checked(ref)
    link = tmp_path/'alias.py'; link.symlink_to(path)
    with pytest.raises(ValueError): m.identity(link)


def test_phase_guard_shape_checked_against_source_and_refuses_drift(tmp_path):
    path = tmp_path/'adapter.py'
    path.write_text('def metadata_child():\n guard(512*1024)\n guard(512*1024)\n guard(65536)\n')
    assert m.phase_guards(m.identity(path)) == [524288, 524288, 65536]
    path.write_text('def metadata_child():\n guard(512*1024)\n guard(65536)\n')
    with pytest.raises(ValueError, match='Modeled phase'): m.phase_guards(m.identity(path))


@pytest.mark.parametrize('samples', [0, 4, True, 1.0])
def test_readonly_ancestry_scan_count_is_bounded(samples):
    with pytest.raises(ValueError, match='three read-only'):
        m.measure_ancestry('/unread/not-touched', samples)


def test_ancestry_component_measured_without_guard_lock_or_authority(tmp_path, monkeypatch):
    source = tmp_path/'source.py'; source.write_text('# fixture readonly component\n')
    calls = []
    fake = SimpleNamespace(_TRANSACTION=None, inherited_evidence=lambda: calls.append('scan') or dict(
        status='NON_FREE_CONDITIONS_VERIFIED', candidate={'logical_bytes': 123}, free_bytes=456,
        full_campaign_reservation_preserved=True))
    monkeypatch.setattr(m, 'module', lambda *args: fake)
    result = m.measure_ancestry(source, 2)
    assert calls == ['scan', 'scan']
    assert len(result['samples_seconds']) == 2
    assert result['includes_guard_or_lock'] is False
    assert result['admission_or_deadline_authorization'] is False
    assert result['includes_metadata_allocation_scans'] is False


def test_locked_context_is_not_accepted_as_readonly_measurement(tmp_path, monkeypatch):
    source = tmp_path/'source.py'; source.write_text('# fixture\n')
    monkeypatch.setattr(m, 'module', lambda *args: SimpleNamespace(_TRANSACTION={}))
    with pytest.raises(ValueError, match='owned transaction'):
        m.measure_ancestry(source)


def test_unregistered_fixture_transport_refuses_before_frozen_worker():
    transport = m.fixture_transport(SimpleNamespace(), {})
    with pytest.raises(ValueError, match='Unregistered offline'):
        transport('GET', 'https://example.com/forbidden', None)


def test_fake_connection_rejects_nonindex_get_without_network():
    connection = m.FixtureConnection(b'')
    with pytest.raises(ValueError, match='URL/method'):
        connection.request('GET', '/native.grib2', {})
    with pytest.raises(ValueError, match='permits HEAD'):
        connection.request('POST', '/unsupported', {})


def test_metadata_component_scan_mirrors_exact_legacy_ancillary_exclusion(tmp_path):
    def put(path, value):
        path.write_text(json.dumps(value))
        return m.identity(path)
    root = tmp_path/'new_recovery'
    old_meta = tmp_path/'metadata'
    recon = tmp_path/'reconciliation'
    retained = tmp_path/'candidate'
    ancillary = tmp_path/'ancillary'
    summary = tmp_path/'summary'
    stage = tmp_path/'stage'; stage.mkdir()
    (stage/'include').mkdir(); (stage/'exclude').mkdir()
    manifest = put(tmp_path/'manifest.json', {'retention_roots': [str(retained)]})
    consumer = put(tmp_path/'consumer.json', dict(ancillary_roots=[str(ancillary)],
        summary_roots=[str(summary)], ancillary_stages=[dict(path=str(stage), excluded_children=['exclude'])]))
    auth_path = tmp_path/'authority.json'
    put(auth_path, dict(resource_manifest=manifest, consumer_authorization=consumer,
        additional_preparation_roots=[]))
    calls = []
    helper = SimpleNamespace(META_AUTH=auth_path, ROOT=root, RECONCILIATION=recon, OLD_META=old_meta,
        combined_usage=lambda paths: calls.append(list(paths)) or dict(logical_bytes=0),
        dedup_roots=lambda paths: paths, measure=lambda path: dict(logical_bytes=0))
    result = m.measure_metadata_scans(helper, auth_path)
    assert calls[0] == [str(retained), *sorted([str(root), str(recon)])]
    assert str(root) not in calls[1]
    assert str(recon) in calls[1] and str(stage/'include') in calls[1]
    assert str(stage/'exclude') not in calls[1]
    assert calls[2] == [str(summary)]
    assert result['actual_guard_called'] is result['admission_authorized'] is False


def test_metadata_profile_refuses_an_authority_from_another_lineage(tmp_path):
    path = tmp_path/'authority.json'; path.write_text('{}')
    helper = SimpleNamespace(META_AUTH=tmp_path/'other.json')
    with pytest.raises(ValueError, match='inherited metadata authority'):
        m.measure_metadata_scans(helper, path)
