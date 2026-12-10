# Continued weather conversion and one-shot supervision

9 December 2026. These additions support the explicit continuation of the
closed failed future-only GEFS campaign. They preserve the original collector,
monitor, converter, R reader and model mapper byte for byte. They neither fit a
model nor establish historical availability, source adoption or forecast skill.

## Continued producer to existing typed reader

`scripts/prepare_continued_weather_summary.R` requires a complete origin from
`continue_gefs_mean_future.py`, its bound continuation manifest, the exact failed
ancestor receipt/manifest and its immutable inherited ledger. The continuation
must retain the same catalogue, tasks and lifetime source/index/attempt limits.
Changes in the allocation of local retention are handled by the family-wide
collector and monitor guards; they do not renew a source-body allowance.

The wrapper privately loads the existing converter, whose qualified bytes are
pinned to SHA-256
`60285e03a66ed118dfa3eeb92bb39bf04b8f562631ee345e85c0f52814db3feb`.
It adapts exactly four character literals identifying the supported new producer,
manifest and converter. Every original native receipt, fixed point, metadata,
role/count, daily arithmetic, conditional discrepancy and typed-reader check
remains the original R expression. It injects only additional lineage metadata
before the original receipt is written. Unexpected validator bytes or a different
count of these four literals refuses conversion and requires review.

The output remains the existing typed `weather_summary.rds`, fixed-point record,
lineage and validation receipt. Its numerical-rule identity names the actual
continuation producer, never the former producer. The receipt additionally binds
the failed ancestor, original numerical validator, adapter-body digest and
literal counts. No fictitious member rows or weather uncertainty is introduced.

A standalone offline conversion is:

```sh
Rscript --vanilla scripts/prepare_continued_weather_summary.R \
  --completion /ABS/CONTINUATION/future_mean/origin=DATE/completion.json \
  --manifest /ABS/CONTINUATION/future_mean/manifest.json \
  --output-dir /ABS/NEW/OUTPUT \
  --repo-root /ABS/FROZEN/CONSUMER/REPOSITORY
```

The frozen consumer repository contains both converters,
`R/calibration/shared_inputs_v2.R` and its existing `input_contract.R` dependency.
The source manifest also records the R version and `digest`/`jsonlite` versions.
Inputs and producer evidence are local and hash-bound. Source, historical-edition,
availability and fitting flags remain false; response/history columns are not
opened. The native decoder is not repeated in R because the producer replay
independently re-decodes the retained native messages.

Six synthetic R cases, comprising 32 assertions, cover the complete output,
actual source lineage, missing/unsupported producer ancestry, changed ledger,
calendar/catalogue/limit changes, changed adapter predicates, an unrelated arithmetic change retaining those predicates, and physical-layer
refusal. Their small byte files are typed fixtures, not actual GRIB records.
The original converter's existing tests remain separate.

## Durable bounded supervision

`scripts/monitor_gefs_mean_continuation.py` defaults to an offline plan. Execution
requires a root authorization bound to the wrapper, actual frozen continuation,
manifest, `continue_authorization.json`, consumer sources/environment and output
root. Its `probe_reconciliation` must bind the exact current closed ledger and
successful probe receipt: at most 25 additional attempts and 16 MiB response body,
with null error. It checks that the scientific continuation authorization binds
the same probe receipt. A probe does not reset any inherited spending.

The monitor runs `continue` exactly once in a separate process group and publishes
15-second heartbeats containing the collector's actual progress. The continuation's large result JSON is already stored in its immutable
`continue_receipt.json`; only that phase sends its duplicate standard output to
`DEVNULL` while retaining bounded standard error. Replay standard output remains
available for its required JSON proof, and converter output remains logged.
Child logs are limited to 1 MiB, or 64 KiB per conversion. Termination stops the child process
group, escalating after a bounded grace period. There are no automatic restarts.
A failed or interrupted continuation never triggers replay or conversion.

Only the closed 51-origin continuation receipt permits a network-refused full
native replay. It must pass all 22,848 fields with zero requests/fits and leave
the acquisition ledger unchanged. Then all 51 distinct frozen origins receive
compact conversion. Each receipt must bind the actual continuation source,
failed ancestor, numerical engine, native evidence and typed outputs. Recheck
of the acquisition ledger after conversion detects an unintended mutation.

The capacity guard counts failed and current candidate revisions together within
4 GiB. Ancillary records across the old/new preparation stages retain their shared
64 MiB ceiling. The monitor reserves 16 MiB for typed summaries, bounded child
logs and ancillary receipts before conversion and maintains the original 40 GiB
allocation plus the 30 GiB free-space reserve. Old future bodies are candidate
data, not incorrectly charged to the ancillary allowance. These retention bounds
are separate from source-body accounting.

If only conversion was interrupted, a separate root-bound
`continuation_conversion_authorization.r01.json` can permit
`--execute --conversion-only`. This path requires the closed campaign, complete
replay identity and replay ledger, invokes no acquisition or replay, and checks
already completed immutable conversions before reuse. An existing incomplete
output refuses recovery; it is not overwritten or silently deleted. This is an
explicit local recovery path, not an automatic restart.

The monitor tests use fake children and make no HTTP requests. They cover a
successful one-shot continuation/replay, failure propagation, source binding,
process-group termination, partial conversion preservation, ancestor/flag
validation, 51-origin dispatch, duplicate-origin refusal, immutable summary
reuse, family-wide capacity, probe bounds, R environment checks, explicit
conversion-only operation and offline ledger mutation refusal.

## Reproduction and execution evidence

```sh
python3 -m pytest -q tests/python/test_monitor_gefs_mean_continuation.py
Rscript --vanilla -e 'testthat::test_file("tests/R/test_prepare_continued_weather_summary.R")'
```

Runtime:
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/weather_input_recovery_20261209_r01`.
`continued_consumer/source_manifest.r01.json` records the frozen R closure and
package environment. `monitor_tests.r05.xml` and
`continued_converter_tests.r03.xml` contain the targeted test evidence.
Actual recovery, launch, origin counts and monitoring outcomes belong in the
root execution record. This design and its fixture results do not assert that
all 51 origins, historical qualification or a model refit are complete.

## Actual recovered-origin integration check

After the root's offline recovery closed January 23 and October 5, the frozen
continued converter successfully prepared both actual outputs in the final
monitor output root. All **112 typed physical values** matched the producer CSV
exactly. January's complete daily export also matched its preserved original.
The inherited acquisition ledger remained unchanged; no HTTP request or fit was
made. `continued_consumer/actual_recovered_conversion.r01.json` binds these
outputs, the readonly helper, consumer freeze and before/after ledger identities
(SHA-256 `72516b7a2ae0838b8030a96bff9ca0a59db4c2badd685b7ff3337803f4c900c0`).

The actual production monitor's source, package-environment and conversion-receipt
readers subsequently accepted both results. That separate integration proof is
`continued_consumer/actual_monitor_alignment.r01.json`, SHA-256
`cbda470226a71fe5eecae91ebed408ac3195921dd60ae52eb783abd5d1e7a7b8`.
The final campaign can validate and reuse these two immutable summaries instead
of converting them again. These checks establish the continued producer/consumer
connection, not historical-source eligibility or predictive quality.
