#!/usr/bin/env python3
"""Summarize retained Stage 1 evidence without requests, fits, or adoption."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import statistics

import stage1_weather_evidence as evidence


def identity(path):
    path = Path(path).resolve()
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def protected_identity(item, root):
    """Preserve prepublication notes without weakening data/source checks."""
    p = Path(item['path'])
    def matches(path):
        if not path.exists():
            return False
        value = identity(path)
        return value['bytes'] == item['bytes'] and value['sha256'] == item['sha256']
    if matches(p):
        return 'unchanged'
    # These two planning files were authored by this stage before its branch
    # was committed. Publication intentionally incorporates their final text.
    allowed = {('docs', 'model_audit', 'README.md'),
               ('docs', 'model_audit', 'stage1_weather_source_qualification_plan_20261207.md')}
    publication = read(root / 'publication.json', {})
    backup = (root / 'premerge_planning_copy').resolve()
    registered = publication.get('planning_notes_backed_up')
    if (tuple(p.parts[-3:]) in allowed and registered and Path(registered).resolve() == backup
            and matches(backup / p.name)):
        return 'original_planning_note_preserved_in_publication_backup'
    raise ValueError('Protected pre-existing file changed: ' + str(p))


def analyze(root, prior):
    institution = read(root / 'institutional_metadata_receipt.json', {'records': []})
    cfs = [r for r in institution['records'] if r['id'].startswith('cfs_')]
    registry = evidence.build_registry(prior / 'era5_inventory/analysis_final_r01/inventory.json',
        prior / 'nldas_recovery/report.json',
        known_notice_path=prior / 'era5_inventory/known_notice_review/review.json', cfs_responses=cfs)
    capture = read(root / 'capture/state.json')
    gefs = read(root / 'gefs_result.json')
    era = read(root / 'era_result.json')
    progress = read(root / 'gefs_progress.json', {})
    replay = read(root / 'gefs_offline_replay.json')
    if gefs and (gefs.get('status') != 'qualified_daily_extraction' or
            [gefs.get(k) for k in ('native_field_count', 'daily_member_count', 'daily_mean_count')] != [496, 62, 2]):
        raise ValueError('GEFS result is not the complete fixed numerical sample')
    if replay and (replay.get('status') != 'verified' or replay.get('network_requests') != 0):
        raise ValueError('Replay receipt does not establish verified offline reproduction')
    verified_responses = 0
    for key, record in capture['requests'].items():
        if record['status'] != 'complete':
            continue
        p = (root / 'capture' / record['body_path']).resolve()
        if not p.is_relative_to((root / 'capture/responses').resolve()):
            raise ValueError('Retained body escaped capture directory')
        actual = identity(p)
        if actual['bytes'] != record['bytes'] or actual['sha256'] != record['sha256']:
            raise ValueError('Retained response identity changed: ' + key)
        verified_responses += 1
    before = read(root / 'preservation_before.json')
    preservation = [protected_identity(item, root) for item in before['files']]
    failed = [{'request_id': key, 'url': r['task']['url'], 'status': r.get('http_status'),
               'error': r.get('error'), 'charged_bytes': r.get('charged_bytes', 0),
               'attempts': r.get('attempts')} for key, r in capture['requests'].items()
              if r['status'] != 'complete']
    rows = []
    if gefs:
        for mean in gefs['daily_means']:
            rows.append({'target_date': mean['target_date'], 'gefs_precip_mm': mean['ppt_mm'],
                         'gefs_soil_m3_m3': mean['soil_m3_m3']})
    if era:
        by_day = {x['target_date']: x for x in era['daily_rows']}
        for row in rows:
            if row['target_date'] in by_day:
                e = by_day[row['target_date']]
                row.update(era_precip_mm=e['precip_mm'], era_swvl1_m3_m3=e['swvl1_m3_m3'],
                    era_soil_approx_m3_m3=e['soil_0_10cm_approx_m3_m3'],
                    precip_difference_gefs_minus_era_mm=row['gefs_precip_mm'] - e['precip_mm'],
                    soil_difference_gefs_minus_era_m3_m3=row['gefs_soil_m3_m3'] - e['soil_0_10cm_approx_m3_m3'])
    phases = [
        {'stage': 'Preservation and finite scope', 'status': 'complete', 'detail': 'Existing article, reference inputs and fits preserved'},
        {'stage': 'Historical source evidence', 'status': 'complete_investigation', 'detail': 'Per-variable unknowns remain explicit; no source adopted'},
        {'stage': 'Institutional metadata', 'status': 'complete' if institution.get('all_requests_complete') else 'partial', 'detail': 'Eight CFS and two historical ECMWF source documents'},
        {'stage': 'GEFS two-day numerical qualification', 'status': 'complete' if gefs else progress.get('outcome', 'running'), 'detail': str(progress.get('completed_object_tasks', 0)) + '/248 native object pairs'},
        {'stage': 'GEFS independent offline replay', 'status': 'complete' if replay else 'pending', 'detail': 'Frozen source, index, message, member and mean reconstruction'},
        {'stage': 'ERA5 four-day numerical qualification', 'status': 'complete' if era else 'blocked', 'detail': 'Four real daily rows' if era else 'TDS HTTP429; no derived ERA5 real daily values'},
        {'stage': 'Source comparison and decision', 'status': 'limited_by_evidence', 'detail': 'A complete eligible historical source is not yet established'}]
    decision = {'production_source_adopted': False, 'complete_input_release': False,
        'recommended_next_step': ('Resolve original-edition evidence and review the demonstrated ERA5 recipe before complete-history acquisition'
             if era else 'Prioritize a bounded CFS numerical and edition qualification; retain the prepared ERA5 checks for a newly authorized access attempt after service recovery'),
        'full_data_model_refits_authorized_by_this_stage': False,
        'empirical_bias_correction_supported': False,
        'reason': 'Small samples establish processing, not seasonal equivalence or historical-edition identity'}
    return {'kind': 'stage1_weather_qualification_analysis', 'recorded_at_utc': datetime.now(timezone.utc).isoformat(),
        'stages': phases, 'source_registry': registry, 'gefs_counts': {k: gefs[k] for k in
        ('native_field_count', 'daily_member_count', 'daily_mean_count')} if gefs else None,
        'daily_values': rows, 'paired_era_values_available': bool(era),
        'source_comparison_is_descriptive_not_equivalence': True,
        'response_integrity_checks': verified_responses,
        'protected_reference_identities_preserved': len(preservation),
        'protected_files_unchanged': preservation.count('unchanged'),
        'original_planning_notes_preserved_in_backup': len(preservation) - preservation.count('unchanged'),
        'requests': capture['attempts'], 'observed_bytes': capture['observed_bytes'],
        'charged_bytes': capture['charged_bytes'], 'category_charged': capture['category_charged'],
        'active_requests': capture['active'], 'reserved_bytes': capture['reserved_bytes'],
        'failed_request_descriptors': failed, 'decision': decision, 'model_fits_started': 0,
        'evidence_bindings': [identity(p) for p in (root / 'capture/state.json', root / 'gefs_result.json',
            root / 'gefs_offline_replay.json', root / 'era_result.json',
            root / 'evidence_analysis/cfs_fragment_review.json', root / 'final_validation.json',
            root / 'era_blocked_preparation_execution.json') if p.exists()]}


def markdown(report):
    lines = ['# Stage 1 weather qualification execution', '',
        'The bounded investigation is implemented. Numerical success, historical eligibility and production adoption are separate results.', '',
        '| Stage | Status | Evidence / remaining condition |', '|---|---|---|']
    lines += ['| ' + ' | '.join(row[x] for x in ('stage', 'status', 'detail')) + ' |' for row in report['stages']]
    lines += ['', '## Numerical values', '',
        '| UTC target day | GEFS precipitation (mm) | GEFS soil water (m³/m³) |', '|---|---:|---:|']
    for row in report['daily_values']:
        lines.append(f"| {row['target_date']} | {row['gefs_precip_mm']:.6g} | {row['gefs_soil_m3_m3']:.6g} |")
    lines += ['', 'These are arithmetic means of all 31 complete members. Soil uses the four agreed right endpoints; precipitation sums four disjoint six-hour amounts.', '',
        '## Interpretation and next decision', '', report['decision']['recommended_next_step'] + '.', '',
        'The two comparison dates cannot establish seasonal compatibility or justify an empirical correction. ERA5 soil depth conversion remains an approximation; successful decoding does not establish original numerical editions.', '',
        f"Requests: {report['requests']}; observed source bodies: {report['observed_bytes']:,} bytes; charged bodies: {report['charged_bytes']:,} bytes, within the 100,000,000-byte package.", '',
        f"Verified {report['response_integrity_checks']} retained successful responses and {report['protected_reference_identities_preserved']} protected pre-existing identities, including saved originals of published planning notes where applicable. No hydrological model was fitted and no reference input or article result was replaced.", '',
        'The detailed JSON preserves unsuccessful requests and source-specific evidence. Request failures must not be interpreted as proof that historical data never existed.', '']
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--prior-runtime', type=Path, required=True)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    report = analyze(args.runtime.resolve(), args.prior_runtime.resolve())
    if not args.write:
        print(json.dumps(report, indent=2, allow_nan=False))
        return
    if report['active_requests'] or report['reserved_bytes']:
        raise ValueError('Closeout cannot be written while requests are active')
    for name, raw in [('analysis.json', (json.dumps(report, indent=2, allow_nan=False) + '\n').encode()),
                      ('analysis.md', markdown(report).encode())]:
        p = args.runtime / name
        if p.exists():
            raise ValueError('Existing closeout report must not be overwritten')
        p.write_bytes(raw)
    print(json.dumps({'analysis': str(args.runtime / 'analysis.json'), 'stages': report['stages']}))


if __name__ == '__main__':
    main()
