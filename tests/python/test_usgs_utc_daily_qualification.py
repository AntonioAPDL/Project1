"""Analytic quadrature and bounded-retrieval checks; no real requests or fits."""
import copy
import importlib.util
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('usgs_utc', ROOT/'scripts/qualify_usgs_utc_daily.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def payload(points, unit='ft3/s'):
    return {'value': {'timeSeries': [{'sourceInfo': {
        'siteCode': [{'value': '11160500'}], 'siteName': 'synthetic fixture',
        'timeZoneInfo': {'defaultTimeZone': {'zoneOffset': '-08:00'}}},
        'variable': {'variableCode': [{'value': '00060'}], 'unit': {'unitCode': unit}, 'noDataValue': -999999},
        'values': [{'value': [{'dateTime': t, 'value': str(v), 'qualifiers': ['A']}
                              for t, v in points]}]}]}}


def hourly_points(function=lambda hour: 5.):
    start = datetime(2021, 1, 20, tzinfo=timezone.utc)
    return [((start + timedelta(hours=h)).isoformat(), function(h)) for h in range(25)]


def parsed(points=None, unit='ft3/s'):
    return mod.parse_samples(payload(hourly_points() if points is None else points, unit),
                             '2021-01-20', '2021-01-21')


def means(samples, gap=3600):
    return mod.daily_means(samples, '2021-01-20', '2021-01-21', maximum_gap_seconds=gap)


def test_constant_and_linear_functions_have_analytic_daily_means():
    for function, expected in [(lambda hour: 5., 5.), (lambda hour: 1 + 2*hour, 25.)]:
        samples, meta = parsed(hourly_points(function))
        result = means(samples)[0]
        assert result['qualification_complete']
        assert result['mean_discharge_cms'] == pytest.approx(expected * mod.CFS_TO_CMS, rel=1e-14)
        assert meta['median_gap_seconds'] == 3600
        assert not meta['original_publication_vintage_reconstructed']


def test_irregular_linear_function_uses_elapsed_time_not_sample_mean():
    start = datetime(2021, 1, 20, tzinfo=timezone.utc)
    points = [((start + timedelta(hours=h)).isoformat(), 1+2*h) for h in (0, 1, 7, 24)]
    samples, _ = parsed(points)
    result = means(samples, gap=17*3600)[0]
    assert result['qualification_complete']
    assert result['mean_discharge_cms'] == pytest.approx(25 * mod.CFS_TO_CMS)
    assert result['mean_discharge_cms'] != pytest.approx(17 * mod.CFS_TO_CMS)


def test_timezone_offsets_define_UTC_day_and_original_strings_are_retained():
    samples, _ = parsed([('2021-01-19T16:00:00-08:00', 2.),
                         ('2021-01-20T04:00:00-08:00', 4.),
                         ('2021-01-20T16:00:00-08:00', 6.)], unit='m3/s')
    result = means(samples, gap=43200)[0]
    assert result['qualification_complete'] and result['mean_discharge_cms'] == 4.
    assert samples[0]['original_timestamp'] == '2021-01-19T16:00:00-08:00'
    assert samples[0]['timestamp_utc'] == '2021-01-20T00:00:00+00:00'


def test_DST_offset_change_preserves_86400_second_UTC_interval():
    points = [('2021-03-13T16:00:00-08:00', 0.),
              ('2021-03-14T03:00:00-07:00', 10.),
              ('2021-03-14T17:00:00-07:00', 24.)]
    samples, meta = mod.parse_samples(payload(points, 'm3/s'), '2021-03-14', '2021-03-15')
    result = mod.daily_means(samples, '2021-03-14', '2021-03-15', maximum_gap_seconds=50400)[0]
    assert result['qualification_complete'] and result['mean_discharge_cms'] == 12.
    assert meta['native_offsets_seconds'] == [-28800, -25200]


@pytest.mark.parametrize('remove,reason', [(0, 'missing_actual_start_boundary'), (-1, 'missing_actual_end_boundary')])
def test_missing_actual_boundary_never_extrapolates(remove, reason):
    points = hourly_points(); points.pop(remove)
    samples, _ = parsed(points)
    result = means(samples)[0]
    assert not result['qualification_complete'] and result['mean_discharge_cms'] is None
    assert reason in result['unqualified_reasons']


def test_long_internal_gap_masks_day_instead_of_silently_imputing():
    samples, _ = parsed([hourly_points()[0], hourly_points()[-1]])
    result = means(samples)[0]
    assert result['mean_discharge_cms'] is None and not result['qualification_complete']
    assert result['maximum_observed_gap_seconds'] == 86400
    assert 'native_gap_exceeds_qualification_threshold' in result['unqualified_reasons']


@pytest.mark.parametrize('value', [-999999, -1, 'Ice', 'nan', 'inf'])
def test_invalid_native_values_mask_day_with_raw_value_preserved(value):
    points = hourly_points(); points[5] = (points[5][0], value)
    samples, meta = parsed(points)
    assert meta['invalid_samples'] == 1 and samples[5]['native_value_text'] == str(value)
    result = means(samples)[0]
    assert result['mean_discharge_cms'] is None and 'invalid_native_sample' in result['unqualified_reasons']


def test_zero_discharge_is_valid_and_qualifiers_are_retained_without_approval_claim():
    raw = payload(hourly_points(lambda h: 0.), 'm3/s')
    raw['value']['timeSeries'][0]['values'][0]['value'][5]['qualifiers'] = ['P', 'e']
    samples, meta = mod.parse_samples(raw, '2021-01-20', '2021-01-21')
    result = means(samples)[0]
    assert result['mean_discharge_cms'] == 0. and result['qualification_complete']
    assert 'P,e' in result['qualifiers_present']
    assert not result['original_publication_vintage_reconstructed']


def test_duplicate_UTC_samples_and_offset_free_timestamps_are_rejected():
    points = hourly_points()
    with pytest.raises(ValueError, match='Duplicate'):
        parsed(points + [('2021-01-19T16:00:00-08:00', 5.)])
    with pytest.raises(ValueError, match='explicit UTC offset'):
        parsed([('2021-01-20T00:00:00', 5.)])


def test_response_site_parameter_unit_and_window_must_match():
    raw = payload(hourly_points())
    for field, value in [('siteCode', [{'value': 'different'}])]:
        wrong = copy.deepcopy(raw); wrong['value']['timeSeries'][0]['sourceInfo'][field] = value
        with pytest.raises(ValueError, match='requested site'):
            mod.parse_samples(wrong, '2021-01-20', '2021-01-21')
    with pytest.raises(ValueError, match='Unsupported'):
        parsed(unit='metres')
    with pytest.raises(ValueError, match='outside'):
        parsed(hourly_points() + [('2021-01-21T01:00:00+00:00', 5.)])
    with pytest.raises(mod.EmptyUSGSResponse):
        mod.parse_samples({'value': {'timeSeries': []}}, '1993-01-01', '1993-01-04')


def test_source_can_be_sorted_but_quadrature_rejects_nonmonotone_input():
    samples, meta = parsed(list(reversed(hourly_points())))
    assert not meta['source_original_order_was_monotone']
    assert means(samples)[0]['qualification_complete']
    with pytest.raises(ValueError, match='strictly increasing'):
        means(list(reversed(samples)))


@pytest.mark.parametrize('gap', [None, True, 0, -1, float('inf'), float('nan')])
def test_qualification_gap_setting_is_required_and_not_silently_defaulted(gap):
    with pytest.raises(ValueError, match='explicit positive'):
        mod.daily_means([], '2021-01-20', '2021-01-21', maximum_gap_seconds=gap)


def test_adjacent_days_each_have_boundaries_and_retain_calendar_order():
    start = datetime(2021, 1, 20, tzinfo=timezone.utc)
    points = [((start + timedelta(hours=h)).isoformat(), float(h)) for h in range(49)]
    samples, _ = mod.parse_samples(payload(points, 'm3/s'), '2021-01-20', '2021-01-22')
    result = mod.daily_means(samples, '2021-01-20', '2021-01-22', maximum_gap_seconds=3600)
    assert [row['date'] for row in result] == ['2021-01-20', '2021-01-21']
    assert [row['mean_discharge_cms'] for row in result] == [12., 36.]
    assert [row['native_samples_including_boundaries'] for row in result] == [25, 25]


class Response:
    status = 200
    headers = {}
    url = 'https://waterservices.usgs.gov/nwis/iv/'
    def __init__(self, body): self.body = body
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, limit): return self.body[:limit]


def test_empty_1993_window_stops_before_further_retrievals(tmp_path):
    body = json.dumps({'value': {'timeSeries': []}}).encode()
    calls = []
    def opener(request, timeout):
        calls.append(request.full_url); return Response(body)
    result = mod.capture_probe(tmp_path/'fixture_runtime'/'run', maximum_gap_seconds=3600, opener=opener)
    assert len(calls) == 1 and result['windows'][0]['status'] == 'empty'
    assert all(row['status'] == 'not_requested' for row in result['windows'][1:])
    assert result['response_bytes_observed'] == result['response_bytes_charged'] == len(body)
    assert result['model_fits_started'] == 0 and not result['full_1993_history_qualified']


def test_unknown_partial_read_uses_reserved_budget_and_is_recorded(tmp_path):
    class BrokenResponse(Response):
        def read(self, limit): raise OSError('partial transport without returned length')
    def opener(request, timeout): return BrokenResponse(b'')
    result = mod.capture_probe(tmp_path/'fixture_runtime'/'run', maximum_gap_seconds=3600, opener=opener)
    assert result['response_bytes_observed'] == 0
    assert result['response_bytes_charged'] == result['uncertain_response_body_allowance_bytes'] == 5_000_000
    assert all(row['status'] == 'unresolved' for row in result['windows'])


def test_only_five_short_explicit_UTC_queries_are_exposed_and_outputs_never_overwrite(tmp_path):
    assert len(mod.WINDOWS) == 5 and all((mod.midnight(b)-mod.midnight(a)).days == 3 for _, a, b in mod.WINDOWS)
    url = mod.request_url('1993-01-01', '1993-01-04')
    assert url.startswith('https://nwis.waterservices.usgs.gov/nwis/iv/?')
    assert 'startDT=1993-01-01T00%3A00%3A00Z' in url
    assert 'endDT=1993-01-04T00%3A00%3A00Z' in url
    root = tmp_path/'fixture_runtime'/'run'; root.mkdir(parents=True)
    with pytest.raises(FileExistsError):
        mod.capture_probe(root, maximum_gap_seconds=3600, opener=lambda *a, **k: None)


def test_padding_changes_retrieval_bounds_but_not_source_timestamps_or_targets():
    from urllib.parse import parse_qs, urlparse
    query = parse_qs(urlparse(mod.request_url('2021-06-04', '2021-06-07', padding_seconds=3600)).query)
    assert query['startDT'] == ['2021-06-03T23:00:00Z']
    assert query['endDT'] == ['2021-06-07T01:00:00Z']
    points = [('2021-01-19T23:00:00+00:00', 999.), *hourly_points(),
              ('2021-01-21T01:00:00+00:00', 999.)]
    raw = payload(points, 'm3/s')
    samples, meta = mod.parse_samples(raw, '2021-01-20', '2021-01-21', retain_outside_target=True)
    assert meta['outside_target_samples'] == 2 and len(samples) == 27
    target = [row for row in samples if row['within_target_utc_window']]
    result = means(target)[0]
    assert result['qualification_complete'] and result['mean_discharge_cms'] == 5.
    assert samples[0]['original_timestamp'] == points[0][0]
    assert samples[-1]['original_timestamp'] == points[-1][0]
    with pytest.raises(ValueError, match='outside'):
        mod.parse_samples(raw, '2021-01-20', '2021-01-21')


def test_padding_does_not_fill_a_missing_actual_boundary():
    points = [('2021-01-19T23:45:00+00:00', 5.), *hourly_points()[1:]]
    samples, _ = mod.parse_samples(payload(points), '2021-01-20', '2021-01-21', retain_outside_target=True)
    result = means([row for row in samples if row['within_target_utc_window']])[0]
    assert not result['qualification_complete'] and result['mean_discharge_cms'] is None
    assert 'missing_actual_start_boundary' in result['unqualified_reasons']


def test_padding_retrieves_only_two_failed_windows_and_preserves_combined_body_budget(tmp_path):
    from urllib.parse import parse_qs, urlparse
    parent = {'kind': 'bounded_usgs_subdaily_utc_qualification', 'site_id': mod.SITE,
              'model_fits_started': 0, 'existing_gauge_inputs_modified': False,
              'maximum_gap_seconds': 3600, 'response_bytes_charged': 128945}
    parent_path = tmp_path/'parent.json'; parent_path.write_text(json.dumps(parent))
    calls = []
    def opener(request, timeout):
        calls.append(request.full_url)
        query = parse_qs(urlparse(request.full_url).query)
        target_start = mod.utc_stamp(query['startDT'][0]) + timedelta(hours=1)
        points = [((target_start + timedelta(hours=h)).isoformat(), 5.) for h in range(-2, 73)]
        return Response(json.dumps(payload(points, 'm3/s')).encode())
    receipt = mod.capture_probe(tmp_path/'fixture_runtime'/'run', maximum_gap_seconds=3600,
                               opener=opener, boundary_padding_parent_receipts=[parent_path])
    assert len(calls) == 2 and [row['name'] for row in receipt['windows']] == ['202106_pre_origin', '202110_pre_origin']
    assert receipt['completed_UTC_days'] == 6
    assert all(row['source_metadata']['outside_target_samples'] == 2 for row in receipt['windows'])
    assert receipt['combined_response_bytes_charged'] == 128945 + receipt['response_bytes_charged']
    assert receipt['combined_response_bytes_charged'] <= mod.TOTAL_BODY_CAP


def test_padding_rejects_exhausted_or_duplicate_prior_budget_receipts(tmp_path):
    parent = {'kind': 'bounded_usgs_subdaily_utc_qualification', 'site_id': mod.SITE,
              'model_fits_started': 0, 'existing_gauge_inputs_modified': False,
              'maximum_gap_seconds': 3600, 'response_bytes_charged': 5_000_000}
    path = tmp_path/'parent.json'; path.write_text(json.dumps(parent))
    with pytest.raises(ValueError, match='exhausted'):
        mod.capture_probe(tmp_path/'fixture_runtime'/'run', maximum_gap_seconds=3600,
                          boundary_padding_parent_receipts=[path])
    with pytest.raises(ValueError, match='Duplicate'):
        mod.capture_probe(tmp_path/'fixture_runtime'/'run', maximum_gap_seconds=3600,
                          boundary_padding_parent_receipts=[path, path])


@pytest.mark.parametrize('lineage', [
    {'parent_receipts': [{'path': 'earlier.json'}]},
    {'prior_response_bytes_charged': 4_000_000},
    {'combined_response_bytes_charged': 4_500_000},
])
def test_nested_parent_budget_is_rejected_before_output_or_network(tmp_path, lineage):
    parent = {'kind': 'bounded_usgs_subdaily_utc_qualification', 'site_id': mod.SITE,
              'model_fits_started': 0, 'existing_gauge_inputs_modified': False,
              'maximum_gap_seconds': 3600, 'response_bytes_charged': 500_000, **lineage}
    path = tmp_path/'parent.json'; path.write_text(json.dumps(parent))
    output = tmp_path/'fixture_runtime'/'run'
    calls = []
    with pytest.raises(ValueError, match='Nested parent budget'):
        mod.capture_probe(output, maximum_gap_seconds=3600,
                          opener=lambda *a, **k: calls.append((a, k)),
                          boundary_padding_parent_receipts=[path])
    assert not output.exists() and not calls
