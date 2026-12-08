#!/usr/bin/env python3
"""Review four UTC-day controls offline; require every bound probe to qualify.

This file contains no submission, status, download or credential machinery.
It checks retained message identities and recomputes the inspector's numeric
checks from its bound observations; it does not perform another value decode.
"""
from __future__ import annotations

import argparse
import copy
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path

import gdex_authenticated_metadata as access
import inspect_gdex_cfs_probe_outputs as inspector

DAYS = {'d093001': '1993-01-01', 'd094001': '2020-09-30'}
LEGACY = {'d093001': 'ds093.1', 'd094001': 'ds094.1'}
CONTROL_KEYS = {'dataset', 'date', 'param', 'level', 'product', 'gridproj',
                'griddef', 'nlat', 'slat', 'wlon', 'elon'}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _bound(item):
    require(isinstance(item, dict) and set(item) == {'path', 'bytes', 'sha256'},
            'malformed_evidence_identity')
    access.verify(item)
    return Path(item['path']).read_bytes()


def validate_gate(draft_path, gate_path):
    """Bind all four reports to the draft, captured files and in-band messages."""
    draft, gate = access.read_json(draft_path), access.read_json(gate_path)
    require(draft.get('kind') == 'gdex_cfs_four_diagnostic_subset_drafts'
        and draft.get('source_adopted') is False and draft.get('model_fits_started') == 0,
        'unqualified_original_probe_draft')
    jobs = draft.get('jobs')
    spatial_recipe = draft.get('spatial_recipe')
    if spatial_recipe is not None:
        module = inspector.fixed_spatial_module()
        module.validate_recipe(spatial_recipe)
        digest = module.recipe_digest(spatial_recipe)
        require(draft.get('spatial_recipe_sha256') == digest
                and gate.get('spatial_recipe_sha256') == digest
                and gate.get('spatial_recipe') == spatial_recipe,
                'fixed_spatial_recipe_gate_binding_mismatch')
        # Semantic bitmap consistency is insufficient: reproduce the proposal
        # from the bound original records once before accepting numeric flags.
        module.verify_recipe_evidence(spatial_recipe)
    else:
        require(not any(key in draft or key in gate for key in ('spatial_recipe_sha256', 'spatial_recipe')),
                'fixed_spatial_recipe_cannot_be_omitted')
    require(isinstance(jobs, list) and len(jobs) == 4
        and {(j['dataset'], j['variable']) for j in jobs}
            == {(d, v) for d in DAYS for v in ('precipitation', 'soil')}
        and len({j['id'] for j in jobs}) == 4, 'four_distinct_probe_roles_required')
    for source in draft['metadata_sources'].values():
        _bound(source)
    require(gate.get('kind') == 'gdex_cfs_four_probe_inspection'
        and gate.get('original_draft') == access.identity(draft_path)
        and gate.get('source_adopted') is False and gate.get('model_fits_started') == 0
        and gate.get('complete_UTC_days_qualified') == 0
        and isinstance(gate.get('all_numeric_targets_qualified'), bool),
        'probe_gate_scope_or_draft_binding_mismatch')
    _bound(gate['original_draft'])
    capture = access.read_json(gate['native_capture_receipt']['path'])
    _bound(gate['native_capture_receipt'])
    require(capture.get('kind') == 'gdex_four_job_native_capture'
        and capture.get('complete') is True and capture.get('source_adopted') is False
        and capture.get('model_fits_started') == 0, 'completed_native_probe_capture_required')
    files = {}
    for row in capture['records']:
        require(row['job'] in {job['id'] for job in jobs}, 'unexpected_captured_probe_job')
        _bound(row['body'])
        require(row['body'] not in files.setdefault(row['job'], []), 'duplicate_captured_probe_body')
        files[row['job']].append(row['body'])
    require(set(files) == {j['id'] for j in jobs}, 'captured_probe_roles_incomplete')
    sources = gate.get('execution_sources')
    modules = [inspector, inspector.native]
    if spatial_recipe is not None:
        fixed = inspector.fixed_spatial_module()
        modules.extend((fixed, fixed.original))
    expected_sources = {Path(module.__file__).name for module in modules}
    require(isinstance(sources, list) and len(sources) == len(modules)
        and {Path(item['path']).name for item in sources} == expected_sources,
        'numeric_inspector_source_bindings_required')
    current = {Path(module.__file__).name: access.identity(module.__file__)
               for module in modules}
    for item in sources:
        _bound(item)
        actual = current[Path(item['path']).name]
        require((item['bytes'], item['sha256']) == (actual['bytes'], actual['sha256']),
                'numeric_inspector_source_version_mismatch')
    reports = gate.get('reports')
    require(isinstance(reports, list) and len(reports) == 4
        and len({r['job_id'] for r in reports}) == 4
        and {r['job_id'] for r in reports} == set(files), 'four_bound_probe_reports_required')
    outcomes, total_messages = [], 0
    for job in jobs:
        inspector._job(job)
        selection = inspector.spatial_binding(job, spatial_recipe)
        require(set(job['control']) == CONTROL_KEYS
            and all(isinstance(x, str) for x in job['control'].values())
            and job['control']['dataset'] == LEGACY[job['dataset']], 'probe_control_scope_changed')
        report = next(r for r in reports if r['job_id'] == job['id'])
        require(report.get('kind') == 'gdex_cfs_native_probe_inspection'
            and (report['dataset'], report['variable']) == (job['dataset'], job['variable'])
            and report.get('source_adopted') is False and report.get('model_fits_started') == 0,
            'probe_report_identity_or_scope_mismatch')
        if selection is not None:
            require(report.get('spatial_selection') == selection
                    and report.get('spatial_recipe_sha256') == selection['recipe_sha256'],
                    'probe_fixed_spatial_selection_changed')
        report_files = report.get('source_files')
        require(isinstance(report_files, list) and report_files
            and sorted((x['path'], x['bytes'], x['sha256']) for x in report_files)
                == sorted((x['path'], x['bytes'], x['sha256']) for x in files[job['id']]),
            'probe_report_files_mismatch')
        raw = b''.join(_bound(item) for item in report_files)
        require(len(raw) == report['source_bytes']
            and hashlib.sha256(raw).hexdigest() == report['source_sha256'], 'probe_concat_identity_changed')
        messages = inspector.split_messages(raw)
        observations = report.get('observations')
        require(isinstance(observations, list) and len(observations) == len(messages)
            and type(report.get('message_count')) is int
            and report['message_count'] == len(messages), 'probe_message_count_mismatch')
        exact, numeric, failed_checks = [], [], []
        for index, (message, retained) in enumerate(zip(messages, observations)):
            digest = hashlib.sha256(message).hexdigest()
            observed = retained.get('observation')
            require(type(retained.get('message_index')) is int and retained['message_index'] == index
                and retained.get('message_bytes') == len(message)
                and retained.get('message_sha256') == digest
                and isinstance(observed, dict) and observed.get('message_bytes') == len(message)
                and observed.get('message_sha256') == digest, 'native_message_observation_binding_mismatch')
            checks, target = (inspector._checks(job, observed, retained['native_subset_geometry'], spatial_recipe)
                             if spatial_recipe is not None else
                             inspector._checks(job, observed, retained['native_subset_geometry']))
            passed = all(checks.values())
            require(retained.get('checks') == checks
                and retained.get('exact_target_time') is target
                and retained.get('numeric_checks_passed') is passed, 'numeric_probe_checks_or_flags_changed')
            numeric.append(passed)
            if target:
                exact.append(index)
                failed_checks = [name for name, okay in checks.items() if not okay]
        selected = exact[0] if len(exact) == 1 else None
        qualified = selected is not None and all(numeric)
        require(type(report.get('exact_target_match_count')) is int
            and report['exact_target_match_count'] == len(exact)
            and (report.get('selected_message_index') is None or type(report['selected_message_index']) is int)
            and report.get('selected_message_index') == selected
            and report.get('selected_target_qualified') is qualified, 'selected_probe_target_flag_changed')
        masked = (selected is not None
            and observations[selected]['observation']['point'].get('masked') is True)
        outcome = {'job': job['id'], 'dataset': job['dataset'], 'variable': job['variable'],
            'qualified': qualified, 'selected_message_index': selected,
            'selected_failed_checks': failed_checks, 'source_files': report_files}
        outcome['selected_native_nearest_cell_masked' if selection is None else 'selected_fixed_cell_masked'] = masked
        outcomes.append(outcome)
        total_messages += len(messages)
    qualified = all(row['qualified'] for row in outcomes)
    require(gate['all_numeric_targets_qualified'] is qualified and type(gate.get('total_messages')) is int
        and gate.get('total_messages') == total_messages, 'aggregate_probe_gate_flag_changed')
    return draft, gate, outcomes


def build(draft_path, gate_path):
    draft, gate, outcomes = validate_gate(draft_path, gate_path)
    all_probes_qualified = all(row['qualified'] for row in outcomes)
    jobs = []
    for probe in draft['jobs']:
        job = copy.deepcopy(probe)
        day = DAYS[job['dataset']]
        following = (datetime.fromisoformat(day) + timedelta(days=1)).strftime('%Y%m%d')
        job.update(id=probe['id'].removesuffix('_probe') + '_day', probe_job_id=probe['id'], target_date=day)
        # Probe authorization does not carry over to these proposed day jobs.
        job['diagnostic_subset_submission_ready'] = False
        job['daily_control_gate_passed'] = all_probes_qualified
        job['execution_authorized'] = False
        job['control']['date'] = day.replace('-', '') + '0000/to/' + following + '0000'
        job['scientific_target'] = {'day': day, 'target_date': day,
            'start_utc': day + 'T00:00:00Z',
            'end_utc': datetime.strptime(following, '%Y%m%d').strftime('%Y-%m-%d') + 'T00:00:00Z',
            'expected_operator': probe['scientific_target']['expected_operator'],
            'date_control_semantics': 'select_full_day_supports_from_actual_native_intervals',
            'scope': 'proposed_UTC_day_extract_not_yet_executed_or_qualified'}
        jobs.append(job)
    blocked = [{'job': row['job'], 'reason': ('fixed_native_cell_masked'
        if row.get('selected_fixed_cell_masked') else 'native_nearest_cell_masked'
        if row.get('selected_native_nearest_cell_masked') else 'numeric_probe_target_not_qualified'),
        'failed_checks': row['selected_failed_checks']} for row in outcomes if not row['qualified']]
    ready = not blocked
    report = {'kind': 'gdex_cfs_two_day_preparation_gate', 'schema_version': 1,
        'status': 'READY_FOR_REVIEW' if ready else 'BLOCKED',
        'runnable_plan_prepared': ready, 'execution_authorized': False,
        'blocked_reasons': blocked, 'probe_outcomes': outcomes, 'jobs': jobs,
        'original_draft': access.identity(draft_path), 'probe_gate': access.identity(gate_path),
        'native_capture_receipt': gate['native_capture_receipt'],
        'metadata_sources': draft['metadata_sources'], 'package': 'B',
        'maximum_listed_output_bytes_all_jobs': 8 * 1024**2,
        'verification_scope': 'bound_inputs_messages_and_recomputed_retained_numeric_checks_no_new_decode',
        'proposed_execution': 'four_new_jobs_only_after_all_four_probes_and_separate_review',
        'network_requests': 0, 'credentials_read': False, 'jobs_submitted': 0,
        'source_adopted': False, 'complete_UTC_days_qualified': 0, 'model_fits_started': 0}
    if 'spatial_recipe' in draft:
        report.update(spatial_recipe=draft['spatial_recipe'], spatial_recipe_sha256=draft['spatial_recipe_sha256'])
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--draft', type=Path, required=True)
    parser.add_argument('--probe-gate', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    output = args.output.resolve()
    require(any(part.endswith('_runtime') for part in output.parts[:-1]), 'output_requires_separate_runtime')
    report = build(args.draft, args.probe_gate)
    output.parent.mkdir(parents=True, exist_ok=True)
    access.immutable_json(output, report)
    print(json.dumps({'output': str(output), 'status': report['status'],
        'runnable_plan_prepared': report['runnable_plan_prepared'], 'network_requests': 0,
        'jobs_submitted': 0, 'blocked_reasons': report['blocked_reasons']}))
    return 0 if report['runnable_plan_prepared'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
