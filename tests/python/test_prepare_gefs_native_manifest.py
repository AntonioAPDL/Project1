"""Offline checks for cache reuse, exact source identity and no retry aliases."""
from collections import Counter
import importlib.util
import json
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[2]/'scripts/prepare_gefs_native_manifest.py'
spec = importlib.util.spec_from_file_location('native_manifest_tests', SOURCE)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def task(role='control'):
    stem = 'gec00' if role == 'control' else 'geavg'
    key = 'gefs.20200924/00/atmos/pgrb2ap5/'+stem+'.t00z.pgrb2a.0p50.f054'
    return dict(role=role, cycle_hour_utc=0, lead_hours=54, weather_issue_date='2020-09-24',
                source_key=key, url=m.BASE_URL+key, variables=['SOILW', 'APCP'])


def raw_index(role='control'):
    marker = 'ENS=low-res ctl' if role == 'control' else 'ens mean'
    return ('1:0:d=2020092400:TMP:surface:54 hour fcst:'+marker+'\n'
            '2:10:d=2020092400:SOILW:0-0.1 m below ground:54 hour fcst:'+marker+'\n'
            '3:20:d=2020092400:TMP:2 m above ground:54 hour fcst:'+marker+'\n'
            '4:30:d=2020092400:APCP:surface:48-54 hour acc fcst:'+marker+'\n').encode()


@pytest.mark.parametrize('role', ['control', 'provider_mean'])
def test_literal_ranges_use_next_message_and_final_parent_boundary(role):
    selected = m.reconstruct_ranges(raw_index(role), task(role), dict(size=40))
    assert [(r['short_name'], r['start'], r['end']) for r in selected] == [('SOILW', 10, 19), ('APCP', 30, 39)]


@pytest.mark.parametrize('old,new', [
    (b'3:20:', b'4:20:'),
    (b'3:20:', b'3:10:'),
    (b'd=2020092400', b'd=2020092500'),
    (b'ENS=low-res ctl', b'ENS=ens mean'),
    (b'48-54 hour acc fcst', b'0-54 hour acc fcst'),
    (b'0-0.1 m below ground', b'0.1-0.4 m below ground'),
    (b'1:0:', b'1:1:'),
])
def test_malformed_or_wrong_physical_inventory_cannot_supply_ranges(old, new):
    with pytest.raises(m.Hold):
        m.reconstruct_ranges(raw_index().replace(old, new), task(), dict(size=40))


@pytest.mark.parametrize('size', [0, 30, True])
def test_native_parent_bounds_are_strict(size):
    with pytest.raises(m.Hold):
        m.reconstruct_ranges(raw_index(), task(), dict(size=size))


@pytest.mark.parametrize('change', [
    {'url': 'https://foreign.test/parent'}, {'cycle_hour_utc': 12}, {'role': 'perturbed_member'},
    {'lead_hours': 55}, {'lead_hours': True}, {'weather_issue_date': '2020-09-25'},
    {'variables': ['APCP']}, {'source_key': 'another'},
])
def test_task_mutation_refused(change):
    item = task(); item.update(change)
    with pytest.raises(m.Hold):
        m.validate_task(item, '2020-09-26')


def cache_fixture(tmp_path):
    payload = tmp_path/'field.grib'; payload.write_bytes(b'0123456789')
    bridge = tmp_path/'bridge.json'; bridge.write_text('{}')
    source = tmp_path/'native.json'; source.write_text('{}')
    index = tmp_path/'index'; index.write_bytes(raw_index())
    parent = dict(size=40, etag='"generation"', last_modified='Thu, 24 Sep 2020 04:27:05 GMT')
    selected = m.reconstruct_ranges(raw_index(), task(), parent)[0]
    ref = m.identity(payload); idx_ref = m.identity(index)
    cache = dict(payload=ref, bytes=10, variable='SOILW', cache='fixture', bridge_assessment=m.identity(bridge))
    row = dict(retained_message_path=ref['path'], message_sha256=ref['sha256'], message_bytes=10,
               byte_start=10, byte_end=19, index_line=selected['raw'], index_sha256=idx_ref['sha256'],
               object_size=40, etag=parent['etag'], last_modified=parent['last_modified'],
               weather_issue_date='2020-09-24', lead_hours=54, cycle_hour_utc=0, member=0,
               value=.4, selected_cell_lat=37., selected_cell_lon_0_360=238.,
               start_step_hours=54, end_step_hours=54)
    row['_retained_transport_proof'] = dict(parent=parent.copy(), completion_sha256=ref['sha256'])
    decoded = dict(value=.4, message_sha256=ref['sha256'], message_bytes=10,
                   cell=dict(lat=37., lon=238.), start_step_hours=54, end_step_hours=54)
    provenance = {(task()['url'], 'SOILW'): (row, m.identity(source))}
    def decoder(raw, **kwargs):
        assert raw == b'0123456789'
        assert kwargs == dict(role='control', variable='SOILW', issue_date='2020-09-24', lead_hours=54)
        return decoded
    return cache, selected, parent, idx_ref, row, decoded, provenance, decoder


def test_cache_credit_requires_fresh_decode_and_exact_generation(tmp_path):
    cache, selected, parent, idx, row, decoded, provenance, decoder = cache_fixture(tmp_path)
    result = m.qualify_cache(cache, task(), selected, parent, idx, provenance, decoder)
    assert result['physical_hash_verified'] and result['parent_generation_verified']
    assert result['exact_range_verified'] and result['native_metadata_qualified']
    assert result['fixed_spatial_operator_verified'] and result['decoded']['value'] == .4


@pytest.mark.parametrize('field,value', [
    ('etag', '"changed"'), ('object_size', 41), ('byte_start', 11),
    ('byte_end', 20), ('index_sha256', 'wrong'), ('index_line', 'wrong'),
    ('weather_issue_date', '2020-09-25'), ('lead_hours', 60), ('member', 1),
    ('selected_cell_lat', 36.5), ('value', .5), ('start_step_hours', 48),
    ('message_sha256', 'wrong'), ('retained_message_path', '/other'),
])
def test_cache_provenance_mutations_never_receive_credit(tmp_path, field, value):
    cache, selected, parent, idx, row, decoded, provenance, decoder = cache_fixture(tmp_path)
    row[field] = value
    with pytest.raises(m.Hold):
        m.qualify_cache(cache, task(), selected, parent, idx, provenance, decoder)


def test_changed_retained_bytes_refused_before_decoder(tmp_path):
    cache, selected, parent, idx, row, decoded, provenance, decoder = cache_fixture(tmp_path)
    Path(cache['payload']['path']).write_bytes(b'abcdefghij')
    with pytest.raises(m.Hold, match='changed'):
        m.qualify_cache(cache, task(), selected, parent, idx, provenance,
                        lambda *a, **k: pytest.fail('Decoder cannot accept changed bytes'))


def test_decoder_failure_is_not_turned_into_cache_miss(tmp_path):
    cache, selected, parent, idx, row, decoded, provenance, decoder = cache_fixture(tmp_path)
    def broken(*args, **kwargs):
        raise ValueError('missing fixed point')
    with pytest.raises(ValueError, match='missing fixed point'):
        m.qualify_cache(cache, task(), selected, parent, idx, provenance, broken)


def test_native_request_identity_is_generation_independent_but_range_specific():
    a = dict(start=10, end=19, short_name='SOILW')
    b = dict(start=11, end=19, short_name='SOILW')
    assert m.field_id(task()['url'], a) != m.field_id(task()['url'], b)
    assert len(m.field_id(task()['url'], a)) == 64


def test_spent_missing_tuple_is_not_renamed_to_new_allowance():
    field = dict(url=task()['url'], range=dict(start=10, end=19), cache=None)
    key = json.dumps(['GET', field['url'], 10, 19], separators=(',', ':'))
    with pytest.raises(m.Hold, match='already attempted'):
        m.annotate_lifetime_attempts([field], Counter({key: 1}))


def test_cache_retains_actual_old_attempts_while_missing_requires_zero():
    a = dict(url=task()['url'], range=dict(start=10, end=19), cache={})
    b = dict(url=task()['url'], range=dict(start=30, end=39), cache=None)
    key = json.dumps(['GET', a['url'], 10, 19], separators=(',', ':'))
    result = m.annotate_lifetime_attempts([a, b], Counter({key: 2}))
    assert result == dict(exact_native_attempts=2, missing_fields_with_ancestral_attempts=0,
                          cached_fields_with_ancestral_attempts=1)
    assert a['ancestral_exact_GET_attempts'] == 2 and b['ancestral_exact_GET_attempts'] == 0


def test_immutable_output_and_nonfinite_values_refused(tmp_path):
    path = tmp_path/'manifest.json'
    m.write_immutable(path, dict(status='PASS'))
    with pytest.raises(FileExistsError):
        m.write_immutable(path, dict(status='PASS'))
    with pytest.raises(ValueError):
        m.write_immutable(tmp_path/'other', dict(value=float('nan')))


def test_bound_symlink_refused(tmp_path):
    source = tmp_path/'source'; source.write_bytes(b'body')
    link = tmp_path/'link'; link.symlink_to(source)
    with pytest.raises(m.Hold, match='nonsymlink'):
        m.identity(link)


def transport_ledger(**changes):
    key = (task()['url'], 10, 19)
    headers = {'Content-Range': 'bytes 10-19/40', 'Content-Length': '10', 'Content-Encoding': None,
               'ETag': '"generation"', 'Last-Modified': 'stamp'}
    headers.update(changes)
    events = [dict(event='request', request_id='r', url=key[0], byte_start=10, byte_end=19),
              dict(event='response_headers', request_id='r', status=206, headers=headers),
              dict(event='request_complete', request_id='r', response_body_bytes=10, sha256='hash')]
    return key, b''.join((json.dumps(x)+'\n').encode() for x in events)


def test_old_http_content_range_recovers_missing_parent_size():
    key, raw = transport_ledger()
    result = m.cached_transport_proofs(raw, {key})
    assert result[key]['parent'] == dict(size=40, etag='"generation"', last_modified='stamp')
    assert result[key]['settled_body_bytes'] == 10


@pytest.mark.parametrize('changes', [
    {'Content-Range': 'bytes 11-20/40'}, {'Content-Range': 'bytes 10-19/*'},
    {'Content-Length': '11'}, {'Content-Encoding': 'gzip'},
])
def test_cached_http_generation_or_wire_bounds_must_match(changes):
    key, raw = transport_ledger(**changes)
    with pytest.raises(m.Hold):
        m.cached_transport_proofs(raw, {key})


def test_unsettled_cache_response_receives_no_credit():
    key, raw = transport_ledger()
    raw = b'\n'.join(raw.splitlines()[:-1])+b'\n'
    with pytest.raises(m.Hold, match='settled'):
        m.cached_transport_proofs(raw, {key})
