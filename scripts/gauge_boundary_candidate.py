"""Separate UTC boundary-interpolation candidate, preserving strict daily data."""
import bisect
from collections import Counter
import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import io
import json
import math
from pathlib import Path

import audit_provisional_history as audit


def integrate(points, day, maximum_gap_seconds=3600):
    """Integrate a piecewise-linear path with bounded genuine boundary brackets.

    points maps UTC timestamps to (physical cms Decimal or None, quality JSON).
    Missing observations are never extrapolated, and no quality rule is adopted.
    """
    start = datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    ordered = sorted(points)
    used, interpolated = set(), []

    def endpoint(t):
        j = bisect.bisect_left(ordered, t)
        if j < len(ordered) and ordered[j] == t:
            used.add(t)
            return points[t][0]
        if j == 0 or j == len(ordered):
            return None
        left, right = ordered[j - 1], ordered[j]
        a, b = points[left][0], points[right][0]
        if (right - left).total_seconds() > maximum_gap_seconds or a is None or b is None:
            return None
        used.update((left, right)); interpolated.append(t.isoformat())
        weight = Decimal(int((t - left).total_seconds())) / Decimal(int((right - left).total_seconds()))
        return a + weight * (b - a)

    left, right = endpoint(start), endpoint(end)
    inside = ordered[bisect.bisect_right(ordered, start):bisect.bisect_left(ordered, end)]
    used.update(inside)
    sequence = [(start, left)] + [(t, points[t][0]) for t in inside] + [(end, right)]
    gaps = [(b[0] - a[0]).total_seconds() for a, b in zip(sequence, sequence[1:])]
    valid = all(v is not None and v.is_finite() and v >= 0 for _, v in sequence)
    complete = valid and max(gaps, default=86400) <= maximum_gap_seconds
    mean = None
    if complete:
        mean = sum((Decimal(int((b[0] - a[0]).total_seconds())) * (a[1] + b[1]) / 2
                    for a, b in zip(sequence, sequence[1:])), Decimal(0)) / 86400
    return dict(candidate_complete=complete, mean_discharge_cms=None if mean is None else str(mean),
        log1p_discharge=None if mean is None else math.log1p(float(mean)),
        interpolated_boundaries=interpolated if complete else [],
        failure_reason=None if complete else 'MISSING_OR_INVALID_BOUNDARY_VALUE' if not valid else 'GAP_OVER_ONE_HOUR',
        maximum_internal_gap_seconds=max(gaps, default=86400),
        native_quality_signatures=dict(Counter(points[t][1] for t in used)))


def clipped_segment_reference(points, day):
    """Independent float integration of clipped original measurement segments."""
    start = datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    ordered = sorted(points)
    begin = max(0, bisect.bisect_left(ordered, start) - 1)
    finish = min(len(ordered), bisect.bisect_right(ordered, end) + 1)
    ordered = ordered[begin:finish]
    areas, coverage = [], 0.0
    for a, b in zip(ordered, ordered[1:]):
        lo, hi = max(a, start), min(b, end)
        if lo >= hi:
            continue
        va, vb = points[a][0], points[b][0]
        seconds = (b - a).total_seconds()
        if seconds > 3600 or va is None or vb is None or not va.is_finite() or not vb.is_finite() or min(va, vb) < 0:
            return None
        left = float(va) + (float(vb) - float(va)) * (lo - a).total_seconds() / seconds
        right = float(va) + (float(vb) - float(va)) * (hi - a).total_seconds() / seconds
        duration = (hi - lo).total_seconds()
        areas.append(duration * (left + right) / 2)
        coverage += duration
    return math.fsum(areas) / 86400 if coverage == 86400 else None


def build(catalog, preparation, output_root):
    output_root = Path(output_root)
    original = list(csv.DictReader(io.StringIO(audit.checked(catalog['outputs']['gauge']).decode())))
    bad = {r['date'] for r in original if r['numerically_complete'] != 'True'}
    needed = {(datetime.fromisoformat(day) + timedelta(days=k)).date() for day in bad for k in (-1, 0, 1)}
    tasks = [(r['task'], r['native_archive']) for r in preparation['gauge']['retained_objects']]
    roots = {Path(ref['path']).parents[2] for ref in catalog['native_references']
             if '/gauge.' in ref['path'] and ref['path'].endswith('/native.response.json.gz')}
    for root in sorted(roots):
        child = json.loads((root / 'child.result.json').read_bytes())
        for row in child['result']['results']:
            if row.get('status') == 'GAUGE_HISTORY_CANDIDATE_CAPTURED':
                tasks.append((row['task'], row['archive']))
    points = {}
    for task, archive in tasks:
        first = datetime.fromisoformat(task['start_day']).date()
        last = datetime.fromisoformat(task['end_exclusive']).date()
        if not any(first <= day <= last for day in needed):
            continue
        raw = audit.unpack(archive['gzip'], task['max_body_bytes'])
        for feature in json.loads(raw)['features']:
            p = feature['properties']; stamp = datetime.fromisoformat(p['time'].replace('Z', '+00:00'))
            if stamp.date() not in needed:
                continue
            unit = p['unit_of_measure']
            audit.need(unit in ('ft3/s','ft^3/s','cfs','m3/s','m^3/s','cubic feet per second','cubic meters per second'))
            factor = Decimal(1) if unit in ('m3/s','m^3/s','cubic meters per second') else Decimal('0.0283168466')
            try:
                value = Decimal(p['value'])
                value = value * factor if value.is_finite() and value >= 0 else None
            except Exception:
                value = None
            quality = json.dumps(dict(approval_status=p.get('approval_status'), qualifier=p.get('qualifier') or []), sort_keys=True)
            pair = (value, quality)
            audit.need(stamp not in points or points[stamp] == pair)
            points[stamp] = pair
    rows, recovered, incomplete = [], [], []
    for r in original:
        strict = r['numerically_complete'] == 'True'
        if strict:
            result = dict(candidate_complete=True, mean_discharge_cms=r['mean_discharge_cms'],
                log1p_discharge=r['log1p_discharge'], interpolated_boundaries=[], failure_reason=None,
                maximum_internal_gap_seconds=None, native_quality_signatures={})
        else:
            result = integrate(points, r['date'])
            reference = clipped_segment_reference(points, r['date'])
            audit.need(result['candidate_complete'] == (reference is not None))
            if reference is not None:
                audit.need(math.isclose(float(result['mean_discharge_cms']), reference, rel_tol=5e-14, abs_tol=1e-12))
            (recovered if result['candidate_complete'] else incomplete).append(r['date'])
        rows.append(dict(date=r['date'], original_strict_complete=strict,
            candidate_complete=result['candidate_complete'], mean_discharge_cms=result['mean_discharge_cms'],
            log1p_discharge=result['log1p_discharge'], interpolated_boundaries=json.dumps(result['interpolated_boundaries']),
            failure_reason=result['failure_reason'], maximum_internal_gap_seconds=result['maximum_internal_gap_seconds'],
            native_quality_signatures=json.dumps(result['native_quality_signatures'], sort_keys=True)))
    out = io.StringIO(newline=''); writer = csv.DictWriter(out, fieldnames=list(rows[0]))
    writer.writeheader(); writer.writerows(rows)
    path = output_root / 'gauge.boundary_interpolation.candidate.csv'
    raw = out.getvalue().encode()
    with path.open('xb') as f:
        f.write(raw)
    return dict(kind='utc_boundary_interpolation_candidate_v1', source_strict_table=catalog['outputs']['gauge'],
        output=dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()),
        original_days=len(original), original_incomplete_days=len(bad), newly_numerically_complete_days=len(recovered),
        remaining_incomplete_days=len(incomplete), recovered_dates=recovered, remaining_incomplete_dates=incomplete,
        maximum_boundary_bracket_seconds=3600, maximum_internal_gap_seconds=3600,
        genuine_missing_days_filled=False, strict_values_changed=False, quality_policy_adopted=False,
        independent_clipped_segment_reference='PASS',
        source_adopted=False, training_use_permitted=False, fitting_authorized=False, model_fits_started=0)
