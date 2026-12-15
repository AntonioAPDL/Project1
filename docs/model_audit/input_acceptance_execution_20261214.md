# Completed-input acceptance and common model preparation

December 14, 2026, Pacific. Implements the audited
[acceptance plan](input_acceptance_plan_20261214.md). The numerical release and
all bounded model-input checks have finished. No collector remains active, and
no model has been fitted or calibrated in this stage.

| Work | Result | Remaining |
|---|---|---|
| Completed collections | 331/331 missing NLDAS months; 335/335 missing gauge windows; existing GEFS completion retained | 0 scheduled downloads |
| Full gauge native-quality audit | 362 archives; 1,047,155 captured sample records inspected | Historical publication/numerical vintage remains separate |
| UTC observation release | 10,833/10,979 usable days; 142 numerical absences and four additional quality exclusions | No long-gap imputation |
| Common verification masks | 406/408 eight-day and 1,420/1,428 28-day cases | Eight cases excluded identically across methods |
| Shared origin descriptors | 51/51; shared histories and issued forecasts referenced by SHA-256 | Scientific acceptance remains held |
| Actual-data diagnostic mappings | 918/918: 51 origins × two recipes × nine variants | No statistical fitting claim |
| Policy/calendar/quality tests | 70 passed, including 39 new tests | 0 failed tests |
| Model calibration/replacement fits | 0 launched | Source acceptance, protocol and separate fit approval |

The [machine-readable execution record](input_acceptance_execution_20261214.json)
binds the native analysis, producer code, observation policy, actual R mapping
receipt, protected files and source decisions. The working input release is
[`release.json`](/home/jaguir26/project1_ucsc_phd_input_acceptance_20261214_r01/release.json).
Its status is **numerical preparation complete, scientific source acceptance
held**. It is not an accepted operational experiment.

## Observation definition and new quality finding

The [versioned policy](../../config/input_observation_policy_20261214.json)
integrates a piecewise-linear instantaneous-discharge path over each UTC day
and divides by 86,400 seconds. A missing midnight value can be interpolated
only between actual nonnegative finite observations no more than one hour
apart. No extrapolation or internal gap longer than one hour is allowed.
Convert ft³/s to m³/s before integration, and apply log(1+x) afterward.

Every consumed sample must be Approved with a null, empty-string or empty-array
qualifier. Nonempty qualifier arrays are not silently coerced to good records.
Every date remains on the daily state calendar. An unavailable gauge contributes
no observation on that date. Gauge training ends at T−1; state T and covariates
remain explicitly represented. The old strict table and boundary candidate are
preserved unchanged.

Daily integrals were compared with both the separately retained numerical
candidate and an independent integration of clipped native line segments.
Agreement uses relative tolerance 5×10⁻¹⁴ and absolute tolerance 10⁻¹² m³/s.
The complete quality scan found these additional excluded dates:

| Date | Consumed nonempty native qualifier | Consequence |
|---|---|---|
| 2010-01-20 | 18 ESTIMATED samples | Historical training mask only |
| 2021-12-13 | 38 REVISED samples | Training and two verification cases |
| 2022-11-21 | 10 ESTIMATED samples, including the next midnight endpoint | Training and two verification cases |
| 2022-11-22 | One ESTIMATED sample | Training and two verification cases |

The Approved-and-unflagged policy is conservative. REVISED alone does not imply
that a measurement is poor; that day is excluded because it carries a nonempty
qualifier under the frozen rule. These are current captured metadata, not proof
of which values or flags had been published at a historical origin. Future
relaxation must be explicit, versioned and applied equally to all methods.

The other two missing verification cases are October 19–20, 2021, at leads
14–15 from October 5. They lack sufficient numerical support. Counts are
origin/lead cases, with repeated target dates, not independent observations.

| Existing origin role | Eight-day usable/total | 28-day usable/total |
|---|---:|---:|
| Calibration | 168/168 | 585/588 |
| Separation | 24/24 | 83/84 |
| Assessment | 182/184 | 640/644 |
| Illustration | 32/32 | 112/112 |

These roles preserve the existing classification. Producing a physical input
map for an assessment origin does not select parameters or evaluate its scores.

## Weather support and transition

The shared weather table covers 10,951 consecutive dates, January 1, 1993
through December 25, 2022: 10,130 NLDAS prefix dates and 821 recent GEFS dates.
Precipitation remains a physical daily total in mm; soil is the 0–10 cm water
quantity expressed as a volumetric fraction. NLDAS uses FORA precipitation and
NOAH total layer water divided by 100. GEFS uses APCP and SOILW. Soil is sampled
at 06, 12, 18 and next 00 UTC; precipitation intervals partition the UTC day.
The retained [quantity and point review](nldas_gefs_point_comparison_requirements_20261207.md)
and [provider-supported conversion assessment](nldas_provider_response_assessment_20261210.md)
remain part of the evidence. Format equivalence does not settle historical
science-edition or publication evidence.

NLDAS uses 37.0625° N, 122.0625° W; GEFS uses 37° N, 122° W. Their cells and
land models differ, although the units/depth definitions have been made
explicit. Exact equality of physical support has not been asserted.

Across September 25–26, 2020, soil changes from 0.065525 to approximately
0.054500 m³/m³: −0.011025, or −16.83%. The preceding 90 days contain 0.9094 mm
of rain, compared with 33.2671 mm in the following 90 days. The transition
review also records monthly distributions and ten earlier matching autumn
windows. Neither adjacent windows nor different years identify source bias:
weather, season and year differ, and there is no consumed overlap.

No continuity correction was applied. The
[log(1+x) transition figure](/home/jaguir26/project1_ucsc_phd_input_acceptance_20261214_r01/weather_transition.pdf)
shows the dry late-2020 period in context. Any later cross-source calibration
requires compatible overlapping training data and a declared physical mapping;
it cannot be justified by visual smoothing or forecast scores.

The historical February 6, 2021 GEFS soil fallback remains a **labelled,
unadopted preview**, with its original and candidate references retained.
It does not change any forecast case. This stage has not silently accepted it.

## Reusable preparation and what was checked

Large native bodies, product-history components and ensemble matrices are
stored once. Origin descriptors reference these objects and the shared gauge
and weather tables by SHA-256. Verification values/masks are a separate compact
table. There are no 51 copies of 30-year histories and no saved posterior arrays.

The [diagnostic reader](../../R/calibration/completed_input_diagnostic.R) reads
this candidate by reference and permits actual-data diagnostic views only from
2010 onward. It invokes existing common preparation and named model mappings;
it does not contain an inference engine. The two checked recipes are PPT/SOIL
and their antecedent/interaction extension. They are examples of supported
specifications, not final covariate selections. Precipitation uses an explicit
log(1+x) transformation and historical-only scaling in these checks.

Every one of the 918 maps preserved the daily calendar through T, common raw
responses and masks, common historical/future feature identities, direct
regression, transfer-policy metadata, the recursive univariate quantile
forecast rule, and the eight-day NWM/28-day GloFAS horizons. NWM after day eight
remains absent. No member trajectories were invented for GEFS: the typed
weather route preserves its mean/control composite and conditional numerical
bounds, without claiming weather-forecast uncertainty or individual paths.
The projected first-origin weather values and native-field identities also
matched the retained qualified typed summary.

Five negative controls refused an unknown origin, an impermissible diagnostic
start, a changed observation mask, changed product values and an attempted
conversion of preparation into fitting permission. These input checks do not
demonstrate likelihood accuracy or comparative predictive skill.

The labelled direct-coefficient controls (variance 1 and discount 1−10⁻¹⁰)
only exercise layout. No lambda, discounts, c, epsilon, covariates or priors
were calibrated. Actual diagnostics include held numerical hydrological
candidates solely to verify interfaces. Their numerical masks must not be
mistaken for masks certified by historical publication. Final per-source masks,
including product data at T, still require valid-time and as-of release evidence.

The first isolated-reader attempt lacked an explicit `utils::tail` binding;
the next exposed the private module's dependency-directory requirement. Both
were corrected in the new reader without changing shared model code. The final
full 918-map run passed under the common worker lock with one BLAS thread.
The initial failed log is retained separately from the successful mapping
receipt; a stale log is not the final stage status.

## Scientific decisions before calibration

1. **Resolve NWM spatial correspondence.** The published v2.1.6 crosswalk maps
   gauge 11160500 to reach 17682474; the retained forecast archive is declared
   as 17684066, associated in that crosswalk with gauge 11161000. The owner has
   been asked whether to require a gauge-matched replacement candidate or use
   the latter explicitly as a nearby predictor. No dependent choice was
   implemented. Historical v2.0 applicability remains a separate evidence check.
2. **Keep operational release and registered model labels distinct.** The
   [scoped decision ledger](input_source_decisions_20261214.json) records the
   provider's six v2.0, 32 v2.1 and 13 v2.2 origins alongside the old registered
   six 2.0 and 45 2.1 labels. Cosgrove's v2.2 machine/compiler explanation does
   not establish identical numerical files or reach applicability. The legacy
   numerical manifest's `expected_operational_version` and
   `declared_operational_version` are inherited registration fields; use the
   separate ledger for the provider-supported operational chronology.
3. **Resolve as-of scientific evidence.** Preserve the requirement to reconstruct
   historical publication availability. Complete current archives do not prove
   historical numerical editions, publication delays or per-origin admissible
   training endpoints. Apply evidence to its actual scope for USGS, NLDAS,
   GloFAS and NWM; do not infer unrelated source facts from an operational date.
4. **Dispose of the held weather exception explicitly**, and finish physical
   source acceptance. Keep the unadjusted NLDAS–GEFS history as a documented
   candidate while investigating compatible overlap and representation.
5. **Only then freeze an accepted release and calibration protocol.** Bind the
   approved sources, source-specific as-of masks, origin roles, common scoring
   cases, candidate specifications and compact output contract. Full-data
   replacement fitting for all model families requires the owner's separate
   approval. No such launch occurred here.

There is no collection ETA: all collectors are finished. Scientific acceptance
has no defensible clock ETA while source facts and the spatial decision remain
unresolved. Independent preparation is complete; repeating downloads or these
unchanged mapping checks would not resolve those dependencies.

## Reproduction

Verify the frozen numerical release and all its hash-bound inputs:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/prepare_input_acceptance.py verify
```

The native build is a one-shot operation into the existing fresh candidate root;
it intentionally refuses to overwrite it. The retained strict table, numerical
candidate and complete raw archives remain available for independent replay.

Run the relevant policy, analytic-integration and calendar tests:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest -q tests/python/test_input_acceptance.py tests/python/test_gauge_continuation.py
```

Repeat the input-only R checks into a **new** receipt path (the current receipt
is immutable); the process uses no network or fits:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
flock -n /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/model_consumer_20261208_r01/model_worker.lock \
timeout 240 Rscript --vanilla scripts/check_completed_input_diagnostic.R \
/data/muscat_data/jaguir26/project1_ucsc_phd \
/home/jaguir26/project1_ucsc_phd_input_acceptance_20261214_r01/release.json \
/home/jaguir26/project1_ucsc_phd_input_acceptance_20261214_r01/model_mapping.recheck.json
```

The compact source data, native evidence and existing absolute paths are
required on another machine; hashes allow verification after restoring those
objects. All original article/reference results and six protected user files
were preserved.
