"""Offline finite-candidate guards and real reused accounting/cache behavior.

The original transport is never opened. Negative fixtures exercise scientific
identity, range and phase boundaries rather than duplicating arithmetic tests.
"""
from datetime import date, timedelta
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import socket
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import qualify_gefs_mean_control as m
import prepare_gefs_remaining_origins as shared


DAYS = ['2021-01-24', '2021-01-27', '2021-02-06', '2021-02-07',
        '2021-02-12', '2021-02-20']


@pytest.fixture(autouse=True)
def no_http(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('Finite-candidate unit checks must remain offline')
    class OfflineSocket:
        __init__ = forbidden
        connect = forbidden
        connect_ex = forbidden
    monkeypatch.setattr(socket, 'socket', OfflineSocket)


def daily_rows():
    rows = [{'date': (date(2021, 1, 24) + timedelta(days=i)).isoformat(), 'ppt_mm': '5'}
            for i in range(28)]
    for row in rows:
        if row['date'] == '2021-01-27':
            row['ppt_mm'] = '10'
        elif row['date'] == '2021-02-12':
            row['ppt_mm'] = '0'
    return rows


def sample_item():
    return m.task('2021-01-23', 'provider_mean', 54, 'pilot_parity', '2021-01-24')


def index_bytes(*, issue='2021012200', depth='0-0.1 m below ground', second_soil=False):
    text = (f'1:0:d={issue}:TMP:surface:54 hour fcst:ENS=ens mean\n'
            f'2:100:d={issue}:SOILW:{depth}:54 hour fcst:ENS=ens mean\n'
            f'3:200:d={issue}:WEASD:surface:54 hour fcst:ENS=ens mean\n'
            f'4:300:d={issue}:APCP:surface:48-54 hour acc fcst:ENS=ens mean\n'
            f'5:400:d={issue}:CSNOW:surface:48-54 hour ave fcst:ENS=ens mean\n')
    if second_soil:
        text += f'6:500:d={issue}:SOILW:{depth}:54 hour fcst:ENS=ens mean\n'
        text += f'7:600:d={issue}:TMP:surface:54 hour fcst:ENS=ens mean\n'
    return text.encode()


def objects(item=None, size=1000):
    item = sample_item() if item is None else item
    return {item['key']: {'size': size}}


def test_preselection_uses_preserved_forecast_weather_only():
    assert m.select_sample(daily_rows()) == DAYS
    tasks = m.selected_tasks(DAYS)
    assert len(tasks) == len({row['url'] for row in tasks}) == 30
    parity = [row for row in tasks if row['case'] == 'pilot_parity']
    assert len(parity) == 24 and {row['role'] for row in parity} == {'provider_mean'}
    assert {row['lead'] for row in parity if row['target_day'] == '2021-02-06'} == {366, 372, 378, 384}
    assert {row['lead'] for row in parity if row['target_day'] == '2021-02-07'} == {390, 396, 402, 408}
    assert {(row['role'], row['lead']) for row in tasks if row['case'] == 'quarantine_structure'} == {
        ('provider_mean', 588), ('control', 588)}
    assert all('gep15' not in row['url'] for row in tasks)


@pytest.mark.parametrize('mutation', ['missing', 'duplicate', 'different_extreme'])
def test_preselected_sample_cannot_be_reselected_or_incomplete(mutation):
    rows = daily_rows()
    if mutation == 'missing':
        rows.pop()
    elif mutation == 'duplicate':
        rows[-1]['date'] = rows[0]['date']
    else:
        rows[2]['ppt_mm'] = '20'
    with pytest.raises(ValueError):
        m.select_sample(rows)


@pytest.mark.parametrize('role,lead', [('member', 54), ('provider_mean', True),
                                     ('control', 53), ('control', 726)])
def test_exact_role_and_native_lead_allowlist(role, lead):
    with pytest.raises(ValueError):
        m.task('2021-01-23', role, lead, 'pilot_parity')


def test_index_ranges_select_exact_supported_depth_and_disjoint_bytes():
    row = m.index_ranges(index_bytes(), sample_item(), objects(), shared.legacy)
    assert row['selected_bytes'] == 200
    assert {(r['short_name'], r['start'], r['end']) for r in row['ranges']} == {
        ('SOILW', 100, 199), ('APCP', 300, 399)}


@pytest.mark.parametrize('change', ['url', 'key', 'role', 'issue'])
def test_changed_task_identity_is_refused_before_index_selection(change):
    item = sample_item()
    item[change] = {'url': item['url'].replace('amazonaws.com', 'example.org'),
                    'key': item['key'].replace('geavg', 'gec00'),
                    'role': 'control', 'issue': '2021-01-23'}[change]
    with pytest.raises(ValueError, match='identity changed'):
        m.index_ranges(index_bytes(), item, objects(item), shared.legacy)


@pytest.mark.parametrize('raw', [index_bytes(issue='2021012300'),
                               index_bytes(depth='0.1-0.4 m below ground'),
                               index_bytes(second_soil=True), b'not an index'])
def test_wrong_issue_depth_duplicate_field_or_malformed_index_refused(raw):
    with pytest.raises(ValueError):
        m.index_ranges(raw, sample_item(), objects(), shared.legacy)


def test_selected_range_cannot_extend_outside_actual_parent():
    with pytest.raises(ValueError, match='exceeds native parent'):
        m.index_ranges(index_bytes(), sample_item(), objects(size=350), shared.legacy)


@pytest.mark.parametrize('ranges,reason', [
    ([{'short_name': 'SOILW', 'start': 0, 'end': 2*1024**2},
      {'short_name': 'APCP', 'start': 3*1024**2, 'end': 3*1024**2+10}], '2 MiB'),
    ([{'short_name': 'SOILW', 'start': 100, 'end': 300},
      {'short_name': 'APCP', 'start': 200, 'end': 400}], 'overlap'),
    ([{'short_name': 'SOILW', 'start': True, 'end': 10},
      {'short_name': 'APCP', 'start': 20, 'end': 30}], 'native parent'),
])
def test_independent_range_guard_refuses_oversize_overlap_or_boolean_offset(ranges, reason):
    legacy = SimpleNamespace(parse_idx=shared.legacy.parse_idx,
                             select_ranges=lambda *args: ranges)
    with pytest.raises(ValueError, match=reason):
        m.index_ranges(index_bytes(), sample_item(), objects(size=10*1024**2), legacy)


def dump(path, value):
    path.write_text(json.dumps(value))
    return m.identity(path)


def manifest_fixture(root):
    ledger = root/'requests.jsonl'; ledger.write_text('')
    protected = root/'protected'; protected.write_text('unchanged')
    prefix = root/'old_ledger'; prefix.write_text('original-prefix\n')
    baseline = dump(root/'preservation.json', {'protected_immutable': [m.identity(protected)],
                                             'original_ledger_prefix': m.identity(prefix)})
    sources = []
    for index in range(2):
        original = root/f'original{index}.py'; original.write_text('source')
        frozen = root/f'frozen{index}.py'; frozen.write_text('source')
        sources.append({'original': m.identity(original), 'frozen': m.identity(frozen)})
    references = {}
    for name in ('receipt.json', 'native_points.csv', 'daily_means.csv'):
        references[name] = dump(root/name, {'fixture': name})
    inv = dump(root/'inventory.json', {'fixture': 'inventory'})
    page = dump(root/'page.json', {'fixture': 'raw listing'})
    value = {'kind': 'gefs_mean_control_finite_manifest', 'limits': dict(m.LIMITS),
             'sample_days': DAYS, 'tasks': m.selected_tasks(DAYS), 'sources': sources,
             'reference': references, 'catalogue': dump(root/'catalogue.json', {}),
             'original_transport_binding': dump(root/'transport_binding.json', {}),
             'preservation': baseline,
             'inventories': {origin: {'inventory': inv, 'raw_xml_pages': [page]}
                             for origin in ('2021-01-23', '2021-10-05', '2022-12-25')},
             'expected_indexes': 30, 'expected_new_native_fields': 60,
             'source_adopted': False, 'original_contract_changed': False, 'model_fits_started': 0}
    dump(root/'manifest.json', value)
    return value


def test_bound_preflight_allows_ledger_append_without_changing_old_prefix(tmp_path, monkeypatch):
    manifest_fixture(tmp_path)
    monkeypatch.setattr(m, 'RUNTIME', tmp_path); monkeypatch.setattr(m, 'guard', lambda: None)
    with (tmp_path/'old_ledger').open('a') as handle:
        handle.write('new-campaign-record\n')
    assert m.verify()['source_adopted'] is False


@pytest.mark.parametrize('change', ['reference', 'original_source', 'frozen_source', 'old_prefix',
                                  'lost_candidate_ledger', 'adoption', 'contract', 'model_fit',
                                  'sample_days', 'inventory_origins', 'expected_indexes', 'expected_fields'])
def test_bound_preflight_rejects_changed_evidence_or_scope(tmp_path, monkeypatch, change):
    value = manifest_fixture(tmp_path)
    monkeypatch.setattr(m, 'RUNTIME', tmp_path); monkeypatch.setattr(m, 'guard', lambda: None)
    if change == 'reference':
        Path(value['reference']['native_points.csv']['path']).write_text('corrupt')
    elif change in ('original_source', 'frozen_source'):
        Path(value['sources'][0]['original' if change == 'original_source' else 'frozen']['path']).write_text('changed')
    elif change == 'old_prefix':
        (tmp_path/'old_ledger').write_text('modified-prefix\n')
    elif change == 'lost_candidate_ledger':
        (tmp_path/'requests.jsonl').unlink()
    elif change in ('adoption', 'contract', 'model_fit'):
        key = {'adoption': 'source_adopted', 'contract': 'original_contract_changed', 'model_fit': 'model_fits_started'}[change]
        value[key] = True if change != 'model_fit' else 1
        dump(tmp_path/'manifest.json', value)
    else:
        if change == 'sample_days':
            value['sample_days'] = DAYS[::-1]
            value['tasks'] = m.selected_tasks(value['sample_days'])
        elif change == 'inventory_origins':
            value['inventories']['2021-01-24'] = value['inventories'].pop('2021-01-23')
        else:
            value['expected_indexes' if change == 'expected_indexes' else 'expected_new_native_fields'] -= 1
        dump(tmp_path/'manifest.json', value)
    with pytest.raises(ValueError):
        m.verify()


def test_actual_reused_budget_retains_interrupted_charge_across_processes(tmp_path):
    url = sample_item()['url']+'.idx'
    events = [{'event': 'request', 'request_id': 'interrupted', 'url': url,
               'byte_start': None, 'byte_end': None, 'reserved_bytes': 10},
              {'event': 'body_charge', 'request_id': 'interrupted', 'read_bytes': 4}]
    (tmp_path/'requests.jsonl').write_text(''.join(json.dumps(row)+'\n' for row in events))
    def restore():
        return shared.Budget(tmp_path, m.LIMITS, shared.Storage(tmp_path, m.LIMITS), 'indices', 60)
    first = restore(); after = m.identity(tmp_path/'requests.jsonl'); second = restore()
    assert (first.bytes, first.observed_bytes, first.uncertain_bytes, first.request_attempts) == (10, 4, 6, 1)
    assert (second.bytes, second.observed_bytes, second.uncertain_bytes, second.request_attempts) == (10, 4, 6, 1)
    assert second.new_requests == 0 and not second.pending and not second.reservations
    assert m.identity(tmp_path/'requests.jsonl') == after


def index_plan_fixture(root):
    manifest = manifest_fixture(root)
    parents = []
    for index, item in enumerate(manifest['tasks']):
        raw = index_bytes(issue=item['issue'].replace('-', '')+'00')
        manifest['inventories'][item['origin']].setdefault('objects', {})[item['key']] = {'size': 1000}
        row = m.index_ranges(raw, item, manifest['inventories'][item['origin']]['objects'], shared.legacy)
        retained = root/f'index{index}.idx'; retained.write_bytes(raw)
        row['retained_index'] = m.identity(retained); parents.append(row)
    dump(root/'manifest.json', manifest)
    plan = {'kind': 'gefs_mean_control_indices', 'parents': parents,
            'selected_native_bytes': sum(row['selected_bytes'] for row in parents)}
    receipt = {'kind': 'gefs_mean_control_acquisition_receipt', 'phase': 'indices', 'status': 'complete',
               'manifest': m.identity(root/'manifest.json'), 'source': m.identity(m.__file__),
               'ledger': m.identity(root/'requests.jsonl'), 'index_plan': dump(root/'indices_plan.json', plan),
               'counters': {'bytes': 0}, 'source_adopted': False, 'model_fits_started': 0}
    return manifest, plan, receipt


def test_native_preflight_recomputes_all_thirty_cached_range_plans(tmp_path, monkeypatch):
    manifest, plan, receipt = index_plan_fixture(tmp_path)
    monkeypatch.setattr(m, 'RUNTIME', tmp_path)
    assert m.validate_index_plan(manifest, receipt, shared.legacy) == plan
    assert plan['selected_native_bytes'] == 6000


@pytest.mark.parametrize('change', ['wrong_manifest', 'wrong_source', 'changed_ledger', 'corrupt_index',
                                  'missing_task', 'reordered_tasks', 'changed_range', 'changed_sum',
                                  'remaining_body_cap'])
def test_native_preflight_refuses_incomplete_unbound_or_overbudget_plan(tmp_path, monkeypatch, change):
    manifest, plan, receipt = index_plan_fixture(tmp_path)
    monkeypatch.setattr(m, 'RUNTIME', tmp_path)
    if change == 'wrong_manifest':
        receipt['manifest'] = receipt['source']
    elif change == 'wrong_source':
        receipt['source'] = receipt['manifest']
    elif change == 'changed_ledger':
        (tmp_path/'requests.jsonl').write_text('new unreviewed record\n')
    elif change == 'corrupt_index':
        Path(plan['parents'][0]['retained_index']['path']).write_text('corrupt')
    elif change == 'remaining_body_cap':
        receipt['counters']['bytes'] = m.LIMITS['source_body_bytes'] - plan['selected_native_bytes'] + 1
    else:
        if change == 'missing_task':
            plan['parents'].pop()
        elif change == 'reordered_tasks':
            plan['parents'][0], plan['parents'][1] = plan['parents'][1], plan['parents'][0]
        elif change == 'changed_range':
            plan['parents'][0]['ranges'][0]['end'] += 1
        else:
            plan['selected_native_bytes'] += 1
        receipt['index_plan'] = dump(tmp_path/'indices_plan.json', plan)
    with pytest.raises(ValueError):
        m.validate_index_plan(manifest, receipt, shared.legacy)


def test_authorization_binds_initial_ledger_and_closed_index_receipt(tmp_path, monkeypatch):
    manifest_fixture(tmp_path); dump(tmp_path/'indices_receipt.json', {'fixture': 'complete receipt'})
    monkeypatch.setattr(m, 'RUNTIME', tmp_path)
    common = {'root_review_approved': True, 'manifest': m.identity(tmp_path/'manifest.json'),
              'source': m.identity(m.__file__), 'maximum_lifetime_body_bytes': m.LIMITS['source_body_bytes']}
    dump(tmp_path/'indices_authorization.json', {**common, 'phase': 'indices',
                                               'ledger_before': m.identity(tmp_path/'requests.jsonl')})
    dump(tmp_path/'native_authorization.json', {**common, 'phase': 'native',
                                              'indices_receipt': m.identity(tmp_path/'indices_receipt.json')})
    m.auth('indices'); m.auth('native')
    (tmp_path/'requests.jsonl').write_text('changed ledger\n')
    with pytest.raises(ValueError, match='ledger changed'):
        m.auth('indices')
    dump(tmp_path/'indices_receipt.json', {'fixture': 'changed complete receipt'})
    with pytest.raises(ValueError, match='receipt changed'):
        m.auth('native')


def test_actual_reused_budget_caps_and_index_only_phase_refuse_before_wire(tmp_path):
    (tmp_path/'requests.jsonl').write_text('')
    limits = {**m.LIMITS, 'source_body_bytes': 10, 'maximum_total_attempts': 1}
    budget = shared.Budget(tmp_path, limits, shared.Storage(tmp_path, limits), 'indices', 60)
    with pytest.raises(ValueError, match='Index phase'):
        budget.before_request(sample_item()['url'], 0, 9)
    with pytest.raises(RuntimeError, match='budget'):
        budget.reserve(11)
    budget.before_request(sample_item()['url']+'.idx')
    budget.event({'event': 'request', 'request_id': 'one', 'url': sample_item()['url']+'.idx',
                  'byte_start': None, 'byte_end': None, 'reserved_bytes': 0})
    budget.event({'event': 'request_error', 'request_id': 'one'})
    with pytest.raises(ValueError, match='Total request'):
        budget.before_request(sample_item()['url']+'.idx')
    assert budget.request_attempts == 1


def cache_fixture(root):
    url = sample_item()['url']; raw = b'GRIB-fixture-7777'; start, end = 100, 116
    end = start+len(raw)-1
    expected = {'size': 1000, 'etag': '"object-fixture"', 'last_modified': '2021-01-22T04:00:00Z'}
    headers = {'etag': expected['etag'], 'last_modified': 'Fri, 22 Jan 2021 04:00:00 GMT',
               'content_range': f'bytes {start}-{end}/1000'}
    (root/'responses').mkdir(); path = root/'piece.grib'; path.write_bytes(raw)
    key = hashlib.sha256(json.dumps([url, start, end]).encode()).hexdigest()
    entry = {'request': {'url': url, 'byte_start': start, 'byte_end': end},
             'archive_object': expected, 'payload': m.identity(path), 'headers': headers}
    receipt = root/'responses'/(key+'.json'); dump(receipt, entry)
    return url, start, end, expected, raw, entry, receipt


def test_exact_cache_replay_refuses_all_network_and_uses_no_fresh_allowance(tmp_path, monkeypatch):
    url, start, end, expected, raw, _, _ = cache_fixture(tmp_path)
    budget = SimpleNamespace(before_request=Mock(side_effect=AssertionError('Cache cannot grant a new attempt')))
    monkeypatch.setattr(shared.daily, 'fetch_exact', Mock(side_effect=AssertionError('Offline replay')))
    assert shared.old.cached_response(url, budget, tmp_path, expected, start=start, end=end)[0] == raw
    budget.before_request.assert_not_called()


@pytest.mark.parametrize('change', ['archive_etag', 'cached_etag', 'content_range', 'payload'])
def test_cache_replay_rejects_provider_identity_range_or_payload_changes(tmp_path, change):
    url, start, end, expected, _, entry, receipt = cache_fixture(tmp_path)
    if change == 'archive_etag':
        expected = {**expected, 'etag': '"another-edition"'}
    elif change == 'cached_etag':
        entry['headers']['etag'] = '"another-edition"'; dump(receipt, entry)
    elif change == 'content_range':
        entry['headers']['content_range'] = f'bytes {start}-{end}/2000'; dump(receipt, entry)
    else:
        Path(entry['payload']['path']).write_bytes(b'corrupt')
    with pytest.raises(ValueError):
        shared.old.cached_response(url, None, tmp_path, expected, start=start, end=end)


def test_no_acquisition_for_unrecognized_phase_or_incomplete_index_receipt(tmp_path, monkeypatch):
    monkeypatch.setattr(m, 'RUNTIME', tmp_path)
    monkeypatch.setattr(m, 'verify', lambda **kwargs: {})
    monkeypatch.setattr(m, 'auth', lambda phase: None)
    forbidden = Mock(side_effect=AssertionError('Preflight must precede transport loading'))
    monkeypatch.setattr(m, 'load_original', forbidden)
    for phase in ('replay', 'analyze', 'full_history', 'native_member'):
        with pytest.raises(ValueError):
            m.acquire(phase)
    forbidden.assert_not_called()
    monkeypatch.setattr(m, 'load_original', lambda: (SimpleNamespace(legacy=shared.legacy), None))
    dump(tmp_path/'indices_receipt.json', {'status': 'failed'})
    with pytest.raises(ValueError, match='Complete matching frozen index'):
        m.acquire('native')
    assert not (tmp_path/'native_started.json').exists()


def test_failed_index_attempt_retains_accounting_and_cannot_automatically_restart(tmp_path, monkeypatch):
    (tmp_path/'requests.jsonl').write_text(''); dump(tmp_path/'manifest.json', {'fixture': True})
    item = sample_item()
    manifest = {'tasks': [item], 'inventories': {item['origin']: {'objects': {
        item['key']+'.idx': {'size': 7}, item['key']: {'size': 1000}}}}}
    monkeypatch.setattr(m, 'RUNTIME', tmp_path)
    monkeypatch.setattr(m, 'guard', lambda *args: None)
    monkeypatch.setattr(m, 'verify', lambda **kwargs: manifest)
    monkeypatch.setattr(m, 'auth', lambda phase: None)
    def fail(url, budget, *args, **kwargs):
        budget.before_request(url); budget.reserve(7); budget.local.request_id = 'bounded-failure'
        budget.event({'event': 'request', 'request_id': 'bounded-failure', 'url': url,
                      'byte_start': None, 'byte_end': None, 'reserved_bytes': 7})
        budget.record(3); budget.charge_uncertain_remaining()
        budget.event({'event': 'request_error', 'request_id': 'bounded-failure'})
        budget.release()
        raise ValueError('fixture transport failed after partial read')
    opener = SimpleNamespace(close=lambda: None)
    module = SimpleNamespace(Storage=shared.Storage, Budget=shared.Budget, payload=fail,
        pooled=SimpleNamespace(PooledOpener=object), metadata=SimpleNamespace(open_metadata=None),
        legacy=shared.legacy)
    core = SimpleNamespace(FreshOpener=lambda **kwargs: opener,
                           RecoveryPayload=lambda **kwargs: kwargs['original'])
    @contextmanager
    def offline_transport(*args, **kwargs):
        yield fail
    monkeypatch.setitem(sys.modules, 'gefs_mean_control_transport', SimpleNamespace(transport=offline_transport))
    monkeypatch.setattr(m, 'load_original', lambda: (module, core))
    receipt = m.acquire('indices')
    assert receipt['status'] == 'failed' and receipt['index_plan'] is None
    assert receipt['counters'] == {'bytes': 7, 'observed_bytes': 3, 'uncertain_bytes': 4,
                                   'request_attempts': 1, 'new_requests': 1, 'index_bytes': 7}
    assert receipt['source_adopted'] is False and receipt['model_fits_started'] == 0
    before = m.identity(tmp_path/'requests.jsonl')
    with pytest.raises(FileExistsError):
        m.acquire('indices')
    assert m.identity(tmp_path/'requests.jsonl') == before


@pytest.mark.parametrize('change', ['kind', 'missing', 'order', 'task_url'])
def test_offline_analysis_requires_exact_native_product_and_task_calendar(tmp_path, monkeypatch, change):
    manifest = manifest_fixture(tmp_path)
    fields = [{'task': item, 'variable': variable}
              for item in manifest['tasks'] for variable in ('SOILW', 'APCP')]
    native = {'kind': 'gefs_mean_control_native', 'fields': fields}
    if change == 'kind':
        native['kind'] = 'complete_model_input_release'
    elif change == 'missing':
        fields.pop()
    elif change == 'order':
        fields[0], fields[1] = fields[1], fields[0]
    else:
        # Copy the task so the manifest remains untouched.
        fields[0]['task'] = {**fields[0]['task'], 'url': 'https://example.org/other.grib'}
    receipt = {'status': 'complete', 'phase': 'native', 'manifest': m.identity(tmp_path/'manifest.json'),
               'source': m.identity(m.__file__), 'ledger': m.identity(tmp_path/'requests.jsonl'),
               'index_plan': dump(tmp_path/'native_plan.json', native)}
    dump(tmp_path/'native_receipt.json', receipt)
    monkeypatch.setattr(m, 'RUNTIME', tmp_path)
    monkeypatch.setattr(m, 'verify', lambda **kwargs: manifest)
    forbidden = Mock(side_effect=AssertionError('No decoder before artifact preflight'))
    monkeypatch.setattr(m, 'load_original', forbidden)
    with pytest.raises(ValueError, match='60 exact ordered'):
        m.analyze(replay=True)
    forbidden.assert_not_called()


def test_analysis_network_refusal_is_scoped_and_restored_even_on_error(monkeypatch):
    original = (socket.socket.connect, socket.socket.connect_ex, socket.create_connection, socket.getaddrinfo)
    def accidental_network(*, replay):
        assert replay is True
        socket.create_connection(('example.org', 443))
    monkeypatch.setattr(m, '_analyze', accidental_network)
    with pytest.raises(RuntimeError, match='analysis is offline'):
        m.analyze(replay=True)
    assert (socket.socket.connect, socket.socket.connect_ex, socket.create_connection, socket.getaddrinfo) == original


def test_hard_retention_guard_refuses_file_creation_before_exceeding_allowance(tmp_path, monkeypatch):
    monkeypatch.setattr(m, 'RUNTIME', tmp_path)
    monkeypatch.setattr(m, 'LIMITS', {**m.LIMITS, 'retained_bytes': 16})
    monkeypatch.setattr(m.shutil, 'disk_usage', lambda path: SimpleNamespace(free=100*1024**3))
    with pytest.raises(ValueError, match='retention allowance'):
        m.write(tmp_path/'too_large.json', {'payload': 'x'*100})
    assert not list(tmp_path.iterdir())


def test_joint_space_guard_reserves_full_candidate_retention_and_old_campaign(tmp_path, monkeypatch):
    monkeypatch.setattr(m, 'RUNTIME', tmp_path)
    fixed = 40*1024**3 + m.LIMITS['retained_bytes'] + m.LIMITS['minimum_free_bytes']
    monkeypatch.setattr(m.shutil, 'disk_usage', lambda path: SimpleNamespace(free=fixed))
    m.guard(1)  # The full candidate allowance already reserves this byte.
    monkeypatch.setattr(m.shutil, 'disk_usage', lambda path: SimpleNamespace(free=fixed-1))
    with pytest.raises(ValueError, match='reservation'):
        m.guard()


def test_default_command_is_offline_and_does_not_adopt_source(capsys):
    assert m.main([]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report['network_requests'] == 0 and report['source_adopted'] is False
