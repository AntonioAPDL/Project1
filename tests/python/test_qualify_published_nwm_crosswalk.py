"""Native IDs, gauge strings and archive boundaries must retain their meaning."""
import csv
import gzip
import hashlib
import io
from pathlib import Path
import sys
import tarfile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import qualify_published_nwm_crosswalk as m


def row(index, native, gauge):
    out = dict.fromkeys(m.COLUMNS, '0')
    out.update(feature_id=str(index), nwm_feature_id=native, usgs_site_code=gauge,
        longitude='-122.07135', latitude='37.046753')
    return out


@pytest.fixture
def rows(monkeypatch):
    monkeypatch.setattr(m, 'ROWS', 4)
    return [row(1, '17682474', '11160500'), row(2, '17684066', '11161000'),
        row(3, '99999999', '02OJ007'), row(4, '88888888', '00123456')]


def encoded(rows, columns=None, metadata=True):
    stream = io.StringIO()
    if metadata:
        stream.write('# version: NWM v2.1\n# history: NWM v2.1 alpha\n'
            '# Extracted from NetCDF on 2021-10-14 21:22:40.373655+00:00\n')
    writer = csv.DictWriter(stream, fieldnames=columns or m.COLUMNS)
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def test_native_id_is_distinct_from_index_and_codes_remain_literal(rows):
    out = m.conus_table(encoded(rows))
    assert out['target_rows']['17682474']['usgs_site_code'] == '11160500'
    assert out['target_rows']['17684066']['usgs_site_code'] == '11161000'
    assert out['target_rows']['17682474']['feature_id'] == '1'
    assert out['native_id_column'] == 'nwm_feature_id' and out['gauge_codes_preserved_as_strings']
    assert out['leading_zero_gauge_codes'] == 2 and out['alphanumeric_nondecimal_gauge_codes'] == 1
    assert out['connectors_not_in_filtered_crosswalk'] == list(m.CONNECTORS)
    assert out['absent_gauged_row_does_not_establish_network_absence'] is True


@pytest.mark.parametrize('change', ['wrong_gauge', 'swapped_ids', 'duplicate_native', 'duplicate_index',
    'duplicate_target_gauge', 'missing_target', 'missing_row', 'extra_row', 'nan', 'bad_lat', 'trimmed_code'])
def test_wrong_mapping_or_incomplete_scope_refused(rows, change):
    if change == 'wrong_gauge': rows[0]['usgs_site_code'] = '11161000'
    elif change == 'swapped_ids':
        for r in rows: r['feature_id'], r['nwm_feature_id'] = r['nwm_feature_id'], r['feature_id']
    elif change == 'duplicate_native': rows[2]['nwm_feature_id'] = rows[0]['nwm_feature_id']
    elif change == 'duplicate_index': rows[2]['feature_id'] = rows[0]['feature_id']
    elif change == 'duplicate_target_gauge': rows[2]['usgs_site_code'] = '11160500'
    elif change == 'missing_target': rows[0]['nwm_feature_id'] = '77777777'
    elif change == 'missing_row': rows.pop()
    elif change == 'extra_row': rows.append(row(5, '77777777', '99999999'))
    elif change == 'nan': rows[2]['longitude'] = 'nan'
    elif change == 'bad_lat': rows[2]['latitude'] = '91'
    else: rows[2]['usgs_site_code'] = ' 02OJ007'
    with pytest.raises(ValueError):
        m.conus_table(encoded(rows))


def test_column_order_metadata_and_native_version_are_explicit(rows):
    columns = list(m.COLUMNS)
    columns[0], columns[1] = columns[1], columns[0]
    with pytest.raises(ValueError, match='column identities'):
        m.conus_table(encoded(rows, columns))
    with pytest.raises(ValueError, match='version/extraction'):
        m.conus_table(encoded(rows, metadata=False))
    with pytest.raises(ValueError, match='version/extraction'):
        m.conus_table(encoded(rows).replace(b'NWM v2.1\n', b'NWM v2.0\n'))


def test_connector_presence_is_reported_without_inventing_network_topology(rows):
    rows[2]['nwm_feature_id'] = m.CONNECTORS[0]
    out = m.conus_table(encoded(rows))
    assert list(out['connector_rows_found']) == [m.CONNECTORS[0]]
    assert m.CONNECTORS[0] not in out['connectors_not_in_filtered_crosswalk']
    assert out['absent_gauged_row_does_not_establish_network_absence'] is True


def archive_bytes(monkeypatch, *, unsafe=None, duplicate=False, trailing=False):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w:') as archive:
        directory = tarfile.TarInfo('csv');directory.type=tarfile.DIRTYPE
        archive.addfile(directory)
        names = dict(m.MEMBERS)
        for i, name in enumerate(names):
            payload = b'fixture'
            member = tarfile.TarInfo(name)
            member.size = len(payload)
            if i == 0 and unsafe == 'symlink':
                member.type = tarfile.SYMTYPE;member.linkname = '../../outside';member.size=0
            if i == 0 and unsafe == 'traversal': member.name = '../outside'
            archive.addfile(member, io.BytesIO(payload) if member.isfile() else None)
            if duplicate and i == 0: archive.addfile(member, io.BytesIO(payload))
    raw = stream.getvalue()+(b'EXTRA' if trailing else b'')
    entity = gzip.compress(raw, mtime=0)
    monkeypatch.setattr(m, 'ENTITY_BYTES', len(entity))
    monkeypatch.setattr(m, 'ENTITY_MD5', hashlib.md5(entity).hexdigest())
    monkeypatch.setattr(m, 'MEMBERS', {name: 7 for name in names})
    return entity


def test_archive_stays_in_memory_with_exact_regular_members(monkeypatch):
    entity = archive_bytes(monkeypatch)
    tables, count = m.archive_tables(entity)
    assert set(tables) == set(m.MEMBERS) and set(tables.values()) == {b'fixture'}
    assert count <= m.MAXIMUM_TAR_BYTES


@pytest.mark.parametrize('change', ['symlink', 'traversal', 'duplicate', 'trailing'])
def test_unsafe_or_hidden_archive_content_refused(monkeypatch, change):
    entity = archive_bytes(monkeypatch, unsafe=change, duplicate=change=='duplicate', trailing=change=='trailing')
    with pytest.raises(ValueError):
        m.archive_tables(entity)


def test_full_tar_decompression_is_bounded_and_checksum_checked(monkeypatch):
    with pytest.raises(ValueError, match='decompression bound'):
        m.decompress_bounded(gzip.compress(b'x'*1025), 1024)
    entity = archive_bytes(monkeypatch)
    with pytest.raises(ValueError, match='size/MD5'):
        m.archive_tables(entity+b'x')
