"""Offline, independent evidence and closeout failure fixtures."""
import hashlib
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import analyze_cfs_qualification as module
from cfs_bounded_capture import BoundedCapture, canonical


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))
    return path


def small(path, raw=b'fixed evidence\n'):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return module.identity(path)


class Response:
    status = 200
    headers = {'Content-Length': '4'}
    def __init__(self):
        self.offset = 0
    def read(self, count):
        raw = b'data'[self.offset:self.offset + count]
        self.offset += len(raw)
        return raw
    def __enter__(self):
        return self
    def __exit__(self, *unused):
        return False


@pytest.fixture
def sample(tmp_path, monkeypatch):
    root = tmp_path / 'task_runtime'
    root.mkdir()
    prior_capture = tmp_path / 'prior/capture'
    save(prior_capture / 'state.json', {'active': 0, 'reserved_bytes': 0, 'requests': {}})
    collector = BoundedCapture(root / 'capture', prior_capture=prior_capture,
                               opener=lambda *a, **k: Response(), pace_seconds=0)
    task = {'id': 'metadata', 'url': 'https://gdex.ucar.edu/datasets/d094001/',
            'category': 'metadata', 'max_body_bytes': 100, 'expected_status': 200}
    collector.register_manifest('metadata', [task], 'A')
    body, headers = collector.fetch(task)
    manifest = {'tasks': [task]}
    frozen_dir = root / 'source_freezes/metadata'
    freeze = []
    for name, raw in [('metadata_manifest.json', json.dumps(manifest).encode()),
                      ('cfs_bounded_capture.py', b'# frozen transport'),
                      ('execute_cfs_manifest.py', b'# frozen runner')]:
        item = small(frozen_dir / name, raw)
        freeze.append({'frozen_path': item.pop('path'), **item})
    save(frozen_dir / 'source_freeze.json', freeze)
    manifest_sha = module.identity(frozen_dir / 'metadata_manifest.json')['sha256']
    save(root / 'metadata_receipt.json', {'kind': 'cfs_finite_manifest_execution',
        'phase': 'metadata', 'policy': 'A', 'manifest_sha256': manifest_sha,
        'planned_tasks': 1, 'all_requests_complete': True, 'finished_at_utc': '2026-12-08T00:00:00Z',
        'model_fits_started': 0, 'source_recipe_adopted': False,
        'records': [{'id': task['id'], 'url': task['url'], 'task': task, 'complete': True,
                     'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest(),
                     'body_path': str(collector.response_path(task))}]})
    means = [{'target_date': '2020-09-26', 'ppt_mm': 0.0, 'soil_m3_m3': 0.05, 'members': 31},
             {'target_date': '2020-09-30', 'ppt_mm': 0.0, 'soil_m3_m3': 0.04, 'members': 31}]
    result = save(tmp_path / 'prior/gefs_result.json', {'daily_means': means})
    protected = [module.identity(result)] + [small(tmp_path / 'protected' / str(i)) for i in range(8)]
    save(root / 'preservation_before.json', {'files': protected})
    references = [small(tmp_path / 'oldreference' / str(i)) for i in range(60)]
    reference = save(tmp_path / 'prior/prior_reference_preservation.json', {
        'kind': 'stage1_prior_60_reference_preservation', 'count': 60, 'checks': references})
    prior = save(tmp_path / 'prior_execution.json', {'kind': 'stage1_weather_source_qualification_execution',
        'model_fits_started': 0, 'source_recipe_adopted': False,
        'evidence': [module.identity(reference)], 'numerical_gefs': {
            'offline_replay_status': 'verified', 'offline_replay_network_requests': 0,
            'native_fields': 496, 'daily_members': 62, 'daily_means': 2,
            'daily_values': [{'target_date': row['target_date'], 'gefs_precip_mm': row['ppt_mm'],
                             'gefs_soil_m3_m3': row['soil_m3_m3']} for row in means]}})
    def prior_bound(path):
        for item in module.read(path)['evidence']:
            module.verify(item)
        return {'sources': []}
    monkeypatch.setattr(module, 'load_retained_evidence', prior_bound)
    return root, prior, collector, task


def test_actual_retained_fixture_produces_truthful_offline_analysis(sample):
    root, prior, _, _ = sample
    before = {p: module.identity(p) for p in [root / 'capture/state.json', root / 'capture/journal.jsonl']}
    report = module.analyze(root, prior)
    assert report['resources']['new_requests'] == 1
    assert report['resources']['new_charged_bytes'] == 4
    assert report['resources']['packages']['A']['logical_requests'] == 1
    assert report['resources']['packages']['A']['distinct_transport_keys_attempted_in_new_package'] == 1
    assert report['resources']['registered_phase_tasks_without_outcome'] == 0
    assert report['integrity']['verified_response_bodies'] == 1
    assert report['integrity']['prior_reference_identities_verified'] == 60
    assert report['numerical_cfs']['verified_daily_row_count'] == 0
    assert report['source_qualification_gates']['modern']['numerical_edition'] == 'UNKNOWN'
    assert report['source_qualification_gates']['modern']['availability'] == 'UNKNOWN'
    assert report['network_requests_by_analysis'] == 0
    assert report['prior_gefs']['reused_without_new_requests'] is True
    assert all(module.identity(p) == item for p, item in before.items())
    assert 'No real CFS daily result' in module.markdown(report)


@pytest.mark.parametrize('target', ['body', 'frozen_source', 'manifest', 'receipt', 'prior_reference', 'protected'])
def test_changed_evidence_fails_closed(sample, target):
    root, prior, collector, task = sample
    if target == 'body':
        path = collector.response_path(task)
    elif target == 'frozen_source':
        path = root / 'source_freezes/metadata/cfs_bounded_capture.py'
    elif target == 'manifest':
        path = root / 'source_freezes/metadata/metadata_manifest.json'
    elif target == 'receipt':
        path = root / 'metadata_receipt.json'
        value = module.read(path)
        value['manifest_sha256'] = '0' * 64
        save(path, value)
        with pytest.raises(ValueError, match='frozen manifest'):
            module.analyze(root, prior)
        return
    elif target == 'prior_reference':
        refs = module.read(module.read(prior)['evidence'][0]['path'])
        path = Path(refs['checks'][0]['path'])
    else:
        path = Path(module.read(root / 'preservation_before.json')['files'][1]['path'])
    path.write_bytes(b'changed')
    with pytest.raises(ValueError):
        module.analyze(root, prior)


def test_state_cache_edits_not_accepted_or_repaired(sample):
    root, prior, _, _ = sample
    state_path = root / 'capture/state.json'
    state = module.read(state_path)
    state['attempts'] = 0
    save(state_path, state)
    with pytest.raises(ValueError, match='authoritative journal'):
        module.analyze(root, prior)
    assert module.read(state_path)['attempts'] == 0


def test_torn_journal_fails_without_repair(sample):
    root, prior, _, _ = sample
    path = root / 'capture/journal.jsonl'
    path.write_bytes(path.read_bytes().rstrip(b'\n'))
    with pytest.raises(ValueError, match='Torn authoritative'):
        module.analyze(root, prior)


def test_active_capture_cannot_close(sample):
    root, prior, collector, _ = sample
    with collector._state() as state:
        state['active'] = 1
        state['reserved_bytes'] = 100
    with pytest.raises(ValueError, match='zero active'):
        module.analyze(root, prior)


@pytest.mark.parametrize('attempt,expected', [
    ({'http_status': 301}, 'redirect_refused'),
    ({'http_status': 429}, 'http_429_service_closed'),
    ({'error': {'type': 'timeout', 'message': 'read timed out'}}, 'timeout'),
    ({'error': {'message': 'Content-Length exceeds cap'}}, 'size_or_length_refused'),
    ({'error': {'message': 'Declared response exceeds its allowance'}}, 'size_or_length_refused'),
    ({'http_status': 403}, 'http_403'),
    ({'status': 'abandoned'}, 'abandoned_conservatively_charged'),
])
def test_failure_reasons_remain_distinct(attempt, expected):
    assert module._failure_kind(attempt) == expected


def test_synthetic_algorithm_pass_does_not_qualify_native_or_edition(sample):
    root, prior, _, _ = sample
    save(root / 'cfs_native_offline_qualification_r01/qualification.json', {
        'kind': 'cfs_native_offline_qualification', 'returncode': 0,
        'network_requests': 0, 'model_fits_started': 0, 'source_recipe_adopted': False,
        'messages': 'synthetic generated fixtures', 'real_native_cfs_values_downloaded': False,
        'historical_edition_identity_proven': False})
    report = module.analyze(root, prior)
    assert report['offline_algorithm_qualification']['returncode'] == 0
    assert report['numerical_cfs']['verified_native_field_count'] == 0
    assert report['source_qualification_gates']['early']['native_integrity'] == 'UNKNOWN'


def test_unbound_reviewed_facts_cannot_pass(sample):
    root, prior, _, _ = sample
    save(root / 'cfs_reviewed_evidence.json', {'kind': 'cfs_explicit_historical_evidence_review',
        'records': [{'family': 'early', 'parent_identified': True, 'reviewed_evidence': [{
            'source_url': 'https://gdex.ucar.edu/guessed', 'source_sha256': '0' * 64,
            'reviewed': True, 'applies_to_parent_or_cohort': True,
            'fact': 'identified_original_or_eligible_corrected_edition'}]}]})
    with pytest.raises(ValueError, match='not bound'):
        module.analyze(root, prior)


def test_bound_explicit_review_only_passes_edition_and_availability(sample):
    root, prior, collector, task = sample
    digest = module.identity(collector.response_path(task))['sha256']
    common = {'source_url': task['url'], 'source_sha256': digest,
              'reviewed': True, 'applies_to_parent_or_cohort': True}
    save(root / 'cfs_reviewed_evidence.json', {'kind': 'cfs_explicit_historical_evidence_review',
        'records': [{'family': 'modern', 'parent_identified': True, 'native_processing_passed': True,
            'reviewed_evidence': [dict(common, fact='identified_original_or_eligible_corrected_edition'),
                dict(common, fact='publication_bounds', lower_utc='2020-01-01T00:00:00Z',
                     upper_utc='2020-02-01T00:00:00Z')]}]})
    gates = module.analyze(root, prior)['source_qualification_gates']['modern']
    assert gates['numerical_edition'] == gates['availability'] == 'PASS'
    assert gates['daily_processing'] == 'UNKNOWN'
    assert gates['current_numerical_diagnostic_allowed'] is False
    assert gates['source_recipe_adopted'] is False


@pytest.mark.parametrize('name', ['README.md', 'cfs_native_edition_qualification_plan_20261208.md'])
def test_specific_registered_planning_originals_survive_publication(tmp_path, name):
    root = tmp_path / 'runtime'
    path = tmp_path / 'repo/docs/model_audit' / name
    expected = small(path, b'original')
    path.write_bytes(b'published')
    backup = root / 'premerge_planning_copy'
    small(backup / name, b'original')
    save(root / 'publication.json', {'planning_notes_backed_up': str(backup)})
    assert module.protected_identity(expected, root).startswith('original_planning_note')


@pytest.mark.parametrize('name,publication,alter', [
    ('inputs.json', True, False), ('README.md', False, False), ('README.md', True, True),
])
def test_publication_backup_exception_cannot_expand(tmp_path, name, publication, alter):
    root = tmp_path / 'runtime'
    path = tmp_path / 'repo/docs/model_audit' / name
    expected = small(path, b'original')
    path.write_bytes(b'published')
    backup = root / 'premerge_planning_copy'
    small(backup / name, b'wrong' if alter else b'original')
    if publication:
        save(root / 'publication.json', {'planning_notes_backed_up': str(backup)})
    with pytest.raises(ValueError, match='Protected pre-existing'):
        module.protected_identity(expected, root)


def test_cli_write_refuses_overwrite(sample):
    root, prior, _, _ = sample
    argv = ['--runtime', str(root), '--prior-execution', str(prior), '--write']
    module.main(argv)
    original = (root / 'analysis.json').read_bytes()
    with pytest.raises(ValueError, match='must not be overwritten'):
        module.main(argv)
    assert (root / 'analysis.json').read_bytes() == original


def test_retained_prior_registry_cannot_be_substituted(sample):
    root, prior, _, _ = sample
    save(root / 'retained_sources_bound.json', {'sources': [{'url': 'invented'}]})
    with pytest.raises(ValueError, match='prior source registry differs'):
        module.analyze(root, prior)


def test_identical_published_prior_record_in_new_checkout_is_allowed(sample, monkeypatch):
    root, prior, _, _ = sample
    original_loader = module.load_retained_evidence
    def bound(path):
        return dict(original_loader(path), execution_identity=module.identity(path))
    monkeypatch.setattr(module, 'load_retained_evidence', bound)
    registry = root / 'retained_sources_bound.json'
    save(registry, bound(prior))
    original_registry = registry.read_bytes()
    published = prior.parent / 'published_checkout/prior_execution.json'
    published.parent.mkdir()
    published.write_bytes(prior.read_bytes())
    report = module.analyze(root, published)
    assert report['integrity']['nine_pre_stage_identities_preserved'] is True
    assert report['evidence_bindings'][0] == module.identity(published)
    assert registry.read_bytes() == original_registry


def test_changed_prior_record_at_new_location_is_rejected(sample, monkeypatch):
    root, prior, _, _ = sample
    original_loader = module.load_retained_evidence
    def bound(path):
        return dict(original_loader(path), execution_identity=module.identity(path))
    monkeypatch.setattr(module, 'load_retained_evidence', bound)
    registry = root / 'retained_sources_bound.json'
    save(registry, bound(prior))
    original_registry = registry.read_bytes()
    changed = prior.parent / 'published_checkout/prior_execution.json'
    changed.parent.mkdir()
    # Even a semantically identical JSON document has different source bytes.
    changed.write_bytes(prior.read_bytes() + b'\n')
    with pytest.raises(ValueError, match='prior source registry differs'):
        module.analyze(root, changed)
    assert registry.read_bytes() == original_registry


def test_registered_but_unattempted_scope_is_reported_separately(sample):
    root, prior, collector, task = sample
    second = dict(task, id='unattempted', url=task['url'] + 'unattempted/')
    with collector._state() as state:
        # Independent finite scope extension fixture, never a network call.
        state['manifests']['metadata']['tasks'].append(second)
        state['packages']['A']['logical_keys'].append(module.transport_key(second))
    directory = root / 'source_freezes/metadata'
    manifest = directory / 'metadata_manifest.json'
    value = module.read(manifest)
    value['tasks'].append(second)
    save(manifest, value)
    freeze = module.read(directory / 'source_freeze.json')
    for item in freeze:
        if Path(item['frozen_path']) == manifest:
            item.update({k: module.identity(manifest)[k] for k in ('bytes', 'sha256')})
    save(directory / 'source_freeze.json', freeze)
    receipt = module.read(root / 'metadata_receipt.json')
    receipt.update(planned_tasks=2, all_requests_complete=False,
                   manifest_sha256=module.identity(manifest)['sha256'])
    save(root / 'metadata_receipt.json', receipt)
    report = module.analyze(root, prior)
    assert report['resources']['new_requests'] == 1
    assert report['resources']['registered_phase_task_descriptors'] == 2
    assert report['resources']['registered_phase_tasks_without_outcome'] == 1
    assert report['resources']['packages']['A']['logical_requests'] == 2
    assert report['resources']['packages']['A']['registered_transport_keys_without_new_attempt'] == 1
    assert report['phases'][0]['unattempted_task_ids'] == ['unattempted']


def test_conditional_headers_remain_bound_in_observed_transport_identity(sample):
    root, prior, collector, task = sample
    from cfs_bounded_capture import transport_identity, transport_key
    conditional = dict(task, headers={'If-Match': '"first"'})
    changed = dict(task, headers={'If-Match': '"second"'})
    assert transport_key(conditional) != transport_key(changed)
    assert transport_identity(conditional)['headers']['if-match'] == '"first"'
    assert module.analyze(root, prior)['resources']['new_requests'] == 1
