import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[2] / 'scripts/nwm_version_preparation_resources.py'
spec = importlib.util.spec_from_file_location('version_preparation_resource_test', SOURCE)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def authority():
    refs = [dict(path='/fictional/' + name, bytes=1, sha256='a' * 64)
        for name in ('helper', 'auditor', 'contract')]
    return dict(kind=m.KIND, root_review_approved=True, expires_utc=m.EXPIRY,
        maximum_new_packet_bytes=dict(evidence=m.LIMIT, control=m.LIMIT),
        evidence_output_root=str(m.EVIDENCE), control_output_root=str(m.CONTROL),
        scientific_requests_authorized=0, new_provider_messages_authorized=0,
        full_history_acquisition_authorized=False, fitting_authorized=False,
        additional_ancillary_allowance_bytes=0, sources=refs)


def test_existing_allocation_is_sufficient_without_more_allowance():
    a = authority()
    m.validate(a, datetime.fromisoformat(m.EXPIRY) - timedelta(seconds=1), a['sources'])


@pytest.mark.parametrize('field,value', [
    ('scientific_requests_authorized', 1), ('new_provider_messages_authorized', 1),
    ('full_history_acquisition_authorized', True), ('fitting_authorized', True),
    ('additional_ancillary_allowance_bytes', 1),
    ('expires_utc', '2026-12-11T20:01:00+00:00'),
    ('maximum_new_packet_bytes', dict(evidence=m.LIMIT + 1, control=m.LIMIT)),
])
def test_general_preparation_permission_cannot_expand_old_scope(field, value):
    a = authority(); a[field] = value
    with pytest.raises(ValueError):
        m.validate(a, datetime(2026, 12, 11, 4, tzinfo=timezone.utc), a['sources'])


@pytest.mark.parametrize('stamp', [datetime.fromisoformat(m.EXPIRY), datetime(2026, 12, 11, 4)])
def test_expired_or_timezone_free_clock_refuses(stamp):
    a = authority()
    with pytest.raises(ValueError):
        m.validate(a, stamp, a['sources'])


def test_changed_or_duplicate_source_closure_refuses():
    a = authority(); refs = a['sources'] + [a['sources'][0]]
    with pytest.raises(ValueError):
        m.validate(a, datetime(2026, 12, 11, 4, tzinfo=timezone.utc), refs)
    refs = [dict(r, sha256='b' * 64) for r in a['sources']]
    with pytest.raises(ValueError):
        m.validate(a, datetime(2026, 12, 11, 4, tzinfo=timezone.utc), refs)


def test_save_refuses_path_escape_and_symlink_before_admission(tmp_path, monkeypatch):
    root = tmp_path / 'phase'; root.mkdir()
    monkeypatch.setattr(m, 'EVIDENCE', root)
    monkeypatch.setattr(m, 'guard', lambda *a, **k: pytest.fail('Unsafe output reached admission'))
    with pytest.raises(ValueError):
        m.save(root / 'nested/../../escape.json', {}, packet='evidence')
    outside = tmp_path / 'outside'; outside.mkdir()
    (root / 'alias').symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError):
        m.save(root / 'alias/report.json', {}, packet='evidence')


def test_new_artifact_is_exclusive_and_nonfinite_values_refuse(tmp_path, monkeypatch):
    monkeypatch.setattr(m, 'EVIDENCE', tmp_path)
    calls = []
    monkeypatch.setattr(m, 'guard', lambda n, **k: calls.append((n, k)))
    path = tmp_path / 'report.json'
    ref = m.save(path, dict(status='HOLD'), packet='evidence')
    assert ref == m.identity(path) and calls[0][1] == dict(packet='evidence')
    with pytest.raises(FileExistsError):
        m.save(path, dict(status='PASS'), packet='evidence')
    with pytest.raises(ValueError):
        m.save(tmp_path / 'nonfinite.json', dict(value=float('nan')), packet='evidence')
    assert not (tmp_path / 'nonfinite.json').exists()
