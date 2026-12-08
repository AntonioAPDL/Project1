# Executing the shared input preparation stages

This execution follows the [four-stage preparation plan](shared_input_preparation_20261208.md).
It prepares source access, daily numerical data, common input arrays and bounded
algorithm checks. It selects no statistical calibration protocol and launches
no full-history model fit. The existing article and reference results remain
preserved.

Subsequent token setup and successful current-format GDEX metadata checks are
recorded in the [GDEX execution update](gdex_api_schema_execution_20261208.md).
The pending-token statements below describe the earlier execution snapshot;
they do not override that later evidence.

## Audit and justified changes

| Finding | Implementation decision | Required evidence |
|---|---|---|
| Authenticated GDEX is a different supported route from the stopped public THREDDS service | Add a narrowly scoped authenticated metadata opener; retain the public collector unchanged and the THREDDS stop intact | Four fixed GETs, finite body/time budgets, secret-free receipts and inherited counters/cache identities |
| GEFS inventories do not reveal selected-message lengths | Read indexes before committing to native retrieval | Exact ranges and selected-byte totals in a frozen native manifest; no complete parent GRIB downloads |
| The full campaign has 520,800 one-pass requests | Keep a durable ledger with bounded-cost updates, one worker and resumable phases | Reservations, partial failures, retries, cache identities and finite lifetime caps persist across resumes |
| One auxiliary index was modified after its origin | Permit only the named auxiliary reconstruction, subject to unchanged eligible parent identity and decoded native-message checks | Keep the exception explicit; historical numerical-edition and first-publication eligibility remain UNKNOWN |
| Gaussian multivariate kernels already select finite observations and count retained likelihood rows | Preserve these kernels | Further source-mask and bounded consumer checks; no unnecessary kernel rewrite |
| Gaussian univariate kernels always assimilated every historical date | Add prediction-only missing-response branches to both R and C++ | Independent full-covariance oracle, exact complete-data equivalence, daily evolution and backend agreement |
| The common v2 frame adapter prepared weather but not hydrological member arrays | Add a separate product-array preparation boundary | Exact 7/51-member calendars, physical/log scales, structural NWM absence after day eight and shared feature identity |
| Quantile updates assume complete history in several places | Keep the actual quantile route unqualified for masks | Joint state/local-factor/global-factor/objective checks, not merely an NA-capable input table |

The owner delegated decisions within the four preparation stages. Numerical
resource limits and the narrow auxiliary-index rule below are implementation
decisions under that delegation; they are not quotations of a user-selected
budget or evidence that a source has been scientifically adopted.

## GDEX metadata package

The new runner provides explicit anonymous metadata and private-token modes.
Anonymous mode reads no credentials and does not fall back to authentication.
Private-token mode uses an explicit local token file with private permissions;
it does not use an account password, import the official client's interactive
credential reader, or take a credential from a command argument or manifest.
Documented query authentication is added only in memory at the wire boundary.
Retained logical URLs, headers, bodies and failures must be free of credentials.
Redirects are refused.

The exact scope is summary and control-template GETs for CFS datasets `d093001`
and `d094001`: four requests, one worker, zero retries, 30-second timeouts,
262,144 bytes per response and 1,048,576 new response bytes in total. The
original prospective plan is retained at
`gdex_access_20261208_r01/bounded_metadata_plan.json` under the external runtime
root. A single bounded anonymous summary probe returned HTTP 301, advertising
`/api/summary/d093001/`. Its body was left unread. The new
`canonical_metadata_plan.json` registers the trailing-slash endpoints before
execution, binds that actual redirect evidence, and permits anonymous checks
without assuming authentication is unnecessary for later subset submission.
Subset submission, native download and source adoption are outside this
metadata package.

Execution forks and binds the closed CFS capture, leaving its original files
unchanged. All earlier costs, request lifetimes, cached identities and host
states remain in force. The diagnostic adds one key to the existing 35; four
canonical keys then reach the original 40-key package-A limit. Four additional
attempts bring 31 to 35 of 80. The maximum new bodies remain within the original
cumulative 10,000,000-byte allowance.
`gdex.ucar.edu` was open in that snapshot. `tds.gdex.ucar.edu` remains closed,
with its recovery allowance consumed. No new THREDDS recovery is registered.

Stop on authentication failure, an HTTP/application rate-limit response,
redirect, unsafe body, changed evidence or a resource ceiling. Successful
metadata access establishes only the returned capabilities; it does not prove
historical editions, original publication dates or daily numerical correctness.

## Remaining GEFS numerical paths

The new [configuration](../../config/gefs_remaining_origins_20261208.json)
binds the canonical origin calendar, all 50 remaining inventories and the
preserved January pilot. Each origin has 3,472 object tasks and 6,944 selected
native fields. Across the campaign there are 173,600 indexes and 347,200
selected fields: 520,800 one-pass requests. The full parent objects total about
2.59 TB and must never be retrieved wholesale.

The exact remaining index lengths total 906,896,309 bytes. The pilot-based
selected-message estimate is 32,189,969,150 bytes; it is not an exact field
total. The current metadata/task representation suggests approximately
35.68 GB retained for the 50 origins. Index processing must measure the actual
ranges before a native phase is admitted.

The campaign limits are:

- One pooled download worker, because another user-owned weather retrieval was
  active at audit time. This package does not stop or modify that other job.
- 1.1 GB of index response bodies, within a 40 GB cumulative new source-body
  allowance across all phases and retries.
- At most two attempts per logical request and a finite total attempt ceiling.
  HTTP 429, authentication, source identity changes and resource failures stop
  the campaign; retries must not bypass a service closure.
- At most 40 GiB retained and a **30 GiB free-space reserve**, stricter than the
  previously agreed 20 GiB minimum. Check disk growth while running, including
  the effect of other jobs.
- Immutable source/configuration snapshots, exclusive campaign ownership,
  durable reservations and failed/interrupted attempt accounting. Resume checks
  identities before reuse and does not reset budgets.

Start with a short index-only live check, inspect responses and measured
latency, then continue the registered index phase. A native phase requires its
completed frozen index manifest, exact selected byte cost, remaining body and
retention allowances, and adequate free space. It never follows merely from a
same-named origin or a partial index directory.

Retain selected native messages once for independent offline replay. Retain
the compact physical member/day and mean tables, decoded native-point lineage,
source identities and derivation evidence. Do not duplicate full histories for
each model or remove existing caches to make a new campaign fit its budget.
Daily means use all 31 members on the physical scale before transformations.

### The one late auxiliary index

The exception is restricted to origin 2021-02-22, issue 2021-02-21,
member 24, native lead f114:

`gefs.20210221/00/atmos/pgrb2ap5/gep24.t00z.pgrb2a.0p50.f114.idx`.

An index supplies byte locations and field metadata, not forecast values.
Its later regeneration can support extraction from an eligible original
forecast object, provided the parent ETag, size and retained modification time
match the bound inventory, its timestamp precedes the origin deadline, and the
retrieved native messages independently confirm initialization, member, lead,
parameter, depth, interval and selected cell. The byte ranges and exact parent
identity must agree with the actual response.

This is a numerical extraction exception. It does not establish that the
present forecast bytes are the original historical numerical edition or prove
their first publication. Those source-evidence gates stay separate and UNKNOWN
until reviewed evidence closes them. If a required parent/native check fails,
that case stops; the rule is not extended to another object.

## Common product forecast arrays

`shared_product_forecasts_v2.R` extends the earlier physical-frame preparation
without modifying the old issued-input readers. It accepts explicit physical
NWM and GloFAS member tables and retains:

- NWM's seven members for targets T+1 through T+8; GloFAS's 51 members for
  T+1 through T+28.
- Both physical member arrays and `log1p` member arrays. Discharge summaries
  distinguish the physical mean from the mean of transformed members; weather
  follows its separately declared physical-mean convention.
- Structural NA entries after NWM day eight and no gauge observation in the
  forecast window. No padding contributes a likelihood observation.
- The same historical masks, features and feature identity across all nine
  variant descriptors. Univariate routes do not consume product observations.

Array preparation does not assert member independence, choose likelihood
weights or certify product versions and publication dates. Those choices and
source evidence remain separate. The returned object is preparation-only and
cannot promote fitting readiness or actual-driver qualification.

## Gaussian univariate observation masks

For an unavailable response, the filter now uses

\[
m_t=a_t,\qquad C_t^*=R_t^*,\qquad n_t=n_{t-1},\qquad S_t=S_{t-1}.
\]

The daily transition and discount innovation still apply. The residual is NA
and the applied observation gain is zero. NA represents an unavailable
observation; NaN and infinities are refused as invalid numerical input. Both
the scalar update and fused C++ forward loop implement this rule. The complete
observation branch retains its previous arithmetic.

The bounded synthetic checks compare full covariance matrices with an
independent multidimensional oracle, include internal/trailing/all-NA cases,
verify counts and scale, compare R/C++ forecast and smoother results, and require
exact complete-data equality against frozen original R and C++ kernels. These
are kernel checks; source-qualified loader integration and the other model
families remain separate requirements.

## Remaining scientific and consumer work

The CFS original-edition and native/daily numerical checks still require actual
qualified access and records. Original NLDAS recovery remains a separate route;
the original-edition requirement is unchanged. Complete UTC gauge history,
quality/availability treatment and product retrospective release evidence must
also be resolved before an authoritative source release can be assembled.

For quantile masks, the calendar length must remain distinct from the number
of observed likelihood rows. The active native filters, local latent updates,
scale/skewness sufficient statistics and objective terms must share the same
mask. A source without observations needs a derived prior-only update or an
explicit unsupported-case refusal. Preparing NA arrays alone cannot qualify
this path. All seven probabilities and forecast segmentation remain necessary
checks.

The actual compact producer must still be checked from bounded fit through
forecast projection, seven-constituent synthesis where applicable, export,
reload and score. Saved forecast matrices or a metadata checksum alone do not
establish that this producer ran correctly. Numerical approximation checks and
any materially new production method retain their own qualification scope.

The prior [readiness gate](weather_to_refit_readiness_20261207.md) continues to
govern calibration, named full-history pilots and reference replacement.
No data-preparation success silently grants those permissions.

## Execution evidence and next actions

The external evidence root is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/precalibration_20261208_r01/`.
Receipts identify the actual source snapshots, commands, outputs and checks;
they are not declarations that all four stages have finished.

| Component | Executed evidence | Interpretation and next action |
|---|---|---|
| Gaussian U masks | `gaussian_masks_r01/kernel_check_receipt_final_r01.json`: 279 new assertions and 40 existing recursion assertions pass | Prediction-only missing days are checked in R and C++; complete-data results are exactly equal to both frozen original kernels. Loader/source qualification remains separate. |
| Gaussian M masks | `gaussian_m_masks_r01/kernel_check_receipt_final_r01.json`: 158 assertions pass | Existing kernels correctly select observed rows and count their source-specific likelihood contributions, including both forecast-transfer choices and NWM's day-eight boundary. No multivariate kernel rewrite was needed. |
| Common product arrays | `shared_arrays_r01/receipt.json`: 55 connected cases, 451 assertions pass | New product preparation agrees with the existing v2 feature/mask contracts. No qualified source resolver or automatic production driver is claimed. |
| GDEX metadata adapter | `gdex_metadata_offline_r01/receipt.json`: 77 earlier tests; `gdex_private_continuation_r01/qualification_safe_retention_r02.json`: 101 final tests pass | Anonymous/private separation, bounded transport, application-success checks, negative-response evidence, inherited accounting and the tightly scoped private continuation are tested with fixtures. Actual provider access is a separate result below. |
| GEFS collector | `gefs_remaining_offline_r01/qualification.json`: 96 connected checks; `gefs_remaining_offline_r02/qualification.json`: 36 final focused checks | The later three distinct regressions additionally refuse missing-CSV replay and a lost lifetime ledger. Earlier source snapshots remain retained rather than being relabelled as the final execution. |
| GEFS live startup | `gefs_first20_receipt.json`: 20 indexes, 117,432 observed/charged bytes, zero uncertain bytes | Index identities and selected ranges were reproduced locally without another request. The intentional diagnostic pause is resumable under the same ledger. It is not a completed origin or a downloaded native field. |

The anonymous canonical GDEX run is retained separately at
`gdex_canonical_metadata_20261208_r01/metadata_receipt.json`. Its first response
had HTTP status 200, but no explicit application success code. The adapter
stopped, with one request and 183 bytes observed inside the guarded wire reader.
The public collector received no accepted body and conservatively charged the
full 262,144-byte reservation. The absent body must not be reconstructed from a
guess about its content. This result establishes neither successful dataset
access nor a specific authentication error. A private token is still absent
from the configured local credential file; the owner has been asked to configure
one at the hidden terminal prompt.

The final adapter separates transport evidence from application success. A
complete JSON response that passes credential, header, size and JSON-integrity
checks is now retained even if its application status or schema is unfamiliar.
The receipt records its body identity with `transport_complete=true`, keeps
application `complete=false`, and stops before another GET. Unsafe responses
remain withheld and conservatively charged. The original anonymous episode
predates this correction and retains its actual failure and cost record; its
missing body has not been fabricated or recovered. No further live request was
made to test the correction.

The capture now contains 40 registered package-A keys and 32 cumulative new
attempts. A subsequent private-token attempt must bind this exact closed
snapshot, reuse the same keys and retain its costs. It must not fork again from
the older 35-key capture or retry the anonymous request automatically. Original
NLDAS recovery and the consumed THREDDS recovery allowance remain unchanged.

The prepared schema-3 `authenticated_continuation_plan.json` binds that actual
anonymous receipt and its closed state/journal. It permits private-token mode
only, reuses the same four registered canonical keys, allows only the failed
summary's second lifetime attempt and the other three endpoints' first attempts,
and fixes one output directory. An interrupted second attempt does not create a
third allowance. This continuation was validated offline against the real
parent, without reading a token or making a request. It remains unexecuted
while local token setup is pending.

Configure the token privately with:

```sh
python3 /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gdex_access_20261208_r01/setup_gdex_access.py configure
```

The helper prompts without echo, stores credentials outside Git with private
permissions and makes no network request. No account password is needed.
Once configured, the prepared execution command is:

```sh
python3 -B scripts/gdex_authenticated_metadata.py \
  --plan /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gdex_access_20261208_r01/authenticated_continuation_plan.json \
  --runtime /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gdex_authenticated_continuation_20261208_r01 \
  --token-file /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gdex_access_20261208_r01/private/gdex_token.txt \
  --execute
```

This is a pending command, not a record of successful authenticated access.

The GEFS continuation uses the same frozen configuration and lifetime ledger.
The supervised order is **indexes → native extraction → offline replay**. Each
child must return successfully before the next starts; the native child also
recomputes the measured field cost before its first GET. Any failure stops the
chain without an automatic retry. Runtime progress, process identifiers,
heartbeat and phase logs are retained alongside the campaign. A later explicit
restart selects only the required suffix and never resets the collector's
accounting.

The controller was launched at **2026-12-08 20:02:39 UTC (12:02:39 Pacific)**,
after the first-20 check. Its offline qualification has 14 passing tests in
`gefs_controller_offline_r01/qualification.json`. The controller and collector
have separate frozen sources. Current status is available at
`precalibration_20261208_r01/gefs_campaign_controller_r01/status.json`; the
phase log is `precalibration_20261208_r01/gefs_campaign_launch.log`. These are
live files, not immutable evidence snapshots. Controller status includes the
child PID and a 30-second heartbeat. The collector updates task progress every
128 completed objects, so that nested task snapshot can lag the heartbeat.

For a zero-network progress check from the repository:

```sh
python3 -B scripts/prepare_gefs_remaining_origins.py status \
  --configuration config/gefs_remaining_origins_20261208.json
```

The collector's ETA estimates only its current phase after at least 20 fresh
requests. It includes local validation and cache traversal for that invocation;
it is not an ETA for all 51 origins, historical qualification or calibration.
Native extraction and its replay have no measured full-campaign ETA yet.

The remaining dependency order is:

1. Complete the numerical GEFS chain while resolving legitimate CFS access and
   eligible historical editions independently. Evaluate actual returned native
   records before adopting a historical covariate source or a bridge.
2. Resolve the UTC gauge quality/publication treatment and hydrological product
   retrospective release evidence. Downloading another finalized series cannot
   itself resolve historical availability.
3. Make the quantile historical-mask changes as one coherent algorithm change,
   following the [file-level audit and test plan](quantile_observation_mask_follow_on_20261208.md).
   Keep the complete daily state calendar, observed likelihood counts,
   source-specific latent factors and objective terms distinct. Preserve the
   existing direct-plus-transfer specification and complete forecast members.
4. Bind accepted assets into immutable common origin views, then qualify the
   **actual** bounded fit/projection/synthesis/export/read/score path. Only after
   those exits pass can a later calibration protocol use a newly authoritative
   release. Full-history fits and reference replacement retain their separate
   approval gate.

The article, reference results, legacy input readers and the owner's existing
local changes are preservation checks for this execution. Numerical source
qualification, model-consumer qualification and publication readiness are
reported separately throughout.
