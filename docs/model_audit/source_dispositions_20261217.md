# Prepared-input source dispositions: finite decision review

December 17, 2026, updated after the owner's implementation instruction. This
reviews the existing 51-origin numerical release and records the explicitly
permitted retrospective training-history assumption. It collects no data and
does not alter a strict acceptance gate. The bound release remains
`4c4370e22767db3df72552b90950fb21f5fb7522e6e244397f01c075cf1d8de7`.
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
asked for clarification of this distinction and instructed implementation.
That permission is now recorded in the
[versioned preparation policy](../../config/retrospective_training_history_policy.json).
It applies to finalized training archives, not to future forecast substitutions.
No input value, accepted-source manifest or historical-availability claim is
changed. Version-matched histories and documented prior-issued forecast fills
are preserved. The additional edition assumption narrows the historical-information
claim; it does not replace those fills or certify their other scientific properties.

## Decisions by source, rather than by individual cutoff

| Group and profiles | Existing evidence that can be reused | Disposition under the selected retrospective-history preparation policy |
|---|---|---|
| USGS: training discharge | Complete UTC calendar, integration/quality evidence and masks; the known December 13, 2021 revision is excluded | Use the current documented training archive under the permitted assumption; preserve exclusions. A current Approved flag does not recover earlier values. Verification remains a separate role. |
| NLDAS: FORA precipitation prefix | Fixed point/field, daily physical totals and complete prefix; provider-supported GRIB/NetCDF format equivalence; dated forcing-correction notice | Permit preparation from the current fixed prefix through September 25, 2020. Do not claim proof of the older scientific edition or publication. Original-file recovery is closed. |
| NLDAS: Noah soil prefix | Fixed soil layer, conversion from layer water mass to volumetric water and sampled daily operator | The same retrospective assumption applies independently to soil. It does not establish a correction history or equivalence to the GEFS soil process. |
| GEFS: recent/future precipitation and soil, four profiles | Complete native support, fixed land operator, previous-day 00 UTC future forecasts, physical-scale mean/control composite; pre-study NWS v12 public-product/timing notices; recorded February exception | A scoped archive-to-public-stream inference is a defensible candidate for review. It is not proof of an original retained numerical edition for every field. Record the inference and exceptions explicitly before acceptance; no redownload is indicated. |
| NWM: historical/future products, two profiles | Complete selected-reach forecasts and historical fills, native feature IDs, version chronology and independent readback | Retrospective archive assumption applies to the historical retrospective portion. Issued forecasts and labelled fills retain their evidence requirements. Version-scoped gauge association remains a separate decision. |
| GloFAS: historical/future products, two profiles | Complete issued matrices, registered historical versions, native/time evidence, generation review and subsequent paired western-cell preparation | Historical retrospective editions may be used under the stated assumption. The selected western cell has a declared coarse-basin-proxy role; exact catchment equality is not inferred. Four later forecast-archive generations retain their evidence/exclusion disposition. |

The unresolved statuses are specific claims, not evidence that the numerical
values are necessarily wrong. Conversely, complete files and successful model
input maps cannot certify those claims.

One physical issue is separate from editions: the fixed GloFAS cell has retained
native upstream area 98.720064 km², versus approximately 275 km² of gauge-area
context. This does not automatically invalidate it as a hydrological predictor,
but a finalized-history assumption cannot certify gauge-equivalent spatial
support. The remaining finite decision must state its predictor role and support,
or justify a geographically selected replacement. That subsequent bounded
[geographic decision](glofas_spatial_decision_20261217.md) selects the western
37.05° N, 122.15° W cell as a coarse basin proxy, with paired historical and
forecast arrays prepared in an explicit overlay. The old cell and release are
preserved. This closes the preparation-location decision without claiming exact
gauge-catchment equality or changing this source view's acceptance flags. The
four later forecast generations retain their separate disposition.

## Selected design and its limit

Two coherent designs were considered:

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

The owner explicitly permitted the second design, which is now implemented for
read-only input preparation. It is a practical way to proceed without an
indefinite wait for unrecoverable historical editions. It
does not retrospectively prove availability of the finalized histories. It also
does not excuse an incompatible river reach, soil quantity, grid representation,
known revised training value or unhandled change of source scale.

This updates the earlier historical-publication reconstruction requirement only
within the named training-history scope. Strict source loaders retain their
original meaning. No claim is relabelled QUALIFIED to make them pass. Scientific
source adoption, the calibration protocol and full-data fitting approval remain
separate from this policy.

## Closeout and next action

Collection is closed. The training-history choice is recorded for all eleven
primary profiles; do not ask for it again. The
[execution record](retrospective_history_preparation_20261217.md) gives the new
1993-start read-only checks. Scientific accepted-bundle count remains zero under
the unchanged strict contract, rather than being misreported as missing data.
The next review concerns finite physical/source-interpretation decisions and the
actual method/protocol scope, not another collection or generic qualification
campaign. New provider evidence can update only affected decisions and runs.

The evidence basis is the [numerical release report](input_completion_execution_20261215.md),
[previous source closeout](source_decision_closeout_execution_20261214.md),
[primary-document review](public_source_evidence_review_20261214.json) and
their bound native/source records. The December 17 provider-mail search is
already recorded in the [current plan](current_calibration_planning.md); no
duplicate request or new search was made for this review.
