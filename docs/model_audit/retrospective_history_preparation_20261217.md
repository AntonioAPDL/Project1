# Retrospective training histories: implemented preparation and next decisions

December 17, 2026. Current sequence:
[calibration planning](current_calibration_planning.md). Machine-readable
[execution identities](retrospective_history_preparation_20261217.json) and
[preparation policy](../../config/retrospective_training_history_policy.json).

## Scope and result

The owner explicitly permitted documented retrospective training histories,
asked whether this replaced the historical forecast gap fills, received the
distinction, and then instructed implementation. We have recorded that permission
for preparation. It changes the historical-edition assumption, not the input
values, existing gap fills or the requirement to use issued future forecasts.
It does not claim that current training values reproduce every earlier published
edition. No repeated permission question or indefinite original-file search is
needed for that particular assumption.

| Work | Result | Practical meaning |
|---|---|---|
| Numerical collection | Existing 51/51 origin views retained | No collection campaign needs to finish. |
| Training-archive policy | Explicit dispositions for 11 primary profiles | Five historical archive profiles may use documented retrospective editions; issued forecasts/proxies retain their separate evidence requirements. |
| New 1993-start reader | Nine views exercised across seven operational-version combinations and two feature recipes | The approved common start can be prepared without treating a full-history view as a 2010 diagnostic. |
| Representative model mapping | Six maps passed | Two feature layouts passed through Gaussian M-T1, AL M-T0 and exAL U-T1 adapters; inherited all-nine adapter evidence is reused. |
| Permission/provenance checks | Nine refusals passed | Invalid policy, missing disposition, altered release, false physical certification, unbound mapped policy and a full-history call through the old diagnostic reader are rejected. |
| Model fitting and acquisition | Zero | No calibration, archive download, article modification or reference replacement occurred. |

The successful checks use the existing physical precipitation/soil values,
log(1+x) discharge transformation, UTC calendar, gauge-quality mask and absence
of the gauge observation at state T. The earliest witness has 10,250 states
and 10,108 observed gauge days; the last has 10,951 states and 10,804 observed
gauge days. Missing-day counts include state T. Weather starts January 1, 1993;
NWM and GloFAS histories remain complete on that calendar. Forecast dimensions
remain NWM 8 × 7 and GloFAS 28 × 51; NWM is structurally absent after day eight.

No solver, density or covariance code changed. The strict source loaders,
existing 2010 diagnostic reader, feature builder and model mapper remain byte
identical to base commit `6946ae9`. The new adapter calls these preparation
components and propagates the policy identity into each returned model binding.
Every returned view/map retains its no-fitting status. The old source view is
preserved; its zero accepted-bundle count describes the strict contract, not
missing numerical inputs or a rejection of the owner's new assumption.

The antecedent-feature witnesses explicitly use `zero_before_start` for lags
before January 1993. This exercises a declared boundary convention; it does not
adopt that recipe or choose the eventual initialization policy. Direct prior
variance and discount values used by the mapper are layout fixtures, not
calibrated settings.

## Final finite plan

1. **Record the permitted history assumption and prepare the actual start.**
   Completed here. Reuse the existing 918-map and native-readback evidence.
   The new work is bounded to the previously unexercised 1993 reader path and
   its explicit policy. Do not repeat this because a document is revised.
2. **Resolve the following scientific interpretation questions together.**
   They concern the same prepared data; they do not justify another broad
   collection or model queue. Recommendations below remain for agreement.
3. **Declare the numerical method that the first calibration batch would use.**
   The conditional IW candidate is derived and has independent synthetic
   evidence, but its current implementation deliberately permits only bounded
   synthetic use. Existing real-data pilot evidence concerns the earlier
   covariance rule. A future scope extension must preserve its checks and
   exercise the changed M route on a named bounded real-history case. Do not
   silently activate the candidate or cite the old pilots as its real-data pass.
   The first intended-size pilot should count as calibration if its exact
   inputs/settings later belong to the agreed candidate register.
4. **Agree the small calibration protocol, then approve its first batch.**
   Retain the current plan's pooled rule plus at most one restrained seasonal
   challenger, Gaussian screening with actual quantile confirmation, common
   proper scores/masks and a chronological assessment. Lambda, covariates,
   discounts, priors, c/epsilon, seasonal rule and budget remain unselected.
   Do not launch the 39 held diagnostics simply to complete an old queue.

| Remaining question | Recommended next decision or smallest useful check | Exit |
|---|---|---|
| GloFAS spatial role | Decide whether the frozen cell is a regional hydrological predictor whose discrepancy is estimated, or whether the scientific claim requires a geographically matched gauge-channel product. Native upstream area is 98.720064 km² versus approximately 275 km² gauge context. Retaining it needs the former explicit interpretation; a matched-product claim requires a bounded static river-map decision before any new extraction. Do not choose a cell from assessment skill. | One declared role/cell for every method, with its support stated; no claim of equal catchments without evidence. |
| Four later GloFAS forecast generations | Current training-history permission does not prove the originals of the January 3, March 4, March 19 and April 3, 2022 forecast archives. Use the retained generation review. If available evidence cannot establish unchanged issued values, propose setting these four origins aside from the first confirmatory study, rather than waiting indefinitely or certifying them from timestamps. This is a proposed exclusion, not a calendar change made here. | Scoped archive interpretation or explicit origin exclusion before freezing the study calendar. |
| NWM version-scoped association | Preserve selected reach 17682474 and all labelled native forecast fills. State that the published v2.1.6 crosswalk establishes its association within that scope; native ID continuity alone does not prove association for every earlier network. Decide whether an explicit fixed-reach interpretation is sufficient, or whether version-specific geography is essential to the scientific claim. | A stated assumption/role for the affected versions, or a finite version restriction; no change to completed recovery without a concrete mismatch. |
| NLDAS/GEFS transition | Both have compatible intended units/depth and distinct land-model/spatial support. Existing before/after summaries do not identify a source bias because season/year change at the seam. Preserve the raw join for preparation. If an adjustment or equality claim is intended, obtain a bounded same-date historical overlap and prespecify its comparison; do not estimate a correction from unrelated before/after windows. | Declare a heterogeneous-source predictor or validate a specified adjustment using permitted historical data before selection. No automatic rescaling. |

The table gives alternatives because the intended scientific claims determine
which additional evidence is necessary. Permission to use finalized training
archives resolves their earlier-edition recovery requirement; it cannot supply
missing physical correspondence or prove a future-forecast archive unchanged.
Further provider replies can update affected records without reopening the
entire preparation. No new external message was sent here.

## Reproduction and retention

The [current preparation pointer](../../config/current_input_preparation.json)
links the immutable numerical release, this policy and the passing receipt.
Run once after a relevant dependency change, using a fresh output path:

```sh
Rscript --vanilla scripts/check_retrospective_input_preparation.R \
  "$PWD" "$PWD/config/retrospective_training_history_policy.json" \
  /absolute/path/to/new_receipt.json
```

The parent output directory must already exist. The command reads prepared
arrays, performs policy/mapping checks and writes only a compact receipt. It
does not fit models. Its recorded run uses one R process and one BLAS/OpenMP
thread; adding cluster workers would add setup cost to this seconds-long check.
No input copies, historical draw arrays or background controller are retained.
The first development attempt exposed only a named-versus-unnamed mask comparison
in the checker; the successful check compares the actual logical values. A
subsequent affected rerun verifies propagation of the policy into model bindings.

The execution JSON records actual runtime, peak resident memory, code/data
identities and the retained earlier receipt. No job remains to monitor from
this stage. The next action is the finite source/method discussion above,
followed by calibration agreement—not waiting for collection or inventing
another qualification campaign.
