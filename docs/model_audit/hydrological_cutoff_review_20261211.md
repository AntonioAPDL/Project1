# Hydrological input figures at all 51 cutoffs

Prepared December 11, 2026, Pacific, from baseline main
`f32f7531da7526a7734928d8b1a26a4c2b5372c2` (PR 64).
This implements the requested graphical inspection of existing discharge data.
Final common-bundle qualification remains pending; this review changes no
source decision, model fit, article or reference result.

The [PDF](../../reports/input_cutoff_review_20261211_r01/hydrological_inputs_all_51_cutoffs_log1p.pdf)
has **52 A4 landscape pages**: a self-contained guide and one page for each of
the 51 registered cutoffs, in order. Each cutoff has separate NWM and GloFAS
panels with common vertical limits. All observations, histories, ensemble
members and ensemble means display **natural log(1 + Q)**, with physical Q in
m³/s. Ensemble means are calculated on the physical scale before transforming.
The plot uses a linear axis of transformed values, not a second logarithmic axis.

## Contents and interpretation

- Observations span T−30 through T+30 inclusive: 61 displayed dates per cutoff.
- Published USGS daily means use Pacific local-day labels and appear gray/dashed.
  They supply complete context; they are not silently substituted for UTC means.
- Reconstructed UTC observations use the adopted primary quality mask. The
  January 1–23, 2021 inspection extension appears as open markers. Missing or
  excluded UTC observations remain gaps.
- Product histories span T−30 through T−1. NWM issued-forecast history fills are
  dashed and distinguished from retrospective simulations. Existing reported
  historical dates are retained, with UTC equivalence still under review.
- NWM forecasts contain seven members through T+8; GloFAS contains 51 through
  T+28. Thin curves show every member; thick curves show the ensemble mean.
  No forecasts are extended to fill the remaining display dates.
- Cutoff lines mark T at 23:59 UTC. Observations on both sides are current
  finalized outcomes; plotting them does not establish their historical availability.

The NWM forecast archive's declared reach attribution is 17684066. The published
study-gauge crosswalk instead identifies 17682474, and complete archive/reach
correspondence remains unresolved. GloFAS retains the fixed 37.05° N, 122.05° W
candidate and its drainage-representativeness qualification. These figures expose
the retained numerical candidates without treating them as an accepted release.
They show hydrological components; they do not establish completion of the
precipitation/soil covariate bundles.

## Actual coverage and verification

| Quantity | Actual coverage |
|---|---:|
| Registered cutoffs | 51: 21 calibration, 3 separation, 23 assessment, 4 illustration |
| Cutoff–date rows | 3,111 |
| Unique observation dates | 762, December 24, 2020–January 24, 2023 |
| Published local-day USGS means | All 61 dates at every cutoff |
| UTC primary-quality dates | 719 unique dates |
| Earlier UTC inspection extension | 23 unique dates |
| UTC dates not retained / incomplete / quality excluded | 10 / 8 / 2 |
| Product historical values | 30 per product at every cutoff |
| NWM forecast member-days | 2,856 = 51 × 8 × 7 |
| GloFAS forecast member-days | 72,828 = 51 × 28 × 51 |

The renderer reads four shared hydrological components rather than reopening
51 full history copies. Actual bounded reads covered **164 CSV/JSON files,
14,682,268 content bytes**, below the 32 MiB aggregate ceiling. Each file is
bounded at 8 MiB and checked for stability; prepared identity references are
verified. No native archive, pickle, feather, RDS or GRIB was opened or decoded.

Actual output retention was **1,769,886 bytes**, below the 10 MiB limit:

| Output | Bytes |
|---|---:|
| PDF | 570,429 |
| [Exact physical values](../../reports/input_cutoff_review_20261211_r01/plotted_physical_values.csv) | 1,141,824 |
| [Coverage by cutoff](../../reports/input_cutoff_review_20261211_r01/coverage_by_cutoff.csv) | 7,170 |
| [Source/output manifest](../../reports/input_cutoff_review_20261211_r01/manifest.json) | 50,463 |

An independent reader checked all date/member scopes, roles, gaps, output hashes
and renderer identity. Eight selected forecast matrices across earliest, driest,
highest-flow and latest cutoffs reproduced **5,936 plotted member values exactly**.
PDF inspection confirmed 52 pages and readable source/scale explanations.
Visual checks covered the cover, earliest cutoff, a summer case and latest cutoff.
Common limits include every displayed ensemble member; no series is clipped to
improve its appearance. Existing model implementations were not retested.

## Reproduction

The [renderer](../../scripts/render_hydrological_cutoff_review.py) requires
Matplotlib 3.9.4 and NumPy 2.0.2 in the actual environment. From the repository,
choose a new output directory with an existing parent:

```sh
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/render_hydrological_cutoff_review.py \
  --repository-root /data/muscat_data/jaguir26/project1_ucsc_phd \
  --output-dir /data/muscat_data/jaguir26/project1_ucsc_phd/reports/input_cutoff_review_NEW
```

The actual run had a 240-second external wall limit, 180 CPU seconds, 1.5 GiB
address-space limit and 16 MiB per-file limit. An audit hook prohibited network,
credential access and the native/archive formats listed above. Font discovery
used temporary local cache storage. The actual input/output identities and
library versions are in the manifest; PDF timestamps and absolute paths may
change on reproduction. Existing artifacts are never overwritten by the renderer.

Generated review files remain under ignored `reports/`; the reusable script and
this record are tracked. The live GEFS collector and all source/adoption gates
remain unchanged. This graphical inspection supplies no permission for fitting.
