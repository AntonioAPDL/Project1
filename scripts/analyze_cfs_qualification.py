#!/usr/bin/env python3
"""Verify and summarize retained CFS qualification evidence, entirely offline.

Successful access, numerical processing, historical eligibility, and adoption
are separate findings. This command never constructs a collector or changes a
capture. ``--write`` creates new analysis files and refuses to overwrite them.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from cfs_bounded_capture import POLICY, canonical, transport_key
from cfs_source_qualification import assess_historical_evidence, load_retained_evidence


def identity(path):
    path = Path(path).resolve()
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate JSON evidence key: ' + key)
            result[key] = value
        return result
    def invalid(value):
        raise ValueError('Nonfinite JSON evidence: ' + value)
    return json.loads(Path(path).read_bytes(), object_pairs_hook=pairs, parse_constant=invalid)


def verify(item, path=None):
    actual = identity(path or item['path'])
    if any(actual[k] != item[k] for k in ('bytes', 'sha256')):
        raise ValueError('Evidence identity changed: ' + actual['path'])
    return actual


def protected_identity(item, runtime):
    """Permit only the two specifically registered planning-note backups."""
    path = Path(item['path']).resolve()
    if path.exists() and all(identity(path)[k] == item[k] for k in ('bytes', 'sha256')):
        return 'unchanged'
    allowed = {('docs', 'model_audit', 'README.md'),
               ('docs', 'model_audit', 'cfs_native_edition_qualification_plan_20261208.md')}
    publication_path = runtime / 'publication.json'
    if tuple(path.parts[-3:]) in allowed and publication_path.exists():
        publication = read(publication_path)
        backup = (runtime / 'premerge_planning_copy').resolve()
        registered = publication.get('planning_notes_backed_up')
        if registered and Path(registered).resolve() == backup:
            candidate = backup / path.name
            if candidate.is_file() and all(identity(candidate)[k] == item[k] for k in ('bytes', 'sha256')):
                return 'original_planning_note_preserved_in_publication_backup'
    raise ValueError('Protected pre-existing file changed: ' + str(path))


def _journal_state(path):
    """Read only the final authoritative snapshot, without repairing its cache."""
    with path.open('rb') as stream:
        stream.seek(0, 2)
        size = stream.tell()
        if not size:
            raise ValueError('Empty authoritative journal')
        stream.seek(-1, 2)
        if stream.read(1) != b'\n':
            raise ValueError('Torn authoritative journal requires offline reconciliation')
        data, position = b'', size
        while position:
            count = min(65536, position)
            position -= count
            stream.seek(position)
            data = stream.read(count) + data
            if b'\n' in data[:-1] or not position:
                break
    row = json.loads(data.rstrip(b'\n').split(b'\n')[-1])
    state = row['state']
    if hashlib.sha256(canonical(state)).hexdigest() != row['state_sha256']:
        raise ValueError('Authoritative journal checksum differs')
    return state


def _failure_kind(attempt):
    status = attempt.get('http_status')
    error = attempt.get('error') or {}
    message = str(error.get('message', error) if isinstance(error, dict) else error).lower()
    kind = error.get('type', '') if isinstance(error, dict) else ''
    if status in (301, 302, 303, 307, 308):
        return 'redirect_refused'
    if status == 429:
        return 'http_429_service_closed'
    if kind == 'timeout' or 'timed out' in message or 'timeout' in message:
        return 'timeout'
    if any(word in message for word in ('content-length', 'cap', 'size', 'too large', 'length exceeds', 'declared response exceeds')):
        return 'size_or_length_refused'
    if status and status >= 400:
        return 'http_' + str(status)
    if attempt.get('status') == 'abandoned':
        return 'abandoned_conservatively_charged'
    return 'other_failure'


def _body_binding(record, capture_root, prior_capture):
    path = Path(record['path']).resolve()
    allowed = [(capture_root / 'responses').resolve(), (prior_capture / 'responses').resolve()]
    if not any(base in path.parents for base in allowed):
        raise ValueError('Response escaped its bound capture directories')
    return verify(record, path)


def _collector(root):
    state_path, journal = root / 'capture/state.json', root / 'capture/journal.jsonl'
    before = identity(state_path)
    state = read(state_path)
    if state != _journal_state(journal):
        raise ValueError('State cache differs from authoritative journal; reconcile explicitly')
    if state.get('kind') != 'cfs_manifest_bounded_capture' or state.get('policy') != POLICY:
        raise ValueError('Unexpected collector schema or resource policy')
    if state.get('active') or state.get('reserved_bytes'):
        raise ValueError('Closeout requires zero active requests and reserved bytes')
    prior_identity = state['imported']['source']
    verify(prior_identity)
    prior_capture = Path(prior_identity['path']).parent
    new, imported, bindings, failures = [], [], {}, []
    for key, request in state['requests'].items():
        if hashlib.sha256(canonical(request['identity'])).hexdigest() != key:
            raise ValueError('Stable transport identity differs')
        imported_count = sum(a.get('attempts', 1) for a in request['attempt_records'] if a.get('imported'))
        current = [a for a in request['attempt_records'] if not a.get('imported')]
        if (request['prior_attempts'] != imported_count or
                request['lifetime_attempts'] != imported_count + len(current) or
                request['lifetime_attempts'] > 2):
            raise ValueError('Lifetime request accounting differs')
        imported.extend(a for a in request['attempt_records'] if a.get('imported'))
        cache = request.get('cache')
        if cache:
            item = _body_binding(cache, root / 'capture', prior_capture)
            bindings[item['path']] = item
        for attempt in current:
            if attempt.get('status') not in ('complete', 'failed', 'abandoned'):
                raise ValueError('Unfinished request requires explicit offline reconciliation')
            if transport_key(attempt['task']) != key:
                raise ValueError('Attempt task differs from stable transport identity')
            if attempt.get('path'):
                item = _body_binding(attempt, root / 'capture', prior_capture)
                if (attempt.get('observed_bytes') != item['bytes'] or
                        not item['bytes'] <= attempt.get('charged_bytes', -1) <= attempt['reserved_bytes']):
                    raise ValueError('Observed/charged bytes differ from retained attempt evidence')
                bindings[item['path']] = item
            if attempt['status'] == 'complete' and not attempt.get('path'):
                raise ValueError('Successful attempt lacks retained bytes')
            if attempt['status'] != 'complete':
                failures.append({'key': key, 'url': request['identity']['url'],
                    'phase': attempt.get('phase'), 'attempt': attempt.get('attempt'),
                    'kind': _failure_kind(attempt), 'http_status': attempt.get('http_status'),
                    'error': attempt.get('error'), 'charged_bytes': attempt.get('charged_bytes', 0)})
            new.append(attempt)
    for field, expected in [('attempts', len(new)),
                            ('charged_bytes', sum(a.get('charged_bytes', 0) for a in new)),
                            ('observed_bytes', sum(a.get('observed_bytes', 0) for a in new))]:
        if state[field] != expected:
            raise ValueError('Collector total differs: ' + field)
    if state['imported']['metadata_attempts'] != sum(a.get('attempts', 1) for a in imported):
        raise ValueError('Imported lifetime attempt accounting differs')
    if state['imported']['metadata_charged_bytes'] != sum(a.get('charged_bytes', 0) for a in imported):
        raise ValueError('Imported body accounting differs')
    packages = {}
    for name, values in state['packages'].items():
        attempts = [a for a in new if a['package'] == name]
        if values.get('active') or values.get('reserved_bytes'):
            raise ValueError('Package has an unsettled reservation')
        for field, expected in [('attempts', len(attempts)),
                                ('charged_bytes', sum(a.get('charged_bytes', 0) for a in attempts)),
                                ('observed_bytes', sum(a.get('observed_bytes', 0) for a in attempts))]:
            if values[field] != expected:
                raise ValueError('Package accounting differs: ' + name + '/' + field)
        keys = values['logical_keys']
        limit = POLICY[name]
        if (len(keys) != len(set(keys)) or len(keys) > limit['logical_requests'] or
                values['attempts'] > limit['attempts'] or values['charged_bytes'] > limit['bytes']):
            raise ValueError('Package allowance exceeded')
        packages[name] = {k: values[k] for k in ('attempts', 'charged_bytes', 'observed_bytes', 'active', 'reserved_bytes')}
        attempted_keys = {transport_key(a['task']) for a in attempts}
        packages[name].update(logical_requests=len(keys),
            distinct_transport_keys_attempted_in_new_package=len(attempted_keys),
            registered_transport_keys_without_new_attempt=len(set(keys) - attempted_keys), limits=limit)
    return state, before, {'verified_response_bodies': len(bindings), 'body_bindings': list(bindings.values()),
        'packages': packages, 'failures': failures,
        'failure_counts': dict(Counter(row['kind'] for row in failures)), 'prior_capture': prior_capture}


def _receipts(root, state):
    phases, bindings, source_count = [], [], 0
    for phase, manifest in sorted(state['manifests'].items()):
        directory = (root / 'source_freezes' / phase).resolve()
        freeze = directory / 'source_freeze.json'
        frozen = read(freeze)
        if not frozen:
            raise ValueError('Empty execution source freeze')
        manifests = []
        for item in frozen:
            path = Path(item['frozen_path']).resolve()
            if directory not in path.parents:
                raise ValueError('Frozen source escaped its phase directory')
            verify(item, path)
            source_count += 1
            if path.name.endswith('_manifest.json'):
                manifests.append(path)
        if len(manifests) != 1 or read(manifests[0])['tasks'] != manifest['tasks']:
            raise ValueError('Frozen manifest differs from registered tasks')
        expected_manifest = identity(manifests[0])
        required = {'cfs_bounded_capture.py', 'execute_cfs_manifest.py'}
        if not required <= {Path(item['frozen_path']).name for item in frozen}:
            raise ValueError('Required executed source is absent')
        paths = sorted(p for p in root.glob('*_receipt.json') if read(p).get('kind') == 'cfs_finite_manifest_execution' and read(p).get('phase') == phase)
        if not paths:
            raise ValueError('Registered phase lacks a completed execution receipt: ' + phase)
        records, completed, recorded_ids, complete_ids = 0, 0, set(), set()
        for path in paths:
            receipt = read(path)
            if not receipt.get('finished_at_utc') or receipt.get('model_fits_started') != 0 or receipt.get('source_recipe_adopted') is not False:
                raise ValueError('Unclosed phase or unauthorized model/source action')
            if receipt.get('manifest_sha256') != expected_manifest['sha256'] or receipt['policy'] != manifest['package']:
                raise ValueError('Receipt does not bind its frozen manifest')
            if receipt['planned_tasks'] != len(manifest['tasks']):
                raise ValueError('Receipt task count differs')
            tasks = {task['id']: task for task in manifest['tasks']}
            if len({row['id'] for row in receipt['records']}) != len(receipt['records']):
                raise ValueError('Receipt repeats a task')
            for row in receipt['records']:
                if row.get('task') != tasks.get(row['id']) or row['url'] != row['task']['url']:
                    raise ValueError('Receipt task differs from frozen scope')
                key = transport_key(row['task'])
                if key not in state['requests']:
                    raise ValueError('Receipt lacks lifetime request evidence')
                if row['complete']:
                    cache = state['requests'][key].get('cache')
                    if not cache or any(row[k] != cache[k] for k in ('bytes', 'sha256')) or Path(row['body_path']).resolve() != Path(cache['path']).resolve():
                        raise ValueError('Successful receipt differs from retained successful response')
                    completed += 1
                    complete_ids.add(row['id'])
                recorded_ids.add(row['id'])
                records += 1
            all_complete = len(receipt['records']) == len(tasks) and all(row['complete'] for row in receipt['records'])
            if receipt.get('all_requests_complete') != all_complete:
                raise ValueError('Receipt completion flag differs')
            bindings.append(identity(path))
        bindings.extend([identity(freeze), expected_manifest])
        phases.append({'phase': phase, 'policy': manifest['package'], 'planned_tasks': len(manifest['tasks']),
            'receipt_count': len(paths), 'recorded_task_outcomes': records, 'successful_task_outcomes': completed,
            'distinct_tasks_with_outcomes': len(recorded_ids), 'distinct_successful_tasks': len(complete_ids),
            'planned_tasks_without_outcome': len(set(tasks) - recorded_ids),
            'unattempted_task_ids': sorted(set(tasks) - recorded_ids),
            'new_physical_attempts': sum(not a.get('imported') and a.get('phase') == phase
                for request in state['requests'].values() for a in request['attempt_records'])})
    return {'phases': phases, 'frozen_file_identities_verified': source_count, 'bindings': bindings}


def _reviewed_gates(root, source_pairs):
    records = {}
    path = root / 'cfs_reviewed_evidence.json'
    if path.exists():
        review = read(path)
        if review.get('kind') != 'cfs_explicit_historical_evidence_review':
            raise ValueError('Unexpected explicit historical review schema')
        for record in review['records']:
            family = record['family']
            if family not in ('early', 'modern') or family in records:
                raise ValueError('Ambiguous reviewed source family')
            for fact in record.get('reviewed_evidence', []):
                if (fact.get('source_url'), fact.get('source_sha256')) not in source_pairs:
                    raise ValueError('Reviewed fact is not bound to a verified retained source')
            records[family] = record
    result = {}
    for family in ('early', 'modern'):
        value = assess_historical_evidence(records.get(family, {}))
        # Processing/adoption cannot be asserted by metadata-review switches.
        value.update(native_integrity='UNKNOWN', physical_definition='UNKNOWN',
                     daily_processing='UNKNOWN', current_numerical_diagnostic_allowed=False)
        result[family] = value
    return result, [identity(path)] if path.exists() else []


def analyze(runtime, prior_execution):
    root, prior_path = Path(runtime).resolve(), Path(prior_execution).resolve()
    bound = load_retained_evidence(prior_path)
    retained_binding = root / 'retained_sources_bound.json'
    retained_bindings = []
    if retained_binding.exists():
        retained = read(retained_binding)
        if retained != bound:
            # Publication can place the exact same execution record in another
            # checkout. Only that location may differ; source bodies, reviews,
            # and the execution record's actual bytes remain strictly bound.
            original = retained.get('execution_identity', {})
            current = identity(prior_path)
            normalized = dict(retained)
            normalized['execution_identity'] = dict(original, path=current['path'])
            if (any(original.get(key) != current[key] for key in ('bytes', 'sha256'))
                    or normalized != bound):
                raise ValueError('Retained prior source registry differs from published evidence')
        retained_bindings = [identity(retained_binding)]
    prior = read(prior_path)
    if prior.get('model_fits_started') != 0 or prior.get('source_recipe_adopted') is not False:
        raise ValueError('Unexpected prior source or model action')
    state, capture_before, collector = _collector(root)
    receipts = _receipts(root, state)
    preservation = read(root / 'preservation_before.json')
    if len(preservation['files']) != 9 or len({item['path'] for item in preservation['files']}) != 9:
        raise ValueError('Expected exactly nine protected pre-stage identities')
    protected = [protected_identity(item, root) for item in preservation['files']]
    evidence_index = {Path(item['path']).name: item for item in prior['evidence']}
    reference_path = Path(evidence_index['prior_reference_preservation.json']['path'])
    reference = read(reference_path)
    if (reference.get('kind') != 'stage1_prior_60_reference_preservation' or reference.get('count') != 60 or
            len(reference['checks']) != 60 or len({item['path'] for item in reference['checks']}) != 60):
        raise ValueError('Expected the sixty prior protected reference identities')
    for item in reference['checks']:
        verify(item)
    source_pairs = {(row['url'], row['sha256']) for row in bound['sources']}
    for row in state['requests'].values():
        if row.get('cache'):
            source_pairs.add((row['identity']['url'], row['cache']['sha256']))
    gates, review_bindings = _reviewed_gates(root, source_pairs)
    numerical = prior['numerical_gefs']
    if (numerical.get('offline_replay_status') != 'verified' or numerical.get('offline_replay_network_requests') != 0 or
            [numerical.get(k) for k in ('native_fields', 'daily_members', 'daily_means')] != [496, 62, 2]):
        raise ValueError('Prior GEFS evidence is not the verified fixed two-day sample')
    prior_result_item = next(item for item in preservation['files'] if Path(item['path']).name == 'gefs_result.json')
    means = read(prior_result_item['path'])['daily_means']
    actual_means = [{'target_date': row['target_date'], 'gefs_precip_mm': row['ppt_mm'],
                    'gefs_soil_m3_m3': row['soil_m3_m3']} for row in means]
    if actual_means != numerical['daily_values'] or any(row.get('members') != 31 for row in means):
        raise ValueError('Prior published GEFS means differ from preserved numerical output')
    # No native-result contract is assumed or invented. Future real numerical
    # extraction must supply its own explicit verified reader/replay integration.
    native_response_count = sum(a.get('status') == 'complete' and not a.get('imported') and
        a.get('package') == 'B' and a.get('task', {}).get('category') != 'metadata'
        for r in state['requests'].values() for a in r['attempt_records'])
    optional = root / 'cfs_native_offline_qualification_r01/qualification.json'
    offline = None
    optional_bindings = []
    if optional.exists():
        offline = read(optional)
        for item in offline.get('sources', []) + ([offline['test_log']] if offline.get('test_log') else []):
            verify(item)
        if offline.get('network_requests') != 0 or offline.get('model_fits_started') != 0 or offline.get('source_recipe_adopted') is not False:
            raise ValueError('Offline qualification claimed unauthorized actions')
        optional_bindings = [identity(optional)]
        offline = {key: offline.get(key) for key in ('kind', 'returncode', 'messages', 'real_native_cfs_values_downloaded', 'historical_edition_identity_proven')}
    verify(capture_before)
    journal_end = _journal_state(root / 'capture/journal.jsonl')
    if state != journal_end:
        raise ValueError('Capture changed during offline analysis')
    return {'kind': 'cfs_native_qualification_analysis', 'schema_version': 1,
        'recorded_at_utc': datetime.now(timezone.utc).isoformat(), 'runtime_root': str(root),
        'status': 'bounded_evidence_verified_scientific_qualification_incomplete',
        'network_requests_by_analysis': 0, 'model_fits_started': 0, 'source_recipe_adopted': False,
        'phases': receipts['phases'], 'resources': {
            'new_requests': state['attempts'], 'new_observed_bytes': state['observed_bytes'],
            'new_charged_bytes': state['charged_bytes'], 'packages': collector['packages'],
            'registered_phase_task_descriptors': sum(row['planned_tasks'] for row in receipts['phases']),
            'registered_phase_tasks_without_outcome': sum(row['planned_tasks_without_outcome'] for row in receipts['phases']),
            'imported_metadata_attempts': state['imported']['metadata_attempts'],
            'imported_metadata_charged_bytes': state['imported']['metadata_charged_bytes'],
            'imported_costs_in_new_package': False, 'active_requests': 0, 'outstanding_reserved_bytes': 0},
        'failed_new_attempts': collector['failures'], 'failure_counts': collector['failure_counts'],
        'service_history': state['hosts'], 'source_qualification_gates': gates,
        'numerical_cfs': {'successful_native_response_count': native_response_count,
            'verified_native_field_count': 0, 'verified_daily_row_count': 0,
            'real_numerical_result_replayed': False,
            'reason': 'No independently verified real CFS numerical extraction and replay are bound to this analysis'},
        'offline_algorithm_qualification': offline,
        'prior_gefs': {'reused_without_new_requests': True, 'native_fields': 496, 'daily_members': 62,
            'daily_means': actual_means, 'offline_replay_status': 'verified',
            'limitation': 'Two dry days establish neither seasonal agreement nor historical-edition identity'},
        'integrity': {'capture_unchanged_during_analysis': True,
            'verified_response_bodies': collector['verified_response_bodies'],
            'frozen_file_identities_verified': receipts['frozen_file_identities_verified'],
            'nine_pre_stage_identities_preserved': True, 'protected_files_unchanged': protected.count('unchanged'),
            'original_planning_notes_preserved_in_backup': len(protected) - protected.count('unchanged'),
            'prior_reference_identities_verified': 60, 'prior_execution_evidence_identities_verified': len(prior['evidence'])},
        'decision': {'complete_input_release': False, 'production_source_adopted': False,
            'full_data_refits_authorized_by_this_analysis': False,
            'interpretation': 'An access failure does not establish absence of historical data. Successful access or synthetic processing does not establish an eligible historical numerical edition.'},
        'evidence_bindings': [identity(prior_path), identity(root / 'preservation_before.json'), capture_before,
            identity(root / 'capture/journal.jsonl')] + receipts['bindings'] + retained_bindings + review_bindings + optional_bindings}


def markdown(report):
    lines = ['# CFS qualification execution', '',
        'The retained bounded investigation is verified. Historical source eligibility remains separate from access and algorithm checks.', '',
        '| Phase | Planned tasks | Physical attempts | Successful tasks | Tasks without outcome |', '|---|---:|---:|---:|---:|']
    for row in report['phases']:
        lines.append('| {phase} | {planned_tasks} | {new_physical_attempts} | {distinct_successful_tasks} | {planned_tasks_without_outcome} |'.format(**row))
    values = report['resources']
    lines += ['', f"New requests: {values['new_requests']}; new source bodies observed: {values['new_observed_bytes']:,} bytes; charged: {values['new_charged_bytes']:,} bytes.",
        'Imported request history and bytes are preserved separately. No request or reservation is active.', '',
        f"Registered finite phase tasks: {values['registered_phase_task_descriptors']}; tasks left without a recorded outcome after bounded stops: {values['registered_phase_tasks_without_outcome']}. Registration does not imply a network attempt. Stable logical keys also combine cap-amended requests.", '',
        '| Source family | Numerical edition | Publication availability | Real native/daily processing |', '|---|---|---|---|']
    for family, gates in report['source_qualification_gates'].items():
        lines.append(f"| {family} | {gates['numerical_edition']} | {gates['availability']} | {gates['daily_processing']} |")
    lines += ['', 'No real CFS daily result is claimed. Synthetic algorithm tests and current catalogue access do not establish historical eligibility.', '',
        '| Prior GEFS UTC day | Precipitation (mm) | Soil water (m³/m³) |', '|---|---:|---:|']
    for row in report['prior_gefs']['daily_means']:
        lines.append(f"| {row['target_date']} | {row['gefs_precip_mm']:.6g} | {row['gefs_soil_m3_m3']:.8g} |")
    lines += ['', 'These two previously verified, 31-member daily means were reused without new requests. Both days are dry; they cannot establish seasonal compatibility.', '',
        'All nine pre-stage identities and sixty prior references are preserved, including specifically registered original planning-note backups where applicable. No hydrological fit was launched and no production source or input release was adopted.', '']
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--prior-execution', type=Path, required=True)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args(argv)
    report = analyze(args.runtime, args.prior_execution)
    if not args.write:
        print(json.dumps(report, indent=2, allow_nan=False))
        return
    paths = [args.runtime / 'analysis.json', args.runtime / 'analysis.md']
    if any(path.exists() for path in paths):
        raise ValueError('Existing analysis must not be overwritten')
    with paths[0].open('x') as stream:
        stream.write(json.dumps(report, indent=2, allow_nan=False) + '\n')
    with paths[1].open('x') as stream:
        stream.write(markdown(report))
    print(json.dumps({'analysis': str(paths[0].resolve()), 'status': report['status'],
                      'requests': report['resources']['new_requests'],
                      'real_cfs_daily_rows': report['numerical_cfs']['verified_daily_row_count']}))


if __name__ == '__main__':
    main()
