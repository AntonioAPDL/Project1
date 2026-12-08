# Recent-history availability: model requirements and choices

Date: 7 December 2026. Scope: read-only theory and implementation audit, followed
by this requirements document. No source recipe was selected, model code changed,
numerical checks run or fits started.

## 1. Keep the calendar, observation availability and weather availability separate

The agreed study origin is issue day **T**, with information available by
**23:59 UTC on T**, 28 targets **T+1 through T+28**, and a common historical start
of **1993-01-01**. A latest available daily gauge observation, a latest available
historical soil value and the state date T need not coincide.

For each origin, record separately:

- the daily interval, time zone, edition and actual availability time for every
  gauge/product/weather source;
- the latest available complete interval for each source, plus any internal
  gaps rather than just an endpoint;
- the weather representation used on each historical, bridging and forecast
  day, including issue times when values are forecast-derived;
- the calendar dates of the latent states and the 28 scored targets.

Availability is assessed against the current origin's information cutoff.
An older historical value need not have been available on its own observation
day, but its consumed edition must have been available by this origin. Current
archive access or a row labelled T does not establish that condition.

If a daily gauge interval is [T 00:00 UTC, T+1 00:00 UTC), its complete T value
cannot have been observed by 23:59 UTC on T: the interval has not ended. A local
calendar day can end at a different UTC time and must be checked explicitly.
The source audit must establish the latest eligible complete gauge interval;
this document does not assume that the current gauge archive has a particular
publication delay. A partial-day average is a different observation and needs
an explicit observation model before it can replace a complete daily value.

**Retain available gauge and product history even when soil or precipitation
history ends earlier.** Do not shorten all series to the slowest weather
source. Do not delete unavailable observation dates and treat the next retained
date as the next one-day transition.

## 2. What the current code actually supports

All nine opt-in issued-input variants currently pass through
[`calibration_issued_load_inputs()`](../../R/calibration/gaussian_inputs.R).
It rejects nonfinite historical gauge, NWM and GloFAS values, including values
that would correctly represent an unavailable observation. The shared
[`input contract`](../../R/calibration/input_contract.R) additionally:

- requires the saved manifest to span 1993-01-01 through T;
- requires complete finite physical precipitation and soil for its historical
  feature rows and exact T+1 through T+28 forecast dates;
- requires historical source identifiers `prism_ppt` and `era5_land_soil`;
- marks `history_end != origin` as `historical_to_origin_bridge_not_qualified`;
- uses one historical endpoint/release declaration, which cannot describe
  several source-specific observation and weather publication schedules.

The feature builder can construct a shorter historical prefix, but an internal
gap between that endpoint and T is not filled. Antecedent features correctly
reject missing required dates. With the simple recipe, merely accepting a
shorter prefix would still omit the missing daily state transitions. Changing
only the readiness flag would therefore be insufficient.

The new previous-day GEFS candidate has its own issue-date and time contract.
It must be introduced through an explicitly versioned input policy; relabelling
it as the old same-issue contract would bypass the distinctions under review.

| Variant | Relevant lower-level behavior | What remains before a recent-history bridge is supported |
|---|---|---|
| N-U-T1 | The conjugate filter always consumes `y_t`, updates the state and increments the variance-factor count. A separate recursive prediction routine exists. | Explicit no-observation evolution or an independently qualified tail-prediction bridge; calendar-aligned loadings, transitions and unchanged variance sufficient statistics on unobserved days |
| N-M-T0 | Exact sequence builders select finite source observations; the time-varying R/C++ smoother supports an empty observation list. | Loader masks, full bridge dates, finite covariates, count/summary/anchor qualification; retain historical transfer until T |
| N-M-T1 | Same finite-observation sequence machinery as N-M-T0. | Same source-specific mask and bridge qualification, retaining transfer throughout |
| AL-U-T1 | Active native historical filter consumes every historical response column; latent updates assume those responses exist. New direct-state prediction is recursive. | Observation-mask support throughout fitting, or a qualified contiguous unobserved tail; preserve the accepted forecast innovation rule |
| exAL-U-T1 | Same historical response assumptions, with additional scale/skewness and latent-factor updates. | Same missing-observation work, including all exAL likelihood, latent, scale/skewness and objective terms |
| AL-M-T0 | Active native historical filter consumes the full gauge/product column. | Source-specific historical masks across state and latent/scale/objective updates; preserve the T/T+1 transfer boundary |
| exAL-M-T0 | Same full-column assumption, with exAL scale/skewness updates. | Same masks and source counts throughout the actual inference path |
| AL-M-T1 | Same full-column assumption; future segments have their existing structural product-availability rules. | Historical masks distinct from structural removal of a future product |
| exAL-M-T1 | Same full-column assumption, with exAL scale/skewness updates. | Same historical-mask and uncertainty qualification, including scale/skewness terms |

These are source-inspection findings, not new runtime qualification results.
The U fitting paths use their gauge history; loading product metadata does not
turn it into an additional historical observation likelihood. A revised common
loader should require only the source likelihoods actually consumed by each
variant while retaining shared source evidence where relevant.
For Gaussian M, the finite-observation path is useful existing machinery, not
proof that the full fitting/export workflow accepts ragged history. Raw NA
values must not be handed to the native smoother: its conversion helpers can
replace nonfinite entries with zero. The sequence builder must first remove
unavailable **observation rows**, retaining the daily state and its transition.

Legacy Gaussian input readers also select finite gauge rows before building
their calendar. Those legacy conveniences must not be reused as an availability
bridge. Likewise, numerical floors in quantile latent updates do not implement
missing observations. For example, a nonfinite residual moment being floored is
not the same operation as omitting its likelihood contribution.

## 3. State propagation is different from gauge imputation

Given the available information and a specified finite weather path, the daily
state remains defined on every date. If no observation is available on a day,
the basic conditional Gaussian prediction is

$$
a_t=G_t m_{t-1},\qquad
R_t=G_t C_{t-1}G_t^\top+W_t,\qquad
m_t=a_t,\quad C_t=R_t.
$$

These equations describe a state factor conditional on its process/scale
quantities. Gaussian U uses its existing covariance divided by the common
variance; there, the corresponding unobserved step leaves the inverse-gamma
parameters, equivalently `n` and `S`, unchanged. An observation-free day is not
an extra residual or degree of freedom. Other state/scale conventions must keep
their own units and parameterization.

If an available product observation exists while the gauge is unavailable,
update with that product's actual likelihood and loading. Omit only the
unavailable source's contribution. If all sources are unavailable, carry out
the prediction alone. Initial-state estimates and scale priors must likewise
use only permitted observed values.

Inserting the model's predicted gauge mean into the observation vector would
perform an extra measurement update, reduce covariance and increase likelihood
counts even though no gauge measurement arrived. That is not a valid substitute
for prediction alone. Sampling a latent missing gauge for a correctly derived
data-augmentation algorithm is a different procedure; it would require its own
derivation and qualification, not a fill-and-fit shortcut.

For a contiguous missing gauge tail, Gaussian U and quantile U can in principle
fit through their last available gauge day, propagate the joint endpoint state
to T without observation updates, and then generate the 28 targets. Existing
recursive prediction kernels are potential building blocks. Their current
loaders, date assumptions, sample traversal and saved-object conventions do not
yet qualify that composition.

For M variants, an earlier last gauge day does not imply that all later product
observations should be discarded. The existing synthesis also conditions its
state factor on available issued future product members. Preserve that joint
conditioning when extending the observation schedule; substituting a one-pass
history-only endpoint forecast would change the fitted synthesis. These product
forecasts are not missing gauge observations being filled.

## 4. Missing weather is a separate modelling choice

Direct features change the observation loading; transfer features change the
state transition. Removing a response likelihood does not provide the missing
precipitation or soil needed for either matrix. At least one of these explicit
weather choices is necessary after source qualification:

| Choice | Consequence | Recommendation at this stage |
|---|---|---|
| Complete deterministic weather path using eligible history plus an explicitly defined recent-period representation, potentially forecast-derived | Keeps the existing conditional linear state model and retains later available gauge/product observations. Inference is conditional on that path; weather uncertainty is not integrated. | Smallest defensible extension if the source/support/availability comparison qualifies the path and the user accepts this conditioning |
| Uncertain weather paths or a joint latent-weather model | Can represent uncertainty in missing recent covariates; requires a specified distribution, temporal dependence, transformation rules and inference/averaging scheme. | A separate scientific extension; not obtained by allowing NA inputs or adding an arbitrary variance term |
| End every series at the oldest complete weather day | Discards otherwise available information and changes state age; may still require a long bridge to T. | Do not adopt as an automatic fallback |

Using external weather scenarios while conditioning on later gauge data also
requires a declared treatment of weather/state dependence. Equal averaging of
separate conditional forecasts and a joint posterior that lets gauge data
update weather scenarios are different procedures. This decision should not be
hidden inside an input fill rule.

With a deterministic path, existing full state covariance and observation noise
still contribute to predictive intervals. They do not additionally represent
uncertainty in the chosen weather path. The law of total variance identifies
the distinction:

$$
\operatorname{Var}(Y\mid\mathcal I_T)=
\operatorname{E}\{\operatorname{Var}(Y\mid X,\mathcal I_T)\mid\mathcal I_T\}
+\operatorname{Var}\{\operatorname{E}(Y\mid X,\mathcal I_T)\mid\mathcal I_T\}.
$$

Evaluation at a single weather mean path is generally not this integral.
Products, antecedent summaries and state evolution make that distinction
relevant even though the state model is linear conditional on the features.

## 5. Minimum extension to qualify after the source choice

1. **Version the input representation.** Retain a full daily calendar through T,
   source-specific observed/available masks, interval and release timestamps,
   actual source editions and explicit weather origins. Include separately
   labelled recent-weather rows rather than changing the meaning of existing
   source identifiers. Keep the previous manifests and reference fits intact.
2. **Build complete features before inference.** State which weather rows are
   historical and which are forecast-derived, how they meet the information
   cutoff, and any correction/support rule. Include every bridging day and all
   antecedent carry-in dates. Freeze scaling dates and feature transformations;
   do not estimate transformations from later verification observations.
3. **Separate calendar length from observation counts.** Add actual observation
   masks to the common loaders and the inference paths. Preserve all permitted
   gauge/product observations and daily transitions. Missing likelihoods add
   no residual, observation-linked latent factor/entropy term or observation
   count. State transitions and state-factor uncertainty remain on every day.
   For AL/exAL, review the state coordinate, latent updates, source
   scale/skewness updates, objective, initialization, diagnostics and sampler
   together; changing the Kalman update alone is insufficient.
4. **Preserve the model boundaries.** Direct effects remain active in all
   variants. Historical transfer remains active through T, including a
   pre-T availability bridge. M-T0 removes transfer starting at T+1; M-T1/U-T1
   retain it. Forecast product availability, NWM's eight-day horizon and the
   day-8/day-9 dimension change remain anchored to T, not the last observed
   gauge date. A temporarily missing historical product is not structural
   deletion of its discrepancy state.
5. **Propagate uncertainty and anchor covariances explicitly.** Apply all daily
   transitions and discount innovations through the bridge with full joint
   covariance, including direct/transfer/base cross terms. Specify the actual
   T endpoint used for forecast covariance priors; do not label an older
   observed endpoint's covariance as `W_T`. Preserve Gaussian U common-scale
   units and the accepted U quantile recursive forecast evolution.
6. **Qualify with small independent checks before real-data runs.** The later
   implementation should verify an isolated missing gauge day, a product-only
   day, an entirely unobserved day, a contiguous tail, unequal source delays,
   weather effects through both mechanisms, source-specific observation counts,
   unchanged variance sufficient statistics where appropriate, and all T/T+1
   and day-8/day-9 boundaries. Check R/native agreement and unchanged complete
   input behavior. Use the already required 2010-based bounded real-data window
   only if a subsequent approved diagnostic needs real observations.
7. **Retain compact evidence.** Save the observation schedule, input and model
   identities, bridge lengths, covariance-anchor date, numerical status and the
   same final 28-day forecast record. Bridge predictions are not additional
   scored targets. No full-history timing pilot, calibration campaign or
   reference replacement is authorized by this document.

## 6. Decisions that need agreement

The next concrete recommendation should present the proposed weather source,
its retained physical support and recent-period rule first. The user then needs
to agree to (a) conditional deterministic weather versus a separate uncertainty
model, and (b) the resulting source-specific observation cutoff/mask policy,
including which complete daily gauge interval is actually available. The
calendar, common start, direct-plus-transfer specification and forecast target
dates are already agreed and need not be reopened.

The recommended minimum is **complete, qualified deterministic features plus
explicit source-specific observation availability and prediction through
unobserved days**. It preserves the current conditional model while using the
observations actually available. It remains a proposal until the source recipe
and conditioning choice are accepted and the new paths are qualified.

## 7. Source-inspection record

The statements above were checked against:

- [`input_contract.R`](../../R/calibration/input_contract.R),
  [`gaussian_inputs.R`](../../R/calibration/gaussian_inputs.R), and
  [`quantile_inputs.R`](../../R/calibration/quantile_inputs.R);
- Gaussian U
  [`filter/prediction functions`](../../R/unified/families/ndlm_univar/02_model_spec.R),
  [`fit construction`](../../R/unified/families/ndlm_univar/03_filter_forecast_fit.R)
  and the corresponding native backend;
- Gaussian M
  [`exact sequence and scale updates`](../../R/unified/families/ndlm_main/08_vb_cavi_exact.R),
  [`time-varying smoother`](../../R/unified/families/ndlm_main/02_model_spec.R),
  [`native smoother`](../../R/unified/families/ndlm_main/ndlm_kalman_backend.cpp),
  and [`state registry`](../../R/unified/families/ndlm_main/07_state_registry.R);
- the active quantile drivers
  [`OptimalModelSLexAL.r`](../../OptimalModelSLexAL.r),
  [`M-T0`](../../DISC_Optimal_Synth_Ranges_W.r),
  [`M-T1`](../../DISC_Optimal_Synth_Ranges_W_transfer_forecast.r),
  their native kernels, and
  [`U direct-state prediction`](../../R/unified/univar_quantile_direct.R);
- the local derivations in
  [`gaussian_theory.tex`](gaussian_theory.tex) and
  [`quantile_theory.tex`](quantile_theory.tex), including observed-source counts,
  common-scale prediction and direct/transfer timing.
