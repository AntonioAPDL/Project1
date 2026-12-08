"""An in-band indicator permits only the exact first native message."""
import importlib.util
import hashlib
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import prepare_cfs_native_probes as m


def indicator(size=100):
    return b'GRIB\x00\x00\x00\x02' + size.to_bytes(8, 'big')


def test_indicator_uses_unsigned_native_length():
    assert m.indicator_length(indicator(199), 2000) == 199


@pytest.mark.parametrize('raw,parent', [(b'not GRIB at all!!', 100),
    (indicator()[:-1], 1000), (indicator().replace(b'\x02', b'\x01', 1), 1000),
    (indicator(19), 1000), (indicator(1001), 1000),
    (indicator(4 * 1024**2 + 1), 10_000_000), (indicator(2**63), 2**64)])
def test_invalid_indicator_or_unbounded_message_is_not_scanned_or_repaired(raw, parent):
    with pytest.raises(ValueError):
        m.indicator_length(raw, parent)


def records(tmp_path):
    rows = []
    for family, variable in sorted(m.REQUIRED_ROLES):
        path = tmp_path / (family + variable + '.response')
        raw = indicator()
        path.write_bytes(raw)
        rows.append({'id': f'cfs_{family}_{variable}_native_indicator', 'complete': True,
            'status': 206, 'url': f'https://tds.gdex.ucar.edu/{family}/{variable}.grb2',
            'body_path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'headers': {'Content-Range': 'bytes 0-15/10000', 'ETag': '"version-one"'},
            'task': {'family': family, 'variable_hint': variable, 'expected_total_bytes': 10000,
                     'url': f'https://tds.gdex.ucar.edu/{family}/{variable}.grb2',
                     'method': 'GET', 'category': 'metadata', 'metadata_only': True,
                     'expected_status': 206, 'max_body_bytes': 16, 'headers': {'Range': 'bytes=0-15'}}})
    return rows


def emit(tmp_path, rows):
    path = tmp_path / 'receipt.json'
    path.write_text(json.dumps({'records': rows}))
    return path


def test_exact_four_field_manifest_uses_native_lengths_and_version_guards(tmp_path):
    result = m.field_manifest(emit(tmp_path, records(tmp_path)))
    assert result['total_reserved_body_bytes'] == 400
    assert result['source_recipe_adopted'] is result['sample_days_qualified'] is False
    for task in result['tasks']:
        assert task['headers'] == {'Range': 'bytes=0-99', 'If-Match': '"version-one"'}
        assert task['expected_total_bytes'] == 10000


@pytest.mark.parametrize('fault', ['missing', 'changed', 'wrong_range', 'no_version', 'duplicate', 'failed',
                                'wrong_task', 'wrong_url', 'wrong_category'])
def test_native_field_dependencies_are_not_forged_or_filled(tmp_path, fault):
    rows = records(tmp_path)
    if fault == 'missing': rows.pop()
    elif fault == 'changed': Path(rows[0]['body_path']).write_bytes(indicator(101))
    elif fault == 'wrong_range': rows[0]['headers']['Content-Range'] = 'bytes 0-15/9999'
    elif fault == 'no_version': rows[0]['headers'].pop('ETag')
    elif fault == 'duplicate': rows[0] = rows[1]
    elif fault == 'failed': rows[0]['complete'] = False
    elif fault == 'wrong_task': rows[0]['task']['max_body_bytes'] = 32
    elif fault == 'wrong_url': rows[0]['url'] += '?different'
    elif fault == 'wrong_category': rows[0]['task']['category'] = 'native_probe'
    with pytest.raises(ValueError): m.field_manifest(emit(tmp_path, rows))


def test_weak_etag_uses_actual_last_modified_guard(tmp_path):
    rows = records(tmp_path)
    for row in rows:
        row['headers'].update(ETag='W/"weak"', **{'Last-Modified': 'Sun, 04 Jul 2010 13:05:47 GMT'})
    result = m.field_manifest(emit(tmp_path, rows))
    assert all(task['headers']['If-Unmodified-Since'] == 'Sun, 04 Jul 2010 13:05:47 GMT'
               for task in result['tasks'])


def test_parent_manifest_binds_advertised_bodies_and_native_services(tmp_path):
    rows = []
    for family, variable in sorted(m.REQUIRED_ROLES):
        raw = (f'<p>Dataset: {variable}.grb2 Catalog: test dataFormat GRIB-2 '
               f'dataSize 10000 id files/{family}/{variable}.grb2</p>'
               f'<a href="https://tds.gdex.ucar.edu/thredds/fileServer/files/{family}/{variable}.grb2">HTTPServer</a>').encode()
        path = tmp_path / (family + variable + '.html'); path.write_bytes(raw)
        rows.append({'id': f'cfs_{family}_{variable}_file_metadata', 'complete': True,
            'status': 200, 'url': f'https://tds.gdex.ucar.edu/catalog/{family}/{variable}',
            'body_path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'task': {'family': family, 'variable_hint': variable,
                     'url': f'https://tds.gdex.ucar.edu/catalog/{family}/{variable}'}})
    result = m.header_manifest(emit(tmp_path, rows))
    assert len(result['tasks']) == 4
    assert all(x['max_body_bytes'] == 16 and x['expected_status'] == 206 for x in result['tasks'])
    Path(rows[0]['body_path']).write_bytes(b'changed')
    with pytest.raises(ValueError): m.header_manifest(emit(tmp_path, rows))
