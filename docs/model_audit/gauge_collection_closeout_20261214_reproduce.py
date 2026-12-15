#!/usr/bin/env python3
"""Inspect completed candidate collection; optional offline native re-derivation."""
import argparse
from collections import Counter
import csv
from datetime import date, datetime, timedelta
import io
import json
import math
from pathlib import Path
import sys
import tempfile
from zoneinfo import ZoneInfo

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'scripts'))
import gauge_history_continuation as c
import gauge_boundary_candidate as boundary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--native', action='store_true', help='Re-read all native captures and rebuild the boundary candidate offline')
    args = parser.parse_args()
    complete = c.read(c.ROOT / 'completion.json')
    final = c.read(c.ROOT / 'independent.final.json')
    assert complete['status'] == 'PASS_CANDIDATE_COLLECTION_COMPLETE' and final['status'] == 'PASS'
    assert c.identity(final['completion']['path']) == final['completion']
    assert complete['union_replay'] == final['union_replay']
    catalog = c.runtime.document(complete['catalog'])
    assert not catalog['adjacent_captured_gauge_boundary_conflicts']
    tables = {}
    for name, ref in catalog['outputs'].items():
        assert c.identity(ref['path']) == ref
        rows = list(csv.DictReader(io.StringIO(Path(ref['path']).read_text())))
        dates = [r['date'] for r in rows]
        assert len(dates) == len(set(dates)) == (date.fromisoformat(max(dates)) - date.fromisoformat(min(dates))).days + 1
        tables[name] = rows
    for r in tables['weather']:
        for raw, transformed in [('ppt_mm', 'log1p_ppt_mm'), ('soil_m3_m3', 'log1p_soil_m3_m3')]:
            value = float(r[raw])
            assert math.isfinite(value) and value >= 0 and math.isclose(math.log1p(value), float(r[transformed]), rel_tol=1e-14, abs_tol=1e-14)
    strict_bad = {r['date'] for r in tables['gauge'] if r['numerically_complete'] != 'True'}
    for r in tables['gauge']:
        if r['date'] not in strict_bad:
            assert math.isclose(math.log1p(float(r['mean_discharge_cms'])), float(r['log1p_discharge']), rel_tol=1e-14, abs_tol=1e-14)
        else:
            assert not r['mean_discharge_cms'] and not r['log1p_discharge']
    candidate = complete['boundary_candidate']
    assert c.identity(candidate['output']['path']) == candidate['output']
    candidate_rows = list(csv.DictReader(Path(candidate['output']['path']).open()))
    candidate_bad = {r['date'] for r in candidate_rows if r['candidate_complete'] != 'True'}
    assert candidate_bad == set(candidate['remaining_incomplete_dates'])
    assert candidate['original_incomplete_days'] == len(strict_bad) == 319
    assert len(candidate_bad) == 142 and len(strict_bad - candidate_bad) == 177
    assert candidate['strict_values_changed'] is False and candidate['quality_policy_adopted'] is False
    views = []
    for origin, view in catalog['origin_views'].items():
        assert view['gauge_missing_query_days'] == view['weather_missing_days'] == 0
        cases = []
        for level, bad in [('strict', strict_bad), ('boundary_candidate', candidate_bad)]:
            absent = [dict(lead=h, date=(date.fromisoformat(origin) + timedelta(days=h)).isoformat()) for h in range(1, 29)
                if (date.fromisoformat(origin) + timedelta(days=h)).isoformat() in bad]
            cases.append(dict(observation_rule=level, missing_cases=absent))
        views.append(dict(origin=origin, strict_missing_training_days=sum(d < origin for d in strict_bad),
            candidate_missing_training_days=sum(d < origin for d in candidate_bad), forecast_cases=cases))
    coverage = {}
    for level in ['strict', 'boundary_candidate']:
        cases = [dict(origin=v['origin'], **case) for v in views for rule in v['forecast_cases']
                 if rule['observation_rule'] == level for case in rule['missing_cases']]
        coverage[level] = dict(total_28_day_cases=51*28, missing_28_day_cases=len(cases),
            total_8_day_cases=51*8, missing_8_day_cases=sum(x['lead'] <= 8 for x in cases), absent_cases=cases,
            coverage_is_numerical_not_final_quality_eligibility=True)
    native_replay = 'NOT_REPEATED_THIS_INVOCATION'
    if args.native:
        actual = c.union_replay()
        assert actual == complete['union_replay']
        prep = c.runtime.document(c.read(c.ROOT / 'permission.json')['preparation'])
        with tempfile.TemporaryDirectory(prefix='gauge_closeout_reproduce_', dir='/home/jaguir26') as folder:
            rebuilt = boundary.build(catalog, prep, folder)
            assert all(rebuilt[k] == candidate[k] for k in rebuilt if k != 'output')
            assert all(rebuilt['output'][k] == candidate['output'][k] for k in ('bytes', 'sha256'))
        native_replay = 'PASS_ALL_419_CLOSEOUTS_AND_EXACT_CANDIDATE_REBUILD'
    state = c.state()
    processes = {name:c.alive(c.read(c.ROOT / name)['wrapper']) for name in ['background.launch.json', 'monitor.launch.json']}
    assert state['completed_gauge_windows'] == 335 and state['remaining_windows'] == 0 and not state['held']
    result = dict(kind='completed_history_health_review_20261214', observed_pacific=datetime.now(ZoneInfo('America/Los_Angeles')).isoformat(),
        status='PASS_COMPLETED_CANDIDATE_COLLECTION', progress=state, processes_alive=processes,
        independent_final=c.identity(c.ROOT / 'independent.final.json'), completion=c.identity(c.ROOT / 'completion.json'),
        receipt_written_pacific={name:datetime.fromtimestamp((c.ROOT / name).stat().st_mtime, ZoneInfo('America/Los_Angeles')).isoformat()
            for name in ['completion.json', 'independent.final.json']},
        final_catalog=complete['catalog'], shared_tables=catalog['outputs'], boundary_candidate=candidate['output'],
        weather_days=len(tables['weather']), gauge_days=len(tables['gauge']), strict_complete_days=len(tables['gauge'])-len(strict_bad),
        additional_boundary_complete_days=len(strict_bad-candidate_bad), candidate_remaining_incomplete_days=len(candidate_bad),
        candidate_remaining_by_year=dict(sorted(Counter(d[:4] for d in candidate_bad).items())),
        origin_views=views, numerical_verification_coverage=coverage,
        closed_batches_verified=complete['union_replay']['replayed_batches'], native_replay_this_invocation=native_replay,
        scientific_full_bundles_accepted=sum(v['full_model_bundle_accepted'] for v in catalog['origin_views'].values()),
        original_values_changed=False, observation_policy_adopted=False, source_adopted=False,
        full_data_model_fits_started=0, article_changed=False, provider_requests_here=0)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
