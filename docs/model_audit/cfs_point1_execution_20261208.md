# Historical weather qualification: point 1 results

Date: 8 December 2026. Baseline main `7dbb959`.

**The supported extraction route works, but the agreed nearest-cell recipe
fails for early soil.** Three of four numerical probes pass; the early soil
cell is masked. The two-day expansion remains blocked and no historical source
has been adopted.

This executes the [point 1 plan](cfs_point1_execution_plan_20261208.md). It continues
the earlier [access-metadata qualification](gdex_api_schema_execution_20261208.md)
and preserves the original THREDDS stop. No article result, existing input
bundle, reference fit or statistical specification is replaced.

## What the actual source established

Two exact authenticated selector GETs succeeded: d093001 returned 340,278 bytes
and 610 metadata rows; d094001 returned 323,715 bytes. The retained responses
establish linked parameter/product/layer/grid combinations, rather than an
assumed combination assembled from unrelated tables:

| Stream | Precipitation | Soil | Native grid |
|---|---|---|---|
| d093001/ds093.1 | PRATE, SFC:0, kg m−2 s−1, initial+0–6 h average; metadata row 84 | SOILW, DBLL:0.1,0 m, +6 h forecast; row 276 | Gaussian 1152×576 |
| d094001/ds094.1 | Same surface quantity and averaging product; row 252 | Same native layer and +6 h product; row 378 | Gaussian 1760×880 |

The early full-product d093000 parameter tables were supporting leads. The
actual selected-series API now independently confirms these combinations in
d093001. No pressure-level defaults, liquid-only soil quantity or GEFS grid
definition was substituted.

The four small format-probe jobs were accepted as request indices 1024524–1024527.
Each requested one parameter/layer/product, 00–06 UTC on its fixed technical
day, and the fixed box 36.8–37.3 N, 122.4–121.8 W. No conversion, interpolation
or regridding was requested. All four jobs completed. Six GRIB2 output files,
totalling 2,926 bytes, were captured. The complete raw global parents were not
downloaded. The first and subsequent months both appear at the early January
boundary; validity and interval headers must determine each record's role.

The two selector bodies also replayed exactly in a fresh process with networking
disabled before project imports, frozen executing modules, no credential reads
and unchanged source/capture identities. Numerical native and daily checks are
recorded separately from this metadata replay.

## Decisive native finding and stage decision

All eight returned GRIB messages were inspected offline. Each job contains the
record valid at 00 UTC from the preceding 18 UTC initialization and the record
valid at 06 UTC from the target-day00 UTC initialization. This establishes the
date-filter interpretation for these actual probes. The latter is the selected
scientific target; the preceding record remains retained with its actual time.

| Selected00–06 UTC probe | Actual nearest cell | Value | Numerical target check |
|---|---|---:|---|
| Early PRATE, 1993-01-01 | 36.99911646 N, 122.1875 W; 11.386 km from gauge | 0.000002 kg m−2 s−1 | Pass |
| Early SOILW, 1993-01-01 | Same native cell | Bitmap-masked; NA | **Fail** |
| Modern PRATE, 2020-09-30 | 37.10391124 N, 122.113633 W; 7.559 km | 0 kg m−2 s−1 | Pass |
| Modern SOILW, 2020-09-30 | Same modern cell | 0.1423, native Proportion | Pass |

The early soil cell is masked in **both** returned records. This is not an
absent-variable, wrong-depth, unit-conversion or missing-archive diagnosis.
The encoded source, parameter, 0–0.1 m layer, interval/instant semantics,
Gaussian order and fixed geometric cell all pass their structural checks.
The required value itself is unavailable at the agreed cell. A mask must not
be converted to zero or replaced by a neighboring cell silently.

The other early cell already present in the tiny subset, at 36.99911646 N,
121.875 W and 18.239 km from the gauge, is unmasked at both sampled times, with
SOILW 0.2936 and 0.2927.
This is an alternative to investigate, **not** an adopted source or proof of
land identity. A missing-soil bitmap alone does not establish ocean/land class.

The two-complete-day expansion therefore **did not launch** under the current
four-probe gate. Its offline plan/guard and arithmetic checks remain useful
preparation, but zero complete UTC days have been qualified. This is the
scientifically required finite stop, not successful completion of the daily
stage. No model fit is needed to diagnose this obstacle.

The small subset also exposed a decoder edge case. Its early grid has only one
latitude row; EcCodes' standard nearest-point search raises OutOfAreaError at
the gauge latitude despite the globally nearest native cell being present.
The new inspector enumerates at most 512 native points and selects by spherical
distance, then checks that cell against independently computed full-grid
Gaussian geometry. It never searches for a nonmissing replacement. The known
mask failure is retained after this geometry correction.

The actual inspection receipt is `native_probe_inspection.r02.json` in the
runtime. It binds both the original draft and successful raw capture receipt,
all six input-file identities and four concatenated job identities. Scalar
normalization corrected a NumPy boolean serialization issue; the partial
initial output is preserved, and only the later atomic receipt is a completed
result. The actual run made no requests and preserved all input identities.

A fresh isolated replay subsequently reproduced all eight messages and all
four pass/fail decisions exactly, with networking disabled before project
imports and no credential reads. Native decoding uses EcCodes; independent
Gaussian geometry, encoded timing and arithmetic checks are distinct from a
second independent decoder, which was not claimed. The positive early rate
corresponds to 0.0432 mm over its verified 21,600-second interval; it is not a
complete daily precipitation value.

The guarded offline two-day preparation recomputes retained numeric checks and
binds the actual inputs. Its actual outcome is BLOCKED, with
`runnable_plan_prepared=false`. The four proposed day controls remain reviewable
without a daily executor or new request. Daily arithmetic code is tested on
synthetic GRIB records; no synthetic success is reported as an observed day.

| Requirement | Current result |
|---|---|
| Exact source selectors and four bounded jobs | Complete; all four jobs completed |
| Retrieved native files / inspected records | 6 files / 8 records |
| Selected numerical probe targets | 3 pass / 1 masked early-soil failure |
| Metadata replay / native replay | Both reproduce their recorded outcomes offline |
| Two complete UTC days | 0; blocked by the four-probe gate |
| Winter/transition/full-prefix acquisition | Not launched |
| Historical cohort, publication and exact physical export lineage | Unresolved; no source adoption |
| Hydrological fits / article or reference-result replacements | 0 |

## Actual protocol findings and corrections

The provider's documented example did not cover every current representation.
Each correction preserves the actual refusal, safe response and original source
freeze. No failed stage is rewritten as a historical success.

- The first status body used the exact label `Queued for Processing`. It was
  requalified from its saved 779-byte response after an exact-label regression;
  no repeat GET was needed to interpret that body. Only one explicit second
  observation of that genuinely pending job was made. The other three were
  already complete on their first observations.
- Completed file lists use `request.gdex.ucar.edu/dsrqst/<named job>/`, explicitly
  returned by the authenticated API. This is the supported subset-output host;
  it is not an alternative address for the closed THREDDS route.
- Lists contain optional `.bat`/`.csh` download helpers. All entries count toward
  listed-size validation; only the raw GRIB entries are selected. No helper
  script is downloaded or executed. Exact helper names and job IDs are checked.
- Tiny generated subsets retain monthly parent basenames. A basename alone
  cannot distinguish a subset from a full parent. The job directory, returned
  sizes, fixed controls, complete GRIB messages and actual grid dimensions
  jointly establish the bounded extraction.
- The first raw response omitted Content-Length. Reserving exactly the listed
  375 bytes caused the existing strict cap guard to stop at that bound. Those
  bytes and their charge remain preserved. The prospective descriptor reserves
  one extra byte to distinguish EOF from an overrun, still requires the exact
  listed body size, and used that transport key's final permitted attempt.
  The other five files used one attempt each. The initial refusal was not
  silently promoted or given a fresh lifetime allowance.
- Pull-request review identified a maximum-size boundary: an accepted native
  payload plus its EOF byte could exceed the collector response limit. The
  accepted payload now leaves that byte available, and each generated raw task
  is validated before its manifest is frozen. Exact-boundary regression cases
  pass. This correction does not change the actual tiny captures, accounting
  or scientific findings above.

## Resources and boundaries

The current external runtime is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_point1_20261208_r01`.
It retains the preservation baseline, inherited accounting, policy amendment,
frozen requests/code, actual metadata and raw subsets, independent check outputs
and receipts. New artifact identities and final counts are supplied by the
machine-readable execution record alongside this document.

Package C is the explicit finite selector/access amendment; A/B were not reset.
Package B remains the original 64,000,000-byte/160-attempt numerical sample
allowance. Any subsequent two-day subset setup/status/file-list requests would
be charged explicitly to that exact numerical package; none has launched. The private
token remains outside Git; no credential value is stored in these artifacts.

Historical numerical-edition identity and pre-origin publication eligibility
remain separate from successful current extraction. Catalogue dates alone do
not prove an unchanged historical cohort. No source is adopted while those
requirements remain unresolved, and diagnostic numerical checks do not supply
that missing evidence. Original-NLDAS recovery retains the owner's requirement
for original editions; no converted archive has been adopted as a substitute.

The existing GEFS controller continues in its original namespace. This work
does not alter its code, budget, process or input freeze. There is no calibration
search, hydrological fit, full-history acquisition or article change here.

## Recommended next sequence

1. Resolve the spatial source definition before further acquisition. Evaluate
   an explicitly fixed nearest-soil-defined cell or a physically defined land
   summary, using native geometry/support and available land evidence before
   looking at discharge or forecast scores. Preserve the failed nearest-cell
   recipe as the baseline. Do not use a time-adaptive nearest-nonmissing rule.
2. Verify the chosen candidate's support, masks and representativeness in both
   streams. A neighboring usable value at two times does not establish a
   stable 27-year predictor. Selected-hourly metadata do not advertise a land-mask
   selector, so an independent supported land/support source needs qualification
   if the candidate is described as land-based.
3. Reopen the four-probe gate only under that named prospective source recipe;
   then obtain the two complete UTC days and independently replay interval
   partition, positive-rate integration and four-endpoint soil arithmetic.
   The positive early PRATE probe already permits a nonzero six-hour check;
   the modern dry probe cannot establish rain-event agreement with GEFS.
4. Resolve historical cohort/publication and exact soil-phase/export lineage
   separately, then use the predefined calendar/version checks and cost an
   entire candidate history. Model-level Noah documentation distinguishes total
   from unfrozen moisture ([NCEP Noah guide](https://ftp.emc.ncep.noaa.gov/mmb/gcp/ldas/noahlsm/ver_2.7.1/Noah_LSM_USERGUIDE_2.7.1.htm)), but that alone does not bind a particular CFS GRIB
   export to its source state. No generic physics document replaces that link.

These steps extend source qualification. They do not select statistical
parameters, authorize calibration or change the current article's results.

## Verification and reproducibility

The final frozen regression suite passed **618 tests across 12 files**, with
zero failures, errors or skips, in 210.22 seconds. All 333 frozen Python source
and test files matched their checkout copies before/after qualification. The
suite includes the existing 143-case access reader and 57-case public collector
regressions, native GRIB fixtures, the policy amendment, private submission,
job metadata, source selectors, masked-cell handling, the blocked day gate and
independent daily arithmetic. Synthetic complete-day tests are clearly distinct
from the zero actual complete days.

Actual evidence also includes the two metadata responses, four accepted and
completed subset jobs, six raw files, eight decoded messages, source-bound mask
inspection, blocked two-day preparation and two isolated offline replays.
Independent code/scientific review found no remaining material issue after
the campaign-lock, provenance and response-bound corrections. The earlier
608-test qualification and all executed freezes remain
preserved separately from subsequent defensive improvements.

There were 22 new controlled source attempts and 675,827 charged response bytes
in this continuation. Cumulative inherited capture ends at 58 attempts,
4,964,242 charged bytes and 4,702,098 observed bytes. The inherited conservative
charge remains unchanged. A retains 36 attempts/4,288,415 charged bytes; C uses
15 attempts/672,526 bytes; B uses 7 attempts/3,301 bytes, including the retained
375-byte first refusal. All active and reserved counts are zero. None of
these counts describes a launched daily or full-history campaign.

Preservation checks confirm all six user-owned files, ten previously selected
legacy/reference files, the article revision/clean state, prior capture and
six live GEFS controller/source bindings remain unchanged. The GEFS controller
and child are alive; no CFS job remains queued or running from this stage.

The [machine-readable closeout](cfs_point1_execution_20261208.json) binds the
actual receipts, replay results, test qualification, accounting and preservation
checks. Offline reruns can use the repository's
[metadata replay](../../scripts/replay_gdex_cfs_selectors.py),
[native replay](../../scripts/replay_gdex_cfs_native_probes.py) and
[day gate](../../scripts/prepare_gdex_cfs_daily_gate.py), supplying the named
runtime inputs and a new output path. Native replay requires the recorded
EcCodes environment. Do not rerun a sealed `--execute` stage or overwrite its
original receipt.
