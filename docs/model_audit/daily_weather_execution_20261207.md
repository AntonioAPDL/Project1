# Daily weather qualification and readiness execution

Date: 7 December 2026, America/Los_Angeles.
Base revision: 3215f83ca9a078372cac944d132c7121ee4c1968.

The bounded daily source comparison is complete. It qualifies current NLDAS
extraction for four days and all-member native GEFS extraction for two days.
The two October cache comparisons remain provisional. The user requires
recovered original NLDAS editions; no such original was recovered in this
stage. The approved recovery request was sent to NASA GES DISC.

The [reviewed plan](weather_comparison_to_refit_plan_20261207.md) remains the
sequence for later work. Its source, algorithm, statistical and resource gates
prevent these bounded checks from being treated as a completed input release
or fitting campaign.

## Current completion

| Item | Outcome | Scope |
|---|---|---|
| NLDAS capture | 112/112 native subsets; four complete daily quantities | Current archive, exact point, time, masks, units and conversions |
| NLDAS independent review | 4,406 assertions; all files and daily values reproduced | Offline replay under a separate Python environment |
| Fresh GEFS capture | 248/248 object tasks; 496 native fields, all 31 members | Two complete first-target daily paths |
| GEFS independent replay | All 496 fields, 62 member-day rows and two means reproduced; 744 requests reconciled | Exact encoded ranges, native quantities, grid, depth, member and valid-time evidence |
| October reuse | Two reproducible all-member daily calculations | Provisional: native accumulation/grid/version provenance remains incomplete |
| Physical comparison | Four-row table, member records and standalone PNG/PDF | Selected pairs in physical units; no source adjustment or selection |
| Readiness checks | Preservation and bounded comparison complete; later stages blocked | Explicit decisions, scope, code/input identities and named fitting approval |
| Quantile handoff | Seven prepared constituents validated and assembled; 66 assertions pass | Opt-in interface to existing synthesis; no automatic fitting/save hook |
| Historical editions | Original editions required by the user | Recovery unresolved; current conversions not adopted as historical inputs |
| Provider request | Approved request sent to NASA GES DISC at about 20:28 Pacific | A response and recovered-data qualification remain pending |
| New model fits | 0 | No reference replacement or article change |

## Scientific findings

The [physical comparison report](daily_weather_physical_comparison_20261207.md)
contains the exact definitions, values, evidence classes and reproduction
commands. NLDAS precipitation sums 24 previous-hour amounts; soil averages
the four 06/12/18/next-00 UTC snapshots after converting the 0–10 cm water stock.
GEFS uses issue d−2, leads 54/60/66/72, daily quantities within each member,
and then the arithmetic mean over 31 members.

On 2021-01-02, NLDAS precipitation is 7.536600 mm and the GEFS mean is
0.334516 mm. This difference belongs to that day, issue and pair of cells.
GEFS soil values are also lower in these four selected pairs. The small sample
does not identify a stable adjustment or establish seasonal interchangeability.
No hydrological model comparison follows from these weather-only values.

Native GEFS provider, ensemble, interval, surface/depth, valid-time and bitmap
checks are separate from model-version inference and historical publication
evidence. The retained process identifier is not a unique GEFS version code.
Current NLDAS access likewise does not recover the original numerical editions.
The [original-edition review](original_nldas_recovery_20261207.md) records the
official archive evidence and the new owner decision.

## Implementation audit and corrections

The NLDAS collector defaults to a fixed plan and requires an explicit execution
flag and fresh runtime path. It records its source/specification before
authentication, checks every native subset before daily aggregation, stops
on the first unresolved response and preserves cumulative byte accounting.
It neither follows redirects nor logs credentials or private error bodies.

After the completed capture, independent review prompted three future-facing
hardening changes: validate the same specification bytes that are frozen,
require actual Boolean policy flags, and preserve byte charges and final
receipts across read or cleanup interruptions. The additional offline tests
exercise these cases. The original 112-file capture and its executed source
remain immutable; no source data were downloaded again for these changes.

The GEFS collector requires exact HTTP ranges and matching lengths, reads only
the nominated encoded field messages, checks all member/day keys and refuses
complete multifield fallbacks. Every retained range independently decodes as
one complete GRIB message. Its four source files remained unchanged during
the capture. Retained native messages contain global fields; only the
declared point is extracted for analysis.

The [readiness contract and checker](weather_to_refit_readiness_20261207.md)
distinguish eligibility from execution. They preserve the settled 1993 calendar,
clock, target horizon, member count and direct-plus-transfer boundaries.
Qualified source coverage applies to a finite selected input release, rather
than forcing all 51 registered dates to be prepared before a one-origin pilot.
Each future named run must match the exact qualified origin manifest and model
specification, as well as its explicit approval and resource limits.

The [quantile handoff](compact_producer_handoff_20261207.md) orders seven
prepared results independently of worker completion order. It rejects mixed
cohorts, input identities, shapes, scales or incompatible specifications and
preserves diagnostic statuses. The enabled interface reproduces the existing
finalizer's forecasts, quantiles, anchors and random-number state. It does not
remove historical sampling from active drivers or establish storage savings
for a full production run.

## Resource use and monitoring

| Direct source bodies | Bytes |
|---|---:|
| NLDAS daily subsets | 3,974,879 |
| GEFS indexes and selected messages | 48,093,124 |
| This stage | 52,068,003 |
| Previously recorded source stages | 22,231,497 |
| Cumulative known total | 74,299,500 |

These totals exclude authentication, package installation, public browser tools,
GitHub/Gmail tools and HTTP/TLS overhead. The source work stayed within its
separate 6 MB NLDAS and 60 MB GEFS limits and the proposed 75 MB stage allowance.
The offline comparisons and independent replay added no source requests.

The opening workspace check found about 88 GB available on the data filesystem
and no active fitting worker for this study. Unrelated project fits and
preexisting monitors were left untouched. Source receipts were checked during
execution; both collections finished without source failures or retries.
No background continuation or new fitting queue was launched.

## Verification and reproduction

Final focused Python checks use the separate required environments: NLDAS
needs the pinned Earthaccess client and NetCDF decoder; GEFS needs ecCodes.
The first combined attempt used the Earthdata environment without ecCodes.
Its 12 missing-dependency failures remain in the r01 log. The corrected r02
checks pass **175 tests** with zero failures, errors or skips in their appropriate
environments; the receipt records counts and unchanged before/after source
identities. No source-code change or repeat
download was needed to correct that test setup.

The final Python receipt is:

/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/daily_weather_final_checks_20261207_r02/receipt.json

The separate quantile-handoff qualification records five tests and 66
assertions, with zero failures, errors, warnings or skips:

/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_handoff_qualification_20261207_r01/receipt.json

The [evidence index](daily_weather_execution_20261207.json) binds the captures,
independent replays, physical comparison, readiness report and focused checks.
Heavy native files and private sent-message identifiers remain outside git.
The source capture CLIs default to printing plans; do not repeat a capture to
inspect already retained results.

From the integrated main repository, inspect current readiness with:

~~~sh
python3 -B scripts/check_weather_to_refit_readiness.py \
  --runtime-root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime
~~~

Exit 2 is expected while full-history pilot prerequisites are unresolved.
The JSON distinguishes a valid blocked report from invalid evidence; it does
not launch anything. See the linked component reports for focused tests and
fresh-directory reproduction.

## Remaining decisions and work

1. Obtain a provider response and qualify a small recovered-original sample.
   Only then budget a full historical retrieval. No public-path search so far
   establishes that every offline or third-party original has been lost.
2. Agree weather support, historical lead/boundary, UTC gauge quality and
   source-specific availability, and deterministic weather conditioning.
   These four input-policy choices remain unresolved.
3. Build a selected versioned input release and qualify unavailable-observation
   inference across all nine models. Complete the actual fit/projection to
   compact-output connection.
4. Agree the user's selection procedure, effective priors/discounts, numerical
   approximation/support, scores and chronological comparison rules.
5. Approve named full-history timing pilots, use measured costs to choose the
   campaign, calibrate, freeze, assess and review article/reference replacement.

The bounded stage is complete; the full study is not. Production readiness,
fitting approval and reference replacement remain false in the current
register.
