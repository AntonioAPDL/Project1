# Compatibility of historical and forecast weather inputs

Date: 7 December 2026, America/Los_Angeles.

Later timing decision: the user accepted **qualification** of the previous
day's 00 UTC GEFS issue for the same 28 target days and 31-member means.
The [next-stage execution record](calibration_next_stage_execution_20261207.md)
and [archive update](weather_archive_access_update_20261207.md) document the
delayed extended-range production evidence and the candidate's scope.
Historical source alternatives remain unselected; released inputs are preserved.

Subsequent scope update: the user now requests direct regression alongside
transfer effects. The [extension plan](direct_regression_transfer_extension_plan.md)
supersedes this report's recommendation to leave the statistical specification
unchanged. Its source-compatibility findings still apply to both mechanisms;
no weather provider or replacement input recipe has been selected.

## Recommendation and scope

Keep the existing statistical model families, the common 1993 start, and the
issued GEFS precipitation and soil forecast means. Preserve the NWM/GloFAS
discharge version-matching principle. Investigate compatible historical weather
data and, where justified, a small explicit adjustment to the GEFS predictor
representation before considering a replacement forecast provider.

The user is willing to consider alternative resources if they are valid and
scientifically compatible, but is concerned about systematic differences and
material changes to the analysis. This is conditional openness, not selection
of a replacement source. This document is an investigation and recommendation;
it changes no inputs, inference algorithms, results or article text. No new
model fits or bulk input downloads were performed for this review.

There is no evidence yet that a particular replacement has the best predictive
performance or that its numerical effect would be small. The optimal next
decision is a bounded compatibility comparison, rather than an immediate
provider change. The [recovery audit](historical_publication_recovery.md) and
its [receipt](historical_publication_recovery_receipt.json) distinguish saved
files, recoverable historical releases and unresolved availability.

## Which things should match

| Role | Matching requirement | Consequence for this study |
|---|---|---|
| USGS discharge observations | Consistent response definition, daily interval, units and eligible historical information | The gauge is the discharge reference; it need not share an institution with the forecast centers. Its historical availability remains a separate qualification. |
| NWM and GloFAS discharge products | Match the source/model version as closely as possible; also check forcing, assimilation, reach, daily averaging, forecast lead and available retrospective edition | Their historical discrepancies inform the corrections applied to their forecasts. Preserve the existing version-matched construction and its documented limits. |
| Precipitation and soil predictors | Match physical meaning, depth, spatial support, time interval and statistical relationship between historical estimates and issued forecasts | A different provider is possible. Shared institutional ownership alone does not establish comparable values. |

Reforecasts from a stable model are valuable because corrections can be learned
from forecasts with errors resembling those of the operational system.
Changes in model configuration can change those errors. This supports version
matching; it does not establish equivalence of a retrospective simulation and
an operational forecast merely because they share a label. See
[Hamill's reforecast discussion](https://www.ecmwf.int/sites/default/files/elibrary/2011/9753-addressing-model-uncertainty-through-statistical-post-processing-using-reforecasts.pdf).

Using historical observed/analysed weather in a statistical relationship and
substituting weather predictions later is related to the established perfect
prognosis approach. Training on past forecasts instead is related to model
output statistics. These are different training designs, rather than a rule
that all predictors must originate at the discharge forecast institution;
see [Glahn and Lowry (1972)](https://www.weather.gov/media/mdl/Glahn_1972.pdf).
The present correction model is not identical to either classical design.

## What the current code actually combines

The intended historical covariates are PRISM precipitation at the gauge point
and ERA5-Land `swvl1`, averaged over the source's hourly calendar dates.
The former is a fine-grid precipitation analysis; the latter is volumetric
water content in the top 0–7 cm. Future covariates use issued GEFS values at
the fixed 0.5-degree grid point 37.0 N, 122.0 W. GEFS soil is the top 0–10 cm,
with four six-hour right-endpoint samples per day. Precipitation is the sum of
four disjoint six-hour accumulations. Each daily quantity is constructed within
members before taking the arithmetic mean of all 31 members.

These are source/code findings, not a new empirical comparison:

- `scripts/origin_bundle_history.py` records the canonical historical inputs
  and their intended definitions, while preserving limitations on original
  generation provenance.
- `scripts/origin_bundle_gefs.py` pins the forecast cell, native grid,
  accumulation intervals and daily construction.
- `R/calibration/input_contract.R` constructs features and applies scaling
  estimated from the historical prefix.

PRISM dates denote days ending at 12 UTC according to its
[update schedule](https://prism.oregonstate.edu/documents/PRISM_update_schedule.pdf).
The new GEFS targets denote UTC days starting at midnight. Matching date
strings does not align these intervals. ERA5-Land's documented layer definitions
are available in the [ECMWF documentation](https://confluence.ecmwf.int/pages/viewpage.action?pageId=453673214).

There are therefore already differences in depth, grid support, daily
interval and analysis/forecast status. The existing z-scoring places both
paths in the same historical units; it is not an independently estimated
correction between the products. Introducing another source without checking
these differences could make them larger, smaller, or simply different.

## Why the effect need not be small

The active transfer state contains

\[
\zeta_t=\lambda\zeta_{t-1}+x_t^\top\psi_{t-1}+\epsilon_t^\zeta.
\]

The [Gaussian](gaussian_theory.tex) and [quantile](quantile_theory.tex)
derivations identify this previous-coefficient convention. For two future
covariate paths, holding the starting state, coefficient path and innovations
fixed, their transfer difference obeys

\[
\Delta\zeta_{T+h}
=\sum_{j=1}^{h}\lambda^{h-j}
  \Delta x_{T+j}^{\top}\psi_{T+j-1}.
\]

A persistent source-dependent shift can accumulate through the transfer
recursion. With a fixed coefficient and a constant scalar increment, the
multiplier is \((1-\lambda^h)/(1-\lambda)\): at lambda 0.97 it is about 7.21
at day 8 and 19.13 at day 28. This is an algebraic sensitivity illustration in
transfer-state units, not an estimated change in discharge or a new fit.
The actual effect also depends on fitted coefficients, feature scaling and
the inverse response transformation.

Maintaining the same state dimension, likelihood family and VB algorithm
does not maintain the same fitted model when its predictors change. Historical
predictor changes can also affect M-T0: removing transfer in its forecast
window does not remove transfer from its historical fitting. Later common
refits remain necessary after the input definition is fixed and approved.

Do not compensate for an unexplained input discontinuity by tuning lambda,
discount factors or c/epsilon. Those parameters have different roles. Freeze
the source representation before selecting them.

## Candidate routes, in order of investigation

| Route | What it offers | What remains unresolved | Recommendation |
|---|---|---|---|
| GEFS-compatible history/reforecasts and issued GEFS forecasts | Closest direct model-family relationship; both precipitation and shallow soil are represented | Pre-2000 access, historical publication evidence, 2020 continuity, initialization changes, grids, ensemble size and lead-dependent errors | Investigate first as the compatibility ideal; do not assume a complete homogeneous 1993 history exists in the public archive. |
| Eligible long historical reference plus a checked GEFS-to-reference adjustment | Retains long history and the agreed operational forecast source while treating their differences explicitly | Recoverable historical editions, recent missing data, and enough eligible overlap to estimate and check a simple relationship | Preferred practical fallback if its evidence is sufficient. NLDAS-2 Noah is a candidate to audit, not a selected replacement. |
| A different coherent historical/forecast weather system | Could offer a long paired archive | New forecast paths, physical definitions, archive access and skill; the entire weather specification would change | Reserve option, requiring a separate comparison and agreement. |
| Unadjusted splice of historical products or an automatic forecast-provider swap | Easy to assemble | Unexplained changes in physical/statistical meaning | Do not adopt as the default. |

GEFSv12 reforecasts were generated for 1989–2019; the initial conditions differ
between the 1989–1999 and 2000–2019 phases. The dataset paper describes the
full archive on NOAA HPSS and selected Phase-2 variables in public distribution.
It is therefore inaccurate to say that 1993 reforecasts never existed.
[Guan et al. (2022)](https://doi.org/10.1175/MWR-D-21-0245.1)
is the primary configuration/access reference.

The public [AWS storage description](https://noaa-gefs-retrospective.s3.amazonaws.com/Description_of_reforecast_data.pdf)
documents 2000–2019 precipitation and soil fields, five daily members, eleven
weekly members, and changes in output grid/cadence with lead. These are
reforecasts, distinct from actually issued operational forecasts. NOAA documents
[operational GEFS holdings from 2017](https://www.ncei.noaa.gov/products/weather-climate-models/global-ensemble-forecast).
Neither archive alone establishes uniform 1993-to-origin coverage of the
desired predictor. A current check found an empty public
[NCEP reforecast directory](https://ftp.emc.ncep.noaa.gov/GEFSv12/reforecast/);
this does not prove that HPSS, institutional or other archived copies are lost.

NLDAS-2 Noah deserves examination because its long record and top-10-cm
soil definition could be useful. It is not equivalent to GEFS simply because
both use Noah-related land physics. Also, NASA
[reprocessed August 2022–March 2024 values in June 2024](https://ldas.gsfc.nasa.gov/nldas/news/nldas-2-data-re-processed-2022-08-01-2024-03-01).
Recovering its original operational editions is an eligibility condition.
Do not substitute the local NWM v3.0 soil retrospective, generated after the
study origins, solely because it covers older dates.

CFSR/CFSv2 is an example of the reserved coherent-system route: NOAA lists
[reanalysis, reforecast, and operational analysis/forecast holdings](https://www.ncei.noaa.gov/products/weather-climate-models/climate-forecast-system)
covering older years and operational production since 2011. This warrants
consideration only if the narrower GEFS-based options fail. It is not evidence
that its point fields, dates, original editions and 28-day predictions are all
qualified, or that its forecasts would perform better at this site.

## A parsimonious adjustment, if needed

Choose an eligible historical reference and learn how an issued forecast
predictor relates to it, using only paired data available before the relevant
origin. Start with no adjustment as the comparison, followed by a small
seasonal/lead-aware conditional calibration if systematic discrepancies justify
it. Keep the candidate set small; a sophisticated marginal quantile mapping
is not automatically preferable. Hydrologic precedent for forecast
pre-processing with withheld years and lead dependence is provided by
[Monhart et al. (2019)](https://hess.copernicus.org/articles/23/493/2019/).
Its withheld-year design is an example; this study's availability constraints
require chronological eligible training pairs.

There are two distinctions to preserve:

1. A forecast ensemble mean naturally has different variability and wet-day
   frequency from realized precipitation. Under squared-error calibration, an
   ideal mean is \(m=\mathbb E[X\mid\mathcal I]\), and the total-variance
   identity gives \(\operatorname{Var}(X)=\operatorname{Var}(m)+
   \mathbb E[\operatorname{Var}(X\mid\mathcal I)]\). Do not force the mean's
   marginal variance or distribution to equal that of realizations merely to
   make their plots agree. Assess conditional bias and forecast error instead.
2. Soil reference products are themselves model-based estimates. Matching
   their mean and variance does not make them truth or guarantee correct
   temporal behavior. A soil-rescaling study explicitly illustrates the risk
   of forcing useful observations toward a biased model climatology:
   [Gevaert et al. (2018)](https://hess.copernicus.org/articles/22/4605/2018/index.html).

The earliest study origin is particularly restrictive. Operational GEFSv12
began in September 2020, while ERA5-Land had a substantial publication delay.
Their admissible early overlap may be too short for a seasonal adjustment.
Later 2021 pairs cannot be used to repair a forecast representation for January
2021. A longer eligible reforecast/reference archive, a simpler justified
mapping, or another source would be needed. Availability of enough pairs must
be established before choosing a correction method.

Any adjustment should preserve declared physical support, with explicit
behavior for zero precipitation, bounds and extrapolation. It must not
manufacture a depth conversion from a single layer or reassign a 12-hour-shifted
day by changing its date label. Corrections of forecast means must be trained
and applied to means. Correcting members and then averaging is a different
procedure when the correction is nonlinear.

Apply the selected weather representation before constructing antecedent terms,
interactions, transformations and historical standardization. In particular,
\(\mathbb E[PS\mid\mathcal I]\) need not equal
\(\mathbb E[P\mid\mathcal I]\mathbb E[S\mid\mathcal I]\).
The current product-of-means recipe is a defined deterministic feature, not
proof that all uncertainty in precipitation/soil interaction is integrated.
Keeping the current fixed-path inference is possible, but its interpretation
remains conditional on the chosen weather paths.

## The bounded comparison before parameter selection

1. **Eligibility and access:** compare a GEFS-compatible route and a qualified
   long-history-reference route. Inspect 1993–1999, 2000–2019, January–September
   2020 and the post-upgrade operational interval separately. Retain the
   1993 start unless a later scientific decision changes it. A historical
   reforecast produced before a 2021 origin may be eligible even though it was
   not issued in its nominal 1993 weather year. Establish availability at the
   study origin, not at the historical target year.
2. **Small site extraction:** use metadata and existing native caches first,
   then a few calibration-origin point windows (2021-01-23, 2021-06-07,
   2021-10-20) if needed. Propose a 100 MB initial transfer ceiling and two
   retrieval workers for missing native samples; this is a feasibility sample,
   not the final 31-member predictor series or sufficient evidence of tail
   equivalence. Establish late-2022 edition availability from metadata without
   using assessment performance. No hydrological fits are required here.
3. **Compatibility over eligible historical overlap:** compare precipitation
   event timing, conditional amounts/errors and extremes; compare soil levels,
   seasonal variation, persistence, wetting/drying behavior and joint behavior
   with precipitation. Display coverage, bias and uncertainty by source, lead
   and season. A few short point windows establish retrieval feasibility only;
   year-round historical overlap is needed before seasonal adjustments can be
   qualified. Record all original release and later revision constraints.
4. **Prespecified adjustment checks:** compare identity with at most a small
   conditional adjustment on withheld earlier periods, with coefficients and
   reference values eligible at each origin. Fix scientific tolerances before
   checking held-out performance. Lack of a significant difference is not
   evidence of practical equivalence. Do not pool future assessment values to
   estimate a correction used at earlier origins.
5. **Freeze and integrate:** present one source/feature recipe, original and
   adjusted physical values, correction parameters, eligible fitting dates and
   source identities. Preserve raw issued forecasts. Qualify recent missing
   covariate dates and each state transition before using the nine model
   variants. Keep available gauge history rather than deleting it to match an
   older soil endpoint. Publication qualification of USGS and discharge
   products remains necessary independently of the weather choice.
6. **Then select model parameters:** only after this input definition is fixed
   choose lambda, discounts, prior settings and features using the agreed
   calibration origins. Later common full-history fits and any reference
   replacement require the previously specified approval.

An archive route that fails availability, physical-definition or support checks
does not become eligible because a corrected series looks smooth or a fit
predicts well. Conversely, using a different institution is not itself a
reason to reject a physically and statistically justified predictor.

If no soil route qualifies, present a precipitation-only transfer candidate
for agreement rather than insert an unexplained soil series. This would retain
the statistical family while changing its predictor set, and would still
require precipitation and discharge availability to be qualified. It is a
contingency, not a decision to remove soil now.
