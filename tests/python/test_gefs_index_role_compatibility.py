"""Strict role-text compatibility against the actual frozen scientific readers."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import socket
import sys
from types import SimpleNamespace

import pytest

SOURCE = Path(__file__).resolve().parents[2] / 'scripts/gefs_index_role_compatibility.py'
spec = importlib.util.spec_from_file_location('_role_compatibility_tests', SOURCE)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
META = BASE / 'common_input_release_20261209_r01/qualification_implementation_r01/rolling_gefs_metadata'


def bound_module(ref, name):
    path = Path(ref['path']); raw = path.read_bytes()
    assert len(raw) == ref['bytes'] and hashlib.sha256(raw).hexdigest() == ref['sha256']
    sys.path.insert(0, str(path.parent))
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        value = importlib.util.module_from_spec(spec); spec.loader.exec_module(value)
    finally:
        sys.path.pop(0)
    return value


@pytest.fixture(scope='module')
def readers():
    auth = json.loads((META / 'deferred_authorization.r03.json').read_bytes())
    return SimpleNamespace(worker=bound_module(auth['controller'], '_role_frozen_worker'),
        selector=bound_module(auth['selector_source'], '_role_frozen_selector'))


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket.socket, 'connect', lambda *a, **kw: pytest.fail('No HTTP permitted'))


def task(readers, role='provider_mean', issue='2020-09-24', lead=54):
    return readers.selector.source_task(issue, role, lead)


def raw_index(token='ens mean'):
    return ('1:0:d=2020092400:SOILW:0-0.1 m below ground:54 hour fcst:' + token + '\n'
        '2:100:d=2020092400:APCP:surface:48-54 hour acc fcst:' + token + '\n'
        '3:200:d=2020092400:TMP:surface:54 hour fcst:' + token + '\n').encode()


PARENT = dict(size=300, etag='"fixture"', last_modified='Thu, 24 Sep 2020 04:27:19 GMT')


@pytest.mark.parametrize('role,token', [('provider_mean', 'ens mean'),
    ('provider_mean', 'ENS=ens mean'), ('control', 'ENS=low-res ctl')])
def test_admitted_exact_tokens_preserve_all_scientific_rows_and_original_text(readers, role, token):
    item, raw = task(readers, role), raw_index(token)
    expected = readers.selector.selected_ranges(item, raw, PARENT)
    before = copy.deepcopy((item, raw, PARENT, expected))
    actual = m.validate_ranges(readers.worker, readers.selector, item, raw, PARENT)
    assert actual == expected and (item, raw, PARENT, expected) == before
    assert [r['raw'].rsplit(':', 1)[1] for r in actual] == [token, token]
    assert [(r['start'], r['end']) for r in actual] == [(0, 99), (100, 199)]


def test_old_mean_dialect_was_only_the_literal_frozen_role_failure(readers):
    item, raw = task(readers), raw_index()
    with pytest.raises(ValueError, match='ensemble role'):
        readers.worker.validate_ranges(readers.selector, item, raw, PARENT)
    assert m.validate_ranges(readers.worker, readers.selector, item, raw, PARENT)


@pytest.mark.parametrize('role,token', [('provider_mean', 'ENS=low-res ctl'),
    ('control', 'ens mean'), ('control', 'ENS=ens mean'), ('control', 'low-res ctl'),
    ('provider_mean', ''), ('provider_mean', 'ens mean '), ('provider_mean', 'ENS=ens mean '),
    ('provider_mean', 'fooENS=ens mean'), ('provider_mean', 'ens mean extra'),
    ('provider_mean', 'ENS=ens mean:ENS=ens mean'),
    ('provider_mean', 'ens mean:ENS=low-res ctl'), ('provider_mean', 'ENS=ENS=ens mean')])
def test_wrong_unaudited_empty_or_ambiguous_role_tokens_refuse(readers, role, token):
    with pytest.raises(ValueError):
        m.validate_ranges(readers.worker, readers.selector, task(readers, role), raw_index(token), PARENT)


def test_wrong_role_in_an_unselected_field_also_refuses(readers):
    raw = raw_index().replace(b'TMP:surface:54 hour fcst:ens mean', b'TMP:surface:54 hour fcst:ENS=low-res ctl')
    with pytest.raises(ValueError, match='terminal ensemble-role'):
        m.validate_ranges(readers.worker, readers.selector, task(readers), raw, PARENT)


@pytest.mark.parametrize('mutation', ['initialization', 'soil_level', 'soil_lead', 'precip_interval',
    'precip_level', 'missing_precip', 'duplicate_precip', 'duplicate_offset', 'parent_bound'])
def test_unchanged_scientific_checks_still_refuse(readers, mutation):
    raw, parent = raw_index(), dict(PARENT)
    if mutation == 'initialization': raw = raw.replace(b'd=2020092400', b'd=2020092500')
    elif mutation == 'soil_level': raw = raw.replace(b'0-0.1 m below ground', b'0.1-0.4 m below ground')
    elif mutation == 'soil_lead': raw = raw.replace(b'54 hour fcst:ens mean', b'60 hour fcst:ens mean', 1)
    elif mutation == 'precip_interval': raw = raw.replace(b'48-54 hour acc fcst', b'0-54 hour acc fcst')
    elif mutation == 'precip_level': raw = raw.replace(b'APCP:surface', b'APCP:500 mb')
    elif mutation == 'missing_precip': raw = raw.replace(b'APCP:surface', b'RH:surface')
    elif mutation == 'duplicate_precip': raw = raw.replace(b'TMP:surface', b'APCP:surface')
    elif mutation == 'duplicate_offset': raw = raw.replace(b'2:100:', b'2:0:')
    else: parent['size'] = 150
    with pytest.raises(ValueError):
        m.validate_ranges(readers.worker, readers.selector, task(readers), raw, parent)


@pytest.mark.parametrize('key,value', [('role', 'perturbed'), ('cycle_hour_utc', 12),
    ('cycle_hour_utc', False), ('lead_hours', True), ('variables', ['APCP']),
    ('url', 'https://other.example/geavg'), ('source_key', 'wrong'),
    ('weather_issue_date', '2020-09-25')])
def test_exact_task_parent_identity_cannot_be_relabeled(readers, key, value):
    item = task(readers); item[key] = value
    with pytest.raises(ValueError): m.role_signature(item, raw_index())


@pytest.mark.parametrize('raw', [b'', b'x' * (128 * 1024 + 1), 'text', b'\xff'])
def test_original_index_is_bounded_bytes_and_strict_utf8(readers, raw):
    with pytest.raises(ValueError): m.role_signature(task(readers), raw)


def test_original_selector_and_worker_are_called_without_mutation(readers):
    item, raw = task(readers), raw_index(); events = []
    def select(*args):
        assert args == (item, raw, PARENT); events.append('selector')
        return readers.selector.selected_ranges(*args)
    def validate(selector, *args):
        assert args == (item, raw, PARENT); events.append('worker')
        return readers.worker.validate_ranges(selector, *args)
    result = m.validate_ranges(SimpleNamespace(validate_ranges=validate),
        SimpleNamespace(selected_ranges=select), item, raw, PARENT)
    assert events == ['selector', 'worker']
    assert result[0]['raw'].endswith(':ens mean')


def test_worker_cannot_silently_modify_scientific_selection(readers):
    def altered(selector, item, raw, parent):
        rows = copy.deepcopy(selector.selected_ranges(item, raw, parent)); rows[0]['start'] += 1
        return rows
    with pytest.raises(ValueError, match='changed the selected scientific result'):
        m.validate_ranges(SimpleNamespace(validate_ranges=altered), readers.selector,
            task(readers), raw_index(), PARENT)


def test_retained_actual_failed_pilot_index_recovers_without_changed_bytes(readers):
    root = META / 'run=required_weather_pilot_r02'
    receipt = json.loads((root / 'receipt.json').read_bytes())
    assert receipt['new_attempts'] == 2 and receipt['status'] == 'HOLD'
    assert receipt['error']['message'] == 'Index ensemble role differs from exact parent'
    raw = next((root / 'indexes').glob('*.idx')).read_bytes()
    parent = dict(size=12931906, etag='"edb98e7fa79c214e2a1f7a9bc10b4fb6"',
        last_modified='Thu, 24 Sep 2020 04:27:19 GMT')
    selected = readers.selector.selected_ranges(task(readers), raw, parent)
    assert m.validate_ranges(readers.worker, readers.selector, task(readers), raw, parent) == selected
    assert [row['raw'].rsplit(':', 1)[-1] for row in selected] == ['ens mean', 'ens mean']


def test_all_cached_early_control_indexes_keep_frozen_result_exactly(readers):
    plan = json.loads((META / 'plan.r03.json').read_bytes()); checked = paired = 0
    for row in plan['tasks']:
        ref = row['index_payload']
        if ref is None: continue
        raw = Path(ref['path']).read_bytes()
        assert len(raw) == ref['bytes'] and hashlib.sha256(raw).hexdigest() == ref['sha256']
        assert m.role_signature(row['task'], raw)['role'] == 'control'
        if row['parent'] is not None:
            old = readers.worker.validate_ranges(readers.selector, row['task'], raw, row['parent'])
            assert m.validate_ranges(readers.worker, readers.selector, row['task'], raw, row['parent']) == old
            paired += 1
        else:
            # A text audit cannot invent the missing parent-size evidence.
            with pytest.raises(TypeError):
                m.validate_ranges(readers.worker, readers.selector, row['task'], raw, row['parent'])
        checked += 1
    assert checked == 16 and paired == 8


def test_retained_early_late_role_dialect_census_is_reproducible(readers):
    from collections import Counter
    plan = json.loads((META / 'plan.r03.json').read_bytes())
    catalogue = {row['index_payload']['path']: (row['task'], row['index_payload'])
        for row in plan['tasks'] if row['index_payload'] is not None}
    cache = BASE / 'gefs_mean_control_qualification_20261209_r01/cache'
    pattern = (r'https://noaa-gefs-pds.s3.amazonaws.com/gefs\.(\d{4})(\d{2})(\d{2})/'
        r'00/atmos/pgrb2ap5/(geavg|gec00)\.t00z\.pgrb2a\.0p50\.f(\d{3})\.idx')
    for path in cache.glob('*/responses/*.json'):
        response = json.loads(path.read_bytes()); url = response['request']['url']
        if not url.endswith('.idx'): continue
        match = re.fullmatch(pattern, url); assert match is not None
        year, month, day, stem, lead = match.groups()
        item = task(readers, 'provider_mean' if stem == 'geavg' else 'control',
            f'{year}-{month}-{day}', int(lead))
        ref = response['payload']; catalogue[ref['path']] = item, ref
    pilot = next((META / 'run=required_weather_pilot_r02/indexes').glob('*.idx'))
    raw = pilot.read_bytes()
    catalogue[str(pilot)] = task(readers), dict(path=str(pilot), bytes=len(raw),
        sha256=hashlib.sha256(raw).hexdigest())
    files = Counter(); lines = Counter(); dates = {'provider_mean': [], 'control': []}
    for item, ref in catalogue.values():
        raw = Path(ref['path']).read_bytes()
        assert len(raw) == ref['bytes'] and hashlib.sha256(raw).hexdigest() == ref['sha256']
        signature = m.role_signature(item, raw)
        assert len(signature['terminal_token_counts']) == 1
        token, count = next(iter(signature['terminal_token_counts'].items()))
        files[item['role'], token] += 1; lines[item['role'], token] += count
        dates[item['role']].append(item['weather_issue_date'])
    assert len(catalogue) == 47
    assert files == {('provider_mean', 'ens mean'): 28, ('control', 'ENS=low-res ctl'): 19}
    assert lines == {('provider_mean', 'ens mean'): 2380, ('control', 'ENS=low-res ctl'): 1615}
    assert all((min(values), max(values)) == ('2020-09-24', '2022-12-24') for values in dates.values())
