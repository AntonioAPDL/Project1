# Versioned weather producer, R consumer and per-origin supervision

Implementation guide, 9 December 2026. This implements Stage D/E of the
[service recovery plan](gefs_service_recovery_plan_20261209.md). It preserves
legacy collector, converter, reader and runtime copies. It changes no statistical
model or source-eligibility decision.

## Numerical validation and supported producers

`scripts/prepare_versioned_weather_summary.R` separates explicit lineage
validation from physical validation. It accepts qualified original campaigns,
first-generation continuations and schema-2 continuations. Every origin retains
its own manifest, actual producer and native evidence. The producer need not
have a particular filename. Its bytes and SHA must match a root-qualified code
identity, and its own manifest must bind that qualified original to the actual
frozen executed copy. A qualified legacy frozen copy may itself be the bound
code identity. The supported schema profile also names that producer SHA;
being qualified for another schema is insufficient.

The original numerical oracle is unchanged:

```text
scripts/prepare_mean_weather_summary.R
SHA-256 60285e03a66ed118dfa3eeb92bb39bf04b8f562631ee345e85c0f52814db3feb
```

Native/receipt helper functions are loaded directly from this hash-checked
oracle. The new converter statically retains the original numerical,
calendar, physical, serialization and receipt expressions. It checks all **52
expressions** against the oracle before creating an output. It performs no
run-time expression substitution. Their comparison digest is
`57cc2babc8a8a9af249f4d8495b8c19641735cb85454ba8c54da382018954555` under
the qualified R environment. Unexpected changes refuse conversion. Additional
producer, ancestry and qualification metadata is added separately.

The normalized reader remains the existing mean-weather representation. Its
`precision.rule_sha256` continues to identify the actual producer. It is not
silently redefined as a new orchestration-independent formula hash. Conditional
numerical bounds remain discrepancy envelopes, not forecast uncertainty.
New provenance records the oracle, static-expression proof and qualified
ancestry. Legacy January/October summaries remain byte-identical and are
referenced directly; they are not recreated under a new producer.

The root-approved producer qualification has:

```text
kind: gefs_weather_producer_qualification
schema_version: 1
status: qualified
root_review_approved: true
root_manifest: immutable original manifest identity
numerical_engine_sha256: the oracle SHA above
producer_sources: existing qualified code identities
supported_schemas: explicit rows containing
  manifest_kind, manifest_schema_version,
  completion_kind, completion_schema_version, producer_sha256
```

All listed code identities must exist. No anticipated runtime path is declared
as an existing file. A copied frozen producer is subsequently validated through
its qualified original-to-frozen binding. The qualification is itself bound by
the consumer authorization and the collector authorization; an arbitrary
self-declared record is not a substitute for that root-bound qualification.

## Consumer freeze and invocation

Freeze the new converter, original oracle, existing
`R/calibration/shared_inputs_v2.R` and `input_contract.R` in one read-only
repository mirror. Bind original/frozen identities and R, `digest` and
`jsonlite` versions. The standalone converter accepts exactly:

```sh
Rscript --vanilla scripts/prepare_versioned_weather_summary.R \
  --completion /ABS/ORIGIN/completion.json \
  --manifest /ABS/ACTUAL/PRODUCER/manifest.json \
  --qualification /ABS/qualified_producers.json \
  --output-dir /ABS/NEW/COMPACT/OUTPUT \
  --repo-root /ABS/FROZEN/CONSUMER/REPOSITORY
```

It refuses partial origins, unsupported schemas, altered source/recipe/lineage,
modified oracle bytes, invalid native data and existing output directories.
Results remain source-unqualified and fitting-free. Only the preparation
receipt, fixed point, lineage and compact RDS are written; no history, response,
product data or model fit is opened.

## Settled-boundary hook

`scripts/monitor_gefs_service_recovery.py --origin-hook` is the collector's
finite offline consumer callback. The collector retains family ownership,
pauses acquisition, settles every request/reservation and writes a network-refused
448-field replay proof before invoking it. The hook never reacquires the family
lock. It verifies the exact completion/manifest/producer, zero accounting
activity and full current ledger prefix. No append is allowed during conversion.
Later legitimate appends do not invalidate the immutable prefix proof.

The collector's `origin_hook` authorization binds a command of the form:

```text
PYTHON -B FROZEN_MONITOR --origin-hook --runtime RUNTIME
  --consumer-authorization FROZEN_CONSUMER_AUTH
```

The collector appends `--completion`, `--manifest` and `--replay-proof` paths.
The hook writes `origin=DATE/conversion.json`, containing the completion and
replay identities, validation receipt, compact RDS and closed prefix. It returns
zero only after every check passes. Existing valid new outputs are verified,
never overwritten. Incomplete retained outputs require explicit resolution.
The hook does not write inside inherited January/October origin directories.
R conversion has a 180-second bound with process-group cleanup.

The consumer authorization uses kind
`gefs_versioned_weather_consumer_authorization`, schema 1, root approval, and
binds `monitor`, `converter`, `numerical_oracle`, `r_validator`, original/frozen
`sources`, `producer_qualification`, `r_environment`, `repo_root`, `rscript_path`,
`output_root` and `inherited_conversions`. Each inherited item binds its actual
`completion`, `manifest`, `validation_receipt` and `weather_summary`.
The R-environment record uses kind `versioned_weather_r_environment`,
`R_version` and exact `digest`/`jsonlite` versions.

Storage declarations contain nonoverlapping absolute `candidate_roots` covering
all four candidate preparation/recovery stages, exact `ancillary_roots`, and
`summary_roots` covering both inherited and new compact outputs. These lists
must not classify old native bodies as ancillary data or omit earlier outputs.
They retain the 4 GiB candidate, 64 MiB ancillary, 16 MiB summary and conservative
74.3125 GiB joint free-space checks. Their allowances are shared across revisions.

## Window monitor and partial completion

The same script can supervise exactly one authorized `index_probe`,
`native_probe`, `pilot` or `collect` execution window. Each window has a unique
identifier and its own immutable collector and monitor authorizations. The
monitor binds the actual frozen collector, scientific manifest, interpreter,
consumer authorization and existing core window authorization. It does not
approve F2 from F1 success, F3 from F2 success, or collection from pilot success;
root review supplies the next explicit authorization. Collection additionally
requires the exact complete February 7 pilot and its valid conversion receipt.

The monitor publishes a 15-second heartbeat and launches its child once. The
child's duplicate structured stdout is discarded because the immutable window
receipt is the authoritative result; stderr is bounded. Termination stops the
process group. There are no automatic restarts. Runtime boundaries remain the
qualified collector's responsibility; the outer child has a finite 24-hour
plus finalization bound.

Known settled states are `phase_complete`, `checkpoint`, `finished_with_holds`
and `deferred_service`; they are distinct from `fatal`. The monitor examines the
receipt and its exit-code agreement rather than requiring all 51 origins.
Missing/contradictory receipts, unknown states and unsettled accounting refuse
processing. A durable failure record retains monitor failures.

Per-origin exports happen inside the qualified hook immediately. Final window
reporting aggregates actual inherited and new conversion receipts, including a
pilot converted in an earlier window. It verifies the complete-origin map
against all 51 registered dates. **50 complete plus one held is never a complete
registered scope.** Native coverage, typed summaries and scientific readiness
remain separate. A complete future-weather candidate does not adopt a source,
qualify historical availability or authorize fitting.

For local conversion-only recovery, root may supply a newly qualified finite
origin replay proof and invoke the offline hook explicitly at the same settled
family-owned boundary. Do not rerun acquisition, overwrite an earlier proof,
or use a replay process that waits on its parent's family lock.

## Qualification and reproduction

```sh
python3 -m pytest -q tests/python/test_monitor_gefs_service_recovery.py
Rscript --vanilla -e 'testthat::test_file("tests/R/test_prepare_versioned_weather_summary.R")'
```

The R fixtures cover all three producer profiles, exact original/new normalized
RDS parity, unchanged legacy input bytes, qualified original-to-frozen copying,
wrong schemas, altered recipes/ancestry/prefixes, missing or duplicate endpoints,
wrong native metadata/physical values, changed bounds and static-expression
mutation. Tiny fixture byte files are not GRIB data. The Python fixtures use
fake children and local receipts for typed partial states, independent origin
conversion, paused-ledger boundaries, immutable inherited assets, source/schema
binding, explicit window authorization, no restart, pilot prerequisites,
resource boundaries and process timeout/termination.

Runtime root:
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_service_recovery_20261209_r01`.
Root execution records must bind the final sources, focused test receipts,
actual retained-data parity, preparation, bounded gates and any launch. Fixture
qualification alone makes no assertion of completed downloads or accepted inputs.
