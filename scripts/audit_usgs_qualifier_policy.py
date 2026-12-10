#!/usr/bin/env python3
"""Offline impact of an explicit, unadopted approved-only USGS quality policy.

Only the five retained three-day probe windows are assessed. Excluded samples
remain at their original timestamps, with their native values retained, and are
marked invalid before calling the unchanged UTC quadrature. No acquisition,
interpolation, historical-vintage reconstruction or model fitting is performed.
"""
from __future__ import annotations

import argparse
import ast
from collections import Counter
import copy
import csv
import hashlib
import json
from pathlib import Path

import qualify_usgs_utc_daily as gauge


BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOTS = {revision: BASE/('usgs_utc_daily_qualification_20261207_'+revision)
         for revision in ('r02', 'r03')}
APPROVED_DESCRIPTION = 'Approved for publication -- Processing and review completed.'
POLICY = dict(kind='approved_only_usgs_qualification_candidate_v1', accepted_qualifier_sequences=[['A']],
    required_A_definition=APPROVED_DESCRIPTION,
    excluded_samples='retain_timestamp_and_native_value_mark_sample_valid_false',
    interpolation=False, maximum_gap_seconds=3600.0, adopted=False)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def checked(ref):
    path = Path(ref['path'])
    require(path.is_file() and not path.is_symlink() and gauge.identity(path) == ref,
            'Retained evidence identity changed: '+str(path))
    return path


def read(path):
    return json.loads(Path(path).read_bytes())


def function_identity(path, name='daily_means'):
    tree = ast.parse(Path(path).read_text())
    selected = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name]
    require(len(selected) == 1, 'Expected one qualified daily quadrature function')
    raw = ast.dump(selected[0], include_attributes=False).encode()
    return dict(function=name, canonical_ast_sha256=hashlib.sha256(raw).hexdigest())


def csv_matches(path, rows):
    """Validate every retained CSV column against independently reparsed JSON."""
    with Path(path).open(newline='') as stream:
        reader = csv.DictReader(stream)
        saved = list(reader)
        names = reader.fieldnames
    require(bool(names) and len(saved) == len(rows), 'Retained CSV row count differs')
    require(all(set(names) <= set(row) for row in rows), 'Retained CSV has unsupported columns')
    for old, current in zip(saved, rows):
        for key in names:
            expected = '' if current[key] is None else str(current[key])
            # Equivalent integer/float gap thresholds were serialized as 3600
            # and 3600.0 by the original qualification commands.
            if key == 'qualification_maximum_gap_seconds':
                require(float(old[key]) == float(expected), 'Retained threshold differs')
            else:
                require(old[key] == expected, 'Retained CSV differs: '+key)


def apply_quality_policy(samples, definitions):
    """Mask non-A or semantically unmapped samples without removing any row."""
    approved_mapped = any(item.get('qualifierCode') == 'A'
                          and item.get('qualifierDescription') == APPROVED_DESCRIPTION
                          for item in definitions)
    result = copy.deepcopy(samples)
    for row in result:
        codes = row['qualifiers'].split(',') if row['qualifiers'] else []
        allowed = approved_mapped and codes == ['A']
        row['quality_excluded'] = not allowed
        row['quality_exclusion_reason'] = ('' if allowed else
            'approved_code_definition_unavailable' if not approved_mapped else
            'qualifier_sequence_not_exclusively_mapped_A')
        row['sample_valid'] = row['sample_valid'] and allowed
    return result


def evaluate_window(samples, start, end, definitions, *, maximum_gap_seconds=3600.0):
    baseline = gauge.daily_means(samples, start, end, maximum_gap_seconds=maximum_gap_seconds)
    masked = apply_quality_policy(samples, definitions)
    candidate = gauge.daily_means(masked, start, end, maximum_gap_seconds=maximum_gap_seconds)
    require([r['timestamp_utc'] for r in masked] == [r['timestamp_utc'] for r in samples],
            'Quality policy removed or reordered timestamps')
    days = []
    for original, quality in zip(baseline, candidate):
        left, right = gauge.utc_stamp(original['interval_start_utc']), gauge.utc_stamp(original['interval_end_utc'])
        excluded = [row for row in masked if row['quality_excluded']
                    and left <= gauge.utc_stamp(row['timestamp_utc']) <= right]
        days.append(dict(date=original['date'], baseline=original, candidate_quality_masked=quality,
            excluded_samples_including_boundaries=len(excluded),
            became_unavailable_due_to_quality=original['qualification_complete'] and not quality['qualification_complete']))
        if quality['qualification_complete']:
            require(original['qualification_complete']
                and original['mean_discharge_cms'] == quality['mean_discharge_cms'],
                'An accepted day changed its native quadrature mean')
    return dict(samples=len(samples), quality_excluded_samples=sum(r['quality_excluded'] for r in masked),
        baseline_accepted_days=sum(row['qualification_complete'] for row in baseline),
        candidate_accepted_days=sum(row['qualification_complete'] for row in candidate),
        quality_additional_masked_days=sum(row['became_unavailable_due_to_quality'] for row in days),
        baseline_boundary_failure_days=[row['date'] for row in baseline if
            'missing_actual_start_boundary' in row['unqualified_reasons'] or
            'missing_actual_end_boundary' in row['unqualified_reasons']],
        qualifier_sequence_counts=dict(Counter(row['qualifiers'] for row in samples)),
        unaccepted_qualifier_code_counts=dict(Counter(code for row in samples
            for code in row['qualifiers'].split(',') if code and code != 'A')),
        unchanged_retained_calendar=True, excluded_native_values_retained=True, days=days)


def audit():
    algorithm = function_identity(gauge.__file__)
    receipts = {revision: read(ROOTS[revision]/'receipt.json') for revision in ROOTS}
    bindings = []
    for revision, receipt in receipts.items():
        require(receipt['kind'] == 'bounded_usgs_subdaily_utc_qualification'
                and receipt['site_id'] == gauge.SITE and receipt['maximum_gap_seconds'] == 3600
                and receipt['model_fits_started'] == 0 and receipt['full_1993_history_qualified'] is False,
                'Unexpected retained bounded probe')
        freeze = read(checked(receipt['source_freeze']))
        frozen = checked(freeze['frozen_source'])
        require(function_identity(frozen) == algorithm, 'Qualified daily quadrature algorithm changed')
        bindings.append(dict(revision=revision, receipt=gauge.identity(ROOTS[revision]/'receipt.json'),
            source_freeze=receipt['source_freeze'], qualified_source=freeze['frozen_source']))
        for parent in receipt.get('parent_receipts', []): checked(parent)
    windows = []
    for index, (name, start, end) in enumerate(gauge.WINDOWS):
        revision = 'r02' if index < 3 else 'r03'
        old = next(row for row in receipts[revision]['windows'] if row['name'] == name)
        require(old['status'] == 'native_window_captured', 'Required bounded probe window is unavailable')
        response = checked(old['response']); samples_ref = old['samples']; checked(samples_ref)
        raw, metadata = gauge.parse_samples(read(response), start, end, retain_outside_target=revision == 'r03')
        csv_matches(samples_ref['path'], raw)
        selected = [row for row in raw if row['within_target_utc_window']]
        if old.get('target_samples'):
            checked(old['target_samples']); csv_matches(old['target_samples']['path'], selected)
        baseline = gauge.daily_means(selected, start, end, maximum_gap_seconds=3600.0)
        checked(old['utc_daily']); csv_matches(old['utc_daily']['path'], baseline)
        result = evaluate_window(selected, start, end, metadata['source_qualifier_definitions'])
        windows.append(dict(name=name, revision=revision, start=start, end_exclusive=end,
            retained_raw_samples=len(raw), outside_target_samples=len(raw)-len(selected),
            source_qualifier_definitions=metadata['source_qualifier_definitions'],
            evidence={key: old[key] for key in ('response','samples','utc_daily')},
            target_samples=old.get('target_samples'), **result))
    totals = {key: sum(row[key] for row in windows) for key in
        ('samples','retained_raw_samples','outside_target_samples','quality_excluded_samples',
         'baseline_accepted_days','candidate_accepted_days','quality_additional_masked_days')}
    totals.update(attempted_days=sum(len(row['days']) for row in windows),
        boundary_failure_days=sum(len(row['baseline_boundary_failure_days']) for row in windows))
    return dict(kind='usgs_retained_probe_quality_policy_impact_v1', status='passed_offline_impact_assessed',
        finished_at_utc=gauge.now(), site_id=gauge.SITE, parameter_code=gauge.PARAMETER,
        candidate_policy=POLICY, source_bindings=bindings, algorithm_source=gauge.identity(gauge.__file__),
        algorithm=algorithm, audit_source=gauge.identity(__file__), totals=totals, windows=windows,
        qualifier_interpretation={
            'A': APPROVED_DESCRIPTION,
            '[91]': 'Retained source definition is a no-matching-qualifier placeholder; its substantive quality meaning is unresolved.',
            'excluded_samples_are_not_claimed_bad_measurements': True},
        hold_matrix=[
            dict(component='bounded_15_day_UTC_quadrature',status='ASSESSED',eligible_days=totals['baseline_accepted_days']),
            dict(component='approved_only_candidate_policy',status='UNADOPTED',eligible_days=totals['candidate_accepted_days']),
            dict(component='missing_actual_boundary_days',status='HOLD',days=totals['boundary_failure_days']),
            dict(component='full_1993_history_coverage',status='HOLD_NOT_ASSESSED'),
            dict(component='historical_publication_vintages',status='HOLD_NOT_RECONSTRUCTED')],
        raw_inputs_modified=False, existing_gauge_inputs_modified=False, source_policy_adopted=False,
        full_1993_history_qualified=False, original_publication_vintage_reconstructed=False,
        historical_source_release=False, network_requests=0, model_fits_started=0,
        reference_results_modified=False, article_modified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    require(any(part.endswith('_runtime') for part in output.parts), 'Output must remain outside Git in a runtime directory')
    require(output.parent.is_dir() and not output.exists(), 'An existing parent and new exclusive output path are required')
    report = audit()
    gauge.write_json(output, report)
    print(json.dumps(dict(status=report['status'], output=gauge.identity(output), totals=report['totals']), sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
