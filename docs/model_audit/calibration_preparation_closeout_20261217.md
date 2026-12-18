# Pre-calibration preparation: implementation and next decision

Subsequent update: the owner adopted all four source recommendations. The
[adoption record](study_input_scope_adoption_20261217.md) supersedes this
pre-approval report’s pending-source statements; numeric calibration choices
and fitting approval remain pending.

December 17, 2026. This completes the preparation changes justified by the current
plan. No additional diagnostic campaign, model calibration, full-history fit,
source adoption or manuscript change is made. The
[current staged plan](current_calibration_planning.md) remains the single next-step
plan; the [decision packet](calibration_decision_packet_20261217.md) supplies the
concrete choices, and its [pointer](../../config/current_calibration_decision_packet.json)
binds the revised v2 proposal. Previous packets and diagnostic evidence are kept.

## Audit conclusion and changes

| Item | Finding and resulting action |
|---|---|
| Existing diagnostics | Both returned fits passed their bound report-only closeout; 2/2 complete, 0 active or remaining. Reused without refitting. The older controller's reporting failure is preserved separately. |
| Input scope | 51 numerical views remain prepared. Source assumptions and the four proposed GloFAS exclusions remain unagreed; the proposal preserves all files. No repeated collection. |
| Calendar arithmetic | Derived the proposed 7 wet/13 dry assessment counts and 11-origin, January-18-anchored 30-day sensitivity (495 constituents). The primary 20-origin proposal is 900 constituents. No dates selected from scores. |
| Job ordering | Replaced unconditional exAL-first/all-45-first instructions with actual Gaussian structure screening first when needed, then demanding exAL q.95. Successful first jobs enter their real candidates. |
| Relative improvement | Implemented an explicit reference-based comparison. Existing absolute-tolerance callers keep their behavior. Numerical resolution stays absolute. |
| Seasonal comparison | Implemented cached pooled/seasonal assignments with checked paired records. A seasonal rule must clear the selected pooled fallback. No extra fits and no real ranking. |
| Prior interpretation | Derived transfer gains and dimension-dependent covariance ratios offline. Numeric examples remain unselected; no claim of prior-predictive validation. |
| Background work | Fitting is not launched: the complete source/protocol/prior decisions and explicit full-history approval are absent. A monitor or repeated subset run would not resolve these decisions. |

The update does not claim that all production code is ready for an unapproved
1993 fit. The current conditional-covariance production guard remains intact.
That handoff belongs to the first approved intended-size job and needs focused
consumer checks, not another general diagnostic queue.

## Exact relative and seasonal comparison

`calibration_rank_records(..., relative_reference="candidate_id")` interprets
`practical_tolerance` as a relative improvement fraction against that declared
candidate's mean weighted WIS. With reference score R and candidate score C,
qualification requires `R-C >= practical_tolerance*R` and
`R-C > numerical_tolerance`. The latter is measured in score units. Without
`relative_reference`, the existing absolute tolerance semantics are unchanged.
The reference must be eligible across the declared origins. If it is not, no
relative winner is returned. A zero reference cannot be improved by nonnegative
scores and is retained; its relative ratios are undefined rather than fabricated.
Among qualifying challengers, numerical ties favor the prespecified complexity
rank and then lexical ID. In relative mode, the old `within_tolerance` column is
NA; the returned `relative_comparison` contains the relevant qualification fields.

`calibration_rank_seasonal_rules()` takes an explicit candidate/run index, origin
list, finite rule table, pooled reference, wet months and thresholds. It never
finds records by scanning directories. Its rule table has `rule`, `wet_candidate`,
`dry_candidate`, and `complexity_rank` columns. Each base candidate covers every
declared origin. Producers must retain `effective_config$calibration_structure`
and `$uncertainty_profile` as nonempty lists. Structure is common across origins;
profiles are fixed within each candidate. At a common origin, all effective
configuration outside the uncertainty profile, input references, source revision
and representation kind must match. These checks bind declared effective
settings; they do not independently prove an omitted setting was reported.
The later production handoff must therefore retain the complete settings.

The wrapper reuses the existing forecast/verification integrity readers and
numerical eligibility. Rules are scored on all declared assigned origins with
identical observations, provenance and masks. Origin season labels come only
from the declared calendar months. A pooled rule is selected against the named
pooled reference; seasonal rules are then compared against that selected pooled
fallback with the same relative/absolute threshold semantics. A failed assigned
case makes its rule ineligible; it cannot disappear from its mean. No seasonal
claim or temporal uncertainty follows from the fixture checks. Event/block and
version-conditioned summaries remain part of real calibration analysis.

## Prior review and finite execution still to agree

The revised packet records the following analytical consequences:

* Under the retained immediate-transfer parameterization, unit-coefficient
  constant-input gain is `1/(1-lambda)`: 20, 33.3 and 100 for .95/.97/.99.
  Holding the same coefficient prior across lambda therefore changes the induced
  long-run effect; it is not a numerically equivalent reparameterization.
* For quantile M, `kappa=epsilon+1` and active dimension d give
  `Q/M=kappa/(d+1+kappa)`. At illustrative d=30, epsilon 365 gives 366/397 and
  epsilon 30 gives 1/2. Large mean-anchor weights alone do not imply similar
  state-covariance coordinates. The dimensions in this table are illustrations,
  not inferred production state dimensions or observed independent days.
* Matching numerical inverse-gamma or state-prior parameters across families
  does not match their physical implications. Joint direct/transfer, scale,
  skewness support and 28-day predictive implications remain a bounded prior
  review, using permitted training information and the eventual candidate paths.

Next, finish the source decision and eligible calendar, freeze the scoring and
finite rule menu, settle family-specific prior construction and effective
controls, then approve the first actual-size screening job and finite budget.
Prepare three pre-1993 precipitation carry-in days only if P1 is retained; P0
has no such extra dependency. Keep at most two complete finalists per variant.
Do not infer agreement on examples from this implementation request.

Use the existing controller infrastructure after the handoff is approved. Start
with one or at most two actual-size jobs; measure memory/time/storage before
raising concurrency. Freeze identities, seeds, eligibility and support/quantile
conventions; use finite limits and shared inputs; stop dispatch on resource
problems. No automatic wider grid, changed priors, tolerance relaxation or cold
retry. Hummingbird is optional and requires verified benefit. Report eventual
status/ETA in Boston time. No production ETA is justified before measurement.

## Verification and reproduction

The selection tests cover absolute-call compatibility, fixed-reference relative
thresholds, numerical resolution, zero and failed references, calendar assignment,
cached reuse, matching masks, undeclared control changes, changing physical
structures/profiles, and assessment refusal. Packet tests check the arithmetic,
analytical implications, job order and refusal to promote unperformed work.
Validation completed with **46 selection assertions, 37 verification assertions
and five Python packet tests**, with no failures or warnings. Existing
verification tests check score replay and masks. No solver or density
suite was repeated because those implementations did not change.

```sh
python3 -B scripts/prepare_calibration_decision_packet.py --output /absolute/new/path/packet.json
python3 -B -m unittest discover -s tests/python -p test_calibration_decision_packet.py -v
Rscript --vanilla -e 'testthat::test_file("tests/testthat/test_calibration_selection.R",stop_on_failure=TRUE)'
Rscript --vanilla -e 'testthat::test_file("tests/testthat/test_calibration_verification_scores.R",stop_on_failure=TRUE)'
```

The numerical decision packet remains a non-executable proposal. Generated
artifacts and test logs for this preparation are stored under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/calibration_ready_20261217_r01/`.
No source values, verification outcomes, model fits or article files were modified.

## Statistical basis

The use of finite-quantile WIS follows
[Bracher et al. (2021)](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1008618).
The separation of prior checks, computational validation and predictive assessment
follows the distinctions in
[Bayesian Workflow](https://arxiv.org/abs/2011.01808).
Keeping the rule menu small addresses finite-sample selection uncertainty discussed
by [Cawley and Talbot (2010)](https://jmlr.org/papers/v11/cawley10a.html).
These support the general principles, not the proposed 2% threshold, season
boundaries, job counts or a guarantee of editorial acceptance.
