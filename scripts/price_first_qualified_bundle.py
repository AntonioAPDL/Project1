#!/usr/bin/env python3
"""Read-only incremental price model; no acquisition or source acceptance.

Existing expenses, conditional prospective caps, empirical scenarios and
unknown incremental costs are deliberately different objects. Default CLI
prints JSON only. A separately admitted coordinator owns materialization.
"""
from __future__ import annotations

import argparse
import calendar
from datetime import date, timedelta
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
INVENTORY = BASE/'qualified_input_preparation_20261210_r01/release/shared_history_acquisition_inventory.r01.json'
CONTRACT = BASE/'source_evidence_resolution_20261210_r01/control/nwm_version_preparation_r01/first_origin_dependency_contract.r01.json'
RECEIPTS = {
    'nldas_month': BASE/'source_shared_release_20261210_r01/history/giovanni_month_r01/receipt.json',
    'nldas_month_replay': BASE/'source_shared_release_20261210_r01/history/giovanni_month_r01/independent_replay.json',
    'gauge_summary': BASE/'physical_input_readiness_20261210_r01/gauge/receipt.json',
    'gefs_future_summary': BASE/'physical_input_readiness_20261210_r01/control/gefs_forecast51.verification.json',
    'gefs_failed_ancestor': BASE/'weather_inputs_completion_20261209_r01/future_mean/receipt.json',
    'gefs_first_completion': BASE/'weather_input_recovery_20261209_r01/future_mean/origin=2021-01-23/completion.json',
    'gefs_first_validation': BASE/'weather_input_recovery_20261209_r01/shared_mean_weather/continued_summaries/origin=2021-01-23/validation_receipt.json',
    'nwm_metadata': BASE/'source_evidence_resolution_20261210_r01/nwm/metadata_r01/receipt.json',
    'nwm_native': BASE/'source_evidence_resolution_20261210_r01/nwm/native_r01/receipt.json',
    'glofas_forecasts': BASE/'origin_input_bundles_20261206_r01/evidence/glofas_native_provenance/receipt.json',
    'older_31member_bridge': BASE/'cfs_source_decision_20261208_r01/history_bridge_r03/qualification.json',
}
MAX_FILE = 2*1024**2
MAX_READ = 8*1024**2
MAX_REPORT = 128*1024
UNKNOWN_COSTS = ('request_attempts', 'response_body_bytes', 'response_header_bytes',
                 'native_retention_bytes', 'derived_retention_bytes', 'temporary_peak_bytes',
                 'authentication_after_failure_attempts', 'retry_attempts')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def integer(value, label='Count'):
    require(type(value) is int and value >= 0, label+' must be a nonnegative integer')
    return value


def pairs(rows):
    result = {}
    for key, value in rows:
        require(key not in result, 'Duplicate JSON key: '+key)
        result[key] = value
    return result


def finite_json(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError('Nonfinite JSON: '+value)))


def reference_shape(ref):
    require(isinstance(ref, dict) and set(ref) == {'path', 'bytes', 'sha256'}
            and isinstance(ref['path'], str) and Path(ref['path']).is_absolute()
            and type(ref['bytes']) is int and ref['bytes'] >= 0
            and isinstance(ref['sha256'], str) and re.fullmatch('[0-9a-f]{64}', ref['sha256']),
            'Exact typed evidence identity required')


class Evidence:
    """Small documents and selected small ledgers, never native arrays."""
    def __init__(self):
        self.refs = {}
        self.read_bytes = 0

    def raw(self, path, reference=None):
        p = Path(path)
        require(p.is_absolute() and p.is_file() and not p.is_symlink()
                and p.resolve() == p and p.stat().st_size <= MAX_FILE,
                'Canonical bounded regular evidence required')
        before = p.stat()
        require(self.read_bytes+before.st_size <= MAX_READ, 'Pricing evidence-read limit exceeded')
        raw = p.read_bytes()
        self.read_bytes += len(raw)
        after = p.stat()
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
                (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
                and len(raw) == before.st_size, 'Evidence changed during read')
        ref = dict(path=str(p), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        if reference is not None:
            reference_shape(reference)
            require(ref == reference, 'Bound pricing evidence identity differs')
        require(str(p) not in self.refs or self.refs[str(p)] == ref, 'Evidence changed between reads')
        self.refs[str(p)] = ref
        return raw, ref

    def document(self, path, reference=None):
        raw, ref = self.raw(path, reference)
        return finite_json(raw), ref

    def checked(self, ref):
        reference_shape(ref)
        return self.document(ref['path'], ref)[0]


def month_days(first, last):
    require(isinstance(first, date) and isinstance(last, date) and first <= last,
            'Ordered daily calendar required')
    result = []
    current = first
    while current <= last:
        end = min(date(current.year, current.month, calendar.monthrange(current.year, current.month)[1]), last)
        result.append(dict(month=current.strftime('%Y-%m'), first=current.isoformat(),
                           last=end.isoformat(), days=(end-current).days+1))
        current = end+timedelta(days=1)
    return result


def validate_calendar(inventory, contract):
    require(inventory['kind'] == 'shared_history_acquisition_cost_inventory_v1'
            and inventory['diagnostic_only'] is True and inventory['source_adopted'] is False
            and inventory['full_history_acquisition_authorized'] is False,
            'Unadopted historical inventory required')
    require(contract['kind'] == 'first_origin_dependency_preparation_contract_v1'
            and contract['diagnostic_only'] is True and contract['source_adopted'] is False
            and contract['accepted_for_model_inputs'] is False
            and contract['full_history_acquisition_authorized'] is False,
            'Unaccepted first-origin dependency contract required')
    expected = month_days(date(1993, 1, 1), date(2020, 9, 25))
    require(len(expected) == 333 and sum(x['days'] for x in expected) == 10130,
            'Independent prefix calendar differs')
    cols = inventory['monthly_chunk_columns']
    expected_cols = ['month', 'target_start', 'target_end', 'target_days',
        'rain_first_hour_utc', 'rain_last_hour_utc', 'rain_hourly_values',
        'soil_first_hour_utc', 'soil_last_hour_utc', 'soil_hourly_values', 'soil_selected_endpoints']
    require(cols == expected_cols and len(set(cols)) == len(cols)
            and isinstance(inventory['monthly_chunks'], list)
            and all(isinstance(row, list) and len(row) == len(cols) for row in inventory['monthly_chunks']),
            'Exact monthly columns and row widths required')
    rows = [dict(zip(cols, row)) for row in inventory['monthly_chunks']]
    require(len(rows) == len(expected), 'Prefix month count differs')
    for row, actual in zip(rows, expected):
        closing = (date.fromisoformat(actual['last'])+timedelta(days=1)).isoformat()+'T00:00:00Z'
        require(row['month'] == actual['month'] and row['target_start'] == actual['first']
                and row['target_end'] == actual['last']
                and integer(row['target_days']) == actual['days']
                and integer(row['rain_hourly_values']) == 24*actual['days']
                and integer(row['soil_hourly_values']) == 24*actual['days']-5
                and integer(row['soil_selected_endpoints']) == 4*actual['days']
                and row['rain_first_hour_utc'] == actual['first']+'T01:00:00Z'
                and row['soil_first_hour_utc'] == actual['first']+'T06:00:00Z'
                and row['rain_last_hour_utc'] == row['soil_last_hour_utc'] == closing,
                'Prefix target/hourly-support calendar differs')
    first = contract['first_origin']
    require(first['origin'] == '2021-01-23' and first['history_start'] == '1993-01-01'
            and first['historical_state_dates'] == 10250 and first['prefix_target_days'] == 10130
            and first['recent_GEFS_target_days'] == 120
            and first['recent_GEFS_mean_control_parents'] == 960
            and first['recent_GEFS_selected_fields'] == 1920
            and first['nwm_complete_days'] == 8 and first['glofas_days'] == 28
            and first['gauge_complete_day_T_excluded'] is True,
            'First-origin calendar or mean/control scope differs')
    bridge = inventory['rolling_GEFS_first_origin']
    require((bridge['day_issue_pairs'], bridge['mean_control_parents_before_verified_reuse'],
             bridge['variable_fields_before_verified_reuse']) == (120, 960, 1920)
            and bridge['parents_per_day'] == 8 and bridge['selected_variable_fields_per_parent'] == 2
            and bridge['lead_hours'] == [54, 60, 66, 72], 'Recent GEFS mean/control dependencies differ')
    gauge_months = month_days(date(1993, 1, 1), date(2021, 1, 22))
    require(len(gauge_months) == 337 and sum(x['days'] for x in gauge_months) == 10249,
            'Eligible gauge calendar differs')
    return expected, gauge_months


def nldas_envelope(proposal):
    expected = dict(months=333, authentication_requests=333, scientific_requests=666,
        total_requests=999, authentication_body_bytes_per_month=16384,
        precipitation_body_bytes_per_month=65536, soil_body_bytes_per_month=65536,
        response_header_bytes_per_request=16384, attempts_per_declared_request=1)
    require(all(integer(proposal[k], k) == value for k, value in expected.items()),
            'Inherited prefix proposal changed')
    body = 333*(16384+2*65536)
    header = 999*16384
    require(proposal['proposed_response_body_upper_bound_bytes'] == body == 49102848
            and proposal['proposed_response_header_upper_bound_bytes'] == header == 16367616
            and proposal['retries_included'] is False
            and proposal['full_history_authorization_granted'] is False,
            'Inherited response envelope or authority changed')
    return dict(pricing_state='KNOWN_BOUNDED_PROSPECTIVE_COMPONENT_ENVELOPE',
        request_attempts=999, authentication_attempts=333, scientific_attempts=666,
        response_body_bytes_cap=body, response_header_bytes_cap=header,
        retries_included=False, authentication_reuse_assumed=False,
        additional_auth_after_failure_included=False, acquisition_authorized=False,
        completion_guaranteed=False, upper_bound_scope='ONLY_DECLARED_999_RESPONSE_ATTEMPTS',
        excludes=['retries', 'new authentication after failure', 'new metadata or source investigation',
                  'private credential retention', 'native compression and derived output',
                  'temporary disk', 'all other input components', 'pre-1993 carry-in'])


def normal_cost(attempts, body, header, uncertain_body=0, uncertain_header=0):
    result = dict(attempts=integer(attempts), body_bytes=integer(body),
                  header_bytes=None if header is None else integer(header),
                  uncertain_body_bytes=integer(uncertain_body),
                  uncertain_header_bytes=None if uncertain_header is None else integer(uncertain_header))
    require(result['uncertain_body_bytes'] <= result['body_bytes'] and
            (header is None and uncertain_header is None or header is not None
             and uncertain_header is not None and uncertain_header <= header),
            'Uncertainty exceeds charged exposure or is incorrectly zeroed')
    return result


def replay_nldas_ledger(receipt, evidence):
    raw, _ = evidence.raw(receipt['ledger']['path'], receipt['ledger'])
    require(raw.endswith(b'\n'), 'Unclosed NLDAS ledger')
    active = None
    attempts = 0
    summed = dict(body_wire_bytes=0, header_bytes=0, uncertain_body_bytes=0, uncertain_header_bytes=0)
    per_request = {}
    fragments = dict(body=0, header=0, uncertain_body=0, uncertain_header=0)
    for line in raw.splitlines():
        row = finite_json(line)
        event = row['event']
        if event == 'request':
            require(active is None and row['name'] not in per_request, 'Repeated or unsettled NLDAS request')
            active = row
            attempts += 1
            fragments = dict(body=0, header=0, uncertain_body=0, uncertain_header=0)
        elif event == 'wire_charge':
            require(active is not None and row['name'] == active['name'] and row['part'] in ('body', 'header'),
                    'Orphan NLDAS wire fragment')
            part = row['part']
            fragments[part] += integer(row['observed_bytes'])+integer(row['uncertain_bytes'])
            fragments['uncertain_'+part] += row['uncertain_bytes']
        elif event == 'response_headers':
            require(active is not None and row['name'] == active['name'], 'Orphan NLDAS response header')
        elif event == 'request_settled':
            require(active is not None and row['name'] == active['name'], 'Orphan NLDAS settlement')
            require(row['body_wire_bytes'] == fragments['body']
                    and row['header_bytes'] == fragments['header']
                    and row['uncertain_body_bytes'] == fragments['uncertain_body']
                    and row['uncertain_header_bytes'] == fragments['uncertain_header']
                    and row['body_wire_bytes'] <= active['body_reservation']
                    and row['header_bytes'] <= active['header_reservation'], 'NLDAS fragment/settlement cost differs')
            for key in summed:
                summed[key] += integer(row[key])
            per_request[row['name']] = {key: row[key] for key in summed}
            active = None
        else:
            raise ValueError('Unexpected NLDAS accounting event')
    require(active is None and attempts == receipt['attempts'] and summed == receipt['costs'],
            'NLDAS ledger is unsettled or summary differs')
    return normal_cost(attempts, summed['body_wire_bytes'], summed['header_bytes'],
                       summed['uncertain_body_bytes'], summed['uncertain_header_bytes']), per_request


def replay_gauge_ledger(receipt, evidence):
    account = receipt['accounting']
    require(account['unsettled_or_ambiguous'] is False and account['within_limits'] is True,
            'Settled gauge accounting required even if scientific status is HOLD')
    raw, _ = evidence.raw(account['ledger']['path'], account['ledger'])
    require(raw.endswith(b'\n'), 'Unclosed gauge ledger')
    rows = [finite_json(line) for line in raw.splitlines()]
    requests = [x for x in rows if x['event'] == 'request']
    settled = [x for x in rows if x['event'] == 'request_settled']
    require(len(requests) == len(settled) == 1 and settled[0]['attempts'] == 1
            and all(x['event'] in ('request', 'response_headers', 'request_settled') for x in rows)
            and rows[0]['event'] == 'request' and rows[-1]['event'] == 'request_settled',
            'Exactly one closed gauge request required')
    row = settled[0]
    cost = normal_cost(1, row['cumulative_body_wire_bytes'], row['cumulative_header_bytes'],
                       row['uncertain_body_bytes'], row['uncertain_header_bytes'])
    old = account['costs']
    require(cost == normal_cost(old['attempts'], old['body'], old['header'],
                               old['uncertain_body'], old['uncertain_header']), 'Gauge ledger/receipt cost differs')
    return cost


def ceil_ratio(numerator, denominator):
    integer(numerator)
    require(type(denominator) is int and denominator > 0, 'Positive rate denominator required')
    value = Fraction(numerator, denominator)
    return (value.numerator+value.denominator-1)//value.denominator


def gauge_scenarios(months, sample):
    points = integer(sample['summary']['native_points'])
    require(points == 2977 and sample['summary']['requested_days'] == 31
            and sample['summary']['largest_observed_spacing_seconds'] == 900,
            'Declared 31-day, 15-minute empirical gauge example required')
    native = integer(sample['native_archive']['uncompressed_bytes'])
    gzip = integer(sample['native_archive']['gzip']['bytes'])
    body = sample['accounting']['costs']['body']
    header = sample['accounting']['costs']['header']
    result = []
    for cadence in (15, 5, 1):
        ppd = 1440//cadence
        daily_counts = [x['days']*ppd+1 for x in months]
        requested_points = sum(daily_counts)
        pages = sum((value+9999)//10000 for value in daily_counts)
        result.append(dict(cadence_minutes=cadence, monthly_chunks=len(months),
            calendar_days=sum(x['days'] for x in months),
            unique_points_if_dense=sum(x['days'] for x in months)*ppd+1,
            monthly_requested_points_including_shared_midnights=requested_points,
            duplicate_month_boundary_points=len(months)-1,
            theoretical_page_requests_at_10000_points=pages,
            maximum_points_per_month=max(daily_counts),
            one_page_per_month_sufficient_if_dense=max(daily_counts) <= 10000,
            estimated_body_bytes=ceil_ratio(body*requested_points, points),
            estimated_header_bytes=header*pages,
            estimated_uncompressed_native_bytes=ceil_ratio(native*requested_points, points),
            estimated_gzip_native_bytes=ceil_ratio(gzip*requested_points, points),
            estimate_is_upper_bound=False, estimate_is_acquisition_authority=False,
            historical_cadence_assumed_not_established=True,
            authentication_assumption='Repeat the sampled public API route without added authentication; not a service guarantee',
            omissions=['cadence changes or events denser than this scenario', 'pagination overlap/format changes',
                       'retries and new discovery', 'quality-policy resolution', 'derived output and scratch']))
    return result


def unique_spent_packets(packets):
    """A ledger can occur only once, including inside a composite summary."""
    seen = {}
    kept = []
    for row in packets:
        row = dict(row, ledger_refs=sorted(row['ledger_refs'], key=lambda ref: ref['path']))
        for ref in row['ledger_refs']:
            reference_shape(ref)
        require(row['ledger_refs'] and len({x['path'] for x in row['ledger_refs']}) == len(row['ledger_refs']),
                'Distinct ledger identities required')
        paths = tuple(sorted(x['path'] for x in row['ledger_refs']))
        overlap = set(paths) & set(seen)
        if overlap:
            previous = seen[next(iter(overlap))]
            require(tuple(sorted(x['path'] for x in previous['ledger_refs'])) == paths
                    and previous['ledger_refs'] == row['ledger_refs'] and previous['charged_cost'] == row['charged_cost'],
                    'Overlapping ledger groups or changed duplicate charges')
            continue
        require(row['cost_disposition'] == 'SPENT_REMAINS_SPENT', 'Historical expense cannot become a credit')
        for path in paths:
            seen[path] = row
        kept.append(row)
    return kept


def component(name, state='UNPRICED_COMPONENT'):
    return dict(component=name, pricing_state=state, **{key: None for key in UNKNOWN_COSTS},
                reuse_credit_bytes=0, source_qualified=False, acquisition_authorized=False,
                complete_consumed_support=False)


def build(inventory_path=INVENTORY, dependency_contract_path=CONTRACT, *, receipt_paths=None):
    evidence = Evidence()
    inventory, inventory_ref = evidence.document(inventory_path)
    contract, contract_ref = evidence.document(dependency_contract_path)
    require(contract['retained_inventory'] == inventory_ref, 'Dependency contract/inventory identity differs')
    prefix_months, gauge_months = validate_calendar(inventory, contract)
    paths = RECEIPTS if receipt_paths is None else receipt_paths
    require(set(paths) == set(RECEIPTS), 'Exact bounded receipt set required')
    loaded = {key: evidence.document(path) for key, path in paths.items()}
    spent = []
    def packet(name, receipt_ref, ledgers, cost, verification):
        spent.append(dict(packet=name, receipt=receipt_ref, ledger_refs=ledgers,
            charged_cost=cost, cost_disposition='SPENT_REMAINS_SPENT', verification_scope=verification,
            future_acquisition_credit_bytes=0))

    month, month_ref = loaded['nldas_month']
    month_cost, month_requests = replay_nldas_ledger(month, evidence)
    replay, replay_ref = loaded['nldas_month_replay']
    require(replay['parent_receipt'] == month_ref and replay['costs'] == month['costs']
            and replay['attempts'] == month['attempts'] and replay['wire_fragment_sums_replayed'] is True,
            'Independent NLDAS cost replay differs')
    packet('nldas_month_format_example', month_ref, [month['ledger']], month_cost,
           'Small immutable ledger fragments and prior independent replay checked')
    envelope = nldas_envelope(inventory['nldas_month_cost_proposal'])
    prefix = component('nldas_prefix_rain_and_soil_with_authentication', envelope['pricing_state'])
    prefix.update(request_attempts=999, response_body_bytes=49102848, response_header_bytes=16367616,
                  prospective_envelope=envelope)
    require(set(month_requests) == {'earthdata_auth', 'precipitation', 'soil'}, 'Exact observed NLDAS month request set required')
    samples = {r['name']: r for r in month['records']}
    require(set(samples) == {'precipitation', 'soil'}, 'Exact observed NLDAS response pair required')
    comparisons = {row['variable']: row for row in month['comparisons']}
    require(set(comparisons) == {'precipitation', 'soil'}
            and comparisons['precipitation']['service_rows'] == 744
            and comparisons['soil']['service_rows'] == 739
            and all(row['exact_hourly_calendar_qualified'] is True
                    and row['all31_daily_partitions_checked'] is True for row in comparisons.values()),
            'Observed monthly response-rate denominator is unverified')
    body_estimate = 333*month_requests['earthdata_auth']['body_wire_bytes']
    body_estimate += ceil_ratio(samples['precipitation']['uncompressed_bytes']*243120, 744)
    body_estimate += ceil_ratio(samples['soil']['uncompressed_bytes']*241455, 739)
    prefix['observed_format_scenario'] = dict(
        basis_receipt=month_ref, basis_period='January 2021; output format example outside the older prefix',
        estimated_response_body_bytes=body_estimate,
        estimated_response_header_bytes=333*month_cost['header_bytes'],
        estimated_native_gzip_bytes=ceil_ratio(samples['precipitation']['native_gzip']['bytes']*243120, 744)
            +ceil_ratio(samples['soil']['native_gzip']['bytes']*241455, 739),
        estimate_is_upper_bound=False, estimate_is_acquisition_authority=False,
        scientific_cohort_equivalence_inferred=False, authentication_body_retained=False,
        warns='Variable textual values and compression ratios vary. Empirical size estimates are not response or storage caps.')
    prefix['next_pricing_step'] = 'Specify native/derived retention and scratch caps, then separately admit the 999-attempt proposal after source qualification.'

    gauge_summary, gauge_summary_ref = loaded['gauge_summary']
    child_receipts = []
    for child in gauge_summary['months']:
        item = evidence.checked(child['receipt'])
        cost = replay_gauge_ledger(item, evidence)
        packet('gauge_month_'+item['month'], child['receipt'], [item['accounting']['ledger']], cost,
               'Small settled ledger and child receipt checked; HOLD does not erase downloaded bytes')
        child_receipts.append(item)
    require(len(child_receipts) == 2 and {x['month'] for x in child_receipts} == {'201001', '202212'},
            'Exact two contrasting gauge captures required')
    require(sum(x['accounting']['costs']['body'] for x in child_receipts) == gauge_summary['costs']['body']
            and sum(x['accounting']['costs']['header'] for x in child_receipts) == gauge_summary['costs']['header']
            and sum(x['accounting']['costs']['attempts'] for x in child_receipts) == gauge_summary['costs']['attempts'],
            'Gauge parent/child aggregate costs differ')
    late = next(x for x in child_receipts if x['month'] == '202212')
    gauge = component('gauge_history', 'OBSERVED_PRICED_SCENARIOS_NOT_CAP')
    gauge.update(eligible_training_target_start='1993-01-01', eligible_training_target_end='2021-01-22',
        eligible_training_dates=10249, state_calendar_dates=10250, monthly_chunks=337,
        final_closing_endpoint_utc='2021-01-23T00:00:00Z', complete_day_T_included=False,
        empirical_scenarios=gauge_scenarios(gauge_months, late), basis=gauge_summary_ref,
        next_pricing_step='Resolve legacy quality encoding and historical cadence/pagination; set explicit whole-history response, retention and scratch caps before acquisition.')

    recent = component('gefs_recent_weather')
    recent.update(target_days=120, mean_control_parent_count=960, selected_fields=1920,
        lead_hours=[54, 60, 66, 72], native_retention_layout='Immutable selected messages stored once per exact parent generation',
        next_pricing_step='Finish the existing metadata qualification, then enumerate exact mean/control index/message ranges and source identities for all 960 parents; price attempts and retained evidence.')
    old_bridge, old_bridge_ref = loaded['older_31member_bridge']
    require(old_bridge['verified_days'] and all(x['members'] == 31 for x in old_bridge['verified_days']),
            'Older bridge sample representation differs')
    recent['excluded_incompatible_estimate'] = dict(receipt=old_bridge_ref, members=31,
        used_as_mean_control_bound=False, cost_credit_bytes=0,
        reason='Older 31-member message-size extrapolation does not price the current mean/control recipe.')

    future = component('gefs_future_weather', 'UNPRICED_INCREMENTAL_WITH_RETAINED_CANDIDATE')
    completion, completion_ref = loaded['gefs_first_completion']
    validation, validation_ref = loaded['gefs_first_validation']
    require(completion['origin'] == '2021-01-23' and completion['daily_rows'] == 28
            and completion['mean_control_parents'] == 224 and completion['native_fields'] == 448
            and completion['source_adopted'] is False and validation['completion'] == completion_ref
            and validation['source_adopted'] is False, 'Retained first-origin weather scope differs')
    future.update(target_days=28, retained_mean_control_parents=224, retained_selected_fields=448,
        observed_candidate_evidence=dict(completion=completion_ref, validation=validation_ref,
            daily_table=completion['daily_means'], native_provenance_document=completion['native_provenance'],
            weather_summary=validation['weather_summary'], descriptor_only_native_content_not_read=True),
        next_pricing_step='Qualify exact retained source/edition/spatial/UTC identity and acceptance; only then prove any cache reuse and cost remaining work. Existing numerical completion is not adoption.')
    forecast, forecast_ref = loaded['gefs_future_summary']
    require(forecast['origin_count'] == 51 and forecast['counter_scope'] == 'RESPONSE_BODY_BYTES;RAW_HTTP_HEADERS_NOT_MEASURED'
            and forecast['composite_uncertain_bytes'] == 0, 'Future GEFS aggregate accounting scope differs')
    packet('gefs_later_campaign_and_final_supplement', forecast_ref,
        [forecast['old_ledger'], forecast['supplemental_ledger']],
        normal_cost(forecast['composite_attempts'], forecast['composite_charged_body_bytes'], None, 0, None),
        'Bound small independent composition report; large source ledgers not reread; headers remain unknown')
    failed, failed_ref = loaded['gefs_failed_ancestor']
    require(failed['status'] == 'failed' and failed['source_adopted'] is False,
            'Preserved failed GEFS ancestor required')
    counter = failed['counters']
    packet('gefs_failed_first_campaign_ancestor', failed_ref, [failed['ledger']],
        normal_cost(counter['request_attempts'], counter['bytes'], None, counter['uncertain_bytes'], None),
        'Bound failed-ancestor receipt; distinct ledger identity, no refund or reallocation inferred')

    nwm_history = component('nwm_history')
    nwm_history['next_pricing_step'] = 'Choose edition-qualified version/reach correspondence for history and labelled gap fills; inventory exact existing point chunks and missing source requests.'
    nwm_future = component('nwm_future', 'UNPRICED_INCREMENTAL_WITH_SCOPED_NATIVE_SAMPLES')
    for name in ('nwm_metadata', 'nwm_native'):
        item, ref = loaded[name]
        require(item['source_adopted'] is False and item['accepted_for_model_inputs'] is False
                and item['accounting_status'] == 'SETTLED_DURABLE_LEDGER_REPLAYED', 'Settled scoped NWM accounting required')
        c = item['costs']
        packet(name, ref, [item['ledger']], normal_cost(c['attempts'], c['body'], c['header'],
            c['uncertain_body'], c['uncertain_header']),
            'Bound settled native receipt; cached blocks and source ledger not reread')
    native, native_ref = loaded['nwm_native']
    january = [x for x in native['records'] if x['selected']['issue'] == '2021-01-23']
    require(len(january) == 1 and january[0]['exact_match_feature_ids'] == [17684066],
            'Scoped January native attribution differs')
    nwm_future.update(target_days=8, ensemble_member_days=56,
        native_parent_count_for_full_support=None,
        observed_sample=dict(receipt=native_ref, issue='2021-01-23', member=1, lead_hours=12,
            parent_bytes=january[0]['object_bytes'], parent_generation=january[0]['generation'],
            sampled_archived_feature_id=17684066, sample_prices_full_forecast=False),
        next_pricing_step='Qualify the study-gauge reach for the actual production version, enumerate its complete native issue/member/lead schedule, then price exact ranges. Two sampled parents do not price 56 member-days.')

    glofas_history = component('glofas_history')
    glofas_history['next_pricing_step'] = 'Bind eligible historical source editions, geographic candidate and existing time chunks; distinguish reusable bytes from missing data and provenance requests.'
    glofas_future = component('glofas_future', 'UNPRICED_INCREMENTAL_WITH_RETAINED_CANDIDATE')
    glofas, glofas_ref = loaded['glofas_forecasts']
    originals = [x for x in glofas['origins'] if x['origin'] == '2021-01-23']
    require(len(originals) == 1 and originals[0]['passed'] is True
            and originals[0]['compared_member_days'] == 1428, 'Retained GloFAS first-origin support differs')
    glofas_future.update(target_days=28, ensemble_member_days=1428,
        observed_retained_asset=dict(receipt=glofas_ref, native_parent=originals[0]['native_grib'],
            request=originals[0]['request'], cached_point_table=originals[0]['cached_csv'],
            native_array_read=False, fresh_native_content_hash_checked=False,
            historical_acquisition_body_bytes=None, historical_acquisition_header_bytes=None),
        next_pricing_step='Resolve source edition/publication and exact geographic identity; qualify retained native parent reuse. If recovery is needed, price the legacy provider delivery route before requesting it.')

    packets = unique_spent_packets(spent)
    components = [gauge, prefix, recent, future, nwm_history, nwm_future, glofas_history, glofas_future]
    _, source_ref = evidence.raw(Path(__file__).resolve())
    result = dict(kind='first_qualified_bundle_incremental_pricing_v1', schema_version=1,
        source=source_ref,
        diagnostic_only=True, pricing_complete=False, inventory=inventory_ref, dependency_contract=contract_ref,
        first_origin='2021-01-23', scope=dict(history_start='1993-01-01', state_dates=10250,
            eligible_complete_gauge_training_dates=10249, nldas_prefix_months=333, nldas_prefix_days=10130,
            recent_GEFS_days=120, recent_GEFS_parents=960, recent_GEFS_fields=1920,
            statistical_input_specifications_selected=None, carry_in_before1993_priced=False),
        components=components, spent_packet_cost_examples=packets,
        spent_scope='Selected already charged ledgers and summary groups; not a complete project expense inventory or an incremental acquisition total.',
        observed_spent_costs_are_not_added_to_incremental_price=True,
        total_incremental_acquisition_bytes=None, total_incremental_retention_bytes=None,
        total_peak_disk_bytes=None, unknown_cost_is_not_zero=True,
        cache_credit_bytes=0, source_or_cache_relabelled=False,
        storage_obligations=dict(older_individual_member_inventory_reserved_bytes=40*1024**3,
            older_reservation_released=False, candidate_cap_increased=False,
            existing_native_plus_new_conversion_can_coexist=True, cleanup_credit_assumed=False,
            required_peak_terms=['all inherited reservations', 'immutable new native evidence',
                'derived shared chunks', 'control and source metadata', 'concurrent scratch',
                'in-flight uncertain exposure', 'fixed free-space reserve'],
            incremental_native_derived_scratch_bounds_complete=False,
            shared_chunks_count_once_per_source_edition_and_hash=True),
        all_incremental_components_fresh_authority_required=True,
        source_qualification_and_independent_support_still_required=True,
        evidence_refs=list(evidence.refs.values()), evidence_read_bytes=evidence.read_bytes,
        maximum_evidence_file_bytes=MAX_FILE, maximum_evidence_read_bytes=MAX_READ,
        network_requests=0, native_arrays_read=0, scalar_archive_scans=0, model_fits_started=0,
        accepted_for_model_inputs=False, source_adopted=False, fitting_authorized=False,
        article_changed=False, full_history_acquisition_authorized=False)
    require(len((json.dumps(result, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()) <= MAX_REPORT,
            'Compact pricing report bound exceeded')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, default=INVENTORY)
    parser.add_argument('--dependency-contract', type=Path, default=CONTRACT)
    args = parser.parse_args()
    print(json.dumps(build(args.inventory, args.dependency_contract), indent=2,
                     sort_keys=True, allow_nan=False))
