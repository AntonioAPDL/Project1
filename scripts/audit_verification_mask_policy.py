#!/usr/bin/env python3
"""Independent native-flag/calendar replay of the verification-only quality policy.

Does not import the quality-policy producer or modify earlier native evidence.
The existing Decimal auditor separately establishes numerical eligibility.
"""
import argparse
from collections import Counter
import csv
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
import io
import json
from pathlib import Path

import audit_verification_gauge_outputs as decimal_audit

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
OUTPUT = BASE/'source_shared_release_20261210_r01/history/verification_policy_r01'
POLICY_ID = 'approved_utc_discharge_allow_revised_exclude_estimated_v1'


def require(value, message):
    if not value:
        raise ValueError(message)


def ref(path):
    p = Path(path); require(p.is_file() and not p.is_symlink(), 'Regular policy evidence required')
    raw = p.read_bytes()
    return dict(path=str(p.resolve()), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def checked(identity):
    require(ref(identity['path']) == identity, 'Policy evidence changed')
    return Path(identity['path']).read_bytes()


def rows(identity):
    return list(csv.DictReader(io.StringIO(checked(identity).decode())))


def truth(value):
    require(value in ('True', 'False'), 'Literal boolean CSV cell required')
    return value == 'True'


def literal_quality(raw, dates):
    """Separate direct native interpretation; unknown labels never gain eligibility."""
    samples = {}
    for feature in json.loads(raw)['features']:
        p = feature['properties']; qualifier = p.get('qualifier')
        require(qualifier is None or type(qualifier) in (str,list), 'Unsupported native qualifier container')
        if type(qualifier) is list:
            require(all(type(x) is str for x in qualifier), 'Native flag labels must be strings')
            labels = qualifier
        elif qualifier is None or qualifier == '':
            labels = []
        else:
            labels = [qualifier]
        when = datetime.fromisoformat(p['time'].replace('Z', '+00:00'))
        require(when.utcoffset() == timedelta(0) and when not in samples, 'Unique native UTC samples required')
        samples[when] = (p['approval_status'] == 'Approved', labels)
    answer = {}
    for day in dates:
        start = datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
        end = start+timedelta(days=1)
        selected = [v for t,v in sorted(samples.items()) if start <= t <= end]
        approved = bool(selected) and all(a for a,_ in selected)
        labels = sorted({label for _,ls in selected for label in ls})
        answer[day] = dict(all_samples_approved=approved, labels=labels,
                           approved_revised_only=approved and all(label == 'REVISED' for label in labels))
    return answer


def verify(path=OUTPUT/'receipt.json'):
    prior = decimal_audit.verify()
    require(prior['status'] == 'PASS', 'Unchanged parent numerical packet must pass')
    receipt_ref = ref(path); receipt = json.loads(checked(receipt_ref))
    checked(receipt['producer_source']); checked(receipt['numerical_replay_source'])
    require(receipt['kind'] == 'verification_quality_policy_release_v1' and
            receipt['status'] == 'OUTCOME_QUALITY_POLICY_APPLIED' and receipt['policy_id'] == POLICY_ID and
            receipt['policy_adopted'] is True and receipt['verification_only'] is True and
            receipt['training_use_permitted'] is False and receipt['historical_publication_reconstructed'] is False and
            receipt['comparison_mask_final'] is False and receipt['comparison_native_forecast_support_still_required'] is True and
            receipt['source_adopted'] is False and receipt['input_release_accepted'] is False and
            receipt['fitting_authorized'] is False and receipt['network_requests'] == receipt['model_fits_started'] == 0,
            'Verification-only policy scope differs')
    parent = json.loads(checked(receipt['parent_receipt']))
    require(receipt['parent_receipt'] == prior['parent_receipt'], 'Wrong parent verification packet')
    parent_daily = rows(parent['daily_outcomes.csv']); parent_pairs = rows(parent['origin_targets.csv'])
    plan = json.loads(checked(parent['plan']))
    native_results = {}; native_refs = []
    months = parent['monthly_receipts']+[parent['reused_december_receipt']]
    for month_ref in months:
        month = json.loads(checked(month_ref)); archive = month.get('archive',month.get('native_archive'))
        raw = gzip.decompress(checked(archive['gzip']))
        require(len(raw) == archive['uncompressed_bytes'] and
                hashlib.sha256(raw).hexdigest() == archive['uncompressed_sha256'], 'Native gauge bytes differ')
        chunk = next(c for c in plan['calendar']['chunks'] if c['month'] == month['month'])
        dates = [r['date'] for r in parent_daily if chunk['start_day'] <= r['date'] < chunk['end_exclusive']]
        current = literal_quality(raw,dates)
        require(not native_results.keys() & current.keys(), 'Duplicate quality day')
        native_results.update(current); native_refs.append(archive['gzip'])
    require(receipt['native_archives'] == native_refs, 'Native policy source closure differs')
    actual_daily = rows(receipt['daily_policy.csv'])
    require([r['date'] for r in actual_daily] == [r['date'] for r in parent_daily], 'Daily quality calendar differs')
    literal = {}
    for old, current in zip(parent_daily,actual_daily):
        q = native_results[old['date']]; numeric = truth(old['numerically_complete'])
        strict = truth(old['unadopted_quality_candidate_complete'])
        primary = numeric and q['approved_revised_only']
        require(truth(current['numerically_complete']) == numeric and truth(current['primary_eligible']) == primary and
                truth(current['strict_sensitivity_eligible']) == strict and
                truth(current['all_samples_approved']) == q['all_samples_approved'] and
                json.loads(current['native_qualifier_labels']) == q['labels'] and
                current['training_use_permitted'] == 'False', 'Independent native quality decision differs')
        literal[old['date']] = dict(numerical=numeric, primary=primary, strict_sensitivity=strict)
    actual_pairs = rows(receipt['origin_target_policy.csv'])
    require(len(actual_pairs) == len(parent_pairs), 'Origin-target count differs')
    for old, current in zip(parent_pairs,actual_pairs):
        require(all(old[k] == current[k] for k in ('origin','study_role','forecast_day','target_date')) and
                current['training_use_permitted'] == 'False', 'Origin-role-lead identity differs')
        expected = literal[current['target_date']]
        require(truth(current['numerical_eligible']) == expected['numerical'] and
                truth(current['primary_eligible']) == expected['primary'] and
                truth(current['strict_sensitivity_eligible']) == expected['strict_sensitivity'],
                'Pair quality mask differs')
    expected_summary = []
    for horizon in (8,28):
        for role in ('calibration','separation','assessment','illustration'):
            selected = [r for r in parent_pairs if int(r['forecast_day']) <= horizon and r['study_role'] == role]
            origins = {r['origin'] for r in selected}
            row = dict(horizon_days=horizon, study_role=role, origins=len(origins), registered_pairs=len(selected))
            for kind in ('numerical','primary','strict_sensitivity'):
                row[kind+'_pairs'] = sum(literal[r['target_date']][kind] for r in selected)
                row[kind+'_complete_origins'] = sum(all(literal[r['target_date']][kind] for r in selected
                                                        if r['origin'] == origin) for origin in origins)
            expected_summary.append(row)
    require(receipt['role_horizon_summary'] == expected_summary, 'Independent role/horizon totals differ')
    summary_rows = rows(receipt['role_horizon_summary.csv'])
    require(len(summary_rows) == len(expected_summary) and all(
        all(actual[k] == str(v) for k,v in expected.items())
        for actual,expected in zip(summary_rows,expected_summary)), 'Summary CSV differs')
    expected_counts = dict(unique_dates=len(literal), origin_target_pairs=len(actual_pairs))
    for label in ('numerical','primary','strict_sensitivity'):
        expected_counts[label+'_days'] = sum(d[label] for d in literal.values())
        expected_counts[label+'_pairs'] = sum(literal[r['target_date']][label] for r in parent_pairs)
    require(all(receipt[k] == v for k,v in expected_counts.items()), 'Policy aggregate counters differ')
    require(receipt['numerical_missing_dates'] == sorted(d for d,q in literal.items() if not q['numerical']) and
            receipt['primary_quality_excluded_numerical_dates'] == sorted(
                d for d,q in literal.items() if q['numerical'] and not q['primary']), 'Exclusion dates differ')
    return dict(kind='independent_verification_quality_policy_replay_v1', status='PASS',
                source=ref(__file__), parent_receipt=receipt_ref, numerical_parent_auditor=ref(decimal_audit.__file__),
                **expected_counts, native_archives_checked=len(native_refs), role_horizon_groups_checked=8,
                producer_quality_functions_called=False, training_use_permitted=False, comparison_mask_final=False,
                network_requests=0, model_fits_started=0, article_changed=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args(); report = verify()
    if args.write:
        import shared_release_resources as resources
        with resources.packet_lock():
            resources.save(OUTPUT/'independent_replay.json', report, packet='history')
    print(json.dumps({k:report[k] for k in ('status','primary_days','primary_pairs','network_requests')}))
