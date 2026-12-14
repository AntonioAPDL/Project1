# Shared history integration: actual execution and handoff

December 13, 2026, Pacific. Baseline main
`c5f85fbe3c7da37c78eece165470424791351292` (PR 81).
Branch `prep/shared-history-20261213` implements the
[audited plan](shared_history_integration_plan_20261213.md).

## Completed work

| Component | Actual result | Scientific meaning |
|---|---|---|
| Shared GEFS catalog | 821 consecutive recent-history dates; 1,428 forecast cases; 2,199 unique issue/target rows; 50 exact overlaps | Technical combination of previously accepted native products; source adoption remains false |
| Shared daily table | 2,199 physical/log(1+x) rows; 569,139 bytes | One table reused through row references, rather than a separate history per model |
| Origin views | Complete recent history through T and 28 forecast days for all 51 origins | Weather view only; the gauge training calendar independently ends T-1 |
| Exact acquisition schedules | 993 NLDAS requests in 166 candidate batches; 335 gauge requests in 168 candidate batches | Nonexpiring specifications; no live authority or historical acquisition |
| Existing model adapters | **459 input mappings and 459 matrix-constructor checks passed** | Real GEFS weather with 48-state synthetic hydrological fixtures; zero accepted scientific origins |
| New Python checks | **45 passed in 6.50 seconds** | Calendar, identity, refusal, failure and closeout behavior |
| Owned NLDAS integration | One actual offline child completed; six fictional HTTP operations, two fictional credential reads, independent parent replay passed | Existing Session and supervisor reused without enabling real sockets |
| Independent final readback | **PASS in 2.545 seconds**, 430 bound files / 200,059,216 metadata/source bytes | Imports no new producer, acquisition adapter or model code; zero network, credentials and writes |

No calibration, likelihood evaluation, VB iteration, random forecast draw,
replacement fit, source adoption or manuscript edit occurred. No scientific
collection job remains running from this stage.

## Audit findings and implementation choices

The previous history and forecast products had different container formats:
the old 120-day daily products wrap their rows in a `days` field, the new
651-day supplement is a list, and forecasts retain origin CSV/provenance files.
The [catalog builder](../../scripts/shared_gefs_weather.py) handles these formats
explicitly. It binds their receipts and numerical certificates, then independently
recomputes forecast daily means with literal rational 30:1 mean/control arithmetic.
It does not re-download fields, repeat the global native replay or replace an
older certificate with a new raw-decoding claim.

The complete recent history covers **September 26, 2020–December 25, 2022**.
Fifty first-forecast days have exactly the issue, target and native identities
needed by that rolling history. Those rows are shared once. The final catalog
references **35,184 unique native fields** without copying a native object.
Forecasts use the previous day's 00 UTC issue and T+1–T+28 targets. Historical
weather uses the issue two days before its target. Different issues for the same
target remain different records; there is no averaging across issues.

Each record retains physical precipitation and soil water, log(1+x), issue and
target dates, lead support, native field identities, original lineage and numerical
bounds. Forecast conditional discrepancy bounds and historical encoding bounds
retain their separate source meanings. On an overlapping row, the forecast view
uses its original forecast bound. These bounds are not predictive uncertainty.
Nominal mean/control membership does not establish actual participation of all
30 perturbations, reconstruct individual weather paths or adopt the source.

The [origin reader](../../scripts/shared_gefs_weather.py) validates row indices,
complete calendars, issue selection, field identities and transforms. It returns
detached physical summaries and preserves all scientific HOLD flags. The
[exporter](../../scripts/prepare_shared_history_exports.py) writes one shared CSV,
a zero-based origin row index and the exact nonexpiring acquisition schedule.
The original typed R mean-weather and v2 source-aware real-origin loaders remain
unchanged. This catalog does not bypass their eligibility decisions.

## Historical acquisition connection

The [new batch adapter](../../scripts/prepared_history_batches.py) connects the
prepared residual lists to the existing NLDAS Session and gauge transport/UTC
operator. Its APIs require explicit qualification, resources, process custody,
transport, credentials where applicable, publication and clocks. There are no
network or credential defaults and no live-launch command.

NLDAS indices **1–331** exclude both retained boundary months (0 and 332).
The exact ordered 993 requests match the already verified residual proposal.
The four retained fields and seven spent attempts remain separate references
and costs; no cached field becomes a fictional request. Candidate batches use
one or two months, and a caller may choose a smaller admitted unit. The Session
remains responsible for authentication rotation, private data removal, actual
native derivation and its established append-only accounting.

Gauge selection exactly matches the 335 missing windows. The 27 retained captures
and partial January 2021 reuse are preserved. The adapter uses the existing
bounded wire reader, lossless native gzip, original qualifier retention,
trapezoidal UTC daily operator and independent request-ledger reconciler. A
paginated response is retained, then held without following a next link. An HTTP
failure stops subsequent windows and supplies no automatic retry.

Each admitted batch claims its own private root once. A second invocation is
refused before another request. A stopped batch is not a resumable allowance:
future continuation must reference its receipts, retain spending and reprice
the exact complement. The schedule never supplies an expiry or a live grant.
The separate review and closeout clocks allow accounting/native retention after
source eligibility is withdrawn or the request window expires. The next request
is refused. Focused tests found and corrected the need to return the retained
partial batch result when admission fails between gauge windows.

The existing owned-worker bootstrap **deliberately blocks real sockets**. It
was preserved, along with the other qualified transport/model algorithms.
The new [owned qualification entry](../../scripts/qualify_prepared_nldas_offline.py)
connects the prepared months to the actual Session inside that supervisor. Its
positive case and parent readback pass. The actual held-source canary returns
before child creation, resource admission, credentials or any worker artifact.
This qualifies the software connection, not a live production configuration.

The future live configuration still needs adequate source evidence, an explicit
source-bound contract, appropriate wall limits and joint storage admission.
Generating an expiring or supposedly live authority now would misrepresent the
held scientific evidence and needlessly expire before it could be used.

## Model checks and their limits

The [R checker](../../scripts/check_shared_gefs_models.R) used the catalog's last
48 historical states and 28 forecast days separately for each origin. All real
weather values therefore lie after 2010, as required for bounded real-data checks.
Gauge observations, NWM/GloFAS ensembles and their missingness patterns were
explicitly synthetic. Direct/prior/discount settings were fixture controls and
were not selected for the study. No constant series was perturbed to pass a test.

The existing N/AL/exAL × U-T1/M-T0/M-T1 adapters and actual pure Gaussian/quantile
matrix constructors all passed. All routes retain two direct coefficient states.
Forecast transfer remains active in U-T1/M-T1 and absent in M-T0; direct effects
remain in M-T0. Named feature order, shared physical values, masks, NWM eight-day
support, GloFAS 28-day support and existing recursive quantile forecast settings
were exercised. RNG state was unchanged. The complete R check took **64.907 s**.

An initial checker mistakenly expected the old v1 mapping's status text from
the v2 adapter. That reporting assertion was corrected; no model, source value
or constructor was changed. The authoritative report is
[the successful v2 run](shared_gefs_model_checks_20261213.json), not its preserved
initial HOLD. These are 459 mixed-fixture mappings, not 459 forecasts or a
substitute for complete real-origin validation.

The model run used the catalog before its final producer-identity annotation.
Independent readback verifies that **all records, native support, origin views
and origins are identical** in the final catalog. It binds their common semantic
data digest rather than repeat 65 seconds of unchanged numerical checks solely
for an added metadata reference.

## Artifacts, resource bounds and reproduction

Runtime root:
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/shared_history_integration_20261213_r01/`.

| Authoritative artifact | Bytes | Identity/result |
|---|---:|---|
| `gefs.catalog.final.json` | 12,576,309 | SHA-256 `4e9d2e33e27aa44545668775703604260db6e133fda50a05d128268f69469421` |
| `exports_final/gefs.daily.csv` | 569,139 | Physical and log(1+x), one record per unique issue/target |
| `exports_final/gefs.origin_index.json` | 109,398 | All 51 row-reference views; zero-based indices |
| `exports_final/history.batch_schedule.json` | 654,398 | Exact request ordering and retained prior-spending references |
| [Owned offline report](prepared_nldas_owned_qualification_20261213.json) | 88,934 | Sanitized embedded public fixtures and parent replay |
| [Model report](shared_gefs_model_checks_20261213.json) | 39,920 | 51 origins, 459 mappings, 459 constructor checks |
| [Independent readback](shared_history_integration_20261213.json) | 2,420 | `PASS_PREPARATION_QUALIFICATION` |

The catalog producer had 768 MiB address space, 180/200 CPU seconds, a
240-second outer wall limit and 16 MiB per-file output. The R process had
2 GiB address space, 240 CPU seconds, a 300-second outer wall bound and 256 KiB
file output. The owned offline child retained the existing 512 MiB / 30 CPU
seconds / 45 wall seconds / 256 KiB contract; its parent outer wall bound was
180 seconds. The independent reader refuses network/children/credentials/writes
and limits itself to 768 MiB, 120/150 CPU seconds, 180 outer wall seconds,
16 MiB per input and 512 MiB total reads. It freshly checks metadata and saved
numerical products, not the native GRIB bodies already accepted earlier.

This stage's finite control namespace has a **48 MiB** ceiling, including the
preserved prototype catalogs and failed checker report. It occupied about
36.2 MB allocated at closeout. The final exporter group is 1,334,988 bytes;
authoritative inputs remain shared. No native payload was duplicated or deleted.
The existing 70 GiB data reserve, 320 MiB scratch provision and older obligations
were preserved. Shared checkout/space observations do not grant future download
capacity; fresh admission remains necessary.

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 \
python3 -B -m pytest tests/python/test_shared_gefs_weather.py \
  tests/python/test_prepared_history_batches.py -q -p no:cacheprovider
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 -B \
  docs/model_audit/shared_history_integration_20261213_reproduce.py
```

The catalog builder, exporter, owned qualifier and R checker expose explicit
CLI arguments. Reproduction must use new output names and the recorded resource
bounds; it must not overwrite a receipt or reuse a claimed batch directory.
The independent reader needs only the named retained files, starts no acquisition
and writes its report to stdout. Source paths and run times can change report
identities on a different checkout; exact request/data identities remain checked.

## Remaining work and preservation

The targeted provider search again found only the recorded December 10 NASA
original-file response. No new matching scientific response was found and no
message was sent. Historical numerical edition/publication, gauge training
quality/edition, NWM correspondence and GloFAS matching remain unresolved source
questions. Neither an offline process exit nor a metadata flag resolves them.

Once adequate evidence is available, qualify the live owned-child configuration,
admit the missing historical data, independently derive the first complete
physical bundle, and use the existing source-aware real-origin nine-model loader.
Expand through version/season boundaries before accepting all 51 bundles.
Parameter-selection rules and owner-approved replacement fits follow that work.
All Gaussian and quantile variants will use the same qualified inputs and final
study specifications when those runs are approved.

All six protected user files, the Corrected-3 article and saved reference results
are preserved. The work adds preparation modules, tests and evidence without
altering the existing model/transport/source-qualification algorithms. Integration
uses an isolated branch, explicit staging, ordinary push, expected-head PR merge
and fast-forward of local main; the user's `.gitignore` edit and untracked
rejection-audit directory remain intact.
