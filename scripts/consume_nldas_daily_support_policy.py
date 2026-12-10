#!/usr/bin/env python3
"""Offline daily-support consumer of the frozen, scoped NLDAS amendment.

The amendment changes original-file recovery only. This consumer interprets
daily target scope and verifies the exact native timestamps needed to close a
day. It never qualifies source support, editions or publication, downloads
anything, writes an input release, or authorizes inference.
"""
import argparse
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
import hashlib
import importlib.util
import json
from pathlib import Path


POLICY_ADAPTER_SHA256 = '41db036ca0f00d2361f6acff7bf9e339db17e64e6e851e40a2429502b3d25dc3'
POLICY_ID = 'nldas_provider_supported_equivalence_fixed_prefix_20261210_v1'
CONSUMER_ID = 'nldas_scoped_daily_target_closing_support_20261210_v1'
MAXIMUM_INPUT_BYTES = 128 * 1024
MAXIMUM_TARGET_DAYS = 31
START = date(1993, 1, 1)
END = date(2020, 9, 25)
FIELDS = {
    ('NLDAS_FORA0125_H', 'Rainf'): dict(quantity='total_precipitation',
        hours=list(range(1, 25)), native_cell_methods='time: sum',
        physical_operator='sum_24_disjoint_hourly_amounts', physical_units='mm',
        conversion='kg_m_minus2_amount_identity_no_3600'),
    ('NLDAS_NOAH0125_H', 'SoilM_0_10cm'): dict(quantity='total_soil_water_0_10cm',
        hours=[6, 12, 18, 24], native_cell_methods='time: point',
        physical_operator='mean_four_six_hour_right_endpoints', physical_units='m3 m-3',
        conversion='kg_m_minus2_divide_by_100_for_0_10cm_layer'),
}
GATES = ('physical_quantity_spatial_temporal_qualification',
         'historical_numerical_edition', 'historical_publication_by_cutoff')
DEFAULT_PROVIDER = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/'
                        'physical_input_readiness_20261210_r01/provider')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def capture(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink()
            and path.stat().st_size <= MAXIMUM_INPUT_BYTES, 'Bounded regular evidence required')
    raw = path.read_bytes()
    require(len(raw) <= MAXIMUM_INPUT_BYTES, 'Evidence grew beyond its bound')
    return dict(path=str(path.resolve()), bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest()), raw


def bound(ref):
    require(isinstance(ref, dict) and set(ref) == {'path', 'bytes', 'sha256'},
            'Exact evidence identity required')
    actual, raw = capture(ref['path'])
    require(actual == ref, 'Bound evidence changed')
    return raw


def verify_policy_view(view_path):
    """Replay the already frozen adapter, rather than change its path bindings."""
    view_ref, raw = capture(view_path)
    view = json.loads(raw)
    source_ref = view['adapter_source']
    source = bound(source_ref)
    require(hashlib.sha256(source).hexdigest() == POLICY_ADAPTER_SHA256,
            'Unreviewed NLDAS policy adapter')
    bound(view['owner_decision'])
    spec = importlib.util.spec_from_file_location('_frozen_nldas_daily_support_policy', source_ref['path'])
    adapter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(adapter)
    # Executing the original adapter verifies its original contract, provider
    # assessment, exact owner answer and all retained path/hash identities.
    computed = adapter.effective_policy_view(decision_path=Path(view['owner_decision']['path']))
    require(computed == view, 'Stored policy differs from frozen owner-decision replay')
    validate_view(view)
    return view, view_ref


def validate_view(view):
    require(view.get('kind') == 'nldas_provider_supported_equivalence_policy_view_v1'
            and view.get('schema_version') == 1 and view.get('policy_id') == POLICY_ID,
            'Unsupported scoped NLDAS policy')
    expected_scope = dict(valid_start_inclusive=START.isoformat(), valid_end_inclusive=END.isoformat(),
        product_fields=[dict(product=product, field=field, quantity=rule['quantity'])
                        for (product, field), rule in FIELDS.items()],
        representation='NETCDF_2_0_CONVERTED_FROM_CORRESPONDING_GRIB_002')
    policy = view['effective_policy']
    require(policy['scope'] == expected_scope
            and policy['older_nldas_edition_policy'] == 'provider_supported_equivalence_for_fixed_prefix'
            and policy['outside_scope_policy'] == 'recovered_original_editions_only'
            and policy['file_recovery_requirement'] == 'SUPERSEDED_WITHIN_SCOPE_ONLY'
            and policy['remaining_required_qualification'] == {key: 'UNKNOWN' for key in GATES},
            'The amendment cannot extend scope or waive scientific qualification')
    require(all(view.get(key) is False for key in ('source_adopted', 'input_release_accepted',
        'network_requests_authorized', 'full_history_acquisition_authorized', 'fitting_authorized',
        'article_changed', 'original_contract_rewritten')) and view.get('model_fits_started') == 0,
        'Preparation policy cannot imply adoption, requests or inference')


def target_date(value):
    require(isinstance(value, str), 'Canonical target date required')
    parsed = date.fromisoformat(value)
    require(parsed.isoformat() == value, 'Canonical target date required')
    return parsed


def canonical_utc(value):
    require(isinstance(value, str) and 'T' in value, 'Explicit UTC native timestamp required')
    parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    require(parsed.tzinfo is not None and parsed.utcoffset() == timedelta(0)
            and parsed.minute == parsed.second == parsed.microsecond == 0,
            'Native support requires exact UTC hourly endpoints')
    return parsed.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def expected_support(product, field, start, end):
    require((product, field) in FIELDS, 'Unsupported NLDAS product/field/frequency')
    first, last = target_date(start), target_date(end)
    require(START <= first <= last <= END, 'Daily targets outside scoped amendment; carry-in needs separate qualification')
    require((last-first).days < MAXIMUM_TARGET_DAYS, 'Use at most31 daily targets per support chunk')
    rule = FIELDS[(product, field)]
    days = [first + timedelta(days=k) for k in range((last-first).days+1)]
    return [dict(target_date=day.isoformat(), native_endpoint_utc=(
        datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc)+timedelta(hours=hour)
        ).strftime('%Y-%m-%dT%H:%M:%SZ')) for day in days for hour in rule['hours']]


def consume(view, request):
    """Validate one monthly-or-smaller native support selection; keep HOLD."""
    validate_view(view)
    keys = {'kind', 'schema_version', 'product', 'field', 'target_start', 'target_end', 'native_endpoints_utc'}
    require(isinstance(request, dict) and set(request) == keys
            and request['kind'] == 'nldas_daily_support_policy_request_v1'
            and type(request['schema_version']) is int and request['schema_version'] == 1,
            'Exact daily-support request schema required')
    rows = expected_support(request['product'], request['field'], request['target_start'], request['target_end'])
    supplied = request['native_endpoints_utc']
    require(isinstance(supplied, list) and len(supplied) == len(rows), 'Complete finite native support required')
    supplied = [canonical_utc(value) for value in supplied]
    expected = [row['native_endpoint_utc'] for row in rows]
    require(len(set(supplied)) == len(supplied) and supplied == expected,
            'Missing, duplicate, reordered or extended native support')
    rule = FIELDS[(request['product'], request['field'])]
    closing = [value for value in expected if value[:10] > END.isoformat()]
    require(not closing or closing == ['2020-09-26T00:00:00Z'], 'Only the final target closing endpoint may exceed target-date scope')
    return dict(kind='nldas_scoped_daily_support_consumption_v1', schema_version=1,
        consumer_id=CONSUMER_ID, policy_id=POLICY_ID,
        status='SUPPORT_SELECTION_VALID_SOURCE_QUALIFICATION_HELD',
        target_scope_interpretation='DAILY_TARGET_DATES_WITH_THEIR_CLOSING_NATIVE_SUPPORT',
        closing_support_is_additional_target_day=False,
        product=request['product'], field=request['field'], quantity=rule['quantity'],
        target_start=request['target_start'], target_end=request['target_end'],
        target_days=len({row['target_date'] for row in rows}), native_support_count=len(rows),
        first_native_endpoint_utc=expected[0], last_native_endpoint_utc=expected[-1],
        support_outside_target_date_scope=closing, native_units='kg m-2',
        native_cell_methods=rule['native_cell_methods'], physical_operator=rule['physical_operator'],
        physical_units=rule['physical_units'], conversion=rule['conversion'],
        actual_native_metadata_and_values_checked=False,
        regional_spatial_support_inferred=False, native_support=rows,
        remaining_required_qualification=deepcopy(view['effective_policy']['remaining_required_qualification']),
        source_acceptance='HOLD', input_release_accepted=False,
        source_adopted=False, network_requests=0, full_history_acquisition_authorized=False,
        fitting_authorized=False, model_fits_started=0, article_changed=False,
        legacy_contract_and_evaluator_unchanged=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--policy-view', type=Path, default=DEFAULT_PROVIDER/'effective_policy_view.json')
    parser.add_argument('--request', required=True, type=Path)
    args = parser.parse_args()
    view, view_ref = verify_policy_view(args.policy_view)
    request_ref, raw = capture(args.request)
    report = consume(view, json.loads(raw))
    report.update(policy_view=view_ref, request=request_ref, source=capture(__file__)[0])
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
