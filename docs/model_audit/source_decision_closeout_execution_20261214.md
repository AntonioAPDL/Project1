# Source decisions and preparation handoff

December 14, 2026, Pacific. Implements the
[source-decision closeout plan](source_decision_closeout_plan_20261214.md), after
the completed numerical release in PR #90. All independent work in this stage
is finished. There are no collectors or checks left running. Calibration and
replacement fitting have not started.

The dated [preparation entry point](../../config/completed_input_handoff_20261214.json)
binds the shared numerical release, current scoped source view, candidate
weather exception, revision evidence and accepted-source reader checks. The
[machine-readable execution record](source_decision_closeout_execution_20261214.json)
contains their exact identities. Earlier reports, catalogs and source views
are preserved; the new view supersedes their preparation status without
changing their original evidence.

| Stage | Actual result |
|---|---|
| Completed numerical release | Preserved: 51 origins, common January 1993 source references and observation masks |
| GEFS historical exception choice | Accepted for the candidate recipe, with full source acceptance still separate |
| New USGS metadata probe | Two successful requests; 6,012 response-body bytes; no retries or pagination |
| Station revision explanations | Three site records; one matches the consumed discharge series |
| New dated revision evidence | December 13, 2021 revised July 7, 2022; interval matches 38 native Revised samples |
| Actual accepted-source reader checks | 102/102 expected refusals: 51 origins × two loader versions; zero physical reads |
| Negative source controls | Three passed: operational dates, object dates and manually changed flags cannot replace source decisions |
| Focused Python tests | 29 passed, including transport limits and revision-date interpretation |
| Independent replay | Passed: 25 bound files, 620,966 bytes read, no requests or file writes by the reader |
| New retained runtime evidence | About 79.2 KiB; no copies of large native histories |
| Scientifically accepted complete bundles | 0/51; precise remaining requirements below |

The prior 918 input mappings remain valid evidence for interfaces. They were
not repeated or relabelled as scientific source acceptance. These are input
and source checks, not 102 model fits or evidence of predictive accuracy.

## GEFS exception: one bounded recipe decision is now closed

The ordinary recent-history rule uses the d−2, 00 UTC issue. For target
February 6, 2021, the inspected original parent versions did not establish an
eligible numerical generation. The independently checked February 3, 00 UTC
issue supplies the complete same UTC target day at endpoints 78, 84, 90 and
96 hours, at the same fixed land cell. Select that immediately preceding
complete issue as a labelled candidate-recipe exception.

This is an explicit computational recipe decision within the authorized
preparation work. It uses issue/source evidence, not river observations,
calibration scores or assessment performance. The replacement's daily rain is
zero in both versions; soil changes from 0.24450 to 0.24325 m³/m³. Both
variables' native lineage changes to the chosen issue, even though only soil's
numerical value changes. Fifty later histories consume this date. All 51
forecast views and 1,428 forecast cases are unchanged.

The previously recovered March 4 generations retain the March 6 original
values. There is no reason to apply its unnecessary earlier-issue pilot.
Original catalogs and held overlay files remain unchanged. The numerical
release already contained the February candidate as a labelled preview; this
stage records the choice and updates the existing source view's issue rule.
It does not rewrite daily data.

The candidate now has no unresolved object-date exception after the recovered
March evidence and February issue selection. **That is not equivalent to full
scientific source or publication acceptance.** The source view retains each
unresolved criterion; no profile was promoted to QUALIFIED by this choice.

## New USGS evidence and the adaptation it required

The public revision-explanations endpoint was a useful new lead. The bounded
site query returned three records, for three series IDs, describing the same
event. Only one belongs to the consumed discharge series
`81fdf73e98614040959b5c3b2dcc7423`; they are not three independent revisions.
The [original station query](https://api.waterdata.usgs.gov/ogcapi/v1/collections/time-series-revisions/items?f=json&monitoring_location_id=USGS-11160500&limit=1000)
identifies a July 7, 2022 rating-curve revision affecting December 13, 2021.

The provider's revised interval is **12:30–21:45 UTC on December 13, 2021**.
An independent native check found exactly 38 Approved samples with the Revised
qualifier, with the same first and last timestamps. The frozen daily mask
already excludes that day. Its verification denominators remain 406/408
eight-day cases and 1,420/1,428 28-day cases; no observation policy changed.

The general collection properties describe the **affected observation interval**,
not publication time. The actual returned free-text note adds a distinct
**revision action date**. The analysis was extended to preserve that new fact,
rather than incorrectly treating the API as supplying no date information.
It still does not establish an exact public-release timestamp or timezone, or
recover the previous values. Date-only comparisons retain a conservative
one-day ambiguity on each side rather than inventing a UTC action hour.

Sixteen origins have this day in their potential training history and precede
the documented revision action by a clear margin. The present revised edition
cannot be treated as the pre-revision value for those origins. Our current
policy excludes it for all origins, so this finding creates no new input use
or numerical correction. It supports the existing conservative handling.
Other records and earlier numerical editions remain a separate question.

An empty revision collection would not have certified unchanged data. USGS
[documents](https://doi-usgs.github.io/dataretrieval-python/reference/waterdata.html#dataretrieval.waterdata.get_time_series_revisions)
that older explanations are not necessarily available online. The actual query
has no next-page link; no automatic pagination or further downloads occurred.

## Public-source review and proportionate acceptance criteria

The [primary-document review](public_source_evidence_review_20261214.json)
separates positive public-release facts from unresolved numerical/publication
correspondence. NWS's August 2020
[GEFS v12 notice](https://www.weather.gov/media/notification/pdf2/scn20-75gefs_v12_changes.pdf)
describes the public `atmos/pgrb2ap5` product family, mean/control names and
00 UTC extension to 35 days. Its long-range generation schedule, together with
the [service-timing notice](https://www.weather.gov/media/notification/pdf2/scn20-74model_timing_ncep.pdf),
supports retaining the agreed previous-day forecast cycle. These notices
predate the study; the 2023 cloud-partner notes alone did not supply that fact.

Together with complete pre-deadline object-generation evidence, this is a
concrete basis for reviewing a scoped operational-availability reconstruction.
The notice alone does not prove the release time of every consumed object.
The current strict historical-availability policy was not silently replaced.
An authoritative sufficiently early cohort-level bound can be adequate; exact
deployed binaries, historical archive permission logs and a checksum for
every historical hour are not universal requirements. Resolve the actual
archive/public-stream correspondence or state and review the inference used.

NASA's [NLDAS news](https://ldas.gsfc.nasa.gov/nldas/nldas-news)
also records a pre-2021 FORA precipitation correction in 2018, while its land
simulations were not corrected for that particular forcing error. Such an old
correction need not violate a 2021 information cutoff. It does mean that rain
and soil cannot be assumed to share an identical correction history. This
context does not answer the full older-prefix science-cohort question.
Original-file recovery is already answered; no recovery request was resent.

## Exact state of each input

| Input | Prepared and verified | Remaining before scientific acceptance |
|---|---|---|
| USGS discharge | Complete query calendar, UTC operator, current quality masks; one dated revision now matched to native flags | Historical numerical/publication cohorts beyond this specific revision; original values where an earlier edition is required |
| NLDAS precipitation | 333 prefix months, fixed FORA field/point/UTC total; provider-supported format equivalence | Evidence identifying the older numerical cohort and release bound before the first consuming origin |
| NLDAS soil | Same prefix support, NOAH 0–10 cm total-water conversion and four-endpoint mean | Corresponding soil-specific cohort/correction/publication evidence |
| GEFS recent rain/soil | 821 dates; complete native and timing evidence; February exception now selected for the candidate | Scoped scientific publication/edition review using the documented public stream and bound generations |
| GEFS forecast rain/soil | 51 origins × 28 daily targets; actual prior-day mean/control products; object-date checks complete | Same reviewed source qualification; no invented individual-member paths or weather uncertainty |
| NWM history/forecasts | Version-specific numerical histories; 51 issued 8 × 7 matrices; chronology explicitly separated from archive labels | Owner's reach choice, version-scoped spatial correspondence, archive attribution and historical as-of evidence |
| GloFAS history/forecasts | Registered histories and 51 issued 28 × 51 matrices; existing fixed-cell and UTC evidence retained | Physical representation and numerical/publication cohort decisions, including the existing release-cycle questions |

The successor uses the existing 15-profile source-view schema; the primary
recipe still requires 11 profiles. All 11 now explicitly reflect complete
**numerical** consumed support. All scientific criteria and unaccepted profile
flags remain unchanged. Four CFS alternatives remain separate from the primary
NLDAS recipe; the NCAR CFS reply is not a prerequisite to a qualified NLDAS route.

The latest provider search found no new substantive reply beyond Cosgrove's
already scoped operational chronology. The NLDAS scientific-cohort, USGS
historical-edition and remaining NWM correspondence questions are pending.
No new external message was sent.

## What happens next

1. **Obtain the pending NWM choice.** The recommendation remains a separately
   prepared forecast candidate at gauge-matched reach 17682474. Keeping 17684066
   would require explicitly treating it as a nearby predictor. The generic
   continuation did not answer that scientific choice, so no dependent recovery
   or source replacement was implemented.
2. **Resolve the specified source claims, using evidence at the right scope.**
   A new provider response or identifiable release/cohort record should be
   applied directly to its source and consuming dates. Review the GEFS
   public-stream reconstruction basis. Do not repeat the full archive or model
   mappings to answer a documentary question.
3. **If historical reconstruction cannot be supported, make an explicit protocol
   decision.** Alternatives include a source with recoverable editions or an
   openly stated finalized-history assumption. None is adopted here: the owner
   previously chose historical publication reconstruction. Reducing the number
   of origins does not remove a historical prefix shared by all of them.
4. **Create the accepted origin manifests only after those decisions.** Bind
   source-specific valid times, release masks, geographic selectors, numerical
   editions and common observation cases. Product observations at state T are
   numerical candidates until their actual availability is established. Use the
   existing accepted-source loader and independent native binding checks.
5. **Then finalize calibration and request the separate full-data fit approval.**
   All model families, including Gaussian variants, must use the eventual common
   accepted inputs and agreed specification. No final hyperparameters were
   selected by this work.

There is no download or checking job to wait for now. The next useful work
depends on the NWM choice and the stated source-evidence/protocol decisions.
Provider response times are unknown; another overnight collector would not
resolve them. The article, reference fits and all six protected user files are
unchanged.

## Reproduction

Independent read-only replay, with no producer import, requests or fitting:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B docs/model_audit/source_decision_closeout_20261214_reproduce.py \
/home/jaguir26/project1_ucsc_phd_source_closeout_20261214_r01
```

Focused policy, bounded-transport and revision-date tests use injected responses:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest -q \
tests/python/test_source_decision_closeout.py tests/python/test_usgs_revision_action.py
```

The actual-source guard checker is
[`check_completed_source_gates.R`](../../scripts/check_completed_source_gates.R).
It accepts repository, handoff and a **fresh** receipt path. Use the existing
`model_worker.lock`, one BLAS thread and a 60-second wall bound when replaying it.
Do not rerun the one-shot live metadata capture to verify existing responses;
the independent reader is sufficient. All retained source objects remain
outside Git, with small hash-bound metadata in the repository.
