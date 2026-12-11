import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[2] / 'scripts/execute_nwm_loader_preparation.py'
spec = importlib.util.spec_from_file_location('loader_preparation_execution_test', SOURCE)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)


def authority():
    refs = [dict(path='/fictional/' + name, bytes=1, sha256='a' * 64) for name in m.SOURCE_PATHS]
    inputs = {key: dict(path='/fictional/' + key, bytes=1, sha256='b' * 64) for key in m.INPUTS}
    return dict(kind=m.KIND, root_review_approved=True, expires_utc=m.EXPIRY,
        sources=refs, inputs=inputs,
        output_roots=dict(control=str(m.CONTROL), evidence=str(m.EVIDENCE)),
        suballocation_bytes=dict(control=m.LIMIT, evidence=m.LIMIT),
        additional_ancillary_allowance_bytes=0, scientific_HTTP_requests=0,
        new_provider_messages=0, full_history_acquisition_authorized=False,
        fitting_authorized=False, real_origin_mappings_authorized=0,
        maximum_R_child_seconds=180, maximum_R_child_address_space=2 * 1024**3,
        maximum_R_child_file_bytes=128 * 1024)


def validate(a):
    m.validate(a, a['sources'], a['inputs'], datetime(2026, 12, 11, 6, tzinfo=timezone.utc))


def test_exact_offline_scope_and_distinct_source_paths():
    validate(authority())
    a = authority(); a['sources'][1] = a['sources'][0]
    with pytest.raises(ValueError): validate(a)


@pytest.mark.parametrize('key,value', [
    ('scientific_HTTP_requests', 1), ('scientific_HTTP_requests', False),
    ('new_provider_messages', 1), ('real_origin_mappings_authorized', 1),
    ('fitting_authorized', True), ('full_history_acquisition_authorized', True),
    ('additional_ancillary_allowance_bytes', 1), ('maximum_R_child_seconds', 181),
    ('maximum_R_child_address_space', 4 * 1024**3),
    ('maximum_R_child_file_bytes', 256 * 1024),
    ('expires_utc', '2026-12-11T20:01:00+00:00')])
def test_separate_scientific_authority_cannot_be_inferred(key, value):
    a = authority(); a[key] = value
    with pytest.raises(ValueError): validate(a)


def test_changed_sources_or_inputs_refuse():
    a = authority(); refs = [dict(x, sha256='f' * 64) for x in a['sources']]
    with pytest.raises(ValueError):
        m.validate(a, refs, a['inputs'], datetime(2026, 12, 11, 6, tzinfo=timezone.utc))
    with pytest.raises(ValueError):
        m.validate(a, a['sources'], {}, datetime(2026, 12, 11, 6, tzinfo=timezone.utc))


@pytest.mark.parametrize('stamp', [datetime.fromisoformat(m.EXPIRY), datetime(2026, 12, 11, 6)])
def test_expiry_or_naive_clock_refuses(stamp):
    a = authority()
    with pytest.raises(ValueError): m.validate(a, a['sources'], a['inputs'], stamp)


def test_canonical_output_boundary_and_exclusive_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(m, 'CONTROL', tmp_path)
    monkeypatch.setattr(m, 'guard', lambda *args: None)
    out = tmp_path / 'report.json'
    assert m.save(out, dict(status='PASS')) == m.identity(out)
    with pytest.raises(FileExistsError): m.save(out, {})
    with pytest.raises(ValueError): m.save(tmp_path / '../escape.json', {})
    with pytest.raises(ValueError): m.save(tmp_path / 'nan.json', dict(value=float('nan')))
    outside = tmp_path / 'outside'; outside.mkdir()
    (tmp_path / 'alias').symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError): m.save(tmp_path / 'alias/output.json', {})


def test_execution_consumes_authority_before_component_or_child_failure(tmp_path, monkeypatch):
    class Lock:
        def __enter__(self): pass
        def __exit__(self, *args): pass
    class Resource:
        def packet_lock(self): return Lock()
        def measure(self, path):
            return dict(logical_bytes=sum(p.stat().st_size for p in Path(path).rglob('*') if p.is_file()))
    monkeypatch.setattr(m, 'CONTROL', tmp_path)
    monkeypatch.setattr(m, 'EVIDENCE', tmp_path / 'evidence')
    auth = tmp_path / 'authority.json'; auth.write_text('{}')
    monkeypatch.setattr(m, 'AUTHORITY', auth)
    monkeypatch.setattr(m, 'shared', lambda: Resource())
    monkeypatch.setattr(m, 'guard', lambda *args: None)
    calls = []
    def fail(*args):
        calls.append(args); raise RuntimeError('fictional component failure')
    monkeypatch.setattr(m, 'load_module', fail)
    ref = m.execute()
    held = json.loads(Path(ref['path']).read_bytes())
    assert held['status'] == 'HOLD' and held['failed_stage'] == 'BUILD_PROPOSAL'
    assert held['error_type'] == 'RuntimeError' and held['child_disposition'] == 'NOT_STARTED'
    assert held['automatic_restart_permitted'] is False and held['new_work_authorized'] is False
    assert (tmp_path / 'execution.started.r01.json').exists()
    with pytest.raises(FileExistsError): m.execute()
    assert len(calls) == 1


@pytest.mark.parametrize('stamp', [datetime(2026, 12, 11, 19, 57, tzinfo=timezone.utc),
    datetime(2026, 12, 11, 20, tzinfo=timezone.utc), datetime(2026, 12, 11, 6)])
def test_child_needs_complete_execution_and_closeout_window(stamp):
    with pytest.raises(ValueError): m.require_child_window(stamp)


def test_child_can_start_with_adequate_original_time():
    m.require_child_window(datetime(2026, 12, 11, 19, 56, tzinfo=timezone.utc))
