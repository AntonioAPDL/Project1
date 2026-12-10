"""Supplemental GEFS coverage and authority boundaries; entirely offline."""
from collections import Counter
from copy import deepcopy
import importlib.util
from pathlib import Path
import sys

import pytest
from test_gefs_mean_control_transport import environment, Response, INDEX
from test_prepare_weather_mean_campaign import cache

SCRIPTS = Path(__file__).resolve().parents[2] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location('held_gefs', SCRIPTS / 'complete_gefs_held_origin.py')
m = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m)


def cache_fixture(monkeypatch, *, cached_parents=188, index_present=True, unexpected_attempts=False):
    tasks = [dict(url='https://example.test/' + str(i), key=str(i), origin=m.ORIGIN,
                  issue='2022-12-24', role='control', lead=i) for i in range(224)]
    fields = [dict(short_name='SOILW', start=0, end=3), dict(short_name='APCP', start=4, end=7)]
    inv = {m.ORIGIN: {'objects': {key: {'index': key.endswith('.idx')}
                                 for i in range(224) for key in (str(i), str(i) + '.idx')}}}
    manifest = {'catalogue': {'sha256': 'catalogue'}}
    receipt = {'counters': {'request_attempts': 30397, 'bytes': 1000, 'uncertain_bytes': 0}}
    monkeypatch.setattr(m, 'old_context', lambda: (object(), manifest, receipt, inv, tasks))
    old_exhausted = m.key(tasks[188]['url'], 0, 3)
    counts = Counter({old_exhausted: 2})
    if unexpected_attempts:
        counts[m.key(tasks[189]['url'], 0, 3)] = 1
    monkeypatch.setattr(m, 'prior_attempts', lambda _: counts)
    monkeypatch.setattr(m, 'read', lambda _: {'request_holds': [
        {'request_key': old_exhausted, 'attempts': 2}]})
    monkeypatch.setattr(m, 'identity', lambda path: {'path': str(path), 'sha256': 'unchanged'})
    monkeypatch.setattr(m, 'find_record', lambda ctx, man, task, inv, **kw:
        ({'sha256': task['key']}, {}) if int(task['key']) < cached_parents else None)
    monkeypatch.setattr(m.previous.future, 'index_record', lambda task, raw, ev, inv:
        {'ranges': deepcopy(fields), 'index_sha256': 'fixed_index_' + task['key']})

    def lookup(ctx, man, task, expected, **kwargs):
        if expected['index']:
            return (b'index', {}) if index_present else None
        return (b'data', {}) if int(task['key']) < cached_parents else None
    monkeypatch.setattr(m.previous, 'cache_find', lookup)
    return tasks, old_exhausted


def test_inventory_accounts_for_all_72_missing_fields_and_one_prior_override(monkeypatch):
    tasks, exhausted = cache_fixture(monkeypatch)
    result = m.build_inventory()
    assert result['complete_parent_records'] == 188
    assert result['reusable_field_slots'] == 376
    assert result['missing_parent_count'] == 36
    assert result['missing_field_slots'] == result['maximum_new_requests'] == 72
    assert result['maximum_new_body_bytes'] == 72 * 4
    assert len({row['task_index'] for row in result['needed']}) == 36
    assert sum(row['request_key'] == exhausted for row in result['needed']) == 1
    assert result['old_counters']['request_attempts'] == 30397


def test_no_index_http_fallback(monkeypatch):
    cache_fixture(monkeypatch, index_present=False)
    with pytest.raises(ValueError, match='no index HTTP fallback'):
        m.build_inventory()


@pytest.mark.parametrize('cached', [187, 189, 224])
def test_different_coverage_requires_new_review_not_a_changed_missing_set(monkeypatch, cached):
    cache_fixture(monkeypatch, cached_parents=cached)
    with pytest.raises(ValueError, match='scope changed'):
        m.build_inventory()


def test_unexpected_prior_attempt_cannot_obtain_implicit_new_authority(monkeypatch):
    cache_fixture(monkeypatch, unexpected_attempts=True)
    with pytest.raises(ValueError, match='previous-attempt'):
        m.build_inventory()


def budget_fixture(tmp_path, monkeypatch):
    monkeypatch.setattr(m, 'ROOT', tmp_path)
    monkeypatch.setattr(m.resources, 'guard', lambda *a, **kw: None)
    monkeypatch.setattr(m, 'DEADLINE', '2099-01-01T00:00:00+00:00')
    url = 'https://example.test/exact'
    inventory = {'needed': [{'request_key': m.key(url, 0, 3), 'prior_attempts': 2}],
                 'maximum_new_body_bytes': 4}
    storage = m.Storage(tmp_path, {'retained_bytes': m.MAXIMUM_RETAINED_BYTES})
    return m.Budget(storage, inventory), url


def test_one_new_attempt_cannot_be_retried_after_a_failed_request(tmp_path, monkeypatch):
    budget, url = budget_fixture(tmp_path, monkeypatch)
    budget.before_request(url, 0, 3)
    budget.attempts[m.key(url, 0, 3)] = 1
    with pytest.raises(ValueError, match='attempt cap'):
        budget.before_request(url, 0, 3)
    assert budget.limits['maximum_attempts_per_request'] == 1


@pytest.mark.parametrize('url,start,end', [
    ('https://example.test/exact.idx', None, None),
    ('https://example.test/exact', None, None),
    ('https://example.test/exact', 0, 4),
    ('https://different.test/exact', 0, 3),
])
def test_native_only_exact_allowlist_refuses_scope_expansion(tmp_path, monkeypatch, url, start, end):
    budget, _ = budget_fixture(tmp_path, monkeypatch)
    with pytest.raises(ValueError):
        budget.before_request(url, start, end)


def test_total_new_attempt_cap_cannot_be_reset_by_request_key(tmp_path, monkeypatch):
    budget, url = budget_fixture(tmp_path, monkeypatch)
    budget.request_attempts = 72
    with pytest.raises(ValueError, match='Total request-attempt'):
        budget.before_request(url, 0, 3)


def test_expired_authority_prevents_native_request_before_opening(tmp_path, monkeypatch):
    budget, url = budget_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(m, 'DEADLINE', '2000-01-01T00:00:00+00:00')
    with pytest.raises(ValueError, match='deadline'):
        budget.before_request(url, 0, 3)


def test_geometry_coverage_does_not_implicitly_adopt_source(monkeypatch):
    cache_fixture(monkeypatch)
    result = m.build_inventory()
    assert result['network_requests'] == result['model_fits_started'] == 0
    assert result['source_adopted'] is False


def oracle_fixture():
    records = []
    for role in ('provider_mean', 'control'):
        for lead in range(54, 721, 6):
            fields = [dict(variable='APCP', decoded={'value': 10 if role == 'provider_mean' else 20}),
                      dict(variable='SOILW', decoded={'value': .25 if role == 'provider_mean' else .5})]
            records.append(dict(task={'role': role, 'lead': lead}, fields=fields))
    rows = [dict(date=(m.date.fromisoformat(m.ORIGIN) + m.timedelta(days=day + 1)).isoformat(),
                 ppt_mm=float(m.Fraction(1280, 31)), soil_m3_m3=float(m.Fraction(8, 31)))
            for day in range(28)]
    return rows, records


def test_independent_daily_oracle_recomputes_all_56_values_without_aggregation_helper(monkeypatch):
    rows, records = oracle_fixture()
    monkeypatch.setattr(m.previous.future, 'daily_rows', lambda *a: pytest.fail('shared helper used by oracle'))
    assert m.independent_daily_check(rows, records) == 56


@pytest.mark.parametrize('change', ['value', 'date', 'missing', 'duplicate', 'shifted_lead'])
def test_independent_oracle_rejects_wrong_value_calendar_and_native_coverage(change):
    rows, records = oracle_fixture()
    if change == 'value': rows[-1]['ppt_mm'] += .1
    elif change == 'date': rows[0]['date'] = m.ORIGIN
    elif change == 'missing': records.pop()
    elif change == 'duplicate': records[-1] = deepcopy(records[0])
    else: records[-1]['task']['lead'] = 726
    with pytest.raises((ValueError, KeyError)):
        m.independent_daily_check(rows, records)


@pytest.mark.parametrize('mutation', ['omitted', 'changed'])
def test_authority_refuses_omitted_or_changed_executed_dependency(tmp_path, monkeypatch, mutation):
    authority = dict(kind='gefs_held_origin_supplemental_authority_v1', root_review_approved=True,
        runtime=str(m.ROOT), origin=m.ORIGIN, source={'sha256': 'source'},
        inventory={'path': 'inventory'}, maximum_new_requests=72,
        maximum_new_attempts_per_exact_request=1, maximum_new_body_bytes=4,
        maximum_retained_bytes=m.MAXIMUM_RETAINED_BYTES,
        prior_exhausted_request_overrides=[{'key': 'exhausted'}], expires_utc=m.DEADLINE,
        preserve_all_51_origin_roles=True, automatic_retries=0,
        dependencies=[{'sha256': 'dependency'}])
    for flag in ('old_counter_reset', 'old_ledger_modified', 'old_collector_restarted',
                 'historical_requests_authorized', 'index_requests_authorized',
                 'source_adoption_authorized', 'fitting_authorized', 'article_changes_authorized'):
        authority[flag] = False
    inventory = dict(maximum_new_body_bytes=4, prior_exhausted_request_overrides=[{'key': 'exhausted'}])
    if mutation == 'omitted': authority['dependencies'] = []
    else: authority['dependencies'][0]['sha256'] = 'different'
    monkeypatch.setattr(m, 'read', lambda path: inventory if str(path) == 'inventory' else authority)
    monkeypatch.setattr(m, 'checked', lambda ref: ref['path'])
    monkeypatch.setattr(m, 'identity', lambda path: {'sha256': 'source'})
    monkeypatch.setattr(m, 'source_bindings', lambda: [{'sha256': 'dependency'}])
    with pytest.raises(ValueError, match='source closure'):
        m.verify_authority(tmp_path / 'authority')


@pytest.mark.parametrize('failure', ['503', 'partial_body'])
def test_actual_exact_transport_charges_one_failed_supplemental_get_and_preserves_old_ledger(
        environment, monkeypatch, failure):
    env = environment
    monkeypatch.setattr(m, 'ROOT', env['root'])
    monkeypatch.setattr(m.resources, 'guard', lambda *a, **kw: None)
    monkeypatch.setattr(m, 'DEADLINE', '2099-01-01T00:00:00+00:00')
    task = env['task']
    original_ledger = env['root'] / 'old.closed.requests.jsonl'
    original_ledger.write_bytes(b'{"event":"preserved_old_counter","attempts":30397}\n')
    before = m.identity(original_ledger)
    cache(env['root'], task['url'] + '.idx',
          env['objects'][task['origin']]['objects'][task['key'] + '.idx'], INDEX)
    inventory = dict(needed=[{'request_key': m.key(task['url'], 0, 9), 'prior_attempts': 2}],
                     maximum_new_body_bytes=10)
    storage = m.Storage(env['root'], {'retained_bytes': m.MAXIMUM_RETAINED_BYTES})
    budget = m.Budget(storage, inventory)
    response = Response(task['url'], b'S' * 10, native=True,
                        status=503 if failure == '503' else None,
                        fail_after=5 if failure == 'partial_body' else None)
    env['queue'].append(response)
    with m.previous.future.candidate_transport.transport(
            m.previous.future.original, m.previous.future.core, [task], env['objects']) as payload:
        payload.retry_enabled = False
        parent = env['objects'][task['origin']]['objects'][task['key']]
        with pytest.raises((ValueError, ConnectionResetError)):
            payload(task['url'], budget, env['root'], parent, start=0, end=9)
        with pytest.raises(ValueError, match='attempt cap'):
            payload(task['url'], budget, env['root'], parent, start=0, end=9)
    assert len(env['calls']) == budget.request_attempts == 1
    assert not budget.pending and not budget.reservations
    assert budget.observed_bytes == (0 if failure == '503' else 5)
    assert budget.uncertain_bytes == (0 if failure == '503' else 5)
    assert response.raw.reads == (0 if failure == '503' else 2)
    assert m.identity(original_ledger) == before
