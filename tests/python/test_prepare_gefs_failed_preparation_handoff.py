"""The preparation-failure handoff cannot erase issuance or duplicate an ancestor."""
import hashlib
import json
from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import prepare_gefs_failed_preparation_handoff as m
from test_prepare_gefs_dual_site_handoff import predecessor


def write(path, value):
    path.write_bytes(m.old.canonical(value)); return m.identity(path)


@pytest.fixture
def failed(predecessor, monkeypatch):
    p = predecessor; a = m.read(p.root/'campaign.authority.json')
    package_root = p.root/'hummingbird.fixture.package'
    package = m.read(package_root/'package.json')
    for name in sorted(m.SOURCES-{Path(x['path']).name for x in a['sources']}):
        raw = ('# Synthetic source '+name+'\n').encode()
        (p.root/'sources'/name).write_bytes(raw); (package_root/'sources'/name).write_bytes(raw)
        ref = m.identity(p.root/'sources'/name); a['sources'].append(ref)
        package['members'].append(dict(path='sources/'+name, role='source', bytes=ref['bytes'], sha256=ref['sha256']))
    a['remote_fixture_package'] = write(package_root/'package.json', package)
    a['remote_configuration'] = write(p.root/'remote.configuration.json', dict(fixture=True))
    a['zero_issuance_handoff'] = write(p.external/'ancestor.json',
        dict(predecessor_root=str(p.external/'ancestor-control'), predecessor_store=str(p.external/'ancestor-store')))
    a['remote_disposition'] = 'QUALIFIED'
    ar = write(p.root/'campaign.authority.json', a)
    monkeypatch.setattr(m, 'AUTHORITY_SHA256', ar['sha256'])
    table = {Path(x['path']).name:x for x in a['sources']}
    monkeypatch.setattr(m, 'CONTROLLER_SHA256', table['run_gefs_dual_site.py']['sha256'])
    monkeypatch.setattr(m, 'ADAPTER_SHA256', table['prepare_gefs_dual_site.py']['sha256'])
    ancestor = dict(logical_bytes=12345, allocated_bytes=16384, files=3, directories=2)
    monkeypatch.setattr(m.old, 'verify_handoff', lambda _:dict(aggregate=dict(ancestor)))
    final = m.read(p.root/'campaign.final.json')
    final.update(phase='PREPARING_EXACT_NATIVE_DOMAIN', category='CAMPAIGN_EXECUTION_FAILURE',
                 error_type='KeyError', remote_disposition='QUALIFIED')
    fr = write(p.root/'campaign.final.json', final)
    watch = m.read(p.root/'campaign.watch.final.json'); watch['final'] = fr
    write(p.root/'campaign.watch.final.json', watch)
    heartbeat = m.read(p.root/'campaign.heartbeat.json'); heartbeat['phase'] = final['phase']
    write(p.root/'campaign.heartbeat.json', heartbeat)
    proof = m.read(p.root/'campaign.preflight.json')
    proof.update(authority=ar, sources=a['sources'], fixture_package=a['remote_fixture_package'],
                 source=write(p.external/'preflight.source.json', dict(fixture=True)))
    write(p.root/'campaign.preflight.json', proof)
    return p


def test_actual_contract_seals_and_ancestor_debit_occurs_once(failed):
    before = m.old.inventory(failed.root)
    ref = m.seal_handoff(failed.root, failed.output)
    usage = m.verify_handoff(ref)
    assert m.old.inventory(failed.root) == before
    assert usage['aggregate']['logical_bytes'] == before['usage']['logical_bytes']+12345
    assert usage['aggregate']['allocated_bytes'] == usage['direct']['allocated_bytes']+16384
    assert m.read(ref['path'])['native_requests_issued'] == 0


@pytest.mark.parametrize('artifact', ['native.manifest.json', 'partition.json', 'batches', 'remote-job.launch.json'])
def test_any_post_preparation_checkpoint_refuses_regrant(failed, artifact):
    (failed.root/artifact).write_bytes(b'{}')
    with pytest.raises(ValueError, match='POST_PREPARATION'):
        m.seal_handoff(failed.root, failed.output)
    assert not failed.output.exists()


@pytest.mark.parametrize('change', [dict(phase='PILOTS'), dict(accepted_fields=1),
    dict(accepted_fields=False), dict(accepted=[dict(spent=True)]), dict(error_type='OSError')])
def test_a_failed_label_does_not_prove_zero_issuance(failed, change):
    path = failed.root/'campaign.final.json'; value = m.read(path); value.update(change); write(path, value)
    with pytest.raises(ValueError, match='EXACT_PRE_DISPATCH'):
        m.seal_handoff(failed.root, failed.output)


@pytest.mark.parametrize('change', [dict(children=[dict(pid=1)]), dict(remote_cleanup=[dict(job=1)]),
                                   dict(signals=['TERM']), dict(worker_physically_closed=False)])
def test_requires_independent_clean_closure(failed, change):
    path = failed.root/'campaign.watch.final.json'; value = m.read(path); value.update(change); write(path, value)
    with pytest.raises(ValueError, match='ZERO_CHILD_CLOSURE'):
        m.seal_handoff(failed.root, failed.output)


def test_any_native_file_refuses_zero_issuance(failed):
    (failed.store/'intent.jsonl').write_bytes(b'')
    with pytest.raises(ValueError, match='EMPTY_NATIVE_STORE'):
        m.seal_handoff(failed.root, failed.output)


def test_ancestor_change_and_source_change_are_not_zero_credit(failed, monkeypatch):
    ref = m.seal_handoff(failed.root, failed.output)
    monkeypatch.setattr(m.old, 'verify_handoff', lambda _:dict(aggregate=dict(
        logical_bytes=1, allocated_bytes=1, files=1, directories=1)))
    with pytest.raises(ValueError, match='CLOSED_PREDECESSOR_CHANGED'):
        m.verify_handoff(ref)


def test_unknown_authority_cannot_self_report_same_phase(failed, monkeypatch):
    monkeypatch.setattr(m, 'AUTHORITY_SHA256', '0'*64)
    with pytest.raises(ValueError, match='REVIEWED_PREPARATION_AUTHORITY'):
        m.seal_handoff(failed.root, failed.output)
