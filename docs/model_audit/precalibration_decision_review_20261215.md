# Preparation closeout before calibration decisions

> Current sequence: the [December 17 consolidated plan](current_calibration_planning.md)
> supersedes this earlier navigation and the automatic full real-data diagnostic
> requirement. Source-evidence records below retain their dated scope. Input
> collection and the later targeted numerical campaign are now closed.

> Subsequent implementation: the owner approved a bounded current-archive numerical diagnostic and the structured/exact candidate. See the [diagnostic execution and monitoring record](real_data_diagnostic_execution_20261215.md). The planning choices below remain unadopted; statements about zero real-data diagnostic fits describe the earlier preparation snapshot.

Reviewed December 15, 2026, America/Los_Angeles. This is the current navigation
and decision review. It complements the [completed numerical release](input_completion_execution_20261215.md)
and [completed synthetic qualification](precalibration_qualification_execution_20261215.md).
It changes no source-acceptance policy, mathematical model, article, reference
fit or calibration setting. The [calibration discussion](calibration_recommendation_20261215.md)
contains recommendations only.

## Audit conclusion and revised sequence

Collection is complete for all 51 candidate origins. The 918 input mappings,
45 main synthetic constituent fits, six separate capture-equivalence fits,
nine compact forecasts and 18 masked verification records are completed
evidence. They should be reused. No unfinished collection or qualification
queue needs another overnight launch.

The remaining scientific-source decisions and real-data method qualification
cannot be replaced by more repetitions of those checks. In particular, small
capped synthetic fits do not establish variational convergence, approximation
accuracy, full-history memory cost or predictive calibration.

The revised sequence is therefore:

1. Complete one finite source decision review at the scope below. Use retained
   native evidence, dated public notices and any provider response together.
   Preserve unknown claims; do not label a download failure or unanswered
   inquiry as evidence that a source is invalid. No new blanket collection,
   alternative CFS campaign or duplicate provider request is needed now.
2. When source evidence is sufficient, create a versioned source decision and
   verify the actual accepted-source reader. An original per-hour file or
   checksum is not universally required. A justified cohort-level
   reconstruction can suffice. If the present policy cannot be met, obtain
   an explicit source-specific amendment; do not silently substitute current
   finalized history while claiming exact historical information.
3. Qualify a real-data production route before fitting real data. The new
   compact producer is deliberately a 48-row synthetic worker, and the
   structured scale/skewness method retains its synthetic-only restriction.
   Supporting a real-data pilot requires an explicit new route and tests,
   rather than changing a fixture flag or deleting a guard. Preserve qualified
   mathematical coordinates, requested/effective controls and factor support.
4. After those prerequisites, run a named diagnostic pilot from 2010 through
   one calibration cutoff. Begin with Gaussian M-T1 and exAL M-T1 median, then
   a tail if needed, and cover all nine variants before campaign promotion.
   Use declared diagnostic settings and finite resource limits. Measure
   iterations, factor diagnostics, approximation/numerical failures, runtime,
   peak memory, scratch and compact output. This is method qualification,
   not selection; changes of settings in response to forecast scores belong
   to the later agreed selection experiment.
5. Stop before agreeing calibration choices. The separate discussion sets out
   the proposed design and its costs. No candidate list, ranking objective,
   queue or full replacement fit is activated by this review.

Steps 3–4 can be designed now but cannot be reported as completed. A diagnostic
assumption could permit a limited real-data software check before complete
source acceptance, but it must be stated and approved separately; it would not
qualify the historical information set. No such assumption is adopted here.

## Current input state and finite evidence questions

All rows below have complete numerical support for the candidate recipe. None
is a scientific source-acceptance decision. Eleven profiles distinguish the
variables and historical/forecast roles, even where one provider supplies both.

| Input and role | What is already established | Minimum remaining conclusion |
|---|---|---|
| USGS discharge, training | UTC integration, consumed-sample quality, complete collection and missing-day masks | Which earlier numerical editions were available by the origins; retain the known revised-day exclusion. Verification is a separate role and can use subsequently quality-controlled outcomes. |
| NLDAS precipitation prefix | FORA `Rainf`, fixed point, daily physical totals, 333 months through September 25, 2020; provider-supported format equivalence | Tie the consumed prefix to the pre-2021 numerical cohort and release evidence, accounting for known precipitation corrections. |
| NLDAS soil prefix | Noah `SoilM_0_10cm`, kg/m² divided by 100, fixed sampling operator and the same prefix dates | Establish the corresponding soil-specific cohort/release conclusion; FORA corrections do not automatically describe Noah corrections. |
| Recent GEFS precipitation and soil | 821 dates, fixed land cell, complete native scope, reviewed earlier-issue exception | Review correspondence to the documented public operational stream and selected archive generations. |
| Future GEFS precipitation and soil | All 51 previous-day 00 UTC forecasts, 28 target days; physical-scale composite of provider perturbed mean and control | Resolve the same scoped stream/edition question for consumed future fields. Do not claim individually retained member paths or propagated weather uncertainty. |
| NWM history and forecasts | Reach 17682474 selected by owner; all 51 eight-day matrices and 1,455 historical fill days independently recovered | Version-scoped gauge association; historical retrospective cohorts/releases; distinguish original dissemination from later archive copying or replacement. |
| GloFAS history and forecasts | Retained fixed geographic cell, source versions and all 51 28-day × 51-member forecasts | Qualify physical representativeness and the consumed historical/operational numerical cohorts and dissemination. A web-interface release does not itself imply a numerical discontinuity. |

For each held claim, close with one of: sufficient scoped evidence; a precisely
bounded missing claim; a documented alternative or missing-data treatment for
review; or a source-policy amendment for explicit owner decision. An indefinitely
repeated generic search is not another stage. The next useful review is the
GEFS public-stream correspondence, followed by the independent USGS/NLDAS and
hydrological-product questions. Provider responses may be incorporated as they
arrive; the primary NLDAS recipe does not depend on the alternative NCAR CFS
inquiry.

Acceptance needs the actual product/field and consumed support, physical
interpretation, attribution, numerical-cohort correspondence and a defensible
publication bound. No isolated sample, early object modification time or
manually changed boolean suffices. Conversely, the evidence standard does not
require proof against every hypothetical revision or recovery of an obsolete
model executable.

The fresh scoped mail search found only the already interpreted December 14
Cosgrove reply; no additional substantive reply was found in that search. No
message was sent. A fresh NASA news-page review corroborated the already
recorded precipitation correction; it did not recover the missing historical
cohort certificate. The fresh GEFS-notice web open failed; no new document
content was inferred from that failure. Existing reviewed notice evidence
remains retained in the [public-source review](public_source_evidence_review_20261214.json).
The current [AWS GEFS registry](https://registry.opendata.aws/noaa-gefs/)
corroborates the open-data bucket but still describes 21 members and a 16-day
horizon. Those generic statements do not describe the study's v12 specification
and must not override the dated NWS evidence or native fields. Assess
product/version-specific evidence rather than a generic current catalogue.

## Reconciliation of earlier plans

The [longer calibration plan](calibration_validation_plan.md) retains its
methodological detail and dated history. Its current navigation and several
stale implementation statements were updated during this review:

- Numerical collection is complete, and the selected NWM reach is no longer
  awaiting an owner answer. Earlier ledgers remain frozen historical evidence.
- Weather is stored as a provider mean/control composite, with its qualified
  interpretation; it is not a retained individual-member archive.
- Source-specific missing observations, state T with gauge likelihood through
  T−1, and later NWM absence have bounded qualification. This does not certify
  arbitrary source-latency bridges or historical publication.
- Compact production and missing-verification scoring have bounded synthetic
  evidence. Real-data production, general resynthesis and exact restart are
  separate capabilities and are not certified by those checks.
- Routine real-data diagnostic fits begin in 2010. A 1993-start cost pilot is
  a separate, explicitly approved stage, not an automatic diagnostic launch.

No original evidence or input release is rewritten. The new read-only review
summarizes current facts rather than editing older pinned source dictionaries
whose nested fields describe earlier sample-only scopes.

## Reproduction and completion

Run from the workflow repository:

```sh
python3 -B scripts/check_current_input_preparation.py
python3 -B scripts/check_precalibration_preparation.py
python3 -B scripts/check_precalibration_preparation.py --decision-review
python3 -m pytest -q tests/python/test_precalibration_decision_review.py tests/python/test_precalibration_controller.py
```

The extended review reuses the existing full handoff checks, verifies the
eleven profiles' directly referenced evidence, and calculates the registered
calendar and unlaunched cost scenarios. It makes no network request, source
decision or fit. A changed source disposition or origin design requires a new
review rather than automatic promotion.

The saved execution report is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/precalibration_decision_review_20261215_r01/decision_review.json`.
It binds the current preparation/source references. The report and a compact
receipt are retained outside Git; code and documentation are tracked. There
are **zero remaining collection jobs, zero new solver jobs, and zero selected
calibration configurations**. Scientific acceptance remains **0/51 complete
bundles**. Source-response arrival times have no defensible ETA.

Focused verification passed **26 Python cases**, including source-promotion
refusal, missing/duplicate source profiles, changed origin roles, target
separation and the existing controller recovery checks. The extended live
review verified **29 unique directly referenced source-evidence files** in
addition to the existing complete preparation handoff. The earlier 1,014 R
assertions and solver-parity evidence were verified by their retained receipts;
no mathematical kernel changed and no solver was repeated for this review.
