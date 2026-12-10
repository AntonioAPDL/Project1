# Mean/control candidate assessment

The optional [assessor](../../scripts/assess_mean_weather_release.py) joins the
current mean/control preparation evidence to the existing weather-to-refit
evaluator. It leaves the legacy handoff assessor and its original contract
unchanged. Its output is an **assessment with disposition HOLD**, not an input
release or a qualification of historical editions. It makes no network
request, reads no fitting or verification responses, changes no controller or
source policy, and starts no model.

This interface addresses a specific compatibility gap. The older handoff
assessor expects a 31-member recovery controller, a 40 GiB forecast allocation,
and retained individual weather paths. Applying it unchanged to the current
scalar mean/control campaign would describe the wrong producer, storage
family and capabilities. The new entry point selects the explicit
`mean_control_candidate` mode and uses
`check_mean_weather_to_refit_readiness.engine()`; it does not guess a mode
from filenames or accept an arbitrary controller kind.

## Request and execution

Prepare a new immutable JSON request with exactly these top-level fields:

| Field | Content |
|---|---|
| `kind`, `schema_version`, `mode` | `mean_weather_release_assessment_request`, `1`, `mean_control_candidate`. |
| `evidence` | Exactly `stage_contract`, `producer_qualification`, `collector_manifest`, `consumer_authorization`, `controller_snapshot`, `source_origin_register`, and `protected_forecast_configuration`. Each is an identity-bound JSON document. |
| `code` | The exact current repository file set exported as `CODE_FILES` by the assessor. Each entry uses the repository-root identity and its exact relative path. |
| `release_scope` | Explicit finite registered `origins` and sorted `source_ids`, including the gauge, both hydrological products, future precipitation/soil and prospective historical weather sources. |
| `controller` | `window_authorization`, `window_started`, nullable `window_receipt`, and `ledger_prefix`. These bind the actual current collection window. |
| `candidates` | Zero or more distinct selected origins, with `origin`, `completion`, `manifest`, `validation_receipt`, `weather_summary`, `replay`, and `conversion`. |
| `filesystem_snapshot` | UTC measurement time, actual filesystem path/device, available bytes, complete candidate-family root measurements, joint storage limits, and ancillary/compact-summary measurements. |
| `future_storage_caps` | Explicit nullable `history_retained_bytes`, `history_scratch_bytes`, and `shared_store_bytes`. An estimate is not a cap. |

Repository references use `root`, relative `path`, `bytes` and `sha256`.
Retained runtime lineage may instead use an absolute runtime `path`, `bytes`
and `sha256`. Preserve the actual reference representation when comparing
producer, manifest, authorization and completion bindings; the same file
rewritten into a different reference shape is not silently substituted for
the recorded identity. Absolute paths outside the supplied runtime, traversal,
symlink escapes, duplicate JSON keys and nonfinite JSON are refused. JSON
documents have an 8 MiB limit; a captured ledger prefix has a 128 MiB limit.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/assess_mean_weather_release.py \
  --request /absolute/path/to/new/request.json \
  --repository-root /absolute/path/to/reviewed/repository \
  --runtime-root /absolute/path/to/project_runtime \
  --output /absolute/path/to/new/assessment.json
```

An exit code of zero means the requested **offline assessment completed**.
The returned source and input-release disposition remains HOLD. An existing
output path is refused. The actual executed source must be frozen before an
execution is presented as reviewed evidence; the request also binds the
current repository assessor source and its dependent code closure.

## Producer and numerical evidence

The current campaign must be a schema-2
`gefs_future_mean_continuation_campaign` with the existing cumulative family
limits. The trusted producer qualification must pair the actual producer hash
with the actual manifest and completion schemas. The frozen source must match
the original byte identity; one qualified hash does not qualify every schema.
The consumer authorization binds the actual versioned R converter, unchanged
numerical oracle, typed reader, monitor and source closure. Current reader,
converter, mapper, Gaussian/quantile consumers and compact-output code are
included in the repository binding.

A submitted completed origin needs 224 parent records, 448 native fields and
28 ordered daily rows. The assessor rehashes the retained native payloads and
receipts, checks the exact role/lead/variable key set and daily physical
values, and binds the existing numerical conversion evidence. It does not
repeat native decoding or claim a new independent physical qualification.
Changing one retained byte or substituting an incomplete count is refused.
Schema-2 origins additionally require their settled zero-network replay and
conversion records. Inherited schema-1 origins must match the exact inherited
completion, manifest, validation and summary records in the reviewed consumer
authorization; they retain their actual older producer identities.

The output accurately records that individual member paths and ensemble spread
are unavailable. Numerical discrepancy bounds remain conditional precision
quantities, rather than weather uncertainty or predictive variance. Successful
preparation does not establish all-30 participation, historical publication,
historical source acceptance or predictive performance.

## Active collection and cumulative accounting

The controller snapshot is a point-in-time immutable observation. Completed,
held and pending origins remain distinct; completed index tasks cannot become
completed numerical origins. The supplied ledger prefix is checked by exact
length and hash while allowing legitimate later appends. Closed ancestor
ledgers retain whole-file checks, and their immediate parent prefix must still
begin the current ledger. The assessor never settles an in-flight request or
allocates a new allowance.

Independent event replay preserves cumulative observed/uncertain/index charges,
attempts keyed by exact URL/range and outstanding reservations. Older qualified
producers can reuse an identifier after settlement; active identifier reuse is
refused. A supplementary legacy response does not charge twice. Unknown charge
events, changed prefixes, truncated prefixes, duplicate active requests,
reservation overcharges or an enlarged family limit are refused. A prefix may
contain one in-flight request and remain suitable for a read-only progress
assessment; origin replay itself must be settled before conversion evidence
is accepted.

## Finite first-origin source scope

The source document is explicitly a
`weather_source_origin_candidate_register`, schema 1, status `candidate`.
It is **not** the established qualification register. Its `release_scope`,
`required_source_origins` and rows must cover the exact selected Cartesian
product of source identifiers and origins, without duplicates or omissions.
Each row records `source_id`, `origin`, `status`,
`availability_by_cutoff_established`, `publication_evidence` and `blockers`.
Pending/held rows require false availability and nonempty blockers. A
`qualified_evidence_only` row requires nonempty identity-bound publication
evidence, but still cannot promote the register into a qualification receipt.

A first-origin assessment therefore need not await all 51 future paths.
Conversely, a complete future path cannot repair unresolved gauge quality,
product UTC support, historical numerical editions, publication or rolling
weather history. The existing readiness evaluator and named later-run approval
remain the governing gates.

## Shared storage and preservation

The candidate family retains its existing 4 GiB aggregate cap, 64 MiB ancillary
cap, 16 MiB compact-summary cap, and 320 MiB scratch allowance. The existing
40 GiB forecast obligation and 30 GiB free reserve remain protected; neither
is an additional allowance to this preparation. The conservative free guard
is 74.3125 GiB before proposed new history/shared-store allocations. Already
allocated assets are not subtracted from this conservative reserve.

The original, identity-bound root candidate campaign has a distinct retained
allocation of **4 GiB minus 192 MiB (4,093,640,704 bytes)**, reserving space for
qualification/shared assets. Its remaining source/index/attempt/worker/free
limits match the current family. The assessor accepts that exact historical
profile and separately enforces the current aggregate 4 GiB cap; it does not
interpret a smaller historical allocation as a new allowance or accept an
arbitrary replacement root profile.

`filesystem_snapshot.roots` must measure every actual root in the collector's
frozen `retention_roots`; those roots must match the consumer authorization.
Use `additional_preparation_roots` for this later preparation stage or another
new participating directory. These directories count toward the **same** 4 GiB
cap and must also be included in the appropriate ancillary measurement. No
root may overlap another, escape the project runtime, or silently use another
filesystem. Measurements are dated observations, not continuing enforcement;
the separately authorized collector/watcher performs its own resource checks.

Historical retention, peak scratch and shared-store limits must be stated
separately before acquisition. Missing limits yield HOLD. A one-byte joint
overcommit or a reset of existing obligations is refused. No old acquisition
estimate is reused as a mean/control retention cap, and no protected native
evidence or fit is deleted.

## Focused verification

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest -q -p no:cacheprovider \
  tests/python/test_assess_mean_weather_release.py
```

Fixtures are explicitly synthetic identity/lineage records, not fabricated
GRIB, RDS or historical-source qualification. The suite refuses network access
and checks mode/schema separation, complete counts, producer/schema pairing,
native/code corruption, exact finite source coverage, active-prefix appends,
request-identifier reuse, cumulative caps and storage boundaries. Existing
legacy handoff and mean-readiness tests should also pass unchanged. Actual
retained-source execution and its measured outcome belong in a separate dated
execution record.
