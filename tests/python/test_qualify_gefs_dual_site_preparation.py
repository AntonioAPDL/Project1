"""The same batch boundary must pass before a real launch; all checks offline."""
import json
from pathlib import Path
import sys
import time
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import qualify_gefs_dual_site_preparation as m
from test_run_gefs_dual_site import environment, fields, write, stub_worker_environment, metadata_markers


@pytest.mark.parametrize('remote,branches,pilots,deferred', [(False, 4, 4, 6), (True, 10, 12, 0)])
def test_composed_local_remote_mixed_and_unavailable_domains(tmp_path, monkeypatch, remote, branches, pilots, deferred):
    a, root, store, metadata = environment(tmp_path)
    monkeypatch.setattr(m.campaign, 'remote_connection', lambda _:dict(fixture=True))
    rows = fields(41)
    manifest = dict(kind='gefs_dual_site_manifest_v1', fields=rows,
                    summary=m.campaign.planning.validate_fields(rows))
    result = m.qualify_layout(a, manifest, remote)
    assert len(result['branches']) == branches and result['pilot_components'] == pilots
    assert result['deferred_packets'] == deferred
    assert all(b['fields'] == 656 for b in result['branches'])
    assert not (root/'batches').exists() and not any(store.iterdir())


def proof_fixture(tmp_path):
    a, root, _, _ = environment(tmp_path)
    a['requires_composed_preflight'] = True
    a['sources'] = [m.campaign.identity(root/'sources'/name) for name in m.campaign.SOURCES]
    source = next(x for x in a['sources'] if Path(x['path']).name == 'qualify_gefs_dual_site_preparation.py')
    value = dict(status='PASS_COMPOSED_NATIVE_PREPARATION',
        authority=m.campaign.identity(root/'campaign.authority.json'), sources=a['sources'], source=source,
        composed_preparation_passed=True, actual_HTTP_requests=0, network_and_child_audit_block=True,
        source_adopted=False, model_fits_started=0)
    return a, root, value


@pytest.mark.parametrize('change', [dict(status='PASS'), dict(actual_HTTP_requests=1),
    dict(actual_HTTP_requests=False), dict(network_and_child_audit_block=False),
    dict(composed_preparation_passed=False), dict(sources=[]), dict(source_adopted=True)])
def test_invalid_proof_blocks_launch_before_process_or_native_grant(tmp_path, monkeypatch, change):
    a, root, value = proof_fixture(tmp_path); value.update(change)
    write(root/'campaign.preflight.json', value)
    monkeypatch.setattr(m.campaign, 'authority', lambda _: (a, root, Path(a['store'])))
    monkeypatch.setattr(m.campaign.subprocess, 'Popen', lambda *x, **y:pytest.fail('No launch with invalid proof'))
    with pytest.raises(ValueError, match='COMPOSED_PREFLIGHT'):
        m.campaign.launch(root/'campaign.authority.json')
    assert not (root/'campaign.launch.json').exists()


def test_missing_proof_and_changed_authority_do_not_launch(tmp_path, monkeypatch):
    a, root, value = proof_fixture(tmp_path)
    with pytest.raises((ValueError, FileNotFoundError)):
        m.campaign.composed_preflight(a, root)
    write(root/'campaign.preflight.json', value)
    assert m.campaign.composed_preflight(a, root) == value
    write(root/'campaign.authority.json', dict(changed=True))
    with pytest.raises(ValueError, match='COMPOSED_PREFLIGHT'):
        m.campaign.composed_preflight(a, root)


def test_key_error_category_identifies_bounded_schema_key_only():
    assert m.campaign.error_category(KeyError('source_key')) == 'PREPARATION_MISSING_FIELD:source_key'
    assert m.campaign.error_category(KeyError('sensitive\ntext')) == 'PREPARATION_MISSING_FIELD'
    assert m.campaign.error_category(ValueError('EXACT_DOMAIN')) == 'EXACT_DOMAIN'


def test_worker_rechecks_preflight_before_manifest_or_dispatch(tmp_path, monkeypatch):
    # The existing controller tests stub authority only; exercise the new actual
    # policy explicitly while keeping all request-bearing functions refused.
    import test_run_gefs_dual_site as controller_tests
    a, root, store, metadata = stub_worker_environment(tmp_path, monkeypatch)
    a['requires_composed_preflight'] = True
    metadata_markers(metadata)
    monkeypatch.setattr(controller_tests.m, 'alive', lambda _:False)
    result = controller_tests.m.worker(root/'campaign.authority.json')
    assert result['status'] == 'HOLD' and result['accepted_fields'] == 0
    assert not (root/'native.manifest.json').exists() and not (root/'batches').exists()


@pytest.mark.parametrize('event', ['socket.connect', 'socket.getaddrinfo', 'subprocess.Popen', 'os.exec'])
def test_preparation_hook_refuses_network_and_children(event):
    with pytest.raises(RuntimeError, match='PREPARATION_NETWORK_OR_CHILD_REFUSED'):
        m.offline_guard(event, ())
