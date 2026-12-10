#!/usr/bin/env python3
"""Offline cohort/availability handoff. Never downloads, fits, or adopts inputs."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
COMMON = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01')
PREVIOUS = COMMON/'source_correspondence_20261209_r01'
STAGE = COMMON/'source_qualification_20261210_r01'
ROLE_COUNTS = dict(calibration=21, separation=3, assessment=23, illustration=4)
CRITERIA = ('forecast_numerical_edition', 'forecast_original_publication_by_cutoff',
            'historical_numerical_edition', 'historical_original_publication_by_cutoff')
MAXIMUM_OUTPUT = 256*1024
PARENT_REFS = {
    'editions': dict(path=str(PREVIOUS/'edition_audit.r01.json'), bytes=176709,
                     sha256='e3b0041677ed85b5c111d0b488f8d390c1fe033f6c62dea650250f23c04a8a60'),
    'candidate': dict(path=str(PREVIOUS/'source_register_candidate.r05.json'),
                      sha256='21987cb2dfe1542d9ff1fdc661d989c4633b3b638baef713f55b6949e498a718'),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(path):
    path = Path(path).resolve()
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            digest.update(block)
    return dict(path=str(path), bytes=path.stat().st_size, sha256=digest.hexdigest())


def checked(ref):
    got = identity(ref['path'])
    require(got['sha256'] == ref['sha256'], 'Bound evidence changed: '+got['path'])
    require('bytes' not in ref or got['bytes'] == ref['bytes'], 'Evidence size changed')
    return json.loads(Path(ref['path']).read_text())


def aware(value):
    stamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
    require(stamp.tzinfo is not None, 'Timezone-aware timestamp required')
    return stamp.astimezone(timezone.utc)


def cohort_matrix(editions):
    rows = editions['source_by_origin']
    require(len(rows) == 102, 'Exactly 102 hydrological source-origin rows required')
    roles = editions['origin_roles']
    require(len(roles) == 51 and dict(Counter(roles.values())) == ROLE_COUNTS,
            'Registered origins/roles changed')
    keys = {(r['source'], r['origin']) for r in rows}
    require(len(keys) == 102 and keys == {(s, o) for s in
            ('nwm_discharge', 'glofas_discharge') for o in roles}, 'Missing/duplicate source-origin')
    groups = defaultdict(list)
    for row in rows:
        require(row['role'] == roles[row['origin']], 'Origin role mismatch')
        require(row['information_cutoff_utc'] == row['origin']+'T23:59:00Z', 'Deadline changed')
        require(row['source_eligible'] is False, 'Unsupported inherited acceptance')
        for criterion in CRITERIA:
            require(row[criterion] == 'UNKNOWN', 'New evidence requires separate scoped review')
            component = row['declared_version'] if criterion.startswith('forecast') else row['historical_component']
            groups[(row['source'], component, criterion)].append(row['origin'])
    cohorts = []
    for (source, component, criterion), origins in sorted(groups.items()):
        origins = sorted(origins)
        cohorts.append(dict(source=source, component=component, criterion=criterion,
            origins=origins, first_required_cutoff=origins[0]+'T23:59:00Z', status='UNKNOWN',
            criterion_instances=len(origins),
            closing_evidence=('Candidate-bound processing/revision and numerical-cohort correspondence'
                if 'numerical_edition' in criterion else
                'Authoritative release upper bound covering the consumed numerical cohort by each deadline')))
    require(sum(c['criterion_instances'] for c in cohorts) == 408, 'Criterion accounting changed')
    cells = editions['CFS']['cells']
    require(len(cells) == 6 and {(c['cohort_id'], c['variable']) for c in cells} ==
            {(c, v) for c in ('C1', 'C2', 'C3') for v in ('prate', 'soilm1')}, 'CFS scope changed')
    require(all(c['numerical_edition'] == c['release_bound'] == 'UNKNOWN' for c in cells),
            'CFS numerical samples cannot establish edition/publication')
    return dict(kind='source_cohort_closing_matrix_v1', origin_roles=roles,
        hydrological_criterion_instances=408, shared_closing_groups=len(cohorts), cohorts=cohorts,
        CFS_cells=cells, CFS_carry_in=editions['CFS']['carry_in'],
        grouping_does_not_certify_cohort_identity=True,
        later_evidence_rule='Accept only the explicitly covered variable/cohort/date/origin scope; retain earlier holds',
        operational_chronology_is_not_publication=True, source_adopted=False,
        source_eligible_pairs=0, model_fits_started=0)


def metadata_transition(now, deadline, future_settled, older_settled, terminal_accepted,
                        metadata_phase, metadata_attempts, older_inventory_usable=True):
    """A decision, never an execution or a reset of existing request authority."""
    now, deadline = aware(now), aware(deadline)
    require(isinstance(metadata_attempts, int) and metadata_attempts >= 0, 'Invalid attempt count')
    if metadata_phase in ('complete', 'completed', 'passed'):
        return 'REVIEW_ACTUAL_METADATA_RESULT_AND_SCOPE'
    if now <= deadline and metadata_phase.startswith('waiting'):
        return 'PRESERVE_EXISTING_WATCHER_AND_WAIT_WITHIN_ITS_BOUND'
    if not (future_settled and older_settled):
        return 'PRESERVE_EXPIRED_OR_HELD_WATCHER; WAIT_FOR_PARENT_SETTLEMENT_WITHOUT_NEW_REQUESTS'
    if not terminal_accepted:
        return 'HOLD_TERMINAL_NUMERICAL_AUDIT_NOT_ACCEPTED'
    if not older_inventory_usable:
        return 'HOLD_OLDER_INVENTORY_FAILED_OR_INCOMPLETE; NO_NATIVE_OR_METADATA_RELEASE'
    if metadata_attempts:
        return 'AUDIT_SPENT_HISTORY_AND_PARTIAL_METADATA_BEFORE_ANY_FINITE_CONTINUATION'
    return 'PREPARE_FRESH_FINITE_POST_SETTLEMENT_PACKET; NO_AUTOMATIC_EXECUTION_OR_ALLOWANCE_RESET'


def read_observation(path):
    raw = Path(path).read_bytes()
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                value=json.loads(raw))


def terminal_receipt(root):
    """Only the atomic completion and its SHA-bound final assessment can pass."""
    completion = Path(root)/'completion.json'
    if not completion.exists():
        return None
    value = json.loads(completion.read_text())
    if not (value.get('kind') == 'gefs_mean_terminal_audit_completion' and
            value.get('status') == 'PASS' and value.get('numerical_terminal_accepted') is True):
        return None
    require(value.get('network_requests') == value.get('model_fits_started') == 0 and
            value.get('source_adopted') is False and value.get('fitting_authorized') is False,
            'Terminal completion exceeds preparation scope')
    ref = value['assessment']
    require(Path(ref['path']).resolve() == (Path(root)/'assessment.json').resolve(),
            'Unexpected terminal assessment path')
    assessment = checked(ref)
    require(assessment.get('status') == 'PASS' and assessment.get('numerical_terminal_accepted') is True,
            'Completion and final assessment disagree')
    return identity(completion)


def live_handoff(runtime_root, now):
    rt = Path(runtime_root)
    paths = dict(future=rt/'gefs_service_recovery_20261209_r01/future_mean/progress.json',
        older=rt/'gefs_partial_index_inventory_20261209_r01/progress.json',
        older_controller=rt/'gefs_partial_index_inventory_20261209_r01/controller_status.json',
        terminal=COMMON/'terminal_audit_r01/status.json',
        metadata=COMMON/'qualification_implementation_r01/rolling_gefs_metadata/watch_r02/status.json')
    obs = {key: read_observation(path) for key, path in paths.items()}
    f, o, t, w = [obs[key]['value'] for key in ('future', 'older', 'terminal', 'metadata')]
    auth = json.loads((COMMON/'terminal_audit_authorization.r01.json').read_bytes())
    watchroot = COMMON/'qualification_implementation_r01/rolling_gefs_metadata'
    # A run directory or request ledger makes a zero-acquisition assumption unsafe.
    acquisition_dirs = sorted(str(p) for p in watchroot.glob('run=*') if p.is_dir())
    acquisition_ledgers = sorted(str(p) for p in watchroot.rglob('requests.jsonl') if p.stat().st_size)
    metadata_spent = 1 if acquisition_dirs or acquisition_ledgers else 0
    settled = {'complete', 'phase_complete', 'checkpoint', 'finished_with_holds', 'deferred_service', 'fatal'}
    future_settled = f.get('status') in settled
    older_settled = o.get('status') in settled
    result = terminal_receipt(COMMON/'terminal_audit_r01')
    older_inventory_usable = (o.get('status') in {'complete', 'phase_complete', 'finished_with_holds'}
        and o.get('visited_tasks') == o.get('total_tasks'))
    transition = metadata_transition(now, auth['audit_until_utc'], future_settled,
        older_settled, result is not None, w.get('phase', 'UNKNOWN'), metadata_spent,
        older_inventory_usable=older_inventory_usable)
    return dict(kind='existing_gefs_jobs_observation_v1', observed_utc=now,
        observations=obs, future_collected=f.get('completed_origins'),
        future_pending=f.get('total_origins', 51)-f.get('completed_origins', 0)-len(f.get('held_origins', {})),
        future_held=f.get('held_origins'), older_visited=o.get('visited_tasks'), older_total=o.get('total_tasks'),
        metadata_acquisition_directories=acquisition_dirs, metadata_acquisition_ledgers=acquisition_ledgers,
        metadata_spending_detection='Conservative nonzero marker, not a request-count estimate',
        terminal_accepted_receipt=result, metadata_next_action=transition,
        older_inventory_closed_and_usable=older_inventory_usable,
        original_deadline_utc=auth['audit_until_utc'],
        controllers_changed=False, requests_launched=0, model_fits_started=0)


def origin_readiness(matrix, candidate):
    records = candidate['records']
    source_ids = sorted({r['source_id'] for r in records})
    require(len(records) == len(source_ids) == 9, 'Expected nine first-origin required source rows')
    require(all(r['availability_by_cutoff_established'] is False for r in records),
            'New availability needs actual scoped source review')
    return dict(kind='source_preparation_51_origin_readiness_v1', required_source_ids=source_ids,
        first_origin_candidate=identity(PARENT_REFS['candidate']['path']),
        rows=[dict(origin=o, role=role, information_cutoff_utc=o+'T23:59:00Z',
            source_status={s: 'HOLD_NO_ACCEPTED_SOURCE_RELEASE' for s in source_ids},
            all_nine_model_input_release='NOT_PREPARED_SOURCE_GATES_UNRESOLVED')
            for o, role in sorted(matrix['origin_roles'].items())],
        source_pairs=459, accepted_origins=0, source_adopted=False,
        scope='Conservative preparation readiness; does not claim 459 independently audited native bundles',
        no_fit_handoff='Execute actual current readers only after applicable source gates pass; preserve old producer identity',
        model_fits_started=0)


def terminal_reserve_for_state(completion, owner_alive, retained_bytes):
    """Release only a closed producer's measured unused allowance, never data eligibility."""
    maximum = 16*1024**2
    if (not isinstance(completion, dict) or owner_alive or not 0 <= retained_bytes <= maximum):
        return maximum
    if not (completion.get('kind') == 'gefs_mean_terminal_audit_completion' and
            completion.get('status') in ('PASS','HOLD') and
            completion.get('network_requests') == completion.get('model_fits_started') == 0 and
            completion.get('source_adopted') is False and completion.get('fitting_authorized') is False and
            isinstance(completion.get('finished_utc'),str)):
        return maximum
    aware(completion['finished_utc'])
    return 0


def remaining_terminal_reservation():
    completion_path = COMMON/'terminal_audit_r01/completion.json'
    if not completion_path.exists():
        return 16*1024**2
    launch = json.loads((COMMON/'terminal_audit_launch.r01.json').read_text())
    pid = launch['pid']
    require(type(pid) is int and pid>0, 'Invalid frozen auditor process identity')
    try:
        actual = Path('/proc')/str(pid)/'cmdline'
        command = actual.read_bytes().rstrip(b'\0').split(b'\0')
        owner_alive = command == [v.encode() for v in launch['command']]
    except FileNotFoundError:
        owner_alive = False
    except OSError:
        owner_alive = True
    files = sorted(p for p in completion_path.parent.rglob('*') if p.is_file())
    require(all(not p.is_symlink() for p in files),'Terminal output symlink is not measured closure')
    before = [(str(p),p.stat().st_size,p.stat().st_mtime_ns) for p in files]
    completion = json.loads(completion_path.read_text())
    if completion.get('status') == 'PASS':
        require(terminal_receipt(completion_path.parent) is not None,'Unbound PASS completion')
    retained_bytes = sum(row[1] for row in before)
    after = [(str(p),p.stat().st_size,p.stat().st_mtime_ns)
             for p in sorted(completion_path.parent.rglob('*')) if p.is_file()]
    require(before == after,'Terminal output still changing')
    return terminal_reserve_for_state(completion,owner_alive,retained_bytes)


def resource_guard(incoming, *, report_only=False):
    path = COMMON/'terminal_audit_source_r01.py'
    require(identity(path)['sha256'] == 'f70419daf59ac064f5b5d9b5f3fd3e1cbe1eb3a792c6424e04f071ca60c75815',
            'Frozen resource helper changed')
    spec = importlib.util.spec_from_file_location('_source_handoff_storage', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    auth = json.loads((COMMON/'terminal_audit_authorization.r01.json').read_text())
    # Both preparation roots participate even when an older frozen consumer
    # does not list the second one. Do not mutate that running authority.
    profile = resource_profile(auth)
    require(type(incoming) is int and incoming>=0,'Invalid incoming allocation')
    require(not report_only or incoming<=16384,'Report-only guard is limited to the reserved 16 KiB observer')
    reserve = 0 if report_only else remaining_terminal_reservation()
    result = module.resource_report(profile, module.read(module.checked(auth['manifest'])),
        module.read(module.checked(auth['consumer_authorization'])), incoming=reserve+incoming)
    result.update(terminal_output_reservation_bytes=reserve,
        report_only_guard=report_only,
        terminal_reservation_policy='16 MiB until atomic completion plus stopped original auditor and measured closed output')
    return result


def resource_profile(auth):
    roots = [str(COMMON), str(COMMON.parent/'common_input_qualification_20261209_r01')]
    return dict(auth,
        additional_retention_roots=sorted(set(auth['additional_retention_roots']+roots)),
        additional_ancillary_roots=sorted(set(auth['additional_ancillary_roots']+roots)))


def execute(output):
    output = Path(output)
    require(output.resolve().parent == STAGE.resolve() and not output.exists(),
            'Fresh direct child of declared implementation stage required')
    before = resource_guard(MAXIMUM_OUTPUT)
    editions, candidate = [checked(PARENT_REFS[k]) for k in ('editions', 'candidate')]
    matrix = cohort_matrix(editions)
    readiness = origin_readiness(matrix, candidate)
    now = datetime.now(timezone.utc).isoformat()
    health = live_handoff(COMMON.parent, now)
    contents = {'cohort_matrix.r01.json':matrix, 'origin_readiness.r01.json':readiness,
                'existing_jobs.r01.json':health}
    payloads = {name:(json.dumps(value, indent=2, sort_keys=True)+'\n').encode()
                for name, value in contents.items()}
    require(sum(map(len, payloads.values())) < MAXIMUM_OUTPUT-16384, 'Reporting allocation exceeded')
    output.mkdir()
    for name, raw in payloads.items():
        with (output/name).open('xb') as stream:
            stream.write(raw)
    receipt = dict(kind='source_qualification_offline_handoff_receipt_v1', recorded_utc=now,
        producer=identity(__file__), inputs=PARENT_REFS,
        outputs=[identity(output/name) for name in contents], resource_before=before,
        network_requests=0, model_fits_started=0, source_adopted=False,
        article_changed=False, accepted_common_input_release=False,
        status='OFFLINE_HANDOFF_COMPLETE_SOURCE_QUALIFICATION_HELD')
    raw = (json.dumps(receipt, indent=2, sort_keys=True)+'\n').encode()
    with (output/'receipt.r01.json').open('xb') as stream:
        stream.write(raw)
    resource_guard(4096)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--output', type=Path, default=STAGE/'offline_handoff_r01')
    args = parser.parse_args()
    if args.execute:
        result = execute(args.output)
    else:
        result = dict(status='PLAN_ONLY', output=str(args.output), network_requests=0,
            scope='408 repeated criteria to shared closing groups; conservative 51-origin readiness; existing-job handoff',
            model_fits_started=0, source_adopted=False)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
