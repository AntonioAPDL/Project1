#!/usr/bin/env python3
"""Finite native CFS 2011 transition observations under a diagnostic exception.

This stage does not clear historical source eligibility, adopt inputs, prepare
full history, fit models, repair timestamps or infer operational ancestry from
collection names. The default is an offline plan; only frozen explicit stages
can submit, observe or download the six declared subset jobs.
"""
from __future__ import annotations

import argparse
import copy
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys


SOURCE_NAMES = (
    'cfs_transition_diagnostic.py', 'cfs_cohort_time_contract.py',
    'run_cfs_fixed_day_campaign.py', 'cfs_bounded_capture.py',
    'gdex_authenticated_metadata.py', 'gdex_cfs_subset_capture.py',
    'gdex_cfs_job_metadata.py', 'capture_gdex_cfs_outputs.py',
    'prepare_gdex_cfs_daily_gate.py', 'inspect_gdex_cfs_probe_outputs.py',
    'cfs_native_weather.py', 'cfs_fixed_spatial.py',
    'prepare_gdex_cfs_subset_probes.py', 'analyze_gdex_cfs_days.py',
)


def _bootstrap(runtime):
    runtime = Path(runtime).resolve(); folder = runtime / 'sources'
    records = json.loads((runtime / 'source_freeze.json').read_bytes())
    if (len(records) != len(SOURCE_NAMES) + 1
            or {Path(row['path']).name for row in records} != set(SOURCE_NAMES) | {'campaign.json'}):
        raise ValueError('transition_exact_frozen_module_set_required')
    if Path(__file__).resolve().parent != folder:
        raise ValueError('transition_frozen_entrypoint_required')
    for row in records:
        path = Path(row['path']).resolve(); raw = path.read_bytes()
        if path.parent != folder or len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']:
            raise ValueError('transition_preimport_source_changed')


if __name__ == '__main__' and '--execute' in sys.argv:
    try:
        _bootstrap(sys.argv[sys.argv.index('--runtime') + 1])
    except Exception:
        print(json.dumps({'complete': False, 'failure': 'transition_preimport_binding_refused'}))
        raise SystemExit(2)

import run_cfs_fixed_day_campaign as base
import cfs_bounded_capture as capture
import gdex_authenticated_metadata as access
import gdex_cfs_subset_capture as submitter
import gdex_cfs_job_metadata as metadata
import capture_gdex_cfs_outputs as outputs
import prepare_gdex_cfs_subset_probes as original
import cfs_fixed_spatial as fixed
import cfs_native_weather as native
import analyze_gdex_cfs_days as analyzer
import cfs_cohort_time_contract as cohort_time

POLICY = base.POLICY
MAX_RAW_FILES, MAX_RAW_BYTES = 8, 8 * 1024**2
MAX_NEW_ATTEMPTS, MAX_NEW_LOGICAL, MAX_NEW_CHARGED = 32, 26, 16 * 1024**2
WINDOWS = (
    {'id': 'year_end', 'dataset': 'd093001', 'date': '201012312300/to/201101010000',
     'targets': [{'id': 'year_end_before', 'reference_utc': '2010-12-31T18:00:00+00:00',
                  'valid_utc': '2011-01-01T00:00:00+00:00'}]},
    {'id': 'year_start', 'dataset': 'd094001', 'date': '201101010500/to/201101010600',
     'targets': [{'id': 'year_start_after', 'reference_utc': '2011-01-01T00:00:00+00:00',
                  'valid_utc': '2011-01-01T06:00:00+00:00'}]},
    {'id': 'march_transition', 'dataset': 'd094001', 'date': '201103301100/to/201103301800',
     'targets': [{'id': 'march_before', 'reference_utc': '2011-03-30T06:00:00+00:00',
                  'valid_utc': '2011-03-30T12:00:00+00:00'},
                 {'id': 'march_after', 'reference_utc': '2011-03-30T12:00:00+00:00',
                  'valid_utc': '2011-03-30T18:00:00+00:00'}]},
)
VARIABLES = ('precipitation', 'soil')


def require(ok, why):
    if not ok:
        raise ValueError(why)


def bound_json(record):
    access.verify(record)
    return access.read_json(record['path'])


def box(selection):
    lat, lon = selection['latitude'], selection['longitude']
    return {'nlat': f'{lat + .001:.6f}', 'slat': f'{lat - .001:.6f}',
            'wlon': f'{lon - .001:.6f}', 'elon': f'{lon + .001:.6f}'}


def diagnostic_exception(decision, readiness_identity):
    require(decision.get('kind') == 'cfs_transition_diagnostic_exception'
            and decision.get('readiness') == readiness_identity
            and decision.get('purpose') == 'finite_native_transition_observation_only'
            and decision.get('overrides_historical_eligibility') is False
            and decision.get('full_history_authorized') is False
            and decision.get('source_adopted') is False
            and decision.get('model_fits_started') == 0,
            'Exact limited diagnostic exception required')



def validate_date_filter_evidence(record):
    """Bind actual earlier endpoint selection, rather than assuming API dates are initializations."""
    report = bound_json(record)
    require(report.get('kind') == 'gdex_cfs_two_UTC_day_native_parameter_diagnostics'
            and report.get('all_numeric_UTC_days_qualified') is True,
            'Actual retained fixed-day endpoint evidence required')
    for item in report['execution_sources'] + report['input_identities']:
        access.verify(item)
    draft = bound_json(report['original_draft'])
    controls = {job['id']: job['control'] for job in draft['jobs']}
    proves_lower = proves_upper = False
    for row in report['reports']:
        control = controls[row['job']]
        for item in row['records']:
            access.verify(item['file'])
            body = Path(item['file']['path']).read_bytes()
            raw = body[item['byte_offset']:item['byte_offset'] + item['message_bytes']]
            require(capture.sha(raw) == item['message_sha256'], 'Date-filter evidence native message changed')
            time = native.native_time(header_only(raw))
            if row['dataset'] == 'd093001' and control['date'] == '199301010000/to/199301020000':
                proves_lower |= (time['reference_utc'] == '1992-12-31T18:00:00+00:00'
                                 and time['end_utc'] == '1993-01-01T00:00:00+00:00')
            if row['dataset'] == 'd094001' and control['date'] == '202009300000/to/202010010000':
                proves_upper |= (time['reference_utc'] == '2020-09-30T18:00:00+00:00'
                                 and time['end_utc'] == '2020-10-01T00:00:00+00:00')
    require(proves_lower and proves_upper, 'Both actual endpoint-filter observations must remain demonstrated')


def safe_failure_code(error):
    """Expose fixed diagnostic categories, never a private wire exception string."""
    import re
    if isinstance(error, access.SafeMetadataError) and re.fullmatch('[a-z][a-z0-9_]{1,119}', str(error)):
        return str(error)
    if isinstance(error, capture.CaptureError):
        return 'bounded_capture_transport_or_policy_stopped'
    if isinstance(error, ValueError):
        return 'diagnostic_scope_or_native_contract_refused'
    if isinstance(error, OSError):
        return 'local_io_or_transport_stopped'
    if isinstance(error, (KeyboardInterrupt, SystemExit)):
        return 'explicit_interruption'
    return 'unclassified_diagnostic_stop'

def make_plan(draft_path, recipe_path, readiness_path, exception_path, date_evidence_path=None):
    inputs = {name: access.identity(Path(path).resolve()) for name, path in
              (('original_draft', draft_path), ('spatial_recipe', recipe_path),
               ('readiness', readiness_path), ('diagnostic_exception', exception_path))}
    inputs['date_filter_evidence'] = access.identity(Path(date_evidence_path).resolve() if date_evidence_path
        else Path(recipe_path).resolve().parent / 'fixed_two_day_analysis.json')
    validate_date_filter_evidence(inputs['date_filter_evidence'])
    draft, recipe, readiness, exception = (bound_json(inputs[key]) for key in
        ('original_draft', 'spatial_recipe', 'readiness', 'diagnostic_exception'))
    require(readiness.get('kind') == 'cfs_combined_source_readiness'
            and readiness.get('overall_disposition') == 'HOLD', 'Prior readiness HOLD must remain explicit')
    diagnostic_exception(exception, inputs['readiness'])
    fixed.verify_recipe_evidence(recipe)
    require(draft.get('kind') == 'gdex_cfs_four_diagnostic_subset_drafts'
            and draft.get('source_adopted') is False, 'Retained selected-hourly selector draft required')
    templates = {(job['dataset'], job['variable']): job for job in draft['jobs']}
    require(set(templates) == {(ds, var) for ds in original.DATASETS for var in VARIABLES},
            'Four exact retained selector roles required')
    jobs = []
    for window in WINDOWS:
        dataset = window['dataset']
        for variable in VARIABLES:
            template = templates[dataset, variable]
            selection = fixed.selection_for(recipe, dataset, variable)
            control = copy.deepcopy(template['control'])
            control.update(date=window['date'], **box(selection))
            jobs.append({'id': 'transition_' + window['id'] + '_' + variable,
                'dataset': dataset, 'variable': variable, 'control': control,
                'window_id': window['id'], 'targets': copy.deepcopy(window['targets']),
                'spatial_selection': selection, 'selected_metadata': copy.deepcopy(template['selected_metadata'])})
    result = {'kind': 'cfs_2011_transition_diagnostic_plan', 'schema_version': 1,
        'inputs': inputs, 'jobs': jobs, 'maximum_raw_files': MAX_RAW_FILES,
        'maximum_raw_bytes': MAX_RAW_BYTES, 'maximum_new_attempts': MAX_NEW_ATTEMPTS,
        'maximum_new_logical_requests': MAX_NEW_LOGICAL, 'maximum_new_charged_bytes': MAX_NEW_CHARGED,
        'maximum_status_observations': 2, 'workers': 1, 'automatic_retries': 0,
        'historical_eligibility': 'UNKNOWN', 'source_adopted': False, 'model_fits_started': 0}
    return validate_plan(result)


def validate_plan(plan):
    require(plan.get('kind') == 'cfs_2011_transition_diagnostic_plan' and plan.get('schema_version') == 1
            and plan.get('source_adopted') is False and plan.get('model_fits_started') == 0
            and plan.get('historical_eligibility') == 'UNKNOWN', 'Transition diagnostic scope changed')
    for record in plan['inputs'].values():
        access.verify(record)
    readiness = bound_json(plan['inputs']['readiness'])
    require(readiness.get('overall_disposition') == 'HOLD', 'Diagnostic must preserve the readiness HOLD')
    diagnostic_exception(bound_json(plan['inputs']['diagnostic_exception']), plan['inputs']['readiness'])
    validate_date_filter_evidence(plan['inputs']['date_filter_evidence'])
    recipe = bound_json(plan['inputs']['spatial_recipe']); fixed.verify_recipe_evidence(recipe)
    draft = bound_json(plan['inputs']['original_draft'])
    templates = {(job['dataset'], job['variable']): job for job in draft['jobs']}
    expected = []
    for window in WINDOWS:
        for variable in VARIABLES:
            template = templates[window['dataset'], variable]
            selection = fixed.selection_for(recipe, window['dataset'], variable)
            control = dict(template['control'], date=window['date'], **box(selection))
            expected.append({'id': 'transition_' + window['id'] + '_' + variable,
                'dataset': window['dataset'], 'variable': variable, 'control': control,
                'window_id': window['id'], 'targets': window['targets'],
                'spatial_selection': selection, 'selected_metadata': template['selected_metadata']})
    require(plan.get('jobs') == expected, 'Transition controls, references, variables or fixed cells changed')
    require(all(plan.get(key) == value for key, value in {
        'maximum_raw_files': MAX_RAW_FILES, 'maximum_raw_bytes': MAX_RAW_BYTES,
        'maximum_new_attempts': MAX_NEW_ATTEMPTS, 'maximum_new_logical_requests': MAX_NEW_LOGICAL,
        'maximum_new_charged_bytes': MAX_NEW_CHARGED, 'maximum_status_observations': 2,
        'workers': 1, 'automatic_retries': 0}.items()), 'Transition finite budget changed')
    for job in plan['jobs']:
        require(set(job['control']) == original.CONTROL_KEYS, 'Native-only control keys required')
        analyzer.metadata_crosswalk(job)
        coverage = job['selected_metadata']['row']
        for target in job['targets']:
            valid = datetime.fromisoformat(target['valid_utc']); ref = datetime.fromisoformat(target['reference_utc'])
            require(valid - ref == timedelta(hours=6)
                    and coverage['start_date'] <= int(valid.strftime('%Y%m%d%H%M')) <= coverage['end_date'],
                    'Selected metadata coverage/reference does not cover the exact transition target')
    return plan


def prepare(runtime, plan_path, parent):
    runtime = Path(runtime).resolve(); plan = validate_plan(access.read_json(plan_path))
    require(not (runtime / 'sources').exists(), 'Transition source freeze already exists')
    base.fork_preserved(parent, runtime)
    collector = capture.BoundedCapture(runtime / 'capture', policy=POLICY)
    state = collector.snapshot(); budget = state['packages']['B']
    require(not state['active'] and not state['reserved_bytes']
            and budget['attempts'] + MAX_NEW_ATTEMPTS <= POLICY['B']['attempts']
            and budget['charged_bytes'] + MAX_NEW_CHARGED <= POLICY['B']['bytes']
            and len(budget['logical_keys']) + MAX_NEW_LOGICAL <= POLICY['B']['logical_requests'],
            'Insufficient inherited B allowance for finite transition diagnostic')
    folder = runtime / 'sources'; folder.mkdir()
    for name in SOURCE_NAMES:
        shutil.copyfile(Path(__file__).resolve().parent / name, folder / name)
    manifest = {'kind': 'cfs_transition_frozen_campaign', 'plan': plan,
        'original_plan': access.identity(plan_path), 'deadline_utc': (datetime.now(timezone.utc) + timedelta(hours=6)).isoformat(),
        'baseline': {'attempts': state['attempts'], 'charged_bytes': state['charged_bytes'],
                     'B_logical_requests': len(budget['logical_keys'])},
        'source_adopted': False, 'model_fits_started': 0}
    access.immutable_json(folder / 'campaign.json', manifest)
    access.immutable_json(runtime / 'source_freeze.json', [access.identity(path) for path in sorted(folder.iterdir())])
    return {'prepared': True, 'network_requests': 0, 'entrypoint': str(folder / Path(__file__).name)}


def verify(runtime):
    runtime = Path(runtime).resolve(); folder = runtime / 'sources'
    records = access.read_json(runtime / 'source_freeze.json')
    require(len(records) == len(SOURCE_NAMES) + 1
            and {Path(record['path']).name for record in records} == set(SOURCE_NAMES) | {'campaign.json'},
            'Exact transition frozen module set required')
    require(Path(__file__).resolve().parent == folder, 'Frozen transition entrypoint required')
    for record in records:
        access.verify(record)
        require(Path(record['path']).parent == folder, 'Transition source path escaped frozen folder')
    names = {Path(record['path']).name for record in records}
    for module in tuple(sys.modules.values()):
        path = getattr(module, '__file__', None)
        if path and Path(path).name in names:
            require(Path(path).resolve().parent == folder, 'Transition dependency imported from another source folder')
    manifest = access.read_json(folder / 'campaign.json'); access.verify(manifest['original_plan'])
    require(validate_plan(manifest['plan']) == access.read_json(manifest['original_plan']['path']),
            'Transition plan changed after freeze')
    return manifest


def budget_guard(collector, manifest):
    state = collector.snapshot(); base_counts = manifest['baseline']; budget = state['packages']['B']
    require(state['attempts'] - base_counts['attempts'] <= MAX_NEW_ATTEMPTS
            and state['charged_bytes'] - base_counts['charged_bytes'] <= MAX_NEW_CHARGED
            and len(budget['logical_keys']) - base_counts['B_logical_requests'] <= MAX_NEW_LOGICAL,
            'Transition stage exhausted its finite additional allowance')



class TransitionCapture(capture.BoundedCapture):
    """Apply the additional stage allowance at the inherited reservation boundary.

    Both GET and authenticated POST reserve inside ``_state`` before opening
    the wire. Refusing a prospective state aborts that journal mutation and
    the subsequent request. Cleanup preserves charged-plus-reserved totals.
    """
    def __init__(self, *args, stage_baseline, **kwargs):
        self.stage_baseline = stage_baseline
        super().__init__(*args, **kwargs)

    @contextmanager
    def _state(self):
        with super()._state() as state:
            yield state
            if state:
                baseline = self.stage_baseline
                require(0 <= state['attempts'] - baseline['attempts'] <= MAX_NEW_ATTEMPTS,
                        'Transition prospective attempt allowance exceeded')
                require(0 <= state['charged_bytes'] + state['reserved_bytes'] - baseline['charged_bytes'] <= MAX_NEW_CHARGED,
                        'Transition prospective charged-plus-reserved allowance exceeded')
                require(0 <= len(state['packages']['B']['logical_keys']) - baseline['B_logical_requests'] <= MAX_NEW_LOGICAL,
                        'Transition prospective logical-request allowance exceeded')
                require(state['active'] <= 1, 'Transition requires one active request worker')

def accepted_jobs(manifest, receipt):
    jobs = {job['id']: job for job in manifest['plan']['jobs']}
    require(receipt.get('complete') is True and receipt.get('campaign') == access.identity(Path(__file__).parent / 'campaign.json')
            and len(receipt.get('records', [])) == len(jobs)
            and {row['job'] for row in receipt['records']} == set(jobs)
            and len({row['request_id'] for row in receipt['records']}) == 6,
            'Exact six distinct accepted transition jobs required')
    for row in receipt['records']:
        submission = bound_json(row['receipt']); raw = capture.canonical(jobs[row['job']]['control'])
        require(submission.get('application_qualified') is True and submission.get('request_id') == row['request_id']
                and submission.get('request_body_sha256') == capture.sha(raw)
                and submission.get('request_body_bytes') == len(raw), 'Transition submission/control identity mismatch')
        require(submitter.qualify_submission_response(bound_json(submission['body'])) == row['request_id'],
                'Transition accepted provider request identity mismatch')
    return receipt['records']


def execute(runtime, stage, token_file=None):
    runtime = Path(runtime).resolve(); manifest = verify(runtime)
    require(stage in ('submit', 'status', 'refresh', 'filelists', 'capture'), 'Unknown finite transition stage')
    path = runtime / (stage + '.json'); require(not path.exists(), 'Transition stage already closed; no automatic retry')
    require(datetime.now(timezone.utc) <= datetime.fromisoformat(manifest['deadline_utc']), 'Transition campaign deadline reached')
    with (runtime / 'campaign.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        collector = TransitionCapture(runtime / 'capture', policy=POLICY, stage_baseline=manifest['baseline'])
        error_code = None
        budget_guard(collector, manifest); rows = []; failure = None
        try:
            token = access.read_private_token(token_file) if stage != 'capture' else None
            if stage == 'submit':
                for job in manifest['plan']['jobs']:
                    result = submitter.submit_once(collector, job['control'], token, package='B')
                    output = runtime / (job['id'] + '_submission.json'); access.immutable_json(output, result)
                    rows.append({'job': job['id'], 'request_id': result['request_id'], 'receipt': access.identity(output)})
                    require(result['application_qualified'], 'Transition subset submission unqualified')
                    budget_guard(collector, manifest)
            else:
                submitted = access.read_json(runtime / 'submit.json'); accepted = accepted_jobs(manifest, submitted)
                if stage in ('status', 'refresh', 'filelists'):
                    for item in accepted:
                        if stage == 'refresh':
                            prior, _ = metadata.cached_qualification(collector, metadata.task('status', item['request_id']), token)
                            if prior['completed']:
                                rows.append({'job': item['job'], 'metadata': prior, 'skipped_completed': True}); continue
                            require(prior['pending'], 'Only an explicitly pending status can be refreshed')
                        result = metadata.fetch_job_metadata(collector, 'get_req_files' if stage == 'filelists' else 'status',
                            item['request_id'], token, refresh=stage == 'refresh', package='B')
                        rows.append(dict(result, job=item['job'])); require(result['complete'], 'Transition job metadata unqualified')
                        budget_guard(collector, manifest)
                    if stage == 'filelists':
                        require(sum(row['metadata']['total_bytes'] for row in rows) <= MAX_RAW_BYTES,
                                'Transition listed numerical size exceeds finite raw allowance')
                else:
                    listing = access.read_json(runtime / 'filelists.json')
                    require(listing.get('complete') is True and len(listing['records']) == 6
                            and listing.get('campaign') == access.identity(runtime / 'sources' / 'campaign.json'),
                            'Transition complete file-list binding required')
                    ids = {row['job']: row['request_id'] for row in accepted}; tasks = []
                    for item in listing['records']:
                        require(item['request_index'] == ids[item['job']], 'Transition file-list request identity differs')
                        status, _ = metadata.cached_qualification(collector, metadata.task('status', ids[item['job']]), None)
                        actual = metadata.qualify_envelope(bound_json(item['body']), 'get_req_files', ids[item['job']], status['job_identity'])
                        require(actual == item['metadata'], 'Transition file-list body changed')
                        tasks.extend(outputs.native_task(item['job'], i, entry) for i, entry in enumerate(actual['files']))
                    require(0 < len(tasks) <= MAX_RAW_FILES and sum(task['listed_bytes'] for task in tasks) <= MAX_RAW_BYTES,
                            'Transition native output count or size exceeds fixed bounds')
                    collector.register_manifest('cfs_2011_transition_native_outputs', tasks, 'B')
                    for task in tasks:
                        raw, _ = collector.fetch(task)
                        require(len(raw) == task['listed_bytes'] and raw[:4] == b'GRIB' and raw[7] == 2,
                                'Transition returned incomplete or nonnative output')
                        rows.append({'job': task['job'], 'filename': task['filename'],
                                     'body': access.identity(collector.response_path(task))})
                        budget_guard(collector, manifest)
        except BaseException as error:
            failure = 'transition_' + stage + '_stopped_without_retry'
            error_code = safe_failure_code(error)
        result = {'kind': 'cfs_transition_campaign_stage_receipt', 'stage': stage,
            'campaign': access.identity(runtime / 'sources' / 'campaign.json'), 'at_utc': capture.now(),
            'complete': failure is None and len(rows) > 0, 'failure': failure, 'error_code': error_code, 'records': rows,
            'cumulative_resources': collector.summary(), 'source_adopted': False, 'model_fits_started': 0}
        access.immutable_json(path, result)
        return {'complete': result['complete'], 'stage': stage, 'records': len(rows), 'failure': failure, 'error_code': error_code}


def decode(raw, job):
    """Observe exact encoded references and fixed nodes; no operational label is inferred."""
    observed = fixed.observe_fixed_message(raw, job['spatial_selection'])
    h, time, point = observed['headers'], observed['time'], observed['point']
    require(observed['native_time_status'] == 'structurally_verified' and time is not None
            and time['time_role'] == 'forecast', 'Transition native time/role unresolved')
    variable = job['variable']; soil = variable == 'soil'
    require((h.get('discipline'), h.get('parameterCategory'), h.get('parameterNumber'))
            == ((2, 0, 192) if soil else (0, 1, 7)), 'Transition native parameter differs')
    units = native._normalized_units(h.get('units'))
    require(units in ({'m3m-3', 'fraction', 'proportion', '~', 'numeric', '1'} if soil else {'kgm-2s-1', 'mms-1'}),
            'Transition native units differ')
    if soil:
        top, bottom = native._depth(h)
        require(top == 0 and math.isclose(bottom, .1, abs_tol=1e-12), 'Transition soil layer differs')
    else:
        require(h.get('typeOfFirstFixedSurface') == 1, 'Transition precipitation is not surface')
    require(not point['masked'] and math.isfinite(point['value']) and point['value'] >= 0
            and (not soil or point['value'] <= 1), 'Transition fixed point is masked or physically invalid')
    ref, start, end = (native._stamp(time[key]) for key in ('reference_utc', 'start_utc', 'end_utc'))
    require(end - ref == timedelta(hours=6)
            and start == (end if soil else ref)
            and time['operator'] == ('instantaneous' if soil else 'mean_rate'),
            'Transition is not the exact requested six-hour forecast product')
    matches = [target for target in job['targets']
               if target['reference_utc'] == time['reference_utc'] and target['valid_utc'] == time['end_utc']]
    require(len(matches) == 1, 'Transition native reference/valid pair differs from the registered sample')
    return {'sample_id': matches[0]['id'], 'dataset': job['dataset'], 'variable': variable,
        'headers': h, 'time': time, 'point': point, 'message_sha256': capture.sha(raw), 'message_bytes': len(raw),
        'generating_process_identifier_observed': h.get('generatingProcessIdentifier'),
        'announced_operational_timing': ('CFSR_archive' if job['dataset'] == 'd093001' else
            'before_announced_operational_handoff' if ref < cohort_time.HANDOFF else
            'at_or_after_announced_operational_handoff'),
        'operational_model_ancestry': 'UNKNOWN', 'original_monthly_parent_identity': 'UNKNOWN',
        'subset_export_provenance_only': True, 'historical_eligibility': 'UNKNOWN'}



def verify_capture_provenance(runtime, manifest, accepted, captured):
    """Requalify provider lists and durable output-cache keys without a request."""
    runtime = Path(runtime); listing = access.read_json(runtime / 'filelists.json')
    require(listing.get('kind') == 'cfs_transition_campaign_stage_receipt'
            and listing.get('complete') is True and listing.get('stage') == 'filelists'
            and listing.get('campaign') == access.identity(runtime / 'sources' / 'campaign.json'),
            'Actual matching transition file-list receipt required')
    by_job = {row['job']: row['request_id'] for row in accepted}
    require(len(listing['records']) == 6 and {row['job'] for row in listing['records']} == set(by_job),
            'File lists must bind all six exact accepted job identities')
    collector = capture.BoundedCapture(runtime / 'capture', policy=POLICY)
    expected = {}
    for row in listing['records']:
        require(row['request_index'] == by_job[row['job']], 'File-list provider request index changed')
        status, _ = metadata.cached_qualification(collector, metadata.task('status', by_job[row['job']]), None)
        require(status['completed'], 'Native output must descend from a completed provider job')
        actual = metadata.qualify_envelope(bound_json(row['body']), 'get_req_files', by_job[row['job']], status['job_identity'])
        require(actual == row['metadata'], 'Provider native file-list contents changed')
        for i, item in enumerate(actual['files']):
            task = outputs.native_task(row['job'], i, item); key = (row['job'], item['filename'])
            require(key not in expected, 'Duplicate native output identity in provider lists')
            expected[key] = task
    require(0 < len(expected) <= MAX_RAW_FILES and len(captured['records']) == len(expected),
            'Captured native file count differs from provider lists')
    seen = set()
    for row in captured['records']:
        key = (row['job'], row['filename'])
        require(key in expected and key not in seen, 'Native capture contains an unlisted or duplicate output')
        seen.add(key); task = expected[key]
        require(row['body']['bytes'] == task['listed_bytes']
                and Path(row['body']['path']).resolve() == collector.response_path(task).resolve(),
                'Native source body differs from the exact provider-list output cache')
        request = collector.snapshot()['requests'].get(capture.transport_key(task))
        require(request is not None, 'Native output has no durable inherited capture request identity')
        body, _, _ = collector._cache(task, request)
        require(capture.sha(body) == row['body']['sha256'], 'Native output cache hash differs')
    return listing


def header_only(raw):
    """Retain diagnostics even if an unexpected exported grid cannot be qualified."""
    native.validate_message(raw)
    import eccodes as codes
    handle = codes.codes_new_from_message(raw)
    try:
        result = {key: native._get(codes, handle, key, 'int') for key in native.INT_KEYS}
        result.update({key: native._get(codes, handle, key, 'str') for key in native.STRING_KEYS})
        result.update({key: native._get(codes, handle, key, 'float') for key in native.DOUBLE_KEYS})
        result['encoded_grid'] = {key: native._get(codes, handle, key, 'int') for key in ('N', 'Ni', 'Nj')}
        return result
    finally:
        codes.codes_release(handle)

def analyze(runtime, output):
    runtime = Path(runtime).resolve(); manifest = verify(runtime)
    captured = access.read_json(runtime / 'capture.json'); submitted = access.read_json(runtime / 'submit.json')
    accepted = accepted_jobs(manifest, submitted)
    require(captured.get('complete') is True and captured.get('campaign') == access.identity(runtime / 'sources' / 'campaign.json'),
            'Complete matching transition numerical capture required')
    jobs = {job['id']: job for job in manifest['plan']['jobs']}; expected = {
        (job['id'], target['id']) for job in jobs.values() for target in job['targets']}
    verify_capture_provenance(runtime, manifest, accepted, captured)
    observations = []; seen = set(); total_bytes = 0; errors = []
    for record in captured['records']:
        require(record['job'] in jobs, 'Unregistered transition native output role')
        access.verify(record['body']); raw = Path(record['body']['path']).read_bytes(); total_bytes += len(raw)
        require(total_bytes <= MAX_RAW_BYTES, 'Transition retained collection exceeds raw allowance')
        for message in fixed.inspector.split_messages(raw):
            require(len(observations) < 16, 'Transition capture exceeds sixteen-message diagnostic bound')
            try:
                observation = decode(message, jobs[record['job']]); key = (record['job'], observation['sample_id'])
                require(key not in seen, 'Duplicate transition native reference/valid pair'); seen.add(key)
                observation['diagnostic_contract'] = 'PASS'
            except ValueError as error:
                observation = {'dataset': jobs[record['job']]['dataset'],
                    'variable': jobs[record['job']]['variable'], 'headers': header_only(message),
                    'message_sha256': capture.sha(message), 'message_bytes': len(message),
                    'diagnostic_contract': 'FAIL', 'error_code': safe_failure_code(error),
                    'contract_reason': str(error), 'operational_model_ancestry': 'UNKNOWN',
                    'original_monthly_parent_identity': 'UNKNOWN', 'historical_eligibility': 'UNKNOWN'}
                errors.append({'job': record['job'], 'error_code': observation['error_code'], 'contract_reason': str(error)})
            observations.append(dict(observation, job=record['job'], filename=record['filename'], source_export_identity=record['body']))
    all_qualified = seen == expected and len(observations) == 8 and not errors
    result = {'kind': 'cfs_2011_transition_native_diagnostic', 'schema_version': 1,
        'all_expected_messages_qualified': all_qualified, 'observations': observations,
        'diagnostic_contract_errors': errors,
        'missing_expected_samples': [list(item) for item in sorted(expected - seen)],
        'job_provenance': [{'job': row['job'], 'request_id': row['request_id'], 'submission': row['receipt']} for row in accepted],
        'source_manifest': access.identity(runtime / 'sources' / 'campaign.json'),
        'source_freeze': access.identity(runtime / 'source_freeze.json'),
        'inputs': {name: access.identity(runtime / name) for name in ('submit.json', 'filelists.json', 'capture.json')},
        'readiness_hold_preserved': True, 'readiness': manifest['plan']['inputs']['readiness'],
        'diagnostic_exception': manifest['plan']['inputs']['diagnostic_exception'],
        'historical_eligibility': 'UNKNOWN', 'original_monthly_parent_identity': 'UNKNOWN',
        'first_publication_proven': False, 'source_adopted': False, 'model_fits_started': 0,
        'full_history_preparation_launched': False, 'network_requests': 0, 'native_bytes': total_bytes}
    access.immutable_json(Path(output), result)
    return {'complete': True, 'observations': len(observations),
            'all_expected_messages_qualified': all_qualified, 'network_requests': 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', required=True); parser.add_argument('--plan')
    parser.add_argument('--parent'); parser.add_argument('--draft'); parser.add_argument('--recipe')
    parser.add_argument('--readiness'); parser.add_argument('--exception'); parser.add_argument('--date-evidence')
    parser.add_argument('--prepare-plan', action='store_true'); parser.add_argument('--prepare', action='store_true')
    parser.add_argument('--execute', action='store_true'); parser.add_argument('--analyze', action='store_true')
    parser.add_argument('--stage', choices=('submit', 'status', 'refresh', 'filelists', 'capture'))
    parser.add_argument('--token-file'); parser.add_argument('--output')
    args = parser.parse_args()
    try:
        if args.prepare_plan:
            result = make_plan(args.draft, args.recipe, args.readiness, args.exception, args.date_evidence)
            access.immutable_json(Path(args.output), result)
            result = {'prepared': True, 'network_requests': 0, 'jobs': 6}
        elif args.prepare:
            result = prepare(args.runtime, args.plan, args.parent)
        elif args.execute:
            result = execute(args.runtime, args.stage, args.token_file)
        elif args.analyze:
            result = analyze(args.runtime, args.output)
        else:
            result = {'kind': 'cfs_transition_offline_scope', 'windows': WINDOWS,
                'new_request_limit': MAX_NEW_ATTEMPTS, 'new_body_limit': MAX_NEW_CHARGED,
                'source_adopted': False, 'network_requests': 0}
    except Exception as error:
        result = {'complete': False, 'failure': str(error) if isinstance(error, ValueError) else type(error).__name__,
                  'source_adopted': False, 'model_fits_started': 0}
    print(json.dumps(result))
    return 0 if result.get('complete', result.get('prepared', result.get('network_requests') == 0)) else 2


if __name__ == '__main__':
    raise SystemExit(main())
