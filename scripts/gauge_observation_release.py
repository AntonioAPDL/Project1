"""Freeze the approved UTC operator and independently check every consumed day."""
from bisect import bisect_left, bisect_right
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from functools import lru_cache
import csv
import hashlib
import io
import json
import math
from pathlib import Path

import gauge_history_continuation as collection
import gauge_boundary_candidate as numeric

audit = collection.audit


def validate_policy(policy):
    audit.need(policy['kind'] == 'utc_gauge_observation_operator_policy' and policy['schema_version'] == 1)
    audit.need(policy['gauge_id'] == 'USGS-11160500' and policy['time_series_id'] == '81fdf73e98614040959b5c3b2dcc7423')
    audit.need(policy['parameter_code'] == '00060' and policy['statistic_id'] == '00011')
    audit.need(policy['maximum_internal_gap_seconds'] == policy['maximum_midnight_bracket_seconds'] == 3600)
    audit.need(policy['day_seconds'] == 86400 and policy['required_approval_status'] == 'Approved')
    audit.need(policy['native_cfs_to_cms'] == '0.0283168466' and policy['historical_state_start'] == '1993-01-01')
    audit.need(policy['unflagged_native_qualifier_encodings'] == [None, '', []])
    audit.need(policy['last_gauge_training_target'] == 'T-1' and policy['state_calendar_end'] == 'T')
    for key in ['extrapolation_permitted', 'long_gap_imputation_permitted', 'nonempty_qualifier_arrays_accepted',
                'historical_publication_availability_certified', 'historical_numerical_vintage_certified',
                'full_data_fitting_authorized', 'article_changes_authorized_by_this_policy']:
        audit.need(policy[key] is False)
    return policy


def quality_good(signature):
    data = json.loads(signature)
    return data['approval_status'] == 'Approved' and data['qualifier'] in (None, '', [])


def evaluate_day(points, day):
    value = numeric.integrate(points, day)
    reference = numeric.clipped_segment_reference(points, day)
    audit.need(value['candidate_complete'] == (reference is not None))
    if reference is not None:
        audit.need(math.isclose(float(value['mean_discharge_cms']), reference, rel_tol=5e-14, abs_tol=1e-12))
    quality = value['candidate_complete'] and all(quality_good(s) for s in value['native_quality_signatures'])
    observed = value['candidate_complete'] and quality
    return dict(date=day, gauge_cms=value['mean_discharge_cms'] if observed else None,
        gauge_log1p_cms=value['log1p_discharge'] if observed else None, gauge_observed=observed,
        numerically_complete=value['candidate_complete'], approved_unflagged_used_samples=quality,
        midnight_interpolation_applied=bool(value['interpolated_boundaries']),
        used_native_sample_count=sum(value['native_quality_signatures'].values()),
        unavailable_reason='' if observed else 'NUMERICAL_SUPPORT' if not value['candidate_complete'] else 'APPROVAL_OR_QUALIFIER')


def objects(preparation, complete):
    result = [(x['task'], x['native_archive']) for x in preparation['gauge']['retained_objects']]
    refs = complete['union_replay']['additional_closeouts']
    paths = list(collection.PREDECESSOR.glob('gauge.*.closeout.json')) + [Path(r['path']) for r in refs]
    for path in paths:
        row = collection.read(path)
        if row['status'] != 'CANDIDATE_BATCH_REPLAYED':
            continue
        child = collection.read(path.parent / row['item_id'] / 'child.result.json')
        for item in child['result']['results']:
            audit.need(item['status'] == 'GAUGE_HISTORY_CANDIDATE_CAPTURED')
            result.append((item['task'], item['archive']))
    result.sort(key=lambda x:(x[0]['start_day'], x[0]['end_exclusive']))
    audit.need(len(result) == 362)
    for left, right in zip(result, result[1:]):
        audit.need(left[0]['end_exclusive'] == right[0]['start_day'])
    audit.need(result[0][0]['start_day'] == '1993-01-01' and result[-1][0]['end_exclusive'] == '2023-01-23')
    return result


def table(path, rows):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    for row in rows:
        writer.writerow({k:('TRUE' if v else 'FALSE') if isinstance(v, bool) else v for k,v in row.items()})
    return collection.runtime.owned._new(Path(path), stream.getvalue().encode())


def build(policy, directory):
    """No provider call, full-data fit, source promotion, or original overwrite."""
    validate_policy(policy)
    directory = Path(directory)
    directory.mkdir(mode=0o700)
    complete = collection.read(collection.ROOT / 'completion.json')
    final = collection.read(collection.ROOT / 'independent.final.json')
    audit.need(final['status'] == 'PASS' and collection.identity(final['completion']['path']) == final['completion'])
    catalog = collection.runtime.document(complete['catalog'])
    preparation = collection.runtime.document(collection.read(collection.ROOT / 'permission.json')['preparation'])
    inputs = objects(preparation, complete)
    expected = {r['date']:r for r in csv.DictReader(io.StringIO(audit.checked(complete['boundary_candidate']['output']).decode()))}
    approvals, qualifiers, units, loaded = Counter(), Counter(), Counter(), set()

    @lru_cache(maxsize=3)
    def load(index):
        task, archive = inputs[index]
        raw = audit.unpack(archive['gzip'], task['max_body_bytes'])
        audit.need(len(raw) == archive['uncompressed_bytes'] and hashlib.sha256(raw).hexdigest() == archive['uncompressed_sha256'])
        obj = json.loads(raw)
        audit.need(obj['type'] == 'FeatureCollection' and not any(x.get('rel') == 'next' for x in obj.get('links', [])))
        points = {}
        for feature in obj['features']:
            p = feature['properties']
            audit.need(p['time_series_id'] == policy['time_series_id'] and p['monitoring_location_id'] == policy['gauge_id'] and
                p['parameter_code'] == policy['parameter_code'] and p['statistic_id'] == policy['statistic_id'])
            stamp = datetime.fromisoformat(p['time'].replace('Z', '+00:00'))
            audit.need(stamp.utcoffset() == timedelta(0) and stamp not in points)
            audit.need(datetime.fromisoformat(task['start_day']).replace(tzinfo=timezone.utc) <= stamp <=
                       datetime.fromisoformat(task['end_exclusive']).replace(tzinfo=timezone.utc))
            unit = p['unit_of_measure']
            audit.need(unit in ('ft3/s','ft^3/s','cfs','m3/s','m^3/s','cubic feet per second','cubic meters per second'))
            factor = Decimal(1) if unit in ('m3/s','m^3/s','cubic meters per second') else Decimal(policy['native_cfs_to_cms'])
            try:
                value = Decimal(p['value'])
                value = value*factor if value.is_finite() and value >= 0 else None
            except Exception:
                value = None
            signature = json.dumps(dict(approval_status=p.get('approval_status'), qualifier=p.get('qualifier')), sort_keys=True)
            points[stamp] = (value, signature)
            if index not in loaded:
                approvals[str(p.get('approval_status'))] += 1
                qualifiers[json.dumps(p.get('qualifier'), sort_keys=True)] += 1
                units[unit] += 1
        loaded.add(index)
        return points

    rows = []
    for index, (task, _) in enumerate(inputs):
        points = {}
        for neighbor in range(max(0,index-1), min(len(inputs),index+2)):
            for stamp, value in load(neighbor).items():
                if stamp in points:
                    audit.need(points[stamp] == value)
                points[stamp] = value
        ordered = sorted(points)
        day = date.fromisoformat(task['start_day'])
        end = date.fromisoformat(task['end_exclusive'])
        while day < end:
            start = datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc)
            stop = start + timedelta(days=1)
            selected = ordered[max(0,bisect_left(ordered,start)-1):min(len(ordered),bisect_right(ordered,stop)+1)]
            row = evaluate_day({t:points[t] for t in selected}, day.isoformat())
            old = expected[row['date']]
            audit.need(row['numerically_complete'] == (old['candidate_complete'] == 'True'))
            if row['numerically_complete']:
                # Numerical candidate is separately retained; a quality exclusion
                # cannot be used to hide disagreement with that candidate.
                independent = numeric.clipped_segment_reference({t:points[t] for t in selected}, day.isoformat())
                audit.need(math.isclose(independent, float(old['mean_discharge_cms']), rel_tol=5e-14, abs_tol=1e-12))
            rows.append(row); day += timedelta(days=1)
    audit.need(len(rows) == len(expected) == 10979 and len({r['date'] for r in rows}) == len(rows))
    table(directory / 'gauge_utc.csv', rows)
    table_ref = collection.identity(directory / 'gauge_utc.csv')
    policy_ref = collection.save(directory / 'observation_policy.json', policy)
    return dict(kind='approved_current_utc_gauge_observation_release_v1', policy=policy_ref,
        output=table_ref, original_strict_table=catalog['outputs']['gauge'],
        independent_numerical_candidate=complete['boundary_candidate']['output'],
        native_archives=len(inputs), native_approval_counts=dict(approvals), native_qualifier_counts=dict(qualifiers),
        native_unit_counts=dict(units), days=len(rows), observed_days=sum(r['gauge_observed'] for r in rows),
        numerically_incomplete_dates=[r['date'] for r in rows if not r['numerically_complete']],
        additional_quality_exclusions=[r['date'] for r in rows if r['numerically_complete'] and not r['gauge_observed']],
        operator_adopted=True, historical_training_vintage_verified=False, source_adopted=False,
        model_fits_started=0, fitting_authorized=False, article_changed=False), rows
