"""Synthetic, offline native metadata and scoped-claim controls only."""
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
import importlib.util
import io
import json
from pathlib import Path
import socket
import sys

import h5py
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import audit_nwm_cached_version_correspondence as p


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('Offline fixtures cannot create sockets')
    monkeypatch.setattr(socket, 'socket', forbidden)
    monkeypatch.setattr(socket, 'create_connection', forbidden)


@pytest.fixture
def frozen_reader():
    # Source-only import; never calls replay() or opens production evidence.
    spec = importlib.util.spec_from_file_location('cached_fixture_reader', p.READER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.RetainedReader


def document(path, value):
    path.write_text(json.dumps(value))
    return p.identity(path)


def native_record(tmp_path, *, issue='2021-01-23', version='v2.0', nominal='primary_v20',
                  member='1', valid_shift=0, include_version=True, coords=False):
    initial = datetime.fromisoformat(issue).replace(hour=12, tzinfo=timezone.utc)
    valid = initial+timedelta(hours=12+valid_shift)
    buf = io.BytesIO()
    with h5py.File(buf, 'w') as h:
        feature = h.create_dataset('feature_id', data=np.asarray([17682474, 99, 17684066], dtype='i4'))
        feature.attrs['comment'] = 'NHDPlusv2 ComIDs within CONUS, arbitrary Reach IDs outside of CONUS'
        h.create_dataset('streamflow', data=np.asarray([14, 0, 27], dtype='i4'))
        if include_version:
            h.attrs['NWM_version_number'] = version
        h.attrs['code_version'] = 'fixture-code'
        h.attrs['model_configuration'] = 'medium_range'
        h.attrs['model_output_type'] = 'channel_rt'
        h.attrs['ensemble_member_number'] = member
        h.attrs['model_initialization_time'] = initial.strftime('%Y-%m-%d_%H:%M:%S')
        h.attrs['model_output_valid_time'] = valid.strftime('%Y-%m-%d_%H:%M:%S')
        h.attrs['TITLE'] = 'OUTPUT FROM NWM '+version
        if coords:
            h.create_dataset('latitude', data=np.asarray([37., 37.1, 37.2]))
            h.create_dataset('longitude', data=np.asarray([-122., -122.1, -122.2]))
    raw = buf.getvalue()
    assert len(raw) < 65536
    body = tmp_path/(issue+'.body')
    body.write_bytes(raw)
    header = tmp_path/(issue+'.headers')
    header.write_bytes((f'HTTP/1.1 206 Partial Content\r\nContent-Length: {len(raw)}\r\n'
        f'Content-Range: bytes 0-{len(raw)-1}/{len(raw)}\r\n'
        'x-goog-generation: 1234\r\nETag: "fixture"\r\n\r\n').encode())
    url = 'https://storage.googleapis.com/national-water-model/fixture.nc'
    return dict(selected=dict(issue=issue, member=1, cycle_utc=12, lead_hours=12, name=nominal,
                    key=issue+'.fixture.nc', url=url, consumed_forecast_support=True,
                    purpose='primary_consumed'), object_bytes=len(raw), generation='1234', etag='"fixture"',
                outcome='UNIQUE_EXACT_MATCH', exact_match_feature_ids=[17684066],
                reference_utc=initial.isoformat(), valid_utc=(initial+timedelta(hours=12)).isoformat(),
                feature_shape=[3], candidates=[dict(feature_id=17682474, feature_index=0, exact_archive_match=False),
                    dict(feature_id=17684066, feature_index=2, exact_archive_match=True)],
                native_ranges=[dict(task=dict(url=url+'?generation=1234', generation='1234', etag='"fixture"',
                    start=0, end=len(raw)-1, range=f'bytes=0-{len(raw)-1}'),
                    body=p.identity(body), header=p.identity(header), complete=True)])


def fixture_plan(tmp_path):
    native = dict(status='NATIVE_PAIRS_CAPTURED_SOURCE_HELD',
        records=[native_record(tmp_path), native_record(tmp_path, issue='2022-12-25',
            version='v2.2', nominal='primary_v21')], source_adopted=False,
        accepted_for_model_inputs=False, historical_publication_certified=False,
        fitting_authorized=False, article_changed=False)
    crosswalk = dict(declared_resource_scope='published_v2.1.6_gauge_crosswalk',
        all_operational_patches_qualified=False, v2_0_network_qualified=False,
        conus=dict(target_rows={'17682474': {'usgs_site_code': '11160500'},
                               '17684066': {'usgs_site_code': '11161000'}},
                   native_version_lines=['# version: NWM v2.1']))
    geometry = dict(scope='Retained v3 geometry and retained selection receipts; not historical v2.0/v2.1 network certification',
                    geometry=dict(reaches=[], topology={'flow_direction_established': False}))
    retro = {}
    for version in ('1.2', '2.0', '2.1', '3.0'):
        retro[version] = document(tmp_path/('retro-'+version+'.json'), dict(version=version,
            selected_feature_id=17682474, selected_feature_index=123,
            selected_longitude=float('nan') if version == '1.2' else -122.07135,
            selected_latitude=float('nan') if version == '1.2' else 37.046753,
            created_utc='2026-04-06T19:08:50+00:00', start_date='2018-01-05',
            end_date='2018-01-07', zarr_url='s3://fixture-not-accessed'))
    return dict(limits=p.LIMITS, network_requests=0, source_adoption_authorized=False,
        fitting_authorized=False, source={'fixture': True}, reader={'fixture': True},
        evidence=dict(native=document(tmp_path/'native.json', native),
            crosswalk=document(tmp_path/'crosswalk.json', crosswalk),
            retained_geometry_report=document(tmp_path/'geometry.json', geometry), retrospectives=retro))


def test_native_version_is_independent_of_nominal_selector(tmp_path, frozen_reader):
    row = native_record(tmp_path, issue='2022-12-25', version='v2.2', nominal='primary_v21')
    result = p.inspect_native(row, frozen_reader, p.Budget())
    assert result['native_attributes']['NWM_version_number'] == 'v2.2'
    assert result['selector_nominal_version'] == 'v2.1'
    assert result['native_version_matches_selector_label'] is False
    assert result['optional_coordinate_or_gauge_datasets'] == []
    assert result['point_coordinates_established'] is False


def test_complete_offline_scope_keeps_retrospective_and_production_distinct(tmp_path, frozen_reader):
    report = p.audit(fixture_plan(tmp_path), frozen_reader)
    assert report['native_version_label_mismatches'] == [dict(issue='2022-12-25', selector_label='v2.1', native_version='v2.2')]
    assert report['published_crosswalk']['covers_v2_2_production'] is False
    assert report['published_crosswalk']['covers_v2_0_production'] is False
    assert report['retained_retrospective_selection_receipts'][0]['native_longitude_latitude'] is None
    assert report['retained_retrospective_selection_receipts'][1]['extraction_receipt_is_historical_publication_evidence'] is False
    assert all(report[k] is False for k in p.FALSE_FLAGS)
    assert report['network_requests'] == report['model_fits_started'] == 0
    assert len(json.dumps(report, allow_nan=False).encode()) < p.LIMITS['maximum_report_bytes']


@pytest.mark.parametrize('options,pattern', [
    ({'member': '7'}, 'configuration/member'),
    ({'valid_shift': 1}, 'header time'),
    ({'include_version': False}, 'NWM_version_number')])
def test_missing_or_inconsistent_native_metadata_refused(tmp_path, frozen_reader, options, pattern):
    row = native_record(tmp_path, **options)
    with pytest.raises((ValueError, KeyError), match=pattern):
        p.inspect_native(row, frozen_reader, p.Budget())


def test_coordinate_dataset_presence_is_not_gauge_certification(tmp_path, frozen_reader):
    result = p.inspect_native(native_record(tmp_path, coords=True), frozen_reader, p.Budget())
    assert result['optional_coordinate_or_gauge_datasets'] == ['latitude', 'longitude']
    assert result['point_coordinates_established'] is False
    assert result['gauge_mapping_established'] is False


def test_changed_candidate_coordinate_refused(tmp_path, frozen_reader):
    row = native_record(tmp_path)
    row['candidates'][0]['feature_index'] = 1
    with pytest.raises(ValueError, match='ID/index'):
        p.inspect_native(row, frozen_reader, p.Budget())


def test_changed_cached_body_fails_identity(tmp_path, frozen_reader):
    row = native_record(tmp_path)
    Path(row['native_ranges'][0]['body']['path']).write_bytes(b'changed')
    with pytest.raises(ValueError, match='identity'):
        p.inspect_native(row, frozen_reader, p.Budget())


def test_no_sparse_zero_fallback(tmp_path, frozen_reader):
    row = native_record(tmp_path)
    row['native_ranges'] = []
    reader = frozen_reader(row)
    with pytest.raises(ValueError, match='Unfetched native bytes'):
        reader.read(1)


def test_local_read_bound_admitted_before_reader_construction(tmp_path):
    row = native_record(tmp_path)
    def forbidden(record):
        raise AssertionError('Bound must refuse before opening retained reader')
    with pytest.raises(ValueError, match='read bound'):
        p.inspect_native(row, forbidden, p.Budget(maximum=1))


@pytest.mark.parametrize('key,value', [('network_requests', 1), ('fitting_authorized', True), ('source_adoption_authorized', True)])
def test_scientific_or_network_scope_cannot_expand(tmp_path, frozen_reader, key, value):
    plan = fixture_plan(tmp_path)
    plan[key] = value
    with pytest.raises(ValueError, match='scope'):
        p.audit(plan, frozen_reader)


def test_crosswalk_gauge_changes_refused(tmp_path, frozen_reader):
    plan = fixture_plan(tmp_path)
    target = Path(plan['evidence']['crosswalk']['path'])
    data = json.loads(target.read_bytes())
    data['conus']['target_rows']['17682474']['usgs_site_code'] = '11161000'
    plan['evidence']['crosswalk'] = document(target, data)
    with pytest.raises(ValueError, match='gauge associations'):
        p.audit(plan, frozen_reader)


def test_wrong_retrospective_reach_cannot_be_relabelled(tmp_path):
    plan = fixture_plan(tmp_path)
    target = Path(plan['evidence']['retrospectives']['2.0']['path'])
    data = json.loads(target.read_bytes())
    data['selected_feature_id'] = 17684066
    plan['evidence']['retrospectives']['2.0'] = document(target, data)
    with pytest.raises(ValueError, match='selected ID'):
        p.retrospective_rows(plan, p.Budget())


def test_symlink_source_refused(tmp_path):
    path = tmp_path/'actual'
    path.write_bytes(b'{}')
    link = tmp_path/'link'
    link.symlink_to(path)
    with pytest.raises(ValueError, match='regular source'):
        p.identity(link)


def test_native_time_offsets_are_converted_instead_of_discarded():
    assert p.native_utc('2021-01-23_13:00:00+01:00').isoformat() == '2021-01-23T12:00:00+00:00'
    assert p.native_utc('2021-01-23_12:00:00').isoformat() == '2021-01-23T12:00:00+00:00'


def test_started_marker_prevents_retry_after_offline_failure(tmp_path, monkeypatch):
    from types import SimpleNamespace
    marker = tmp_path/'cached_version.started.r01.json'
    output = tmp_path/'result.json'
    shared = tmp_path/'shared.json'
    shared_ref = document(shared, dict(root_review_approved=True))
    plan = dict(source=p.identity(p.__file__), output=str(output), reader=p.identity(p.READER),
                resource_helper=p.identity(p.RESOURCES))
    plan_path = tmp_path/'plan.json'
    plan_ref = document(plan_path, plan)
    authority_path = tmp_path/'authority.json'
    document(authority_path, dict(kind='nwm_cached_version_audit_authority_v1',
        root_review_approved=True, plan=plan_ref, source=plan['source'], output=str(output),
        no_HTTP=True, expires_utc='2026-12-11T20:00:00+00:00', shared_phase_authority=shared_ref))
    writes = []
    def save(path, value, *, packet):
        with Path(path).open('x') as handle:
            json.dump(value, handle)
        writes.append((path, packet))
        return p.identity(path)
    resources = SimpleNamespace(AUTHORITY=shared, packet_lock=nullcontext,
                                guard=lambda *args, **kwargs: None, save=save)
    def loader(path, sha, name):
        return resources if path == p.RESOURCES else SimpleNamespace(RetainedReader=None)
    attempts = []
    def failing(*args, **kwargs):
        attempts.append(True)
        raise ValueError('Fictional offline diagnostic failure')
    monkeypatch.setattr(p, 'OUTPUT', output)
    monkeypatch.setattr(p, 'STARTED', marker)
    monkeypatch.setattr(p, 'make_plan', lambda: plan)
    monkeypatch.setattr(p, 'load_module', loader)
    monkeypatch.setattr(p, 'audit', failing)
    monkeypatch.setattr(p, 'check_limits', lambda started: 0)
    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 11, 4, tzinfo=timezone.utc)
    monkeypatch.setattr(p, 'datetime', FixedDateTime)
    with pytest.raises(ValueError, match='diagnostic failure'):
        p.execute(plan_path, authority_path)
    assert marker.is_file() and not output.exists() and writes == [(marker, 'control')]
    with pytest.raises(ValueError, match='already started'):
        p.execute(plan_path, authority_path)
    assert len(attempts) == 1


def test_root_authority_cannot_substitute_an_altered_offline_plan(tmp_path, monkeypatch):
    plan = dict(source=p.identity(p.__file__), output=str(p.OUTPUT), extra='scope changed')
    plan_path = tmp_path/'plan.json'
    plan_ref = document(plan_path, plan)
    authority_path = tmp_path/'authority.json'
    document(authority_path, dict(kind='nwm_cached_version_audit_authority_v1',
        root_review_approved=True, plan=plan_ref, source=plan['source'], output=str(p.OUTPUT), no_HTTP=True))
    monkeypatch.setattr(p, 'make_plan', lambda: {k:v for k,v in plan.items() if k != 'extra'})
    with pytest.raises(ValueError, match='Exact fixed offline source plan'):
        p.execute(plan_path, authority_path)


@pytest.mark.parametrize('kib,allowed', [(256*1024, True), (256*1024+1, False)])
def test_rss_bound_arithmetic(monkeypatch, kib, allowed):
    from types import SimpleNamespace
    monkeypatch.setattr(p.resource, 'getrusage', lambda _: SimpleNamespace(ru_maxrss=kib))
    if allowed:
        assert p.check_limits(p.time.monotonic()) == kib*1024
    else:
        with pytest.raises(ValueError, match='RSS'):
            p.check_limits(p.time.monotonic())
