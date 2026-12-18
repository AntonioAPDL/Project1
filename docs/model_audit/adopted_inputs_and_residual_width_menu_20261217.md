# Adopted input consumer and proposed residual-width menu

December 17, 2026 (Boston date). This closes two specific preparation gaps in
the [current plan](current_calibration_planning.md). The owner approved preparing
the width-based menu; **none of its numerical settings has been selected**.
The [approval record](../../config/residual_width_menu_preparation_approval_20261217.json)
records that distinction. No fitting, parameter selection or article change was
performed. Earlier numerical and source reviews are reused.

## What is now usable

`adopted_study_inputs()` reads the adopted input pointer, verifies its release
identity and reuses the existing Python approval/proposal/source-chain validator.
It then constructs the existing retrospective-history and selected-cell GloFAS
readers. The numerical arrays and their original preparation records are unchanged.

The new interface exposes **47 accepted dates** and retains all 51 catalogue rows.
It refuses the four excluded dates before reading their arrays. Each mapped
variant receives the adopted release identity, planned role, season and source
assumptions. Those fields agree in the common, calibration and legacy input
bindings. Missing or changed adoption context is refused.

This resolves the distinction between an accepted metadata manifest and an actual
consumer that respects its exclusions. It is **still a read-only consumer**, not
permission to fit or a claim that historical publication was reconstructed.
Original preparation flags remain false. The adopted context separately records
the approved source scope without weakening the older readers or numerical guards.

One integration readback used January 23, 2021, with **10,250 daily states from
January 1, 1993**, gauge observations ending at T−1, and all nine model mappings.
It checked the history/features/masks against the prepared arrays, consistent
binding propagation, all four exclusions and a changed-release rejection. It did
not repeat the completed 51-origin extraction campaign or fit any model.

```r
source("R/calibration/adopted_study_inputs.R")
inputs <- adopted_study_inputs("config/current_study_input_release.json", getwd())
x <- inputs$view("2021-01-23")
# Mapping additionally requires explicit direct-regression fixture or agreed controls.
# inputs$map(x, "N-M-T1", direct_settings)
```

## Width definition and finite candidate menu

Use the **conditional residual likelihood interquartile range** on the
log1p-discharge scale as a reference. This is distinct from a predictive interval:
the latter also includes state, parameter and future-evolution uncertainty.
It is also distinct from the IQR of a distribution mixed over the prior.

The proposed reference widths are **0.25, 0.50 and 1.00**. They correspond to
ratios of about 1.28, 1.65 and 2.72 between `1+Q75` and `1+Q25` if the endpoints
lie in the physical discharge domain. They are interpretable, unselected brackets,
not estimates of observation error or evidence of optimal coverage. No future
gauge outcomes or calibration scores informed them. In particular, the quiet-day
change statistic from the earlier component review is not used as residual noise.

Let `IG(a,b)` mean `b/G` for `G ~ Gamma(a, rate=1)` and let `g_a` be that gamma
distribution's median. To give a positive parameter median `m`, set `b=m*g_a`.

| Family/route | Reference parameter median for width w | Proposed concentration | Native controls |
|---|---|---|---|
| Gaussian M | variance `(w/1.3489795)^2` | IG shape 3 | `a_sigma=3`, `b_sigma=b` |
| Gaussian U | same variance median | retain `n0=20`, hence IG shape 10 | `S0=b/10` |
| AL, U and M, probability p | scale `w / IQR(AL(p, sigma=1))` | IG shape 3 | `prior_s=(3,b)` |
| exAL, U and M, probability p | same scale reference **at gamma=0** | IG shape 3 | `prior_s=(3,b)`; separate skewness prior below |

Thus matching digits across families is unnecessary. Gaussian U and M still have
different prior concentrations; the menu does not pretend their priors are equal.
The actual AL unit quantiles are

\[
q_u=\begin{cases}\log(u/p)/(1-p),&u<p,\\
-\log\{(1-u)/(1-p)\}/p,&u\ge p.
\end{cases}
\]

This makes the translation probability-specific. For example, at reference width
0.5, Gaussian M has `(a,b)=(3,0.36737)`, AL at p=.50 has `(3,0.48223)`, and AL at
p=.05 has `(3,0.06085)`. Gaussian U has `n0=20, S0=0.13283`.
The machine table contains 48 explicit rows: three widths, two Gaussian routes,
and seven probabilities for each quantile family. Both multivariate transfer
variants share their family's residual prior definition; that does not equate
their covariance or state evolution priors.

### exAL skewness must remain part of the interpretation

The proposed skewness reference is a t(5) with location zero and scale one,
truncated to the existing probability-specific admissible support. This remains
**a proposal**, independent of sigma in the prior. The structured variational
posterior can nevertheless couple sigma and gamma. No new dependent prior is
silently introduced, and no likelihood or variational update is changed.

The exAL widths above are explicitly gamma-zero references. The script also
computes actual conditional exAL IQRs at the skewness prior's .10/.50/.90 quantiles,
using the existing independent convolution CDF and bounded root finding. These
are sensitivity evaluations, not uncertainty bounds over all gamma values.

| Fitted probability | Conditional width / gamma-zero reference at gamma prior .10 / .50 / .90 |
|---|---|
| .05 | 0.944 / 0.624 / 0.349 |
| .50 | 2.999 / 1.000 / 2.999 |
| .95 | 0.349 / 0.624 / 0.944 |

At p=.50, a width reference of .5 becomes about 1.50 at either displayed outer
skewness value, holding sigma at its prior median. Consequently a common
gamma-zero width is **not common exAL uncertainty**. The full seven-probability
table must accompany review of a candidate's skewness prior. A more elaborate
matching of marginal prior widths is possible, but is unnecessary for this finite,
explicit reference menu and would add another numerical construction before any
fit. Neither this calculation nor the earlier review determines the best prior.

Initial state constructor constants are preserved. Choosing a different Gaussian
U observation-variance prior would still change its **marginal** coefficient-state
prior because that route scales state covariance conditionally by the common
observation variance. That consequence must be recorded in any approved candidate;
the menu has not applied the change to existing fits or defaults.

## Remaining decisions and efficient execution

1. **Agree one complete starting candidate and protocol.** A concrete starting
   proposal is P0, lambda .97, reference width .5, the near-static baseline discount
   profile in the current protocol proposal, `c=1` and `epsilon=365` where applicable.
   Review the family-specific translations above, skewness prior, route-specific
   forecast multipliers, support rule, numerical tolerance and finite first-job
   limits together. These are proposals, not accepted settings. Epsilon is a
   concentration parameter, not a count of independent daily observations.
2. **Approve the first actual-size job.** Use Gaussian M-T1 at the first registered
   calibration origin with history from 1993. It should count toward calibration,
   with compact outputs and measured wall time, memory and storage. The new
   read-only consumer supplies inputs; an explicitly approved production handoff
   and solver integration are still needed. No existing guard should be bypassed.
3. **Keep the search finite.** The three widths are a menu, not authorization for
   a width × lambda × discount × epsilon × predictor grid. Choose which single
   uncertainty contrast matters before using the two finalist slots. Reuse the
   existing six-origin lambda screen, serious AL/exAL confirmation and cached
   pooled/seasonal comparisons. If two structures remain finalists, retain pooled
   uncertainty rather than claiming an unrun seasonal comparison.
4. **Prepare the correct EMOS baseline independently once its source work is
   specified.** It needs reach 17682474 and the new daily/mask conventions; the old
   article comparison remains preserved. This does not delay the initial approved
   Bayesian screen, but must be resolved before the new baseline assessment.
5. **Freeze selection, then assess and review replacement.** Retain the 21/20
   calibration/assessment scope, common verification masks, paired comparisons
   and fixed chronology. Assessment results do not choose priors or seasons.

There is no further generic diagnostic campaign to launch. The completed menu
preparation took seconds on one core; Hummingbird or an idle background monitor
would add no useful work. The next meaningful background activity is the first
explicitly approved fitting job. Reference replacement remains a separate approval.

## Evidence and reproduction

The [current preparation pointer](../../config/current_residual_width_menu.json)
binds the immutable manifest, compact tables, report, resources and execution
receipt. No raw draws or copied input bundles are retained. The accepted worker
used one numerical-library thread, a 600-second wall limit and a 3 GiB address-space
limit. The preceding five-second preparation is retained; its report wording was
clarified to distinguish unused later gauge outcomes from reading a shared archive.

```sh
Rscript --vanilla -e 'testthat::test_file("tests/testthat/test_adopted_study_inputs.R",stop_on_failure=TRUE); testthat::test_file("tests/testthat/test_residual_width_menu.R",stop_on_failure=TRUE)'
python3 -B -m unittest discover -s tests/python -p test_study_input_scope.py -v
python3 -B scripts/adopt_study_input_scope.py --validate-release /absolute/path/to/adopted/release.json
```

To reproduce the component menu and readback, copy the bound manifest to a fresh
runtime directory, verify its code/input identities and run
`scripts/prepare_residual_width_menu.R REPO NEW_RUNTIME` under the recorded limits.
The worker refuses to overwrite an existing results directory. Reuse the finished
tables unless their code, definitions or dependencies change.
