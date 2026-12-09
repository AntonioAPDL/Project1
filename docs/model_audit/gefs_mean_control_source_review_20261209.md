# GEFS mean plus control: source interpretation and numerical qualification

9 December 2026, America/Los_Angeles. Baseline `707562d9a23c36afdf08797d6e0a1d5711b83631`.
This is the primary-source component of the bounded mean/control investigation.
It makes no native-data request, changes no collector or numerical contract,
adopts no source and fits no model. Existing article/results, member evidence,
the 51 study roles and the original-NLDAS requirement remain preserved.

## Established definitions and unresolved historical mapping

NOAA's [August 16, 2023 GEFS Office Hours slides, slide 25](https://www.noaa.gov/sites/default/files/2023-08/GEFS_Office_Hours_slides.pdf#page=25)
describe 30 equally weighted perturbed forecasts, a separate control, and
`geavg`/`gespr` formed from the perturbed members. Thus the official mean alone
is not the agreed 31-member mean. The
[NCO raw-product inventory](https://www.nco.ncep.noaa.gov/pmb/products/gens/)
advertises the 0.5-degree mean through hour 840 for the 00 UTC cycle; its linked
[example field inventory](https://www.nco.ncep.noaa.gov/pmb/products/gens/geavg.t00z.pgrb2a.0p50.f003.shtml)
contains instantaneous 0–0.1 m SOILW and accumulated APCP. That example is hour
3, not proof of actual historical hour-54–720 availability. These documents
support a candidate definition; neither dates every 2021–2022 numerical
edition or establishes participation in every archived mean.

The [official current NCO source listing](https://www.nco.ncep.noaa.gov/pmb/codes/nwprod/)
currently advertises `gefs.v12.3.24`. Its
[ensemble-statistics program](https://www.nco.ncep.noaa.gov/pmb/codes/nwprod/gefs.v12.3.24/sorc/gefs_ensstat.fd/gefs_ensstat.f90)
counts successfully decoded member fields, permits calculation above a
configured minimum, weights participants equally and writes the actual count
into the derived GRIB template. It changes instantaneous/interval templates
4.1/4.11 to 4.2/4.12 and writes the mean using a separately selected packing
precision. **Mean-file existence alone does not establish complete participation.**
The default `navg_min=10` belongs to that engine; it is not a claim that
operational production ordinarily uses eleven members or that its wrapper has
no stricter check. These are current-code observations, not a certificate of
the executable/configuration deployed in January or October 2021.

Current NOAA source corroboration further separates the selection rules. The
[parameter file](https://www.nco.ncep.noaa.gov/pmb/codes/nwprod/gefs.v12.3.24/parm/gefs_ensstat.parm)
lists the control among skipped statistical inputs. The
[public ensemble-statistics wrapper](https://raw.githubusercontent.com/NOAA-EMC/GEFS/develop/ush/gefs_ensstat.sh)
checks member files and passes its selected inputs and configured threshold to
the engine. The public development branch is mutable. No historical release
tag or candidate-bound 2021 deployment statement was established by this
finite review. Keep that mapping UNKNOWN rather than backdate the current code.

| Claim | Current evidence / remaining requirement |
|---|---|
| `geavg` excludes control | Explicit NOAA product explanation; consistent with current source. |
| Mean/control can represent the 31-member physical mean | Algebraically true for the exact corresponding 30-member mean and control; actual archived values require qualification. |
| Both fields exist at every required historical lead | UNKNOWN until exact inventories/native messages and original-availability evidence qualify them. |
| Every consumed mean has all 30 perturbed inputs | Require encoded participant count 30 and other product checks on every field. A sample cannot certify all origins; exact member identities/production provenance remain separate evidence. |
| Exact 2021 production code and revisions | UNKNOWN; current code and a 2023 explanatory slide do not supply this mapping. |
| Exact agreement with independently decoded member averages | A bounded numerical question; independent packing and arithmetic can produce small differences. |
| Adoption or member-retention change | Not made by this review or by a successful numerical sample. |

## What the numerical comparison must measure

At a fixed physical point, variable and valid endpoint, let
`A30 = sum(x_p01, ..., x_p30) / 30` be the high-precision mean of the retained
decoded perturbed fields, `C` the decoded control and `M` the decoded official
mean. The candidate is `B31 = (30 M + C) / 31`; the current reference is
`A31 = (30 A30 + C) / 31`. With the same C,

`B31 - A31 = (30 / 31) (M - A30)`.

This identity should itself pass an independent arithmetic check. The two
comparisons are related evidence, not independent validation studies. Report
signed and absolute endpoint differences, exact-equality counts and relative
differences only with a defined denominator; dry zero-precipitation cases need
an absolute criterion. Use the existing complete pilot's member/control cache
and its exact issue, grid and extraction recipe, rather than downloading a
new reference ensemble.

For each future mean message require the unweighted-mean derived product,
participant count 30, correct raw product, provider, issue, valid endpoint,
grid/point/bitmap, units, parameter and layer. Instantaneous top-layer soil and
the exact six-hour precipitation accumulation retain different operators.
Do not assert that an aggregate field has an individual perturbation number,
or reuse a member-specific decoder by disabling its identity checks. A count
other than 30, unknown derived type or missing point is a refusal; no adjustment
to the divisor is implied. At historical cutoff T, availability evidence for
the mean is required independently of the control and member issue labels.

The [current EPDF routine](https://www.nco.ncep.noaa.gov/pmb/codes/nwprod/gefs.v12.3.24/sorc/gefs_ensstat.fd/EPDF.f)
normalizes its weights and sums weighted values using default Fortran REAL.
This motivates an explicitly labelled diagnostic replay of weight
normalization and accumulation in binary32, alongside the higher-precision
reference. Actual compiler precision/reassociation and the historical producer
still need their own evidence. A matching replay supports the sampled
arithmetic interpretation; it does not identify the old executable.

## Prespecified tolerance and truthful conclusions

Freeze the tolerance rule before inspecting mean values. Retain
`packingType`, `bitsPerValue`, decimal/binary scale factors, reference value,
available `packingError` and decoder/software versions for the official mean
and comparison fields. ECMWF's [ecCodes comparison guidance](https://confluence.ecmwf.int/spaces/ECC/pages/45747227/grib_compare)
distinguishes exact comparison from packing-error-based comparison; it does not
justify increasing a tolerance until an arbitrary transformation agrees.

Use three separately reported conclusions:

1. **Exact decoded equality:** literal numerical equality of B31 and A31.
   Independent packing can cause this to fail even when the intended arithmetic
   means agree. Do not call a nonzero difference bitwise equivalent.
2. **Compatibility with a declared numerical mechanism:** an a priori
   point-specific error allowance combines the official mean's packing bound
   and the declared arithmetic-roundoff allowance. If historical production
   may have averaged different prepacked inputs, an additional member-input
   quantization term is a different conditional comparison, not a silent
   widening of the first rule. An unsupported packing/precision mechanism
   remains UNKNOWN. Preserve failures and diagnose their source.
3. **Suitability for the intended predictor:** assess raw and derived-feature
   differences on their stated scales. A packing-compatible value is not by
   itself proof that the difference is negligible after standardization,
   interactions or transfer propagation. Such a scientific acceptance decision
   remains separate from algebra and source identity.

A concrete **conditional** roundoff allowance is available for the inspected
equal-weight routine. Suppose nonnegative normal inputs are cast to standard
binary32, the 30 weights are normalized as shown, and products and sums use
ordinary rounding without overflow/underflow or an additional transformation.
Set `u = 2^(-24)`, `g = 29 u / (1 - 29 u)` and

`alpha = max((1+u)^3 (1+g)/(1-g) - 1, 1 - (1-u)^3 (1-g)/(1+g))`.

Then `alpha = 3.6358959115...e-6` bounds the relative arithmetic contribution
for this mechanism. The normalized-weight error includes the accumulated sum
of 30 equal weights; the other factors cover input rounding, division,
multiplication and summation. A corresponding endpoint rule is
`tau30 = E_M + alpha A30`, with an explicitly bounded allowance for
local double-precision comparison arithmetic. Here `E_M` is the supported,
conservative physical packing bound, not necessarily the literal ecCodes
`packingError` key. When that key is unavailable, the frozen candidate uses a
full integer quantization bin plus the physically scaled reference-value error;
it does not assert an unsupported half-bin rounding rule. That bound remains
conditional on quantization within one bin and excludes unbounded prior
processing or unsupported compression. This is a mathematical bound
under the stated mechanism, not a measured pilot result or evidence that the
historical compiler used it. Unknown historical input transformations or
unsupported packing cannot be certified by this formula. Keep such a
conditional compatibility result separate from historical production lineage.

For a valid endpoint tolerance `tau30` on M versus A30, the corresponding
31-member allowance is `(30/31) tau30`, apart from explicitly bounded local
double-precision evaluation error. Daily precipitation sums four endpoint
differences and therefore uses the sum of their absolute allowances; daily
soil averages four endpoints and uses the mean of those allowances. Verify
these independently using a second summation order. The two operations commute
with a common linear member mean only when all endpoints, intervals and masks
match. Nonlinear transformations must follow the physical mean.

A successful finite probe can establish actual fields, metadata, arithmetic
and measured transfer cost for its named issues/leads. It cannot prove every
historical member participated, every origin is available, exact 2021 source
lineage, model predictive accuracy or availability of 31 individual member
paths. Mean plus control cannot recover those paths. Any later source or
retention-policy change therefore needs its own explicit decision and updated
versioned contract. The current index-only campaign and 31-member contract
are unchanged by this source review.

## Provider observation and remaining source gate

A read-only connected Gmail query at **12:33:05–12:33:06 p.m. Pacific** on
December 9 returned three matching messages: NASA's original sent request,
NASA's acknowledgment and NCAR's acknowledgment for DATAHELP-6314. Both
acknowledgment bodies were reviewed at **12:33:39–12:33:40 p.m. Pacific**.
No substantive technical reply was present in those returned results. This is
a bounded query observation, not a guarantee about all mail. No outgoing
message or attachment access occurred.

Only sanitized status, immutable message IDs and observation intervals were
retained under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_mean_control_qualification_20261209_r01/source_review/provider_status.r01.json`
(1,163 bytes; SHA-256
`e3a0e5e5ebb6f971c6d68c7681a9cf963b844f652947ca50c70cf311e249f2ac`).
Private mail bodies, credentials and action links were not saved in that
record. The six historical CFS edition/release cells, exact early soil
ancestry, UTC gauge/product release obligations and original-NLDAS requirement
remain as recorded in the
[source/input decision handoff](weather_input_decision_handoff_20261209.md).
Current numerical access or a mean/control pilot cannot convert those UNKNOWN
gates into PASS.

The primary links above identify consulted documentation and current source,
rather than a hash-pinned historical producer. A later reproducible source
decision should preserve accepted documentary bodies and bind the applicable
cohort before making a production claim. This review adds no native model-data
or weather-archive API request and no source-adoption receipt.
