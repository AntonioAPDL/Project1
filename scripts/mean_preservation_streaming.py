#!/usr/bin/env python3
"""Finite streamed verification of the reviewed original preservation objects.

Only the explicitly selected mean-policy preservation profile uses this helper.
Small JSON metadata still uses the unchanged established reader. The helper
does not copy original data, change inputs, qualify sources, or authorize fits.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat


PROFILE_ID = 'streamed_original_object_preservation_20261209_v1'
SNAPSHOT_KIND = 'weather_to_refit_streamed_reference_preservation_snapshot'
CHUNK_BYTES = 1024 ** 2
REVIEWED_COUNT = 50
REVIEWED_TOTAL_BYTES = 394047041
REVIEWED_SET_SHA256 = 'f04f94528274b5d1a46e96952394b350b1c6aa29b337cefd3886718c321374e8'
REVIEWED_ROOTS = {
    'repository': '/data/muscat_data/jaguir26/project1_ucsc_phd',
    'runtime': '/data/muscat_data/jaguir26/project1_ucsc_phd_runtime',
}
BASELINE = dict(root='runtime',
    path='common_input_release_20261209_r01/preservation_health.after.r01.json',
    bytes=30430, sha256='6966a5ee9148ac7571ece0170e11b1274c7de40754c4dae217774e5fff67cfc7')
CODE_FILES = ('scripts/check_weather_to_refit_readiness.py',
              'scripts/check_mean_weather_to_refit_readiness.py',
              'scripts/mean_preservation_streaming.py')
LEGACY_SHA256 = 'fcc85d99b0799741d459421cd79d0dd4230e4c5125e5447bc63be2f13870169c'
VERIFICATION_METHOD = 'sha256_streamed_original_objects_with_pre_post_identity_v1'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def digest(refs):
    return hashlib.sha256(canonical(sorted(refs, key=lambda ref: (ref['root'], ref['path'])))).hexdigest()


def evidence_roots(roots):
    require(set(roots) == {'repository', 'runtime'}, 'preservation_requires_two_explicit_roots')
    result = {key: Path(value).resolve(strict=True) for key, value in roots.items()}
    require(all(str(result[key]) == value for key, value in REVIEWED_ROOTS.items()),
            'preservation_requires_reviewed_main_and_runtime_roots')
    return result


def validate_reference(ref):
    require(isinstance(ref, dict) and set(ref) == {'root', 'path', 'bytes', 'sha256'},
            'invalid_original_object_reference')
    require(ref['root'] in REVIEWED_ROOTS and isinstance(ref['path'], str) and ref['path'] and
            '\\' not in ref['path'] and not PurePosixPath(ref['path']).is_absolute() and
            all(part not in ('', '.', '..') for part in ref['path'].split('/')),
            'invalid_original_object_path')
    require(type(ref['bytes']) is int and ref['bytes'] > 0 and isinstance(ref['sha256'], str) and
            re.fullmatch('[0-9a-f]{64}', ref['sha256']), 'invalid_original_object_identity')


def reviewed_references(roots, gate):
    """Read the small immutable inventory, never substitute it for its objects."""
    resolved = evidence_roots(roots)
    baseline = gate.read_ref(BASELINE, roots)
    require(isinstance(baseline.get('protected_identity_checks'), list), 'reviewed_original_inventory_missing')
    refs = []
    for row in baseline['protected_identity_checks']:
        expected = row['expected']
        path = Path(expected['path'])
        matches = [(key, root) for key, root in resolved.items() if root in path.parents]
        require(len(matches) == 1, 'reviewed_original_path_outside_roots')
        key, root = matches[0]
        ref = dict(root=key, path=path.relative_to(root).as_posix(),
                   bytes=expected['bytes'], sha256=expected['sha256'])
        validate_reference(ref)
        refs.append(ref)
    validate_reviewed_set(refs)
    return sorted(refs, key=lambda ref: (ref['root'], ref['path']))


def validate_reviewed_set(refs):
    require(isinstance(refs, list) and len(refs) == REVIEWED_COUNT, 'reviewed_original_count_changed')
    for ref in refs:
        validate_reference(ref)
    require(len({(ref['root'], ref['path']) for ref in refs}) == len(refs), 'duplicate_original_object')
    require(sum(ref['bytes'] for ref in refs) == REVIEWED_TOTAL_BYTES and
            digest(refs) == REVIEWED_SET_SHA256, 'reviewed_original_set_changed')


def reviewed_snapshot(roots, gate):
    """Metadata definition only: no completed hash verification is asserted."""
    return dict(schema_version=1, kind=SNAPSHOT_KIND, profile_id=PROFILE_ID,
        baseline_metadata=BASELINE, checked_references=reviewed_references(roots, gate),
        checked_set_sha256=REVIEWED_SET_SHA256, declared_total_bytes=REVIEWED_TOTAL_BYTES,
        declared_object_count=REVIEWED_COUNT, hash_checks_completed=False,
        evidence_roots={key: str(value) for key, value in evidence_roots(roots).items()},
        source_adopted=False, fitting_authorized=False, model_fits_started=0,
        source_requests_made=0, raw_objects_copied=False)


def fingerprint(value):
    # atime changes caused by verification are immaterial. ctime, mtime, inode,
    # size and mode changes are not; hashing must not qualify a moving object.
    return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns,
            value.st_ctime_ns, value.st_mode)


def safe_original_path(ref, roots):
    validate_reference(ref)
    root = roots[ref['root']]
    path = root.joinpath(ref['path'])
    current = root
    for part in PurePosixPath(ref['path']).parts:
        current = current / part
        require(not current.is_symlink(), 'original_object_symlink_refused')
    require(path.is_file() and root in path.resolve(strict=True).parents, 'original_object_missing_or_outside_root')
    return path


def read_chunk(handle, count):
    """An explicit seam permits bounded-read and concurrent-mutation fixtures."""
    return handle.read(count)


def stream_original(ref, roots):
    path = safe_original_path(ref, roots)
    before = path.stat()
    require(stat.S_ISREG(before.st_mode) and before.st_size == ref['bytes'], 'original_object_size_or_type_changed')
    # O_NOFOLLOW also refuses a final-component substitution between path
    # screening and opening. Post-read path/descriptor checks catch replacement.
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0)
    descriptor = os.open(path, flags)
    count = 0
    sha = hashlib.sha256()
    with os.fdopen(descriptor, 'rb', buffering=0) as handle:
        opened = os.fstat(handle.fileno())
        require(fingerprint(opened) == fingerprint(before), 'original_object_changed_before_read')
        while True:
            block = read_chunk(handle, min(CHUNK_BYTES, ref['bytes'] - count + 1))
            if not block:
                break
            count += len(block)
            require(count <= ref['bytes'], 'original_object_grew_during_read')
            sha.update(block)
        after_descriptor = os.fstat(handle.fileno())
    after_path = safe_original_path(ref, roots).stat()
    require(fingerprint(before) == fingerprint(after_descriptor) == fingerprint(after_path),
            'original_object_mutated_or_replaced_during_read')
    require(count == ref['bytes'] and sha.hexdigest() == ref['sha256'], 'original_object_hash_or_length_changed')
    return dict(reference=ref, verified_bytes=count, verified_sha256=sha.hexdigest(),
                descriptor_and_path_unchanged=True)


def code_bindings(roots, gate):
    bindings = []
    for name in CODE_FILES:
        path = Path(roots['repository']) / name
        require(0 < path.stat().st_size <= gate.MAX_DOCUMENT_BYTES, 'preservation_code_too_large')
        raw = path.read_bytes()
        require(0 < len(raw) <= gate.MAX_DOCUMENT_BYTES, 'preservation_code_too_large')
        ref = dict(root='repository', path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        gate.read_ref(ref, roots, json_document=False)
        bindings.append(ref)
    require(bindings[0]['sha256'] == LEGACY_SHA256, 'legacy_preservation_evaluator_changed')
    actual = Path(__file__).read_bytes()
    require(bindings[-1]['bytes'] == len(actual) and bindings[-1]['sha256'] == hashlib.sha256(actual).hexdigest(),
            'executed_preservation_helper_differs_from_main')
    actual_adapter = Path(__file__).with_name('check_mean_weather_to_refit_readiness.py').read_bytes()
    require(bindings[1]['bytes'] == len(actual_adapter) and
            bindings[1]['sha256'] == hashlib.sha256(actual_adapter).hexdigest(),
            'executed_mean_adapter_differs_from_main')
    return bindings


def verify_snapshot(snapshot, roots, gate):
    """Re-read every original even when a prior proof reports completed checks."""
    started = datetime.now(timezone.utc).isoformat()
    resolved = evidence_roots(roots)
    require(snapshot.get('kind') == SNAPSHOT_KIND and type(snapshot.get('schema_version')) is int and
            snapshot['schema_version'] == 1 and snapshot.get('profile_id') == PROFILE_ID,
            'explicit_streamed_preservation_profile_required')
    require(type(snapshot.get('hash_checks_completed')) is bool, 'preservation_completion_flag_must_be_boolean')
    require(snapshot.get('baseline_metadata') == BASELINE and
            snapshot.get('checked_set_sha256') == REVIEWED_SET_SHA256 and
            snapshot.get('declared_total_bytes') == REVIEWED_TOTAL_BYTES and
            snapshot.get('declared_object_count') == REVIEWED_COUNT,
            'streamed_preservation_scope_changed')
    require(snapshot.get('evidence_roots') == {key: str(value) for key, value in resolved.items()},
            'streamed_preservation_roots_changed')
    require(all(snapshot.get(key) is False for key in ('source_adopted', 'fitting_authorized', 'raw_objects_copied'))
            and type(snapshot.get('model_fits_started')) is int and snapshot['model_fits_started'] == 0
            and type(snapshot.get('source_requests_made')) is int and snapshot['source_requests_made'] == 0,
            'preservation_cannot_adopt_sources_or_execute_models')
    expected = reviewed_references(roots, gate)
    submitted = snapshot.get('checked_references')
    validate_reviewed_set(submitted)
    require(sorted(submitted, key=lambda ref: (ref['root'], ref['path'])) == expected,
            'snapshot_does_not_name_actual_reviewed_originals')
    bindings = code_bindings(roots, gate)
    objects = [stream_original(ref, resolved) for ref in expected]
    return dict(snapshot, hash_checks_completed=True, checked_references=expected,
                verification_started_utc=started, verification_finished_utc=datetime.now(timezone.utc).isoformat(),
                verification_method=VERIFICATION_METHOD,
                maximum_read_chunk_bytes=CHUNK_BYTES, actual_verified_bytes=sum(row['verified_bytes'] for row in objects),
                actual_verified_objects=len(objects), verified_originals=objects, code_files=bindings,
                preservation_scope_only=True, source_requests_made=0, model_fits_started=0)


def validate_qualification(identifier, slot, decisions, roots, qualifications, gate):
    """The existing common rules, narrowed to this one explicit new profile."""
    gate.require(identifier == 'reference_preservation_snapshot' and slot['status'] == 'qualified',
                 'streamed_preservation_qualification_not_complete')
    record = gate.read_ref(slot['receipt'], roots)
    gate.common_receipt(record, 'weather_to_refit_qualification', identifier)
    qualified_at = gate.receipt_time(record.get('qualified_at_utc'))
    rule = gate.QUALIFICATIONS[identifier]
    gate.require(rule['all9'] is False and not rule['policies'] and
                 not gate.QUALIFICATION_BINDINGS.get(identifier, []), 'preservation_rule_changed_requires_review')
    gate.require(record.get('status') == 'qualified' and record.get('scope') == rule['scope'],
                 'qualification_scope_mismatch')
    gate.require(record.get('policy_bindings') == {} and record.get('prerequisite_qualifications', {}) == {},
                 'qualification_policy_or_prerequisite_mismatch')
    gate.require(isinstance(record.get('claims'), dict) and
                 all(record['claims'].get(key) is True for key in rule['claims']), 'qualification_claims_incomplete')
    gate.require(record.get('preservation_profile_id') == PROFILE_ID, 'unknown_streamed_preservation_profile')
    evidence = record.get('evidence')
    gate.require(isinstance(evidence, list) and evidence and record.get('preservation_snapshot') in evidence,
                 'streamed_preservation_proof_not_bound_as_evidence')
    for ref in evidence:
        gate.read_ref(ref, roots)
    snapshot = gate.read_ref(record['preservation_snapshot'], roots)
    gate.require(snapshot.get('hash_checks_completed') is True and
                 snapshot.get('actual_verified_objects') == REVIEWED_COUNT and
                 snapshot.get('actual_verified_bytes') == REVIEWED_TOTAL_BYTES and
                 snapshot.get('maximum_read_chunk_bytes') == CHUNK_BYTES and
                 snapshot.get('verification_method') == VERIFICATION_METHOD,
                 'completed_streamed_preservation_proof_required')
    originals = snapshot.get('verified_originals')
    expected_refs = snapshot.get('checked_references')
    gate.require(isinstance(originals, list) and isinstance(expected_refs, list) and
                 len(originals) == len(expected_refs) == REVIEWED_COUNT and
                 all(row.get('reference') == ref and row.get('verified_bytes') == ref.get('bytes') and
                     row.get('verified_sha256') == ref.get('sha256') and
                     row.get('descriptor_and_path_unchanged') is True
                     for row, ref in zip(originals, expected_refs)),
                 'streamed_proof_does_not_verify_actual_original_references')
    gate.require(qualified_at >= gate.receipt_time(snapshot.get('verification_finished_utc')),
                 'preservation_qualification_predates_proof')
    try:
        current = verify_snapshot(snapshot, roots, gate)
        gate.require(record.get('code_files') == current['code_files'] == snapshot.get('code_files'),
                     'streamed_preservation_current_code_mismatch')
    except (ValueError, OSError, KeyError, TypeError) as error:
        raise gate.ContractError(str(error)) from error
    gate.streamed_preservation_verification = current
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository-root', required=True, type=Path)
    parser.add_argument('--runtime-root', required=True, type=Path)
    parser.add_argument('--snapshot', type=Path)
    parser.add_argument('--definition-only', action='store_true')
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    require(not args.output.exists(), 'preservation_output_already_exists')
    adapter_path = Path(__file__).with_name('check_mean_weather_to_refit_readiness.py')
    spec = importlib.util.spec_from_file_location('_mean_preservation_adapter', adapter_path)
    adapter = importlib.util.module_from_spec(spec); spec.loader.exec_module(adapter)
    gate = adapter.engine(args.repository_root)
    roots = dict(repository=args.repository_root, runtime=args.runtime_root)
    if args.definition_only:
        require(args.snapshot is None, 'definition_does_not_consume_prior_proof')
        result = reviewed_snapshot(roots, gate)
    else:
        require(args.snapshot is not None, 'preservation_snapshot_required')
        raw = args.snapshot.read_bytes()
        require(len(raw) <= gate.MAX_DOCUMENT_BYTES, 'preservation_snapshot_too_large')
        result = verify_snapshot(gate.parse_json(raw), roots, gate)
    raw = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    require(len(raw) <= gate.MAX_DOCUMENT_BYTES, 'preservation_proof_too_large')
    with args.output.open('xb') as handle:
        handle.write(raw); handle.flush(); os.fsync(handle.fileno())
    print(json.dumps(dict(kind=result['kind'], profile_id=PROFILE_ID,
                          hash_checks_completed=result['hash_checks_completed'],
                          output=str(args.output), model_fits_started=0, source_requests_made=0)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
