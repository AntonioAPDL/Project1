#!/usr/bin/env python3
"""Read-only retained-data health review; no provider calls or model fitting.

The optional boundary calculation is a diagnostic of numerical feasibility,
not an adopted averaging operator, data repair, or gauge-quality decision.
"""
import bisect
from collections import Counter
import csv
from datetime import date, datetime, timedelta, timezone
import hashlib
import io
import json
import math
from pathlib import Path
import shutil
import sys
from zoneinfo import ZoneInfo

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'scripts'))
import audit_provisional_history as audit
import provisional_history_controller as controller
from monitor_provisional_history_r02 import read_stable

controller.read = read_stable
ROOT = controller.ROOT
MONITOR = controller.CONTROL / 'provisional_history_20261214_r02'


def identity(path):
    path = Path(path)
    raw = path.read_bytes()
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def main():
    final_path = MONITOR / 'independent.final.json'
    final = read_stable(final_path)
    assert final['status'] == 'PASS' and not final['collection_complete']
    assert final['replayed_batches'] == len(final['batch_results']) == 251
    assert all(x['status'] == 'PASS' for x in final['batch_results'])
    catalog_path = Path(final['shared_catalogs'][0]['path'])
    catalog = read_stable(catalog_path)
    tables = {}
    for key, ref in catalog['outputs'].items():
        assert identity(ref['path']) == ref
        tables[key] = list(csv.DictReader(io.StringIO(Path(ref['path']).read_text())))
    weather, gauge = tables['weather'], tables['gauge']
    assert len({r['date'] for r in weather}) == len(weather)
    assert len({r['date'] for r in gauge}) == len(gauge)
    for row in weather:
        for physical, transformed in [('ppt_mm', 'log1p_ppt_mm'), ('soil_m3_m3', 'log1p_soil_m3_m3')]:
            value = float(row[physical])
            assert math.isfinite(value) and value >= 0
            assert math.isclose(math.log1p(value), float(row[transformed]), rel_tol=1e-14, abs_tol=1e-14)
    for row in gauge:
        if row['numerically_complete'] == 'True':
            assert math.isclose(math.log1p(float(row['mean_discharge_cms'])), float(row['log1p_discharge']), rel_tol=1e-14, abs_tol=1e-14)
        else:
            assert not row['mean_discharge_cms'] and not row['log1p_discharge']
    first, last = min(r['date'] for r in weather), max(r['date'] for r in weather)
    assert (date.fromisoformat(last) - date.fromisoformat(first)).days + 1 == len(weather)
    bad = sorted(r['date'] for r in gauge if r['numerically_complete'] != 'True')
    preparation = read_stable(controller.PREPARATION)
    objects = [(x['task'], x['native_archive']) for x in preparation['gauge']['retained_objects']]
    for path in sorted(ROOT.glob('gauge.*/child.result.json')):
        for row in read_stable(path)['result']['results']:
            if row.get('status') == 'GAUGE_HISTORY_CANDIDATE_CAPTURED':
                objects.append((row['task'], row['archive']))
    reasons, global_points, seen = {}, {}, set()
    for task, archive in objects:
        lo, hi = date.fromisoformat(task['start_day']), date.fromisoformat(task['end_exclusive'])
        if not any(lo - timedelta(days=1) <= date.fromisoformat(day) <= hi for day in bad):
            continue
        native = json.loads(audit.unpack(archive['gzip'], task['max_body_bytes']))
        points = {}
        for feature in native['features']:
            prop = feature['properties']
            stamp = datetime.fromisoformat(prop['time'].replace('Z', '+00:00'))
            try:
                value = float(prop['value'])
                if not math.isfinite(value) or value < 0:
                    value = None
            except (TypeError, ValueError):
                value = None
            pair = (value, prop['unit_of_measure'])
            assert stamp not in points
            points[stamp] = pair
            assert stamp not in global_points or global_points[stamp] == pair
            global_points[stamp] = pair
        ordered = sorted(points)
        for day in [d for d in bad if task['start_day'] <= d < task['end_exclusive']]:
            assert day not in seen
            seen.add(day)
            start = datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
            end = start + timedelta(days=1)
            ss = ordered[bisect.bisect_left(ordered, start):bisect.bisect_right(ordered, end)]
            why = []
            if not ss:
                why.append('no_points')
            else:
                if ss[0] != start:
                    why.append('missing_start_midnight')
                if ss[-1] != end:
                    why.append('missing_end_midnight')
                if any((b - a).total_seconds() > 3600 for a, b in zip(ss, ss[1:])):
                    why.append('gap_over_one_hour')
                if any(points[t][0] is None for t in ss):
                    why.append('invalid_or_negative_value')
            reasons[day] = why
    assert seen == set(bad)
    ordered = sorted(global_points)
    recoverable = []
    for day in bad:
        start = datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
        end = start + timedelta(days=1)
        ok = True
        for boundary in (start, end):
            j = bisect.bisect_left(ordered, boundary)
            if j < len(ordered) and ordered[j] == boundary:
                ok = ok and global_points[boundary][0] is not None
            else:
                ok = ok and j > 0 and j < len(ordered) and (ordered[j] - ordered[j - 1]).total_seconds() <= 3600 and global_points[ordered[j - 1]][0] is not None and global_points[ordered[j]][0] is not None
        inside = ordered[bisect.bisect_right(ordered, start):bisect.bisect_left(ordered, end)]
        sequence = [start] + inside + [end]
        ok = ok and all((b - a).total_seconds() <= 3600 for a, b in zip(sequence, sequence[1:])) and all(global_points[t][0] is not None for t in inside)
        if ok:
            recoverable.append(day)
    processes = {}
    for name in ['background.launch.json', 'monitor.background.r02.launch.json']:
        witness = read_stable(ROOT / name)['wrapper']
        actual = controller.runtime.owned._proc(witness['pid'])
        processes[name] = bool(actual and actual['state'] not in ('Z', 'X') and all(actual[k] == witness[k] for k in ('pid', 'start_ticks', 'pgid')))
    result = dict(
        kind='history_health_and_nwm_reply_20261214', observed_pacific=datetime.now(ZoneInfo('America/Los_Angeles')).isoformat(),
        current_progress=controller.state(), processes_alive=processes,
        final_replay=identity(final_path), catalog=identity(catalog_path), shared_tables=catalog['outputs'],
        replay_status=final['status'], collection_complete=final['collection_complete'], replayed_batches=251,
        successful_batches=sum(x['candidate_status'] == 'CANDIDATE_BATCH_REPLAYED' for x in final['batch_results']),
        weather=dict(days=len(weather), first=first, last=last, missing_calendar_days=0,
            nldas_prefix_days=sum(x['date'] <= '2020-09-25' for x in weather), gefs_history_days=sum(x['date'] >= '2020-09-26' for x in weather),
            precipitation_range_mm=[min(float(x['ppt_mm']) for x in weather), max(float(x['ppt_mm']) for x in weather)],
            soil_range_m3_m3=[min(float(x['soil_m3_m3']) for x in weather), max(float(x['soil_m3_m3']) for x in weather)], log1p_checks='PASS'),
        gauge=dict(queried_days=len(gauge), numerically_complete_days=sum(x['numerically_complete'] == 'True' for x in gauge), incomplete_days=len(bad),
            incomplete_by_year=dict(Counter(x[:4] for x in bad)), reasons_by_day=reasons,
            cause_counts_overlap=dict(Counter(reason for values in reasons.values() for reason in values)),
            diagnostic_boundary_interpolation_feasible_days=recoverable, diagnostic_still_incomplete_days=len(bad) - len(recoverable),
            diagnostic_is_adopted=False, values_changed=False, log1p_checks='PASS'),
        origins=dict(count=len(catalog['origin_views']), weather_missing_days={k:v['weather_missing_days'] for k,v in catalog['origin_views'].items()},
            accepted_full_bundles=sum(v['full_model_bundle_accepted'] for v in catalog['origin_views'].values()),
            calendar_expected_versions=dict(Counter('v2.0' if o < '2021-04-20' else 'v2.1' if o < '2022-06-28' else 'v2.2' for o in catalog['origin_views'])),
            calendar_assignment_is_not_native_version_verification=True),
        storage_free_gib={str(p): shutil.disk_usage(p).free / 2**30 for p in [Path('/home/jaguir26'), Path('/data/muscat_data/jaguir26')]},
        email=dict(message_id='1a2762ef01b64f63', received_pacific='2026-12-14T12:11:41-08:00',
            url='https://mail.google.com/mail/u/?authuser=jaguir26%40ucsc.edu#all/1a2762ef01b64f63',
            note='Read separately through connected Gmail; this offline program does not verify email content or contact the provider.'),
        provider_requests_here=0, model_fits_started=0, article_changed=False, source_adopted=False)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
