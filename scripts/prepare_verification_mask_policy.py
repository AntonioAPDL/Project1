#!/usr/bin/env python3
"""Apply a prospective verification-only quality policy to immutable gauge data.

No acquisition, interpolation, training view or model inference is performed.
The prior native/numerical packet and its conservative diagnostic are preserved.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, datetime, timedelta, timezone
import gzip
import hashlib
import io
import json
import os
from pathlib import Path

import audit_verification_gauge_outputs as numerical

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
PACKET = BASE/'physical_input_readiness_20261210_r01/gauge/verification_r01'
OUTPUT = BASE/'source_shared_release_20261210_r01/history/verification_policy_r01'
POLICY_ID = 'approved_utc_discharge_allow_revised_exclude_estimated_v1'
REFERENCES = [
    'https://water.usgs.gov/osw/RevisionsGuidance.html',
    'https://api.waterdata.usgs.gov/ogcapi/v1/collections/continuous/schema?f=html',
    'https://doi-usgs.github.io/dataretrieval-python/reference/waterdata.html',
]
MAX_OUTPUT = 512*1024
require = numerical.require


def identity(path):
    p = Path(path)
    require(p.is_file() and not p.is_symlink(), 'Regular evidence required')
    raw = p.read_bytes()
    return dict(path=str(p.resolve()), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def native_flags(value):
    """Decode only actual native string/list containers, without normalizing labels."""
    require(value is None or isinstance(value, str) or
            type(value) is list and all(type(v) is str for v in value),
            'Unreviewed native qualifier container')
    if value is None or value == '':
        return ()
    return tuple(value) if type(value) is list else (value,)


def assess_native(raw, first_day, end_exclusive):
    """Closed UTC-day sample quality, conditional on unchanged numerical eligibility."""
    values, _ = numerical.literal_days(raw, first_day, end_exclusive)
    samples = {}
    vocabulary = Counter()
    for feature in json.loads(raw)['features']:
        p = feature['properties']; flags = native_flags(p.get('qualifier'))
        when = numerical.stamp(p['time'])
        vocabulary[json.dumps(p.get('qualifier'), separators=(',', ':'))] += 1
        # The literal numerical oracle has already checked identity and uniqueness.
        samples[when] = dict(approved=p['approval_status'] == 'Approved', flags=flags)
    rows = []
    for value in values:
        start = numerical.midnight(value['date']); end = start+timedelta(days=1)
        day = [samples[t] for t in sorted(samples) if start <= t <= end]
        all_approved = bool(day) and all(s['approved'] for s in day)
        flags = sorted({flag for s in day for flag in s['flags']})
        primary = value['numerically_complete'] and all_approved and set(flags) <= {'REVISED'}
        # Preserve the earlier diagnostic exactly: even a native empty array was
        # conservatively considered an additional opaque qualifier by that parser.
        strict = value['quality']
        rows.append(dict(date=value['date'], numerically_complete=value['numerically_complete'],
                         primary_eligible=primary, strict_sensitivity_eligible=strict,
                         all_samples_approved=all_approved,
                         native_qualifier_labels=json.dumps(flags, separators=(',', ':')),
                         training_use_permitted=False))
    return rows, dict(vocabulary)


def csv_bytes(rows):
    require(bool(rows), 'Nonempty table required')
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]))
    writer.writeheader(); writer.writerows(rows)
    return buf.getvalue().encode()


def aggregate(daily, pairs):
    by_day = {r['date']: r for r in daily}
    require(len(by_day) == len(daily), 'Duplicate outcome dates')
    result = []
    for horizon in (8, 28):
        for role in ('calibration', 'separation', 'assessment', 'illustration'):
            selected = [p for p in pairs if p['study_role'] == role and p['forecast_day'] <= horizon]
            origins = sorted({p['origin'] for p in selected})
            row = dict(horizon_days=horizon, study_role=role, origins=len(origins), registered_pairs=len(selected))
            for field, label in (('numerically_complete', 'numerical'), ('primary_eligible', 'primary'),
                                 ('strict_sensitivity_eligible', 'strict_sensitivity')):
                row[label+'_pairs'] = sum(by_day[p['target_date']][field] for p in selected)
                row[label+'_complete_origins'] = sum(
                    all(by_day[p['target_date']][field] for p in selected if p['origin'] == origin)
                    for origin in origins)
            result.append(row)
    return result


def build():
    # This independently replays all old archives, Decimal integrals, boundaries,
    # calendars and durable settlements. It makes no network request or write.
    replay = numerical.verify()
    require(replay['status'] == 'PASS', 'Existing numerical packet must independently pass')
    receipt_ref = identity(PACKET/'receipt.json')
    receipt = numerical.document(receipt_ref)
    plan = numerical.document(receipt['plan'])
    chunks = {c['month']: c for c in plan['calendar']['chunks']}
    refs = receipt['monthly_receipts']+[receipt['reused_december_receipt']]
    daily = []; native = []; vocabulary = Counter()
    for ref in refs:
        month = numerical.document(ref)
        archive = month.get('archive', month.get('native_archive'))
        packed = numerical.file_bytes(archive['gzip'])
        raw = gzip.decompress(packed)
        require(len(raw) == archive['uncompressed_bytes'] <= numerical.MAX_BODY and
                hashlib.sha256(raw).hexdigest() == archive['uncompressed_sha256'],
                'Unchanged native content required')
        chunk = chunks[month['month']]
        rows, labels = assess_native(raw, chunk['start_day'], chunk['end_exclusive'])
        daily.extend(rows); vocabulary.update(labels); native.append(archive['gzip'])
    daily.sort(key=lambda r:r['date'])
    require([r['date'] for r in daily] == plan['calendar']['dates'], 'Exact registered outcome dates required')
    original = list(csv.DictReader(io.StringIO(numerical.file_bytes(receipt['daily_outcomes.csv']).decode())))
    for old, new in zip(original, daily):
        require(old['date'] == new['date'] and old['numerically_complete'] == str(new['numerically_complete']) and
                old['unadopted_quality_candidate_complete'] == str(new['strict_sensitivity_eligible']),
                'Numerical or strict diagnostic mask changed')
    by_day = {r['date']: r for r in daily}
    original_pairs = list(csv.DictReader(io.StringIO(numerical.file_bytes(receipt['origin_targets.csv']).decode())))
    pairs = []
    for p in original_pairs:
        d = by_day[p['target_date']]
        pairs.append(dict(origin=p['origin'], study_role=p['study_role'], forecast_day=int(p['forecast_day']),
                          target_date=p['target_date'], numerical_eligible=d['numerically_complete'],
                          primary_eligible=d['primary_eligible'],
                          strict_sensitivity_eligible=d['strict_sensitivity_eligible'],
                          training_use_permitted=False))
    summary = aggregate(daily, pairs)
    report = dict(kind='verification_quality_policy_release_v1', status='OUTCOME_QUALITY_POLICY_APPLIED',
        policy_id=POLICY_ID, policy_adopted=True,
        adoption_authority='Owner instruction to implement the plan and exercise authority for important decisions',
        scientific_basis=dict(primary='Numerically complete; every supporting sample Approved; qualifiers empty or REVISED',
                              estimated='ESTIMATED excluded from primary',
                              unknown='Any other native qualifier excluded and retained',
                              strict_sensitivity='Existing approved/no-other-flag diagnostic retained exactly',
                              revised='USGS surface-water revision procedures mark corrected computed discharges Revised and re-approve the affected period',
                              references=REFERENCES),
        numerical_operator=dict(utc_midnight_endpoints='Actual native observations required',
                                maximum_spacing_seconds=3600, interpolation=False,
                                operator='Piecewise linear trapezoidal integration over the complete UTC day'),
        recorded_at_utc=datetime.now(timezone.utc).isoformat(),
        parent_receipt=receipt_ref, numerical_replay_source=identity(numerical.__file__),
        producer_source=identity(__file__), native_archives=native,
        native_qualifier_container_counts=dict(vocabulary), unique_dates=len(daily), origin_target_pairs=len(pairs),
        numerical_days=sum(d['numerically_complete'] for d in daily),
        primary_days=sum(d['primary_eligible'] for d in daily),
        strict_sensitivity_days=sum(d['strict_sensitivity_eligible'] for d in daily),
        numerical_pairs=sum(p['numerical_eligible'] for p in pairs),
        primary_pairs=sum(p['primary_eligible'] for p in pairs),
        strict_sensitivity_pairs=sum(p['strict_sensitivity_eligible'] for p in pairs),
        numerical_missing_dates=[d['date'] for d in daily if not d['numerically_complete']],
        primary_quality_excluded_numerical_dates=[d['date'] for d in daily if d['numerically_complete'] and not d['primary_eligible']],
        role_horizon_summary=summary, verification_only=True, training_use_permitted=False,
        historical_publication_reconstructed=False, comparison_mask_final=False,
        comparison_native_forecast_support_still_required=True, source_adopted=False,
        input_release_accepted=False, fitting_authorized=False, model_fits_started=0,
        network_requests=0, original_packet_modified=False, article_changed=False)
    return report, {'daily_policy.csv':csv_bytes(daily), 'origin_target_policy.csv':csv_bytes(pairs),
                    'role_horizon_summary.csv':csv_bytes(summary)}


def execute():
    import shared_release_resources as resources
    report, tables = build()
    require(sum(map(len, tables.values()))+65536 <= MAX_OUTPUT, 'Bounded policy packet required')
    with resources.packet_lock():
        require(not OUTPUT.exists(), 'Fresh policy output required')
        resources.guard(sum(map(len, tables.values()))+65536, packet='history')
        OUTPUT.mkdir(parents=True)
        for name, raw in tables.items():
            resources.guard(len(raw), packet='history')
            with (OUTPUT/name).open('xb') as stream:
                stream.write(raw); stream.flush(); os.fsync(stream.fileno())
            report[name] = identity(OUTPUT/name)
        report['resource_authorization'] = identity(resources.ROOT/'resource.authorization.json')
        resources.save(OUTPUT/'receipt.json', report, packet='history')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='Write only after the separate resource gate admits the offline package')
    args = parser.parse_args()
    require(args.write, 'Use --write for the admitted offline package; import build() for read-only replay')
    result = execute()
    print(json.dumps({k:result[k] for k in ('status','primary_days','primary_pairs','strict_sensitivity_days','network_requests')}))
