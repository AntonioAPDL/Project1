# Streamed preservation qualification for the mean/control policy

This optional profile verifies the **actual 50 protected originals**, totaling
394,047,041 bytes. Five exceed the established reader's 4 MiB metadata limit;
the largest is 91,701,703 bytes. Increasing the generic JSON limit or replacing
those original references with small summary receipts would not resolve the
verification requirement correctly.

The new [helper](../../scripts/mean_preservation_streaming.py) streams each
original in chunks of at most 1 MiB. The
[mean adapter](../../scripts/check_mean_weather_to_refit_readiness.py) selects
it only when a reviewed preservation qualification receipt explicitly names
`streamed_original_object_preservation_20261209_v1`. Receipts without that
field retain the existing qualification behavior; unknown profiles are refused.
The legacy evaluator and its generic reader remain byte-identical, including
the 4 MiB limit. Other qualifications delegate to that evaluator unchanged.

The helper qualifies preservation only. It makes no source request, copies no
raw original, changes no controller or data, adopts no source and starts no
model. Preserving references does not establish historical publication,
scientific source suitability, accepted model inputs or fitting permission.

## Exact original set and evidence roots

The reviewed inventory is the immutable previous report:

```text
root: runtime
path: common_input_release_20261209_r01/preservation_health.after.r01.json
bytes: 30430
sha256: 6966a5ee9148ac7571ece0170e11b1274c7de40754c4dae217774e5fff67cfc7
```

Its old-controller HOLD remains a separate historical observation. Only its
explicit original-object identities define this preservation set; its status
and earlier Boolean checks do not replace the new reads.

The canonical, sorted list of original root/path/bytes/SHA-256 references has
SHA-256 `f04f94528274b5d1a46e96952394b350b1c6aa29b337cefd3886718c321374e8`.
The helper binds that digest, count and aggregate size. Omitting an object,
duplicating one, adding another, or substituting its describing receipt fails.
Reordering the same complete set is canonicalized.

This dated profile uses two explicit original evidence roots:

- `repository`: `/data/muscat_data/jaguir26/project1_ucsc_phd`
- `runtime`: `/data/muscat_data/jaguir26/project1_ucsc_phd_runtime`

An isolated worktree cannot substitute its `.gitignore` or absent user files
for the main workspace. A relocated preservation collection would require a
separately reviewed profile; changing a root argument does not silently select
a copy instead of these originals. Executed frozen code has its own identity
and can reside elsewhere. Its helper bytes must match the deployed helper in
main, and the proof binds the current main adapter, helper and unchanged legacy
evaluator. Qualify after deploying the reviewed code to main.

## Bounded reads and mutation refusal

For every direct original reference, the helper checks canonical relative
paths, permitted roots, regular-file status, expected size and SHA-256. It
refuses symlinks in the selected path. It opens read-only, with `O_NOFOLLOW`
where available, compares the opened descriptor with the screened path, and
checks device, inode, size, modification/change times and mode before and
after streaming. It rechecks the path afterward. Growth, truncation,
replacement, timestamp mutation or content corruption fails verification.
Access time is excluded because the verification itself may update it.

At most one original chunk is held at a time. Actual bytes are counted, each
digest is computed from the original file, and no original is written or
copied. Small inventory, snapshot, code and qualification documents retain
the existing metadata reader and bound. Proof output contains identities and
verification outcomes, never copied data rows or original contents.

## Root execution and qualification recipe

Root owns actual execution and the eventual mean-contract slot update. First
freeze the new helper **and** mean adapter beside each other, binding their
original/frozen identities. Their filenames must remain
`mean_preservation_streaming.py` and
`check_mean_weather_to_refit_readiness.py`; the helper loads its adjacent
adapter, which binds the unchanged main legacy evaluator. Use a new output
name for every attempt.

Create the small definition without claiming completed raw checks:

```sh
python3 -B /absolute/frozen/scripts/mean_preservation_streaming.py \
  --definition-only \
  --repository-root /data/muscat_data/jaguir26/project1_ucsc_phd \
  --runtime-root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime \
  --output /absolute/new/runtime/preservation_definition.r01.json
```

The definition reports `hash_checks_completed=false`. Then stream the originals
and produce a fresh proof:

```sh
python3 -B /absolute/frozen/scripts/mean_preservation_streaming.py \
  --snapshot /absolute/new/runtime/preservation_definition.r01.json \
  --repository-root /data/muscat_data/jaguir26/project1_ucsc_phd \
  --runtime-root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime \
  --output /absolute/new/runtime/preservation_proof.r01.json
```

The Python API is `helper = mean_adapter.engine(code_root).streamed_preservation_helper`,
followed by `helper.reviewed_snapshot(roots, gate)` for a definition and
`helper.verify_snapshot(snapshot, roots, gate)` for actual reads. A prior proof
can be supplied, but all originals are read again. A Boolean in a prior report
is never trusted instead of direct verification.

After reviewing the actual proof, create the existing
`weather_to_refit_qualification` receipt for
`requirement_id=reference_preservation_snapshot`. Keep its ordinary contract,
invariant digest, scope and three claims. Add:

```python
preservation_profile_id = helper.PROFILE_ID
preservation_snapshot = proof_identity
evidence = [proof_identity]
code_files = proof["code_files"]
policy_bindings = {}
prerequisite_qualifications = {}
# qualified_at_utc must be at or after proof["verification_finished_utc"]
```

The receipt still needs its normal schema/kind, qualified status, contract and
requirement identities, scope, claims and offset-aware qualification time.
The helper checks those existing rules, current code bindings, the exact raw
set and root context. It also verifies that the supplied proof actually lists
the direct originals and the specified streaming method. Each subsequent
readiness evaluation rehashes the originals before marking this qualification
complete. It does not alter the return type or limits of generic `read_ref`.

Only root updates the mean contract's preservation slot after that reviewed
execution. The historical contract and evaluator remain unchanged. Source,
versioned-release, statistical-selection and named-run requirements remain
unresolved until their own evidence passes; this qualification cannot launch
work or turn a candidate source register into an accepted release.

## Verification

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest -q -p no:cacheprovider \
  tests/python/test_mean_preservation_streaming.py \
  tests/python/test_mean_weather_readiness.py \
  tests/python/test_weather_to_refit_readiness.py
```

New tests use explicitly synthetic originals and a synthetic reviewed set;
they do not scan or copy the production 394 MB collection. They cover bounded
chunks; explicit large-object success and unchanged legacy refusal; missing,
duplicate and substituted objects; wrong main roots, traversal and symlinks;
one-byte corruption; concurrent growth, truncation, inode replacement and
timestamp mutation; receipt/code/profile binding; and preservation completion
without source or fitting readiness. The actual 50-object scan and its source
freeze belong in the dated execution record, separately from unit fixtures.
