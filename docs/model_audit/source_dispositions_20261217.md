# Prepared-input source dispositions: finite decision review

December 17, 2026. This reviews the existing 51-origin numerical release; it
does not collect data, alter an acceptance gate or adopt a historical-data
assumption. The bound release remains `4c4370e22767db3df72552b90950fb21f5fb7522e6e244397f01c075cf1d8de7`.
The [current pointer](../../config/current_input_preparation.json) identifies
the release, native readback, scientific-source view and observation masks.

## What is complete

All requested numerical origin views and common input mappings are prepared.
The selected NWM reach is **17682474**, and the original article inputs remain
preserved. Recent weather and future forecasts are distinct roles. This review
uses the primary NLDAS-prefix/GEFS-recent recipe, with no climate PC1. Additional
CFS collection is unnecessary for that recipe. All-model histories are planned
from 1993; numerical development diagnostics use the approved 2010-start subset.

## Gap reconstruction and numerical editions are separate

The existing reconstruction remains unchanged:

* Missing NWM retrospective dates can use previously issued forecasts, usually
  one-day-ahead, with the approved longer-lead exceptions explicitly labelled.
* Recent weather histories use the agreed earlier-issued GEFS forecast proxies;
  those are distinguished from measured weather or a land reanalysis.

These choices specify **which numerical value to use** when constructing a
historical predictor. The edition question asks whether a historical value
downloaded now is the same value available by an earlier issue date. That
question also applies to nonmissing values. Forecast-based gap filling does not
recover an unretrievable earlier edition of every existing NLDAS, gauge or
hydrological retrospective value.

The owner answered “Allow documented retrospective training histories,” then
asked for clarification of this distinction. No input value, accepted-source
manifest or historical-availability claim has been changed during that discussion.
The recommendation remains version-matched histories with documented prior-issued
forecast fills. The additional edition assumption concerns only the scope of
historical-information claims; it is not an instruction to replace those fills.

## Decisions by source, rather than by individual cutoff

| Group and profiles | Existing evidence that can be reused | Disposition under the current strict historical-information policy |
|---|---|---|
| USGS: training discharge | Complete UTC calendar, integration/quality evidence and masks; the known December 13, 2021 revision is excluded | Hold the general numerical-edition claim. A current Approved flag does not recover earlier values. Verification with later quality-controlled observations is a separate role. |
| NLDAS: FORA precipitation prefix | Fixed point/field, daily physical totals and complete prefix; provider-supported GRIB/NetCDF format equivalence; dated forcing-correction notice | Hold the remaining older science-cohort/publication claim. Original-file recovery is closed, and recovering original GRIB files is no longer the acceptance requirement. The owner's approved equivalence criterion still needs a scoped scientific interpretation. |
| NLDAS: Noah soil prefix | Fixed soil layer, conversion from layer water mass to volumetric water and sampled daily operator | Hold the soil-specific cohort/publication claim. A precipitation correction notice does not establish the Noah correction history. |
| GEFS: recent/future precipitation and soil, four profiles | Complete native support, fixed land operator, previous-day 00 UTC future forecasts, physical-scale mean/control composite; pre-study NWS v12 public-product/timing notices; recorded February exception | A scoped archive-to-public-stream inference is a defensible candidate for review. It is not proof of an original retained numerical edition for every field. Record the inference and exceptions explicitly before acceptance; no redownload is indicated. |
| NWM: historical/future products, two profiles | Complete selected-reach forecasts and historical fills, native feature IDs, version chronology and independent readback | Issued numerical versions are documented. Remaining retrospective-cohort/publication and version-scoped gauge association conclusions need explicit disposition. A version label or generic gauge crosswalk cannot certify all editions. |
| GloFAS: historical/future products, two profiles | Complete issued matrices, fixed geographic candidate, registered historical versions, native/time evidence and generation review | Hold blanket historical cohort/publication and physical-representation claims pending a scoped conclusion. Four later archive generations require a copying-versus-replacement interpretation; their dates alone do not establish either. |

The unresolved statuses are specific claims, not evidence that the numerical
values are necessarily wrong. Conversely, complete files and successful model
input maps cannot certify those claims.

One physical issue is separate from editions: the fixed GloFAS cell has retained
native upstream area 98.720064 km², versus approximately 275 km² of gauge-area
context. This does not automatically invalidate it as a hydrological predictor,
but a finalized-history assumption cannot certify gauge-equivalent spatial
support. The remaining finite decision must state its predictor role and support,
or justify a geographically selected replacement. No cell has been changed here.

## Finite alternatives and recommendation

There are two coherent study designs to choose between:

1. **Retain strict reconstruction of historical information.** Accept a cohort
   when existing/provider evidence supports its scientific edition and release
   scope. Where it does not, keep that input/claim held or identify a bounded
   alternative. Production calibration cannot claim this design before its
   required source decisions are resolved. Another generic search or repeated
   collection does not remove the missing evidence.
2. **Adopt an explicitly retrospective training-history assumption for portions
   whose earlier editions cannot be recovered.** Identify the current numerical
   editions, known corrections, exclusions and physical/model-version matching.
   Preserve actual historically issued hydrological/weather forecasts and the
   agreed issue-time rule; do not replace forecasts with realized future data.
   Report that historical training values are reconstructed from the stated
   archives, rather than claiming a fully reproduced real-time information set.

The second design is a practical way to proceed without an indefinite provider
wait **if the owner accepts that narrower historical-information claim**. It
does not retrospectively prove availability of the finalized histories. It also
does not excuse an incompatible river reach, soil quantity, grid representation,
known revised training value or unhandled change of source scale.

The earlier instruction chose historical publication reconstruction. Therefore
this review does not adopt alternative 2 by inference from a general request
to continue. Diagnostic-only use of current archives is already approved and
remains distinct from scientific acceptance or full-data fitting approval.

## Closeout and next action

Collection and numerical preparation are closed. Await a finite owner decision
on the study assumption, then write only the corresponding source-specific
acceptance/assumption records and use the existing accepted-source loader.
Do not flip its status fields manually or repeat all mappings to make them pass.
The covariance candidate and calibration-protocol drafting can proceed while
this decision is pending.

The evidence basis is the [numerical release report](input_completion_execution_20261215.md),
[previous source closeout](source_decision_closeout_execution_20261214.md),
[primary-document review](public_source_evidence_review_20261214.json) and
their bound native/source records. The December 17 provider-mail search is
already recorded in the [current plan](current_calibration_planning.md); no
duplicate request or new search was made for this review.
