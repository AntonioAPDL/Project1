#!/usr/bin/env python3
"""Offline, explicitly typed adapter for the completed final GEFS origin.

The composite proof remains a composite proof.  A new derived input-view kind
provides its retained native records to the frozen numerical converter.  This
does not adopt a source, repeat native decoding, or authorize inference.
"""
import argparse
from collections import Counter
from datetime import date, timedelta
import hashlib
import json
import os
from pathlib import Path
import selectors
import subprocess
import time

ORIGIN = '2022-12-25'
ORACLE_SHA = '60285e03a66ed118dfa3eeb92bb39bf04b8f562631ee345e85c0f52814db3feb'
ENGINE_SHA = '97c1f5a00a9937e096b264905181b27b30e37ea8f03efd7192b04bb3f5cb7553'
FLAGS = dict(source_adopted=False, fitting_authorized=False,
    original_contract_changed=False, actual_historical_algorithm_proven=False,
    actual_all30_participation_proven=False, member_level_paths_reconstructed=False,
    model_fits_started=0)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(path):
    p = Path(path)
    require(p.is_absolute() and p.is_file() and not p.is_symlink(), 'Regular absolute evidence required')
    size = p.stat().st_size
    digest = hashlib.sha256()
    with p.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    require(p.stat().st_size == size, 'Evidence grew during hashing')
    return dict(path=str(p.resolve()), bytes=size, sha256=digest.hexdigest())


def checked(ref):
    require(isinstance(ref, dict) and set(ref) == {'path', 'bytes', 'sha256'}
        and type(ref['bytes']) is int and ref['bytes'] >= 0, 'Exact integral file identity required')
    require(identity(ref['path']) == ref, 'Bound file identity changed')
    return Path(ref['path'])


def read(path):
    p = Path(path)
    require(p.stat().st_size <= 8 * 1024**2, 'JSON evidence exceeds finite bound')
    return json.loads(p.read_text())


def canonical(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def ledger_totals(path):
    """Replay durable body charges independently; never reset an old ledger."""
    pending, requests = {}, []
    observed = uncertain = 0
    with Path(path).open() as stream:
        for line in stream:
            require(line.endswith('\n') and len(line) <= 65536, 'Incomplete or oversized ledger line')
            e = json.loads(line)
            kind, key = e['event'], e.get('request_id')
            if kind == 'request':
                require(key not in pending and type(e['reserved_bytes']) is int and e['reserved_bytes'] > 0,
                    'Invalid or duplicate request reservation')
                pending[key] = [e['reserved_bytes'], e['reserved_bytes']]
                requests.append((e['url'], e.get('byte_start'), e.get('byte_end')))
            elif kind in ('body_charge', 'uncertain_body_bound_charge', 'interrupted_request_bound_charge'):
                amount = e['read_bytes'] if kind == 'body_charge' else e['charged_bytes']
                require(type(amount) is int and amount > 0 and key in pending and amount <= pending[key][1],
                    'Unbound or excessive body charge')
                pending[key][1] -= amount
                if kind == 'body_charge':
                    observed += amount
                else:
                    uncertain += amount
                if kind == 'interrupted_request_bound_charge':
                    pending.pop(key)
            elif kind in ('request_complete', 'request_error', 'response', 'interrupted_request_settled'):
                require(key in pending, 'Unbound request termination')
                if kind == 'request_complete':
                    require(type(e.get('response_body_bytes')) is int and e['response_body_bytes'] > 0
                        and e['response_body_bytes'] == pending[key][0] - pending[key][1], 'Successful charge differs')
                pending.pop(key)
            elif kind == 'response_headers':
                require(key in pending, 'Unbound response headers')
            else:
                require(kind in ('budget_restored', 'interrupted_request_recovered', 'transport_recovery_decision',
                    'http503_response_evidence', 'http503_retry_decision', 'gefs_mean_deferred503_decision'),
                    'Unknown ledger event')
    require(not pending, 'Unsettled requests cannot be converted')
    return dict(request_attempts=len(requests), bytes=observed + uncertain,
        observed_bytes=observed, uncertain_bytes=uncertain, requests=requests)


def validate_composite(proof_path, verification_path, run_receipt_path, expected_origin=ORIGIN):
    proof_ref, verification_ref, run_ref = map(identity, (proof_path, verification_path, run_receipt_path))
    p, v, run = map(read, (proof_path, verification_path, run_receipt_path))
    require(p.get('kind') == 'gefs_held_origin_composite_numerical_proof_v1'
        and p.get('status') == 'complete' and p.get('origin') == expected_origin,
        'Exact complete composite kind and origin required')
    require(p['mean_control_parents'] == 224 and p['native_fields'] == 448 and p['daily_rows'] == 28
        and p['independently_recomputed_daily_means'] == 56 and p['old_originals_preserved'] is True,
        'Composite scope differs')
    for key in ('source_adopted', 'fitting_authorized', 'first_publication_proven',
            'current_reader_release_qualified', 'member_level_paths_reconstructed',
            'actual_all30_participation_proven', 'article_changed'):
        require(p.get(key) is False, 'Composite capability cannot be promoted: ' + key)
    require(p.get('model_fits_started') == 0 and p.get('source_eligibility') == 'UNRESOLVED', 'Source scope differs')
    require(run['status'] == 'complete' and run['result'] == proof_ref and run['old_counters_reset'] is False,
        'Completed original execution binding required')
    auth = read(checked(run['authorization']))
    require(auth['kind'] == 'gefs_held_origin_supplemental_authority_v1' and auth['root_review_approved'] is True
        and auth['origin'] == expected_origin and auth['inventory'] == p['old_inventory'], 'Supplemental authority differs')
    for ref in [auth['source']] + auth['dependencies']:
        checked(ref)
    inv = read(checked(p['old_inventory']))
    require(inv['kind'] == 'gefs_held_origin_exact_cache_inventory_v1' and inv['origin'] == expected_origin
        and inv['complete_parent_records'] == 188 and inv['missing_parent_count'] == 36
        and inv['reusable_field_slots'] == 376 and inv['missing_field_slots'] == 72,
        'Exact inherited/supplemental union required')
    require(inv['old_ledger'] == p['old_ledger'] and inv['old_counters'] == p['old_counters']
        and inv['prior_exhausted_request_overrides'] == p['prior_exhausted_request_overrides'], 'Original costs or overrides changed')
    manifest = read(checked(inv['old_manifest']))
    old = read(checked(inv['old_receipt']))
    require(old['manifest'] == inv['old_manifest'] and old['ledger'] == p['old_ledger'] and old['closed'] is True
        and old['pending_requests'] == old['active_reservations'] == 0, 'Original campaign is not settled')
    checked(inv['catalogue'])
    require(manifest['catalogue'] == inv['catalogue'], 'Catalogue ancestry changed')
    tasks = [t for t in manifest['tasks'] if t['origin'] == expected_origin]
    require(len(tasks) == 224 and len({(t['lead'], t['role']) for t in tasks}) == 224
        and {(t['lead'], t['role']) for t in tasks} == {(lead, role) for role in ('provider_mean', 'control')
            for lead in range(54, 721, 6)} and canonical(tasks) == inv['tasks_sha256'], 'Complete registered task calendar required')
    records, keys = [], set()
    inherited = {tuple(sorted(ref.items())) for ref in old['parent_records']}
    old_count = 0
    require(len(p['parent_records']) == 224, 'Missing composite parent')
    for ref, task in zip(p['parent_records'], tasks):
        record = read(checked(ref))
        require(record['task'] == task and len(record['fields']) == 2
            and {f['variable'] for f in record['fields']} == {'APCP', 'SOILW'}, 'Wrong origin/task or duplicate native variable')
        old_count += tuple(sorted(ref.items())) in inherited
        for field in record['fields']:
            key = (task['lead'], task['role'], field['variable'])
            require(key not in keys, 'Duplicate composite native field')
            keys.add(key)
        records.append(record)
    require(old_count == 188 and len(keys) == 448, 'Inherited and supplemental record membership differs')
    old_totals = ledger_totals(checked(p['old_ledger']))
    new_totals = ledger_totals(checked(p['supplemental_ledger']))
    for stored, actual in ((p['old_counters'], old_totals), (p['supplemental_counters'], new_totals)):
        require(all(stored[k] == actual[k] for k in ('request_attempts', 'bytes', 'observed_bytes', 'uncertain_bytes')),
            'Stored counters differ from durable spending')
    needed = [(tasks[n['task_index']]['url'], n['start'], n['end']) for n in inv['needed']]
    require(len(needed) == 72 and len(set(needed)) == 72 and Counter(needed) == Counter(new_totals['requests']),
        'Supplemental request set changed or repeated')
    attempts, body = old_totals['request_attempts'] + new_totals['request_attempts'], old_totals['bytes'] + new_totals['bytes']
    require(p['composite_request_attempts'] == attempts and p['composite_body_charge'] == body,
        'Composite costs cannot be reset')
    require(v['kind'] == 'gefs_forecast51_composite_independent_verification_v1' and v['status'] == 'PASS'
        and v['supplemental_completion'] == proof_ref and v['old_ledger'] == p['old_ledger']
        and v['supplemental_ledger'] == p['supplemental_ledger'] and v['origin_count'] == 51
        and v['scope']['last_origin_fields'] == 448 and v['scope']['overlapping_fields'] == 376
        and v['scope']['additional_fields'] == 72 and v['scope']['union_fields'] == 22848
        and v['composite_attempts'] == attempts and v['composite_charged_body_bytes'] == body
        and v['last_origin_native_fields_redecoded_in_qualified_environment'] == 448
        and v['qualified_replay_environment_matches_original'] is True
        and v['independent_rational_daily_means_checked'] == 56
        and v['network_requests'] == v['model_fits_started'] == 0 and v['source_adopted'] is False,
        'Existing qualified native replay does not bind this composite')
    for key in ('source', 'original_terminal_completion', 'original_terminal_assessment'):
        checked(v[key])
    checked(p['daily_means'])
    return dict(proof=p, proof_ref=proof_ref, verification_ref=verification_ref, run_ref=run_ref,
        authorization=run['authorization'], inventory_ref=p['old_inventory'], inventory=inv,
        manifest=manifest, records=records, producer_source=auth['source'],
        counts=dict(inherited_parents=188, supplemental_parents=36, native_fields=448,
            attempts=attempts, charged_body_bytes=body, uncertain_body_bytes=old_totals['uncertain_bytes'] + new_totals['uncertain_bytes'],
            counter_scope=p['counter_scope']))


def exclusive_json(path, value):
    import qualified_input_resources as resources
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    resources.guard(len(raw), packet='conversion')
    with Path(path).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return identity(path)


def bounded_child(command, seconds=180, cap=8192):
    env = dict(os.environ, R_ENVIRON_USER='/dev/null', R_PROFILE_USER='/dev/null')
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    selector = selectors.DefaultSelector()
    for stream in (process.stdout, process.stderr):
        selector.register(stream, selectors.EVENT_READ)
    output = {process.stdout: bytearray(), process.stderr: bytearray()}
    deadline = time.monotonic() + seconds
    try:
        while selector.get_map():
            require(time.monotonic() < deadline, 'R child exceeded 180 seconds')
            for key, _ in selector.select(min(0.25, max(0, deadline - time.monotonic()))):
                block = os.read(key.fileobj.fileno(), 4096)
                if not block:
                    selector.unregister(key.fileobj)
                else:
                    output[key.fileobj].extend(block)
                    require(sum(map(len, output.values())) <= cap, 'R child output exceeded bound')
        code = process.wait(timeout=max(0.01, deadline - time.monotonic()))
        return code, bytes(output[process.stdout]), bytes(output[process.stderr])
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        selector.close()
        process.stdout.close()
        process.stderr.close()


def execute(proof_path, verification_path, run_receipt_path, r_environment, output, repo):
    import qualified_input_resources as resources
    output, repo = Path(output).resolve(), Path(repo).resolve()
    require(output.parent == resources.ROOT / 'conversion' and not output.exists(), 'New exclusive conversion output required')
    result = validate_composite(proof_path, verification_path, run_receipt_path)
    r_source = repo / 'scripts/prepare_composite_weather_summary.R'
    oracle, engine = repo / 'scripts/prepare_mean_weather_summary.R', repo / 'scripts/prepare_versioned_weather_summary.R'
    require(identity(oracle)['sha256'] == ORACLE_SHA and identity(engine)['sha256'] == ENGINE_SHA,
        'Frozen numerical oracle or engine changed')
    bindings = dict(python_adapter=identity(Path(__file__).resolve()), r_adapter=identity(r_source),
        numerical_engine=identity(engine), numerical_oracle=identity(oracle),
        typed_validator=identity(repo / 'R/calibration/shared_inputs_v2.R'),
        r_environment=identity(r_environment), rscript=identity(Path('/usr/bin/Rscript')))
    with resources.packet_lock():
        resources.guard(4 * 1024**2, packet='conversion')
        output.parent.mkdir(exist_ok=True)
        output.mkdir()
        provenance = dict(kind='gefs_composite_retained_native_provenance_v1', origin=ORIGIN,
            records=result['records'], discrepancy_bounds='conditional_unobserved_decoded31_envelopes;not_forecast_uncertainty', **FLAGS)
        native_ref = exclusive_json(output / 'native_provenance.json', provenance)
        view = dict(kind='gefs_composite_mean_weather_input_view_v1', status='complete', origin=ORIGIN,
            composite_proof=result['proof_ref'], producer_source=result['producer_source'],
            daily_means=result['proof']['daily_means'], native_provenance=native_ref,
            mean_control_parents=224, native_fields=448, daily_rows=28,
            source_eligibility='UNRESOLVED', first_publication_proven=False, **FLAGS)
        view_ref = exclusive_json(output / 'composite_input_view.json', view)
        lineage = {k: result[k] for k in ('proof_ref', 'verification_ref', 'run_ref', 'authorization', 'inventory_ref', 'counts')}
        lineage.update(kind='gefs_composite_to_typed_weather_lineage_v1',
            original_manifest=result['inventory']['old_manifest'], original_receipt=result['inventory']['old_receipt'],
            old_ledger=result['proof']['old_ledger'], supplemental_ledger=result['proof']['supplemental_ledger'])
        profile = dict(kind='gefs_composite_typed_conversion_profile_v1', origin=ORIGIN, repository=str(repo),
            output=str(output), input_view=view_ref, manifest=result['inventory']['old_manifest'],
            lineage=lineage, code=bindings, maximum_r_seconds=180, network_requests=0,
            native_decoding_repeated=False, **FLAGS)
        profile_ref = exclusive_json(output / 'conversion.profile.json', profile)
    start = time.monotonic()
    failure = None
    try:
        code, stdout, stderr = bounded_child(['/usr/bin/Rscript', '--vanilla', str(r_source), str(profile_ref['path'])])
    except Exception as error:
        code, stdout, stderr = None, b'', b''
        failure = dict(category=type(error).__name__, message=str(error)[:512])
    receipt = dict(kind='gefs_composite_weather_conversion_execution_v1', status='PASS' if code == 0 else 'HOLD',
        profile=profile_ref, elapsed_seconds=time.monotonic() - start, r_exit_code=code,
        stdout=stdout.decode(errors='replace'), stderr=stderr.decode(errors='replace'),
        native_decoding_repeated=False, network_requests=0, **FLAGS)
    if failure is not None:
        receipt['failure'] = failure
    if code == 0:
        receipt['readback'] = identity(output / 'readback.json')
        require(read(output / 'readback.json')['status'] == 'PASS', 'Actual typed readback failed')
    with resources.packet_lock():
        exclusive_json(output / 'execution.receipt.json', receipt)
        resources.guard(0, packet='conversion')
    require(code == 0, 'Bounded R conversion failed; preserve its new packet')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('proof', 'verification', 'run-receipt', 'r-environment', 'output', 'repo-root'):
        parser.add_argument('--' + name, required=True, type=Path)
    args = parser.parse_args()
    result = execute(args.proof, args.verification, args.run_receipt, args.r_environment, args.output, args.repo_root)
    print(json.dumps({k: result[k] for k in ('status', 'readback', 'network_requests', 'model_fits_started')}, sort_keys=True))


if __name__ == '__main__':
    main()
