# Preparation for a separately approved quantile replacement

This infrastructure freezes the present evidence and prepares **210 approval-pending records**: six AL/exAL families, five forecast origins and seven probabilities. It runs no model and changes no article result. Every eventual full-data replacement run requires the user's explicit approval for that run. Preparing this inventory, choosing proposed parameters, or passing a bounded synthetic check grants no such approval.

The command has only `prepare`, `verify` and `review-cran` operations. It has no fit, execution, package-installation, deletion, promotion or approval-token option. Every pending record carries `execution_permitted=false`, a null approval identity and a null run command. Outputs must be new external directories; existing files, publication trees, historical run roots and installed package directories are protected.

## Current authority and input contract

[prepare_quantile_replacement.py](../../scripts/prepare_quantile_replacement.py) reuses the existing current-authority reader with `deep=False`. This verifies the active pointer, small proof files, accepted Gaussian campaign, retained-fit metadata and forecast caches; it does not run the article checker or redundantly deserialize/hash all full fits. All fifteen corrected Gaussian rows and thirty current quantile rows remain authoritative. The original Gaussian fits and archive copies remain retained. The [current-authority documentation](current_authority_wiring.md) describes its separate deep verification.

The preparer verifies the pinned existing constructor-equivalence receipt and rechecks its seven shared-input files per family/origin against their hashes. It scans each distinct historical response CSV for its schema, exact daily order and row count. It does not reconstruct numerical model matrices or estimate preprocessing parameters. The existing actual-constructor receipt supplies that separate numerical comparison, at tolerance `1e-12`; the source hashes bind it to the current input bytes. Different historical CSV serializations can therefore be numerically equivalent without being byte-identical.

| Origin | Historical start | Historical end | Daily rows | Forecast interval |
| --- | --- | --- | ---: | --- |
| 20210123 | 1987-05-29 | 2021-01-23 | 12,294 | 2021-01-24–2021-02-20 |
| 20211112 | 1987-05-29 | 2021-11-12 | 12,587 | 2021-11-13–2021-12-10 |
| 20211221 | 1987-05-29 | 2021-12-21 | 12,626 | 2021-12-22–2022-01-18 |
| 20220511 | 1987-05-29 | 2022-05-11 | 12,767 | 2022-05-12–2022-06-08 |
| 20221225 | 1987-05-29 | 2022-12-25 | 12,995 | 2022-12-26–2023-01-22 |

Scanning these dates and hashing these existing inputs is preparation, not a full-history fit. The bounded integrated candidate remains a separate synthetic exercise. Any later use of real data for inexpensive diagnostic fits should retain the previously requested 2010-to-cutoff subset; it is not launched here.

The output captures actual hashes for the active manifest/pointer/proofs, selected model sources, historical resolved configurations and score summaries, copied inputs and selected installed package files. It also retains existing Gaussian fit/archive hashes as **recorded metadata**, explicitly distinguished from fresh full-fit hashing. The package inventory covers `exdqlm`, `expint`, `Rcpp` and `truncnorm`; neither loading nor installing them is needed. Selected source files include the three monoliths, native kernels/samplers, shared input/synthesis code, the structured candidate and new driver/engine/moment hooks. The actual file bytes are recorded even while changes are uncommitted, with a separate selected-source dirty flag and Git commit.

Historical settings are exported through a model-field allowlist. Unrelated environment/settings fields are not copied. Settings and pending proposals remain separate: no historical selection is silently reused as the user's new choice.

## Parameters remain proposals

The versioned [configuration](../../config/quantile_replacement_preparation.json) leaves all proposed values null and their status `pending_user_discussion`. It records fields for:

- the scale–skewness method and the AL scale-factor convention;
- transfer persistence `lambda`, state covariance discounts and forecast discount multipliers;
- the evolution-covariance anchor multiplier `c` and anchor weight `epsilon`;
- feature mode/custom columns, scaling, supplied climate-factor versus possible ordinary-PC1 choice, index selection and estimation window;
- fixed scale/skewness priors and separate initialization choices.
- the existing lagged transfer convention and guarded forecast-covariance map.

The [parameter semantics register](quantile_parameter_semantics.md) defines their route-specific meanings. In particular, transfer persistence is distinct from discounting; prior `c` is distinct from `C.fn(gamma)`; forecast `epsilon` is distinct from numerical jitter; and a PCA-named imported file does not establish an ordinary first principal component. Proposed forecast discount multipliers must be positive, but admissibility of their products with component discounts remains a later route-specific decision. No proposed value is materialized into a fitting configuration by this tool.

The bounded pilot's method identifier is `structured_ig`. Its current opt-in scope is `QUANTILE_FACTOR_SCOPE=synthetic`, with a verified `deterministic_synthetic` manifest and at most 512 historical rows. Conditional scale is IG at zero skewness and GIG otherwise. The preparer records the candidate identity; it does not invoke the pilot or weaken its separate input checks. Legacy remains the existing default. Full-data adoption and the production factor lifecycle/draw/objective gates are separate decisions; see the [structured findings](quantile_structured_findings.md).

## Reproducible preparation commands

Run these from the audit worktree. The external runtime below is deliberately separate from the existing article and fitted runs. `review-cran` requires a previously downloaded official tarball; it verifies the pinned SHA256 and writes a source-only copy without installation.

```bash
python3 scripts/prepare_quantile_replacement.py review-cran \
  --tarball /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/exdqlm_cran_review_20261206_r01/exdqlm_1.1.2.tar.gz \
  --output-dir /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_preparation_20261206_r01/cran_source_review

python3 scripts/prepare_quantile_replacement.py prepare \
  --repo-root /data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/quantile_audit_20261206 \
  --output-dir /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_preparation_20261206_r01/preparation

python3 scripts/prepare_quantile_replacement.py verify \
  --bundle /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_preparation_20261206_r01/preparation
```

These are command specifications, not execution receipts. The supervising runtime records actual execution and return codes. A repeated preparation needs a new output directory. Subsequent edits to protected source/configuration/input files intentionally make an older bundle fail `verify`; prepare a new snapshot after decisions or source changes instead of rewriting the earlier evidence.

The preparation bundle contains:

| File | Purpose |
| --- | --- |
| `preparation_manifest.json` | Authority/source identities, plan-only scope, 210-slot count and generated-file hashes |
| `pending_slots.json`, `pending_slots.csv` | One separately approval-pending record per family/origin/probability |
| `pending_choices.json` | Unselected proposals, kept separate from historical settings |
| `validation_protocol.json` | Pending development origins, grouped candidates, scoring rule and explicit full-history approval boundary |
| `input_metadata.json` | Input hashes, daily history scans and linked constructor comparison |
| `source_identity.json` | Actual selected source hashes, commit and dirty flag |
| `package_identity.json` | Selected installed dependency identities and current byte checks |
| `historical_model_settings.json` | Allowlisted historical settings and configuration identities |
| `protected_files.json` | Fresh hashes used for read-only integrity checks |
| `retained_gaussian_fit_metadata.json` | Existing full-fit/archive identities, with no redundant full-fit read |

`verify` checks exact bundle membership, generated hashes, protected-file hashes and all 210 unique pending slots. It cannot grant approval or execute a run. Any later fitting/replacement supervisor must obtain and record explicit approval for each full-data run through its own separately reviewed execution interface.

The validation protocol leaves origins, profiles, primary score, response scale
and selection rule unchosen. It specifies 2010-based diagnostic histories ending
no later than 25 December 2022, separate final comparison periods, representative
quantiles for screening and all seven probabilities for finalists. The declared
cost is counted by grouped candidate, origin, route and probability; the preparer
does not launch a Cartesian search or a validation study. Any full-history
confirmation requires explicit approval. The completed bounded work and its
retained limitations are in the [preparation report](quantile_preparation_report.md).

## Pinned CRAN comparison

The [official CRAN release](https://cran.r-project.org/package=exdqlm) is `exdqlm 1.1.2`, published `2026-09-16 01:00:02 UTC`. The reviewed [source archive](https://cran.r-project.org/src/contrib/exdqlm_1.1.2.tar.gz) has SHA256 `de2de1021b0160ff13ce8ec3aa09fec47274d95f9737da125a718ffc313a49b9`.

`review-cran` archives that tarball plus an allowlist of ten source files, and writes `source_review.json`. It rejects an unpinned archive, unsafe archive paths/symlinks, unexpected version/date, excessive archive size or changed expected source patterns. Its checks are **static source observations**, not numerical passes or evidence about any historical result.

The release exports density/CDF/quantile/RNG/bound helpers in `R/exal.R` and `src/exAL.cpp`. It also contains a structured scale–skewness block genuinely selected, committed and sampled by the dynamic driver; this is not merely a documentation claim. The package's transfer wrapper delegates to a single-response dynamic model, rather than implementing this article's ragged multisource/member model.

The source comparison preserves the limitations relevant to helper adoption: ordinary-scale density/CDF calculations, the `qexal` log-probability validation order and fixed inversion bracket, the small-positive-`psi` IG switch, floored Bessel calculations, finite-difference log moments, local finite gamma grid and invalid-node removal/renormalization. The strict interior synthesis-knot predicate is also still present. Thus a version upgrade is not asserted to replace the locally tested numerical controls or the synthesis correction. Conversely, CRAN already supplies structured consumer/draw paths that the standalone local candidate initially lacked. The comparison distinguishes shared mathematics, different numerical safeguards and different production integration.

The source-only tests use tiny local archive/file fixtures. They cover refused execution/approval flags, missing/duplicate slot cells, non-daily histories, changed inputs/sources, protected output locations, tampered evidence and known source-risk patterns. They never run R or model fits:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest \
  tests/python/test_quantile_replacement_preparation.py \
  tests/python/test_execute_quantile_preparation_checks.py -q -p no:cacheprovider
```
