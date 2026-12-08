"""Offline checks of the registered calendar, native arithmetic and resumable IO."""
from collections import Counter
import csv
from datetime import datetime, timedelta
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
from urllib.parse import urlencode

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('gefs_preparation', ROOT / 'scripts/prepare_gefs_prior_cycle_release.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
ORIGIN = '2021-01-23'
ISSUE = '2021-01-22'
STAMP = 'Fri, 22 Jan 2021 04:00:00 GMT'


def native_rows(origin=ORIGIN):
    issue = mod.prior.weather_issue(origin)
    rows = []
    for member in mod.prior.MEMBERS:
        for lead in mod.prior.LEADS:
            valid = datetime.fromisoformat(issue) + timedelta(hours=lead)
            for variable in ('APCP', 'SOILW'):
                rows.append({
                    'study_origin': origin, 'weather_issue_date': issue, 'cycle_hour_utc': 0,
                    'member': member, 'lead_hours': lead, 'short_name': variable,
                    'value': lead / 10 + member if variable == 'APCP' else lead / 10000 + member / 100000,
                    'units': 'kg m**-2' if variable == 'APCP' else 'Proportion',
                    'start_step_hours': lead - 6 if variable == 'APCP' else lead,
                    'end_step_hours': lead, 'step_type': 'accum' if variable == 'APCP' else 'instant',
                    'grib_data_date': int(issue.replace('-', '')), 'grib_data_time': 0,
                    'grib_perturbation_number': member, 'selected_cell_lat': 37., 'selected_cell_lon_0_360': 238.,
                    'message_sha256': 'a' * 64, 'message_bytes': 5, 'index_sha256': 'b' * 64,
                    'object_url': mod.legacy.object_url(issue, member, lead),
                    'index_line': f'1:0:d={issue.replace("-", "")}00:{variable}:' + ('surface:' if variable == 'APCP' else '0-0.1 m below ground:'),
                    'last_modified': STAMP, 'index_last_modified': STAMP,
                    'grib_type_of_level': 'surface' if variable == 'APCP' else 'depthBelowLandLayer',
                    'grib_first_fixed_surface_code': 1 if variable == 'APCP' else 106,
                    'grib_second_fixed_surface_code': 255 if variable == 'APCP' else 106,
                    'grib_top_depth_m': '' if variable == 'APCP' else 0.,
                    'grib_bottom_depth_m': '' if variable == 'APCP' else .1,
                    'decoded_surface_evidence': 'native_grib_fixed_surface_codes',
                    'interval_evidence': 'decoded_grib_message', 'time_contract': mod.prior.CONTRACT,
                    'native_source_evidence': 'decoded_provider_ensemble_grid_validity_bitmap',
                    'native_point_mask_valid': True, 'native_provider_code': 'kwbc', 'native_subcentre': 2,
                    'native_process_identifier': 107, 'native_ensemble_perturbations': 30,
                    'native_ensemble_type': 1 if member == 0 else 3,
                    'native_grid_points': 259920, 'native_grid_type': 'regular_ll',
                    'native_product_template': 11 if variable == 'APCP' else 1,
                    'native_valid_date': int(valid.strftime('%Y%m%d')), 'native_valid_time': int(valid.strftime('%H%M')),
                    'native_bitmap_present': 1,
                })
    return rows


def test_offline_plan_uses_all_frozen_cutoffs_roles_and_only_one_value_pilot(monkeypatch):
    monkeypatch.setattr(mod.metadata, 'open_metadata', lambda *a, **k: pytest.fail('offline plan made a request'))
    config = mod.load_configuration()
    plan = mod.make_plan(config)
    assert plan['origin_count'] == 51
    assert plan['role_counts'] == {'calibration': 21, 'separation': 3, 'assessment': 23, 'illustration': 4}
    assert plan['all_origin_native_tasks'] == 177072
    assert plan['all_origin_native_fields'] == 354144
    assert plan['pilot_native_tasks'] == len(mod.pilot_tasks(ORIGIN)) == 3472
    assert plan['full_paths_to_extract'] == 1 and plan['remaining_full_paths_to_extract'] == 50
    assert plan['pilot_daily_mean_rows'] == 28
    assert not plan['network_requested'] and not plan['source_recipe_adopted']
    assert not plan['permissions']['model_fitting'] and not plan['complete_model_input_release']
    assert mod.main([]) == 0


def test_registered_first_and_final_target_dates_and_native_endpoints():
    plan = mod.make_plan(mod.load_configuration())
    first, last = plan['origins'][0], plan['origins'][-1]
    assert first['weather_issue_date'] == ISSUE
    assert first['first_target'] == '2021-01-24' and first['last_target'] == '2021-02-20'
    assert last['study_origin'] == '2022-12-25'
    assert last['first_target'] == '2022-12-26' and last['last_target'] == '2023-01-22'
    assert {task['lead_hours'] for task in mod.pilot_tasks(ORIGIN)} == set(range(54, 721, 6))
    assert len({task['object_url'] for task in mod.pilot_tasks(ORIGIN)}) == 3472


@pytest.mark.parametrize('change', ['calendar', 'permission', 'budget', 'pilot', 'workers'])
def test_configuration_rejects_calendar_drift_scope_and_resource_expansion(tmp_path, change):
    config = mod.read_json(mod.DEFAULT_CONFIG)
    if change == 'calendar':
        config['expected_origin_count'] = 50
    elif change == 'permission':
        config['permissions']['model_fitting'] = True
    elif change == 'budget':
        config['resource_limits']['pilot_response_body_bytes'] += 1
    elif change == 'pilot':
        config['pilot_origin'] = '2021-02-07'
    else:
        config['resource_limits']['workers'] = 2
    path = tmp_path / 'config.json'
    path.write_text(json.dumps(config))
    with pytest.raises(ValueError):
        mod.load_configuration(path)


def test_full_native_arithmetic_matches_independent_first_last_day_calculation():
    rows = native_rows()
    checked = mod.validate_source_rows(rows, ORIGIN, complete=True)
    assert checked['native_rows'] == 6944 and checked['complete_all31_coverage']
    daily = mod.prior.aggregate_daily(rows, ORIGIN)
    means = mod.prior.member_means(daily, ORIGIN)
    assert len(daily) == 868 and len(means) == 28
    assert means[0]['date'] == '2021-01-24' and means[-1]['date'] == '2021-02-20'
    assert means[0]['ppt_mm'] == pytest.approx(sum(h / 10 for h in (54, 60, 66, 72)) + 4 * 15)
    assert means[-1]['ppt_mm'] == pytest.approx(sum(h / 10 for h in (702, 708, 714, 720)) + 4 * 15)
    assert means[0]['soil_m3_m3'] == pytest.approx(sum(h / 10000 for h in (54, 60, 66, 72)) / 4 + 15 / 100000)
    assert means[-1]['soil_m3_m3'] == pytest.approx(sum(h / 10000 for h in (702, 708, 714, 720)) / 4 + 15 / 100000)


@pytest.mark.parametrize('field,value', [
    ('weather_issue_date', '2021-01-23'), ('member', 31), ('lead_hours', 48),
    ('units', 'kg m-2 s-1'), ('start_step_hours', 0), ('selected_cell_lat', 37.5),
    ('native_provider_code', 'ecmf'), ('native_valid_time', 0),
    ('native_point_mask_valid', False), ('index_last_modified', 'Sun, 24 Jan 2021 01:00:00 GMT'),
])
def test_native_source_interval_units_or_deadline_mismatch_is_rejected(field, value):
    rows = native_rows()[:2]
    rows[0][field] = value
    with pytest.raises(ValueError):
        mod.validate_source_rows(rows, ORIGIN)


def test_incomplete_or_duplicate_members_never_produce_a_full_forecast_mean():
    rows = native_rows()
    for invalid in (rows[:-1], [*rows, rows[0]], [row for row in rows if row['member'] != 30]):
        with pytest.raises(ValueError):
            mod.prior.aggregate_daily(invalid, ORIGIN)


def test_resumed_budget_restores_observed_uncertain_and_request_attempts(tmp_path):
    ledger = tmp_path / 'ledger.jsonl'
    budget = mod.PersistentBudget(1000, ledger)
    budget.event({'event': 'request', 'request_id': 'one', 'url': 'https://example/a',
                  'byte_start': 10, 'byte_end': 19, 'reserved_bytes': 10})
    budget.reserve(10)
    budget.local.request_id = 'one'
    budget.record(3)
    budget.charge_uncertain_remaining()
    budget.release()
    budget.event({'event': 'request_error', 'request_id': 'one', 'error': 'fixture'})
    resumed = mod.PersistentBudget(1000, ledger)
    assert resumed.bytes == 10 and resumed.observed_bytes == 3 and resumed.uncertain_bytes == 7
    assert resumed.attempts[('https://example/a', 10, 19)] == 1
    resumed.event({'event': 'request', 'request_id': 'two', 'url': 'https://example/a',
                   'byte_start': 10, 'byte_end': 19, 'reserved_bytes': 10})
    with pytest.raises(RuntimeError, match='attempts'):
        resumed.before_request('https://example/a', 10, 19)


def test_interrupted_unknown_reads_consume_remaining_bound_once_on_resume(tmp_path):
    ledger = tmp_path / 'ledger.jsonl'
    ledger.write_text('\n'.join(json.dumps(row) for row in [
        {'event': 'request', 'request_id': 'interrupted', 'url': 'https://example/a', 'reserved_bytes': 100},
        {'event': 'body_charge', 'request_id': 'interrupted', 'read_bytes': 20},
    ]) + '\n')
    resumed = mod.PersistentBudget(500, ledger)
    assert resumed.bytes == 100 and resumed.observed_bytes == 20 and resumed.uncertain_bytes == 80
    resumed_again = mod.PersistentBudget(500, ledger)
    assert resumed_again.bytes == 100 and resumed_again.uncertain_bytes == 80


def test_interrupted_listing_reservation_is_not_reset_by_restart(tmp_path):
    ledger = tmp_path / 'ledger.jsonl'
    ledger.write_text(json.dumps({'event': 'request', 'request_id': 'page1',
                                 'url': 'https://example/listing'}) + '\n')
    resumed = mod.PersistentBudget(3_000_000, ledger)
    assert resumed.bytes == mod.LISTING_LIMIT
    with pytest.raises(RuntimeError, match='allowance'):
        mod.PersistentBudget(1_000_000, ledger)


def test_torn_or_inconsistent_budget_ledger_fails_closed(tmp_path):
    ledger = tmp_path / 'ledger.jsonl'
    ledger.write_text('{"event":')
    with pytest.raises(json.JSONDecodeError):
        mod.PersistentBudget(1000, ledger)
    ledger.write_text(json.dumps({'event': 'body_charge', 'request_id': 'missing', 'read_bytes': 3}) + '\n')
    with pytest.raises(ValueError, match='active'):
        mod.PersistentBudget(1000, ledger)


def archive_headers(start=None, end=None):
    return {'etag': '"abc"', 'last_modified': STAMP,
            'content_range': f'bytes {start}-{end}/100' if start is not None else None}


ARCHIVE = {'etag': '"abc"', 'last_modified': '2021-01-22T04:00:00.000Z', 'size': 100}


def test_exact_cached_response_reuses_native_bytes_without_a_second_request(tmp_path, monkeypatch):
    for name in ('responses', 'indexes', 'native_messages'):
        (tmp_path / name).mkdir()
    calls = []
    def fetch(url, budget, *, start=None, end=None):
        calls.append((url, start, end))
        return b'0123456789', archive_headers(start, end)
    monkeypatch.setattr(mod.daily, 'fetch_exact', fetch)
    budget = mod.PersistentBudget(1000000, tmp_path / 'ledger')
    url = mod.legacy.object_url(ISSUE, 0, 54)
    first = mod.cached_response(url, budget, tmp_path, ARCHIVE, start=20, end=29)
    second = mod.cached_response(url, budget, tmp_path, ARCHIVE, start=20, end=29)
    assert first == second and len(calls) == 1
    path = next((tmp_path / 'native_messages').glob('*.grib'))
    path.write_bytes(b'corrupted')
    with pytest.raises(ValueError, match='identity'):
        mod.cached_response(url, budget, tmp_path, ARCHIVE, start=20, end=29)
    assert len(calls) == 1


def test_index_body_must_have_exact_inventory_length_before_it_can_be_cached(tmp_path, monkeypatch):
    for name in ('responses', 'indexes', 'native_messages'):
        (tmp_path / name).mkdir()
    monkeypatch.setattr(mod.daily, 'fetch_exact', lambda *a, **k: (b'too short', archive_headers()))
    budget = mod.PersistentBudget(1000000, tmp_path / 'ledger')
    url = mod.legacy.object_url(ISSUE, 0, 54) + '.idx'
    with pytest.raises(ValueError, match='byte count'):
        mod.cached_response(url, budget, tmp_path, ARCHIVE)
    assert not list((tmp_path / 'responses').glob('*.json'))


@pytest.mark.parametrize('headers', [
    {**archive_headers(20, 29), 'etag': '"changed"'},
    {**archive_headers(20, 29), 'last_modified': 'Sat, 23 Jan 2021 04:00:00 GMT'},
    {**archive_headers(20, 29), 'content_range': 'bytes 20-29/101'},
])
def test_native_object_revision_or_range_mismatch_is_rejected(headers):
    with pytest.raises(ValueError):
        mod.compare_archive_headers(headers, ARCHIVE, start=20, end=29)


def inventory_page(tmp_path, *, truncated=False, token=None):
    prefix = 'gefs.20210122/00/atmos/pgrb2ap5/'
    key = prefix + 'gec00.t00z.pgrb2a.0p50.f054'
    xml = ('<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
           f'<Prefix>{prefix}</Prefix><IsTruncated>{str(truncated).lower()}</IsTruncated>'
           + (f'<NextContinuationToken>{token}</NextContinuationToken>' if token else '')
           + f'<Contents><Key>{key}</Key><Size>100</Size><ETag>"abc"</ETag>'
           '<LastModified>2021-01-22T04:00:00.000Z</LastModified></Contents></ListBucketResult>')
    path = tmp_path / 'listing.xml'
    path.write_text(xml)
    url = mod.legacy.HTTP_ROOT + '/?' + urlencode({'list-type': '2', 'prefix': prefix, 'max-keys': '1000'})
    return {'status': 200, 'url': url, 'identity': mod.metadata.identity(path)}, key


def test_inventory_coverage_is_recomputed_from_preserved_native_listing(tmp_path, monkeypatch):
    page, key = inventory_page(tmp_path)
    monkeypatch.setattr(mod.prior, 'required_objects', lambda origin: {key, key + '.idx'})
    record = mod.inventory_record(ORIGIN, [page])
    assert record['present'] == 1 and record['missing'] == [key + '.idx']
    assert not record['all_required_objects_present'] and not record['all_retained_timestamps_eligible']
    assert not record['first_publication_proven']
    assert mod.validate_inventory(record, ORIGIN) == record
    record['all_required_objects_present'] = True
    with pytest.raises(ValueError, match='reproduce'):
        mod.validate_inventory(record, ORIGIN)


def test_inventory_rejects_incomplete_page_sequences_or_corrupted_cached_pages(tmp_path):
    page, key = inventory_page(tmp_path, truncated=True, token='next')
    with pytest.raises(ValueError, match='end'):
        mod.parse_inventory_pages([page], ORIGIN)
    Path(page['identity']['path']).write_bytes(b'changed')
    with pytest.raises(ValueError, match='identity'):
        mod.parse_inventory_pages([page], ORIGIN)


def test_completed_evidence_and_stage_allowance_cannot_be_overwritten(tmp_path):
    path = tmp_path / 'immutable.json'
    mod.immutable_json(path, {'a': 1})
    mod.immutable_json(path, {'a': 1})
    with pytest.raises(ValueError, match='overwrite'):
        mod.immutable_json(path, {'a': 2})
    config = mod.load_configuration()
    mod.stage_budget(tmp_path, config, 'inventory', 10_000_000)
    with pytest.raises(ValueError, match='overwrite'):
        mod.stage_budget(tmp_path, config, 'inventory', 20_000_000)


def test_default_cli_refuses_network_stages_without_execute():
    for stage in ('inventory', 'pilot'):
        with pytest.raises(SystemExit):
            mod.main([stage])


def test_pilot_requires_finished_inventory_and_never_starts_automatically(tmp_path, monkeypatch):
    config = mod.load_configuration()
    monkeypatch.setattr(mod, 'runtime_root', lambda path: Path(path))
    monkeypatch.setattr(mod, 'check_resources', lambda *args: 0)
    output = tmp_path / 'run'
    with mod.locked_output(output, config, False):
        (output / 'inventory').mkdir()
        (output / 'inventory/receipt.json').write_text(json.dumps({'status': 'incomplete', 'completed_origins': 3}))
    monkeypatch.setattr(mod.daily, 'fetch_exact', lambda *a, **k: pytest.fail('incomplete inventory started retrieval'))
    with pytest.raises(ValueError, match='51-origin'):
        mod.pilot(config, output, resume=True)


def test_existing_output_needs_resume_and_changed_sources_are_rejected(tmp_path, monkeypatch):
    config = mod.load_configuration()
    monkeypatch.setattr(mod, 'runtime_root', lambda path: Path(path))
    monkeypatch.setattr(mod, 'check_resources', lambda *args: 0)
    own_source = tmp_path / 'prepared.py'
    own_source.write_text('# original fixture\n')
    monkeypatch.setattr(mod, '__file__', str(own_source))
    output = tmp_path / 'run'
    with mod.locked_output(output, config, False):
        pass
    with pytest.raises(ValueError, match='resume'):
        with mod.locked_output(output, config, False):
            pass
    own_source.write_text('# changed fixture\n')
    with pytest.raises(ValueError, match='changed'):
        with mod.locked_output(output, config, True):
            pass


def test_pilot_failure_keeps_completed_task_and_cannot_publish_partial_means(tmp_path, monkeypatch):
    config = mod.load_configuration()
    monkeypatch.setattr(mod, 'runtime_root', lambda path: Path(path))
    monkeypatch.setattr(mod, 'check_resources', lambda *args: 0)
    monkeypatch.setattr(mod.daily, 'environment_evidence', lambda: {'synthetic': True})
    output = tmp_path / 'run'
    first, second = mod.pilot_tasks(ORIGIN)[:2]
    inventory_data = {'objects': {}, 'all_retained_timestamps_eligible': True}
    monkeypatch.setattr(mod, 'validate_inventory', lambda *args: inventory_data)
    monkeypatch.setattr(mod, 'pilot_tasks', lambda origin: [first, second])
    with mod.locked_output(output, config, False):
        (output / 'inventory').mkdir()
        path = output / 'inventory' / f'origin={ORIGIN}.json'
        path.write_text(json.dumps(inventory_data))
        (output / 'inventory/receipt.json').write_text(json.dumps({
            'status': 'complete', 'completed_origins': 51,
            'origins': [{'study_origin': ORIGIN, 'inventory': mod.metadata.identity(path)}]}))
    calls = []
    def extract(task, budget, directory, objects):
        calls.append(task)
        assert (output / 'source_freeze.json').exists()
        assert (directory / 'tasks.json').exists()
        if len(calls) == 2:
            raise OSError('fixture transport interruption')
        return native_rows()[:2]
    monkeypatch.setattr(mod, 'extract_task', extract)
    result = mod.pilot(config, output, resume=True)
    assert result['status'] == 'incomplete' and result['completed_tasks'] == 1
    assert result['native_rows'] == 2 and not result['complete_28_day_path']
    assert not result['all31_means_qualified'] and result['model_fits_started'] == 0
    assert len(list((output / 'pilot/tasks').glob('*.json'))) == 1
    assert not (output / 'pilot/daily_means.csv').exists()


def test_offline_verification_rejects_an_incomplete_pilot(tmp_path, monkeypatch):
    config = mod.load_configuration()
    monkeypatch.setattr(mod, 'runtime_root', lambda path: Path(path))
    monkeypatch.setattr(mod, 'check_resources', lambda *args: 0)
    output = tmp_path / 'run'
    with mod.locked_output(output, config, False):
        (output / 'pilot').mkdir()
        (output / 'pilot/receipt.json').write_text(json.dumps({'status': 'incomplete'}))
    with pytest.raises(ValueError, match='incomplete'):
        mod.verify_pilot(config, output)


def test_forecast_csv_replays_identically_after_json_cache_key_sorting(tmp_path):
    rows = [
        {'date': '2021-01-24', 'soil_m3_m3': .12345678901234567, 'ppt_mm': 12.75},
        {'soil_m3_m3': .25, 'ppt_mm': 0., 'date': '2021-01-25'},
    ]
    cached = json.loads(json.dumps(rows, sort_keys=True))
    assert list(rows[0]) != list(cached[0])
    first = tmp_path / 'first.csv'
    replay = tmp_path / 'replay.csv'
    mod.immutable_csv(first, rows)
    before = first.read_bytes()
    # A real restart reuses the completed table. An independently serialized
    # cached table must also have exactly the same bytes.
    mod.immutable_csv(first, cached)
    mod.immutable_csv(replay, cached)
    assert first.read_bytes() == replay.read_bytes() == before
    assert before.splitlines()[0] == b'date,ppt_mm,soil_m3_m3'
    parsed = list(csv.DictReader(io.StringIO(before.decode())))
    assert parsed == [{key: str(value) for key, value in row.items()} for row in rows]


@pytest.mark.parametrize('rows', [[], [{}], [{}, {}], [None]])
def test_empty_forecast_rows_are_rejected_without_creating_a_table(tmp_path, rows):
    path = tmp_path / 'empty.csv'
    with pytest.raises(ValueError):
        mod.immutable_csv(path, rows)
    assert not path.exists()


@pytest.mark.parametrize('second', [
    {'date': '2021-01-25'},
    {'date': '2021-01-25', 'ppt_mm': 1., 'extra': 0},
    {},
])
def test_forecast_csv_rejects_inconsistent_schemas_without_emitting_blanks(tmp_path, second):
    path = tmp_path / 'inconsistent.csv'
    with pytest.raises(ValueError, match='inconsistent schemas'):
        mod.immutable_csv(path, [{'date': '2021-01-24', 'ppt_mm': 0.}, second])
    assert not path.exists()


def test_csv_canonicalization_does_not_allow_different_values_to_overwrite(tmp_path):
    path = tmp_path / 'complete.csv'
    mod.immutable_csv(path, [{'ppt_mm': 1., 'date': '2021-01-24'}])
    before = path.read_bytes()
    with pytest.raises(ValueError, match='Refusing to overwrite'):
        mod.immutable_csv(path, [{'date': '2021-01-24', 'ppt_mm': 2.}])
    assert path.read_bytes() == before
