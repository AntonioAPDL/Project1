# Executed NWM and multimodel EMOS comparison

The approved addition is complete for the five existing article origins, with
40 NWM and 40 multimodel eight-day fits. The original Bayesian predictions and
140 GloFAS EMOS fits are preserved. The owner explicitly selected the current
article's NWM preprocessing for comparable inputs; the later UTC input study
remains a separate experiment.

## Evidence and acceptance

| Check | Observed result |
|---|---:|
| Original NWM values reproduced | 280 / 280 |
| Maximum physical-scale parity error | 4.13e-13 cubic metres per second |
| Eligible archived issue/lead feature rows | 8,453 |
| NWM fits and training cases per fit | 40; 198--365 |
| Multimodel fits and training cases per fit | 40; 162--364 |
| Accepted optimizer starts | 520 / 520 |
| Maximum scaled projected gradient | 1.289e-5 (tolerance 0.01) |
| Artificial numerical-boundary solutions | 0 |
| Independently reconstructed training rows | 23,594 / 23,594 |
| Maximum analytic CRPS vs independent CDF-integral error | 1.33e-12 |
| Maximum R vs SciPy predictive-grid difference | 3.74e-13 on log1p scale |
| Portable fitting preflight | 80 eligible fits; 21 role/hash checks; zero fits launched |

One multimodel solution has the valid statistical boundary `d_N=0`; it is not
an artificial safety-boundary failure. All fit inputs retain their original
hashes. Neither evaluation outcomes nor the scale-specific tail findings were
used to change the specified model, fit bounds or selected solution.

The one-worker fit completed in approximately 150 seconds. The compact fit
export is approximately 8.9 MB; it retains daily feature inputs, 80 parameter
vectors, training pairs and numerical diagnostics, five compressed predictive
grid files, score/calibration CSVs and exact execution-source snapshots. Heavy
Bayesian fit objects and the 166.6 MB native archive are not copied into it.

## Results on the shared eight-day cases

Scores pool the same 40 cases (five origins times eight leads). CRPS is smaller
when better; CRPSS uses the ratio of pooled scores to matching climatology.

| Method | log1p quantile-grid CRPS | CRPSS | Central 95% coverage |
|---|---:|---:|---:|
| N-U-T1 | 0.25613 | 0.64881 | 27/40 |
| exAL-M-T1 | 0.29926 | 0.58967 | 29/40 |
| Multimodel EMOS | 0.32718 | 0.55138 | 33/40 |
| GloFAS EMOS | 0.44450 | 0.39052 | 27/40 |
| NWM EMOS | 0.47501 | 0.34869 | 27/40 |
| Raw NWM | 0.66478 | 0.08848 | 12/40 |

Multimodel EMOS reduces pooled transformed-scale CRPS by 26.4% relative to
GloFAS EMOS and 31.1% relative to NWM EMOS. It improves on NWM EMOS at all five
origins and GloFAS EMOS at four. It beats exAL-M-T1 in November 2021, May 2022
and December 2022; exAL-M-T1 remains better in the aggregate by 8.5%.
N-U-T1 remains the lowest pooled eight-day CRPS. The 28-day experiment and
all its original method values are unchanged.

Correction is not uniformly beneficial on every scale. Eight-day exact CRPS
for the retained 2,000-point discharge-scale empirical distributions is
18.98336 for multimodel EMOS and 815.60231 for NWM EMOS, versus 6.63303 for
raw NWM and 7.49362 for exAL-M-T1. Large forecast member variances can exceed
the NWM training range and, through fitted variance slopes, yield broad normal
tails on log1p discharge. Exponentiation strongly amplifies these tails.

An independent fixed-parameter investigation confirms both the arithmetic
and a material finite-grid limitation. For NWM at January 23, 2021, lead 5,
the 2,000-point empirical CRPS is 17,041.89 cubic metres per second, whereas
numerical integration for the continuous transformed-normal distribution gives
24,491.77. Increasing the grid to 20,000 and 200,000 gives 22,005.16 and
23,864.87. These are diagnostic calculations, not replacement article scores.
The article explicitly describes its discharge-scale scores as scores of the
retained representations, with sensitivity to tail resolution. No clipping,
evaluation-dependent retuning or replacement was performed.

Calendar-group summaries separate October--April (four origins, 32 cases) and
May--September (one origin, eight cases). They are descriptive, not evidence
from independent seasonal replication. Lead summaries have five cases per
method and lead. The article-side summaries retain all methods and matched
climatology denominators.

## Reproduction

The canonical runtime is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/emos_nwm_multimodel_20261208_r01`.
The article imports `fits_r01` without overwriting historical bundles and adds
its own checksummed presentation and parent-authority snapshots under
`artifacts/emos_comparison_revision`.

From the article repository, validate all scores, training pairs, preserved
parent evidence and current tables without fitting:

```sh
python3 -B scripts/promote_emos_comparisons.py --check
python3 -B scripts/compact_publication.py --check
python3 -B scripts/publication_package.py --check
```

The portable R replay first validates inputs without launching fits:

```sh
Rscript --vanilla artifacts/emos_comparison_revision/portable_replay/scripts/build_emos_nwm_multimodel.R \
  --replay-bundle artifacts/emos_comparison_revision/source_export --validate-only
```

To repeat only these 80 small EMOS fits, replace `--validate-only` with
`--output-root NEW_EMPTY_OUTPUT`. This command does not fit any Bayesian model.
The source export carries original execution snapshots; the separate portable
replay resolves all roles inside that export and checks every bound hash.
Original absolute retrieval paths are provenance rather than prerequisites.
The original code, preprocessing and decision receipts remain immutable.

NWM extraction can be replayed from the pinned native archive using
`scripts/prepare_emos_nwm_features.py`; its source hash and exact preprocessing
settings are in `nwm_preparation_config__preparation_config.json` and
`nwm_inputs_manifest__manifest.json` inside the portable inputs. The archive is
required only for native re-extraction, not score checks or the EMOS fit replay.

## Publication

The successor authority adds the two methods and keeps every previous method
row. Its parent Gaussian numerical and Monte Carlo checks remain required;
parent text, package and figure snapshots preserve their presentation proofs.
The new appendix table compares all methods' eight-day quantile losses, while
the four-method 28-day table retains its original values. New rows are included
in aggregate, origin, interval, exact-score and discharge-score tables and the
reliability figure. The complete article and integrated appendices are compiled
and reviewed before the normal pull-request merges. The live Overleaf ancestry
check is required immediately before article publication.

Verification commands executed on the final workflow sources:

```sh
python3 -m pytest -q tests/python/test_prepare_emos_nwm_features.py tests/python/test_origin_bundle_nwm.py tests/python/test_origin_bundle_nwm_v20_raw.py
Rscript --vanilla -e 'testthat::test_file("tests/testthat/test_emos_nwm_multimodel.R"); testthat::test_file("tests/testthat/test_comment2_external_baselines.R")'
```

They pass 46 Python tests, 81 new R expectations and 39 existing R expectations.
The full article builds to 34 pages, compared with 31 in the unchanged parent;
all references/citations resolve and labels stabilize. The unchanged Wiley
maketitle diagnostics remain in both builds; visual review confirms the title
page is correctly rendered. Updated result tables and the reliability plot
were inspected at their final printed sizes.
