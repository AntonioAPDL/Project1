# Completed historical-input collection: health, interpretation and next plan

December 14, 2026, Pacific. This supersedes the earlier collection ETA and running
status. **All scheduled NLDAS and gauge collection is complete. No collection
job remains to wait for.** The next work is scientific input acceptance and
end-to-end input verification before calibration.

The [dated numerical review](gauge_collection_closeout_20261214.json) is produced
by the [read-only reproduction](gauge_collection_closeout_20261214_reproduce.py).
It retains the exact completion, independent verification, table identities,
per-origin missingness and verification-case counts. The review does not adopt
an observation rule, change any saved value, contact a provider or fit models.

## Health and completed scope

| Item | Complete | Remaining | Evidence |
|---|---:|---:|---|
| Missing NLDAS precipitation/soil prefix | 331/331 months | 0 | Earlier independent completion; two retained boundary months also reused |
| Missing gauge-history collection | 335/335 windows | 0 | All 168 successor windows succeeded |
| Original plus successor closeouts | 419/419 independently verified | 0 | Includes the correctly recorded original HTTP-429 failure; 335 distinct successful gauge windows are verified |
| GEFS collection | Previously completed | 0 scheduled retrievals | Existing native qualification and held historical-day decision preserved |
| Weather/gauge origin views | 51/51 candidate views | 0 missing query dates | Final shared catalog; not complete scientific hydrological bundles |
| Active collector / monitor | Both closed | 0 active jobs | Exact process witnesses; both stderr files empty |
| Scientifically accepted complete model bundles | 0/51 | Acceptance review | No source, quality or fitting permission silently promoted |
| Calibration / full-data replacement fits | 0 launched | Later stage | Current article/reference fits unchanged |

The final gauge request completed at approximately **17:23:55 PST**. The
controller published the shared export and candidate assessment at
**17:25:02 PST**. The separate independent final receipt was written at
**17:26:11 PST**. This is the actual completion time, within the prior
17:20–17:45 estimate. There is no remaining download ETA.

The successor made exactly 168 requests, with zero new uncertain body/header
charges or new held units. Combined original-plus-successor costs remain
1,329 attempts, 496,064,297 accounted body bytes and 1,231,096 header bytes.
The earlier failed request's conservative 4 MiB uncertain body charge remains
included. Earlier retained-capture spending remains separately recorded.

Both final completion receipts passed. A fresh offline replay during this
health review again verified all 419 closeouts against saved native/derived
data. Rebuilding the boundary candidate reproduced its exact saved CSV hash,
all completeness decisions and independent numerical comparisons. GEFS uses
its existing completed native qualification; it was not downloaded again.

The last heartbeat can still describe the final replay phase. For terminal
status use `completion.json`, `independent.final.json` and process witnesses,
not that earlier heartbeat alone.

## What the complete outputs show

The shared weather table has **10,951 consecutive dates**, January 1, 1993
through December 25, 2022. The gauge table has **10,979 queried dates**, January
1, 1993 through January 22, 2023, including the latest verification horizon.
There are no duplicate or missing calendar dates in either table and no
conflicting captured adjacent gauge boundary values. All 51 candidate views
have zero missing query days for weather and gauge history.

Finite/nonnegative physical values and physical-to-log(1+x) consistency passed.
Weather ranges are 0–155.654 mm/day for precipitation and 0.047–0.33275 m³/m³
for soil water. Complete strict gauge means range from approximately 0.172 to
215.813 m³/s. These are numerical/physical checks, not forecast calibration
or evidence of predictive skill.

The two shared CSVs total **1,237,747 bytes**. The separate averaging candidate
adds **849,048 bytes**. Large native bodies remain stored once by reference;
there is no need to copy a full history into every origin/model run. Candidate
trees use approximately 75.4 MiB, plus 21.6 MiB of separate control artifacts.
Home has approximately 32.52 GiB free at this review. No disk-pressure failure
or deletion was needed.

## Gauge averaging: important distinction and recommendation

Under the existing rule requiring actual midnight endpoints, **10,660/10,979
days (97.09%)** are numerically complete and **319 are incomplete**. The full
archive adds 47 incomplete dates to the earlier partial 272-date finding;
that earlier count was not a full-history conclusion.

The separately prepared alternative integrates the piecewise-linear
measurement path exactly over UTC days. It allows interpolation only at a day
boundary, with real bracketing observations no more than one hour apart. It
does not extrapolate or bridge an internal gap longer than one hour. It leaves
all already complete strict daily values unchanged.

That candidate makes **177 additional days** numerically complete, yielding
**10,837/10,979 days (98.71%)**, with **142 still incomplete**. All used native
quality signatures on the 177 added days are Approved with no additional
qualifier. This does not reconstruct their historical publication edition or
authorize the final quality rule. Current retained metadata remain preserved.

The remaining gaps are concentrated in older history. The longest consecutive
span is **16 days, March 17–April 1, 1997**; another is 13 days in April 2005.
Before the first 2021 cutoff there are 140 candidate-incomplete dates. There
are 141 before the October 20, 2021 cutoff and 142 after both October 2021
gaps enter the training history. These differences are calendar-based, not a
cutoff-specific attempt to improve model performance.

**Recommendation:** adopt the bounded-boundary integration rule only after
explicitly freezing its physical definition and quality requirements; retain
the remaining absent gauge observations as absent. Keep every daily state,
advance its transition and discount covariance, and omit only the unavailable
gauge likelihood contribution. The shared Gaussian and quantile routes already
support this behavior and passed current bounded checks in the previous stage.
Do not delete dates, compress time, silently impute long gaps or route the data
through an older complete-input adapter.

## Consequences for verification

| Numerical observation rule | Available eight-day origin/lead cases | Available 28-day origin/lead cases |
|---|---:|---:|
| Strict actual-midnight rule | 404/408 | 1,414/1,428 |
| Bounded-boundary candidate | 408/408 | 1,426/1,428 |

Counts refer to numerical availability only; final quality eligibility remains
separate. They include repeated target dates belonging to different forecast
origins, so they are not counts of independent observations.

With the candidate rule, the only absent verification dates are **October
19–20, 2021**, at leads **14–15** for origin **October 5, 2021**. Every eight-day
verification case is numerically complete. Freeze one observation definition
and common case mask before comparing methods. Exclude the same unavailable
cases for every method, report actual denominators, and do not choose the
averaging rule from forecast scores.

## Next-stage plan, without a new fitting launch

1. **Close the collection stage.** Retain both completion receipts, the final
   catalog, independent native replay and original failure record. Use the
   shared compact tables and native references; do not repeat completed
   downloads or copy native history separately for all 51 origins.
2. **Freeze the observation definition.** Decide the bounded UTC integration
   and approval/qualifier rules. Verify native metadata and the retained older
   observations under one declared policy. Preserve strict and candidate
   versions, list the 142 remaining absences if the candidate is adopted, and
   construct one training/verification mask. Current numerical availability
   cannot be treated automatically as final training eligibility.
3. **Finish hydrological correspondence and source evidence.** Incorporate
   Cosgrove's operational dates within their stated scope. Resolve the NWM
   reach for USGS 11160500, retrospective/forecast applicability and all
   per-origin native versions. Check GloFAS spatial correspondence, actual
   issued lead support and UTC daily aggregation, including the final NWM day.
   Resolve historical edition/publication assumptions explicitly and decide
   the previously held GEFS historical-day overlay. Do not substitute a
   different reach, science edition or physical variable merely to pass a
   completeness check. Independent local checks can proceed while replies
   are pending; a reply cannot automatically certify unrelated facts.
4. **Review the weather-history transition.** Confirm fixed spatial support,
   soil depth/definition, units and physical aggregation across the NLDAS–GEFS
   transition. Examine scale/seasonal discontinuities using training data
   and existing evidence. Keep actual issued forecast conditioning and the
   agreed UTC information deadline explicit. Do not force a visually smooth
   join by an unrecorded correction.
5. **Build one reproducible input release.** Once the observation/source
   decisions are explicit, bind all native and table hashes, 51 origin views,
   history/forecast endpoints, observation masks and product-version records.
   Confirm the January 1993 start, the gauge training endpoint T−1, issuance
   deadline, physical-to-log(1+x) order, forecast means and identical inputs
   across all nine models. Keep state dates even when one channel is absent.
   Validate direct-regression/transfer matrices and shared consumers with
   input-only checks and already qualified bounded fixtures; no full fit is
   needed to establish an input map.
6. **Finalize calibration after release acceptance.** Fix the origin roles,
   common scoring cases, candidate specification space and compact outputs.
   Only then select lambda, covariates, discounts and prior controls using
   the declared calibration origins. Full-data replacement fitting of every
   model, including Gaussian variants, still requires the owner's separate
   approval. This health review grants no such approval.

The useful next action is steps 2–5, not waiting for another collector. Their
scientific acceptance date depends on the remaining evidence and decisions;
there is no defensible clock ETA for that acceptance or for unlaunched refits.
The completed collection itself has **zero runs left**.

Reproduce the quick analysis without source requests or fits:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B docs/model_audit/gauge_collection_closeout_20261214_reproduce.py
```

Add `--native` for the complete offline re-derivation (approximately one minute
on this machine). It creates and removes only its own temporary candidate
table. No original observation, source policy, model fit or article is changed.
