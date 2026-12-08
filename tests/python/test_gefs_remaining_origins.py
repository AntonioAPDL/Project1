"""Offline regressions for finite index-first acquisition and lifetime budgets."""
from datetime import datetime, timezone
import importlib.util
import io
import json
from pathlib import Path
import socket
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import prepare_gefs_remaining_origins as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('Offline test attempted network'))
    monkeypatch.setattr(m.shutil, 'disk_usage', lambda _: SimpleNamespace(free=10**15))


@pytest.fixture
def limits():
    return {'source_body_bytes': 10_000_000, 'index_body_bytes': 5_000_000,
            'retained_bytes': 40 * 1024**3, 'minimum_free_bytes': 30 * 1024**3,
            'workers': 1, 'maximum_attempts_per_request': 2, 'maximum_total_attempts': 10}


def make_budget(tmp_path, limits, phase='indices', maximum_new_requests=None):
    root = tmp_path / 'campaign_runtime' / 'capture'
    root.mkdir(parents=True, exist_ok=True)
    storage = m.Storage(root, limits)
    return m.Budget(root, limits, storage, phase, maximum_new_requests)


def fixture_index(issue='20210206', *, missing=False):
    return (f'1:0:d={issue}00:SOILW:0-0.1 m below ground:54 hour fcst:\n'
            + ('' if missing else f'2:10:d={issue}00:APCP:surface:48-54 hour acc fcst:\n')
            + f'3:30:d={issue}00:TMP:2 m above ground:54 hour fcst:\n').encode()


def task(origin='2021-02-07', member=0, lead=54):
    issue = m.prior.weather_issue(origin)
    return {'study_origin': origin, 'weather_issue_date': issue, 'member': member,
            'lead_hours': lead, 'object_url': m.legacy.object_url(issue, member, lead)}


def parent_inventory(t, size=100):
    key = t['object_url'].removeprefix(m.legacy.HTTP_ROOT + '/')
    return {'objects': {key: {'size': size}}}


def event_request(budget, url, request_id='one', reserved=8):
    budget.before_request(url)
    budget.reserve(reserved)
    budget.local.request_id = request_id
    budget.event({'event': 'request', 'request_id': request_id, 'url': url,
                  'reserved_bytes': reserved, 'byte_start': None, 'byte_end': None})


def test_exact_index_known_answer_ranges_cost_and_finite_task_formula():
    t = task()
    result = m.index_record(t, fixture_index(), parent_inventory(t))
    assert [(r['short_name'], r['start'], r['end']) for r in result['ranges']] == [('SOILW', 0, 9), ('APCP', 10, 29)]
    assert result['selected_native_bytes'] == 30 and not result['late_auxiliary_index']
    tasks = m.old.pilot_tasks(t['study_origin'])
    assert len(tasks) == 31 * 112 == 3472
    assert tasks[0]['lead_hours'] == 54 and tasks[-1]['lead_hours'] == 720
    assert len({r['object_url'] for r in tasks}) == 3472


@pytest.mark.parametrize('failure', ['issue', 'missing', 'parent', 'duplicate', 'oversize'])
def test_index_identity_parameter_parent_and_range_failures(failure):
    t = task(); raw = fixture_index(); inv = parent_inventory(t)
    if failure == 'issue': raw = fixture_index('20210207')
    if failure == 'missing': raw = fixture_index(missing=True)
    if failure == 'parent': inv = parent_inventory(t, 29)
    if failure == 'duplicate': raw = raw.replace(b'2:10', b'2:0')
    if failure == 'oversize': raw = raw.replace(b'3:30', b'3:9999999'); inv = parent_inventory(t, 10000000)
    with pytest.raises(ValueError): m.index_record(t, raw, inv)


def test_index_phase_cannot_open_a_native_range(tmp_path, limits):
    b = make_budget(tmp_path, limits)
    with pytest.raises(ValueError, match='Index phase'):
        b.before_request(task()['object_url'], 0, 9)
    assert b.request_attempts == 0


def test_successful_request_cache_replay_preserves_charge_and_checks_payload(tmp_path, limits, monkeypatch):
    b = make_budget(tmp_path, limits)
    t = task(); raw = fixture_index(); stamp = 'Sat, 06 Feb 2021 04:00:00 GMT'

    class Response(io.BytesIO):
        status = 200
        headers = {'Content-Length': str(len(raw)), 'ETag': '"fixed"', 'Last-Modified': stamp}

    calls = []
    monkeypatch.setattr(m.metadata, 'open_metadata', lambda *a, **k: (calls.append(1), Response(raw))[1])
    directory = m.directories(b.ledger.parent, t['study_origin'])
    expected = {'size': len(raw), 'etag': '"fixed"', 'last_modified': '2021-02-06T04:00:00.000Z'}
    assert m.payload(t['object_url']+'.idx', b, directory, expected)[0] == raw
    assert m.payload(t['object_url']+'.idx', b, directory, expected)[0] == raw
    assert calls == [1] and b.bytes == b.observed_bytes == b.index_bytes == len(raw)
    resumed = make_budget(tmp_path, limits)
    assert resumed.bytes == resumed.index_bytes == len(raw) and resumed.request_attempts == 1
    message = next((directory / 'indexes').glob('*.idx')); message.write_bytes(b'changed')
    with pytest.raises(ValueError, match='identity'):
        m.payload(t['object_url']+'.idx', resumed, directory, expected)


def test_hard_interrupt_reservation_is_settled_once_on_resume(tmp_path, limits):
    b = make_budget(tmp_path, limits)
    event_request(b, task()['object_url']+'.idx')
    b.record(2)
    resumed = make_budget(tmp_path, limits)
    assert resumed.bytes == resumed.index_bytes == 8
    assert resumed.observed_bytes == 2 and resumed.uncertain_bytes == 6 and not resumed.pending
    again = make_budget(tmp_path, limits)
    assert again.bytes == 8 and again.request_attempts == 1


@pytest.mark.parametrize('existing', ['progress', 'cache'])
def test_missing_lifetime_ledger_cannot_reset_an_already_started_campaign(tmp_path, limits, existing):
    b = make_budget(tmp_path, limits)
    if existing == 'progress':
        (b.ledger.parent / 'progress.json').write_text('{"attempts":1}')
    else:
        cache = b.ledger.parent/'origin=2021-02-07'/'responses'; cache.mkdir(parents=True)
        (cache/'completed.json').write_text('{"bytes":4}')
    with pytest.raises(ValueError, match='lost its lifetime ledger'): make_budget(tmp_path, limits)
    assert not b.ledger.exists()


def test_failed_stream_conservative_charge_and_original_cancellation(tmp_path, limits, monkeypatch):
    b = make_budget(tmp_path, limits)
    class Response(io.BytesIO):
        status = 200
        headers = {'Content-Length': '4'}
        def read(self, count): raise KeyboardInterrupt('cancelled')
    monkeypatch.setattr(m.metadata, 'open_metadata', lambda *a, **k: Response())
    url = task()['object_url']+'.idx'
    b.before_request(url)
    with pytest.raises(KeyboardInterrupt): m.daily.fetch_exact(url, b)
    assert b.bytes == b.uncertain_bytes == m.daily.INDEX_LIMIT
    assert not b.pending and not b.reservations
    assert make_budget(tmp_path, limits).bytes == m.daily.INDEX_LIMIT


def test_lifetime_attempt_cap_explicit_resume_and_diagnostic_limit(tmp_path, limits):
    b = make_budget(tmp_path, limits, maximum_new_requests=1); url = task()['object_url']+'.idx'
    event_request(b, url); b.event({'event': 'request_error', 'request_id': 'one'}); b.release()
    with pytest.raises(ValueError, match='diagnostic'): b.before_request(url)
    resumed = make_budget(tmp_path, limits)
    event_request(resumed, url); resumed.event({'event': 'request_error', 'request_id': 'one'}); resumed.release()
    with pytest.raises(ValueError, match='lifetime'): make_budget(tmp_path, limits).before_request(url)
    assert resumed.request_attempts == 2


def test_http429_closes_campaign_service_without_reset(tmp_path, limits):
    b = make_budget(tmp_path, limits); url = task()['object_url']+'.idx'
    event_request(b, url)
    b.event({'event': 'response_headers', 'request_id': 'one', 'status': 429})
    b.event({'event': 'request_error', 'request_id': 'one'}); b.release()
    resumed = make_budget(tmp_path, limits)
    with pytest.raises(ValueError, match='service stop'): resumed.before_request(url)
    assert read_json(b.ledger.parent / 'service_stop.json')['status'] == 429


def read_json(path): return json.loads(path.read_text())


@pytest.mark.parametrize('which', ['source', 'index', 'attempts', 'free', 'retained'])
def test_source_index_attempt_disk_and_retention_guards_pause_before_open(tmp_path, limits, monkeypatch, which):
    if which == 'source': limits['source_body_bytes'] = 1
    if which == 'index': limits['index_body_bytes'] = 1
    if which == 'attempts': limits['maximum_total_attempts'] = 0
    b = make_budget(tmp_path, limits)
    if which == 'free': monkeypatch.setattr(m.shutil, 'disk_usage', lambda _: SimpleNamespace(free=1024))
    if which == 'retained': b.storage.bytes = limits['retained_bytes']
    with pytest.raises((ValueError, RuntimeError)):
        b.before_request(task()['object_url']+'.idx'); b.reserve(8)
    assert b.request_attempts == 0


def test_source_freeze_binds_config_and_helpers_without_opening_network(tmp_path, monkeypatch):
    root = tmp_path / 'freeze_runtime' / 'campaign'; cfg = tmp_path / 'fixture_configuration.json'
    cfg.write_text('{}')
    calls = []
    monkeypatch.setattr(m.daily, 'environment_evidence', lambda: {'fixture': True})
    monkeypatch.setattr(m.subprocess, 'run', lambda command, **kwargs: (calls.append(command), SimpleNamespace(returncode=0))[1])
    assert m.freeze(root, cfg, False, ['indices', '--execute', '--maximum-new-requests', '20']) == 0
    assert '--frozen' in calls[0] and calls[0][2] == str(root / 'sources' / Path(m.__file__).name)
    frozen = root / 'sources' / cfg.name; frozen.write_text('{"changed":true}')
    with pytest.raises(ValueError, match='identity'): m.freeze(root, cfg, True, ['indices', '--execute', '--resume'])


def test_native_phase_requires_completed_matching_exact_cost_plan_before_any_fetch(tmp_path, limits):
    b = make_budget(tmp_path, limits, phase='native')
    cfg = {'_identity': {'bytes': 1, 'sha256': 'a'*64}, 'origins': [{'study_origin': '2021-02-07'}], 'resource_limits': limits}
    with pytest.raises(FileNotFoundError): m.native(cfg, b.ledger.parent, b)
    release = {'kind': 'gefs_remaining_origins_frozen_index_release', 'status': 'complete',
               'origin_count': 50, 'origins': [{'study_origin': '2021-02-07'}], 'native_object_tasks': 173600}
    (b.ledger.parent / 'index_release.json').write_text(json.dumps(release))
    with pytest.raises(ValueError, match='complete matching'): m.native(cfg, b.ledger.parent, b)
    assert b.request_attempts == 0


def test_late_index_exception_does_not_waive_other_native_identity_failures(monkeypatch):
    spec = importlib.util.spec_from_file_location('prior_cycle_fixture', ROOT / 'tests/python/test_gefs_prior_cycle_preparation.py')
    fixture = importlib.util.module_from_spec(spec); spec.loader.exec_module(fixture)
    rows = fixture.native_rows('2021-02-22')
    row = next(r for r in rows if r['member'] == 24 and r['lead_hours'] == 114 and r['short_name'] == 'APCP')
    row['index_last_modified'] = 'Tue, 06 Apr 2021 03:23:03 GMT'
    with pytest.raises(ValueError, match='reconstruction'): m.validate_rows([row], '2021-02-22')
    row['auxiliary_index_reconstruction_verified'] = True
    m.validate_rows([row], '2021-02-22')
    row['native_process_identifier'] = 999
    with pytest.raises(ValueError, match='native_process_identifier'): m.validate_rows([row], '2021-02-22')


def test_late_index_never_waives_a_corrupt_second_cached_field(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location('prior_cycle_cache_fixture', ROOT / 'tests/python/test_gefs_prior_cycle_preparation.py')
    fixture = importlib.util.module_from_spec(spec); spec.loader.exec_module(fixture)
    origin = '2021-02-22'; t = task(origin, 24, 114)
    all_rows = fixture.native_rows(origin)
    rows = [r for r in all_rows if r['member'] == 24 and r['lead_hours'] == 114]
    index = fixture_index('20210221'); idx_path = tmp_path/'source.idx'; idx_path.write_bytes(index)
    entries = m.legacy.select_ranges(m.legacy.parse_idx(index.decode()), 114)
    stamp = 'Sun, 21 Feb 2021 04:32:19 GMT'; key = t['object_url'].removeprefix(m.legacy.HTTP_ROOT + '/')
    for n, row in enumerate(rows):
        selected = next(r for r in entries if r['short_name'] == row['short_name'])
        raw = bytes([n + 1]) * (selected['end']-selected['start']+1)
        path = tmp_path/f'field_{n}.grib'; path.write_bytes(raw)
        row.update(retained_message_path=str(path), retained_index_path=str(idx_path),
            message_sha256=m.legacy.sha256_bytes(raw), message_bytes=len(raw),
            index_sha256=m.legacy.sha256_bytes(index), byte_start=selected['start'], byte_end=selected['end'],
            index_line=selected['raw'], etag='"parent"', last_modified=stamp,
            index_etag='"index"', index_last_modified='Tue, 06 Apr 2021 03:23:03 GMT',
            auxiliary_index_reconstruction_verified=True)
    inv = {'objects': {key: {'size':100,'etag':'"parent"','last_modified':'2021-02-21T04:32:19.000Z'},
        key+'.idx': {'size':len(index),'etag':'"index"','last_modified':'2021-04-06T03:23:03.000Z'}}}
    monkeypatch.setattr(m.legacy, 'decode_message', lambda *a: {})
    monkeypatch.setattr(m.prior, 'decode_surface_evidence', lambda *a: {})
    monkeypatch.setattr(m.daily, 'decode_source_evidence', lambda *a: {})
    record = {'task':t,'time_contract':m.CONTRACT,'rows':rows}
    assert m.cached_rows(t, record, inv) == rows
    Path(rows[1]['retained_message_path']).write_bytes(b'corrupt second native field')
    with pytest.raises(ValueError, match='checksum mismatch'): m.cached_rows(t, record, inv)


def test_status_is_small_receipt_only_without_rehashing_all_inventories(tmp_path, monkeypatch, capsys):
    root = tmp_path / 'status_runtime' / 'gefs_remaining_origins_20261208_r01'; root.mkdir(parents=True)
    cfg = tmp_path / 'cfg.json'; cfg.write_text(json.dumps({'output_root': str(root)}))
    monkeypatch.setattr(m, 'load_config', lambda _: pytest.fail('Status unexpectedly loaded inventories'))
    assert m.main(['status', '--configuration', str(cfg)]) == 0
    assert json.loads(capsys.readouterr().out)['network_requests'] == 0


def test_partial_freeze_can_finish_without_replacing_a_retained_source(tmp_path, monkeypatch):
    root = tmp_path / 'partial_runtime' / 'campaign'; sources = root / 'sources'; sources.mkdir(parents=True)
    cfg = tmp_path / 'fixture_configuration.json'; cfg.write_text('{}')
    retained = sources / Path(m.__file__).name; retained.write_bytes(Path(m.__file__).read_bytes())
    original = retained.read_bytes()
    monkeypatch.setattr(m.daily, 'environment_evidence', lambda: {'fixture': True})
    monkeypatch.setattr(m.subprocess, 'run', lambda *a, **k: SimpleNamespace(returncode=0))
    assert m.freeze(root, cfg, False, ['indices', '--execute']) == 0
    assert retained.read_bytes() == original and (root / 'source_freeze.json').exists()


def test_partial_freeze_changed_copy_is_never_overwritten(tmp_path, monkeypatch):
    root = tmp_path / 'partial_runtime' / 'campaign'; sources = root / 'sources'; sources.mkdir(parents=True)
    cfg = tmp_path / 'fixture_configuration.json'; cfg.write_text('{}')
    retained = sources / Path(m.__file__).name; retained.write_bytes(b'wrong source')
    with pytest.raises(ValueError, match='differs'): m.freeze(root, cfg, False, ['indices', '--execute'])
    assert retained.read_bytes() == b'wrong source' and not (root / 'source_freeze.json').exists()


def test_offline_replay_refuses_pending_accounting_without_writing(tmp_path, limits):
    b = make_budget(tmp_path, limits)
    event_request(b, task()['object_url']+'.idx'); b.record(2)
    previous = b.ledger.read_bytes()
    with pytest.raises(ValueError, match='unfinished'):
        m.Budget(b.ledger.parent, limits, m.Storage(b.ledger.parent, limits), 'replay', settle_abandoned=False)
    assert b.ledger.read_bytes() == previous


def test_resume_eta_uses_only_fresh_requests_and_withholds_tiny_sample(tmp_path, limits, capsys):
    b = make_budget(tmp_path, limits)
    started = datetime.fromtimestamp(datetime.now(timezone.utc).timestamp()-100, timezone.utc)
    b.new_requests = 19
    m.checkpoint(b.ledger.parent, 'indices', 45, 160000, b, started)
    assert read_json(b.ledger.parent/'progress.json')['estimated_seconds_remaining'] is None
    b.new_requests = 20
    m.checkpoint(b.ledger.parent, 'indices', 45, 160000, b, started)
    result = read_json(b.ledger.parent/'progress.json')
    assert result['estimated_seconds_remaining'] == pytest.approx(result['elapsed_seconds']*13600/20)
    assert result['estimated_seconds_remaining'] > 60000  # Cached progress cannot imply an instantaneous finish.
    m.checkpoint(b.ledger.parent, 'native', 50, 173600, b, started, status='complete')
    final = read_json(b.ledger.parent/'progress.json')
    assert final['status'] == 'complete' and final['estimated_seconds_remaining'] == 0
    capsys.readouterr()


@pytest.mark.parametrize('failure', ['retained', 'free'])
def test_large_csv_is_measured_before_any_new_table_is_written(tmp_path, limits, monkeypatch, failure):
    b = make_budget(tmp_path, limits); rows = [{'lineage': 'x'*2_000_000, 'value': 1.25}]
    if failure == 'retained': b.storage.bytes = limits['retained_bytes']-1_000_000
    else: monkeypatch.setattr(m.shutil, 'disk_usage', lambda _: SimpleNamespace(free=limits['minimum_free_bytes']+1_500_000))
    path = b.ledger.parent/'native_points.csv'
    with pytest.raises(ValueError, match='reserve|cap'): m.write_table(path, rows, b.storage)
    assert not path.exists()


def test_completed_csv_replay_compares_bytes_without_reserving_or_rewriting(tmp_path, limits, monkeypatch):
    b = make_budget(tmp_path, limits); rows = [{'value': .125, 'lineage': 'a'}]
    path = b.ledger.parent/'table.csv'; m.write_table(path, rows, b.storage)
    raw = path.read_bytes(); metadata = path.stat()
    monkeypatch.setattr(b.storage, 'guard', lambda *a: pytest.fail('Read-only table replay requested new storage'))
    m.write_table(path, [{'lineage': 'a', 'value': .125}], b.storage, require_existing=True)
    assert path.read_bytes() == raw and path.stat().st_mtime_ns == metadata.st_mtime_ns


def test_missing_csv_offline_replay_does_not_create_files_or_change_ledger(tmp_path, limits):
    b = make_budget(tmp_path, limits)
    event_request(b, task()['object_url']+'.idx')
    b.event({'event': 'request_error', 'request_id': 'one'}); b.release()
    before = {str(path): path.read_bytes() for path in b.ledger.parent.rglob('*') if path.is_file()}
    table = b.ledger.parent / 'daily_means.csv'
    with pytest.raises(ValueError, match='existing completed CSV'):
        m.write_table(table, [{'date':'2021-02-08','ppt_mm':2.0,'soil_m3_m3':.25}],
                      b.storage, require_existing=True)
    assert not table.exists()
    assert {str(path): path.read_bytes() for path in b.ledger.parent.rglob('*') if path.is_file()} == before


@pytest.fixture
def cost_plans(tmp_path, monkeypatch, limits):
    # Use a one-task stand-in per origin to isolate arithmetic/identity preflight;
    # the independent task-formula test above covers the real 3472-task recipe.
    dates = [r['date'] for r in json.loads((ROOT/'config/calibration_input_preparation_20261207.json').read_text())['origins']
             if r['date'] != '2021-01-23']
    monkeypatch.setattr(m.old, 'pilot_tasks', lambda origin: [task(origin)])
    cfg = {'_identity': {'bytes': 1, 'sha256': 'a'*64}, 'origins': [], '_inventories': {}, 'resource_limits': limits}
    records = []
    for index, origin in enumerate(dates):
        t = task(origin); inv = parent_inventory(t); invref = {'fixture_inventory': origin}
        cfg['origins'].append({'study_origin': origin, 'inventory': invref}); cfg['_inventories'][origin] = inv
        row = m.index_record(t, fixture_index(t['weather_issue_date'].replace('-', '')), inv)
        value = {'kind': 'gefs_origin_frozen_index_plan', 'study_origin': origin, 'inventory': invref,
                 'tasks': [row], 'selected_native_bytes': 30}
        path = tmp_path/f'origin_{index}.json'; path.write_text(json.dumps(value))
        records.append({'study_origin': origin, 'index_plan': m.identity(path), 'selected_native_bytes': 30})
    release = {'kind': 'gefs_remaining_origins_frozen_index_release', 'status': 'complete', 'origin_count': 50,
        'origins': records, 'native_object_tasks': 173600, 'selected_native_bytes': 1500,
        'source_body_bytes_charged': 100, 'configuration': cfg['_identity']}
    path = tmp_path/'index_release.json'; path.write_text(json.dumps(release))
    return cfg, tmp_path, release, path


def test_native_preflight_recomputes_all_measured_ranges_before_budget_decision(cost_plans):
    cfg, root, release, path = cost_plans
    actual, measured, binding = m.preflight_native(cfg, root)
    assert measured == 1500 and actual == release and binding == m.identity(path)
    cfg['resource_limits']['source_body_bytes'] = 1599
    with pytest.raises(ValueError, match='does not fit'): m.preflight_native(cfg, root)


@pytest.mark.parametrize('failure', ['total', 'per_object', 'plan_hash'])
def test_native_preflight_rejects_changed_cost_or_plan_identity(cost_plans, failure):
    cfg, root, release, path = cost_plans
    if failure == 'total':
        release['selected_native_bytes'] = 1; path.write_text(json.dumps(release))
    else:
        source = Path(release['origins'][0]['index_plan']['path']); row = read_json(source)
        row['tasks'][0]['selected_native_bytes'] = 1; source.write_text(json.dumps(row))
        if failure == 'per_object':
            release['origins'][0]['index_plan'] = m.identity(source); path.write_text(json.dumps(release))
    with pytest.raises(ValueError): m.preflight_native(cfg, root)
