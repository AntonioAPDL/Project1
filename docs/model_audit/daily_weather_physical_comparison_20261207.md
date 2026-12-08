# Four-day NLDAS–GEFS physical comparison

Date: 7 December 2026, America/Los_Angeles. Baseline: `3215f83`.

Complete daily extraction succeeded for four North American Land Data
Assimilation System (NLDAS) reference days and two Global Ensemble Forecast
System (GEFS) forecast days. Two additional GEFS days were reproduced from
the existing cache and remain **provisional**. No original NLDAS edition was
recovered, no weather recipe was adopted and no hydrological model was fitted.

## Daily values and interpretation

Each GEFS value is the physical-scale arithmetic mean of all 31 members.
Soil values are volumetric fractions for the 0–10 cm layer.

| UTC day | GEFS issue, 00 UTC | NLDAS precipitation (mm) | GEFS precipitation (mm) | NLDAS soil | GEFS soil | GEFS evidence |
|---|---|---:|---:|---:|---:|---|
| 2020-10-03 | 2020-10-01 | 0 | 0 | 0.065000 | 0.050000 | Provisional cache |
| 2020-10-22 | 2020-10-20 | 0 | 0 | 0.065325 | 0.047758 | Provisional cache |
| 2021-01-01 | 2020-12-30 | 0 | 0 | 0.240975 | 0.218250 | Native-qualified daily extraction |
| 2021-01-02 | 2020-12-31 | 7.536600 | 0.334516 | 0.249750 | 0.217121 | Native-qualified daily extraction |

January 2 is the only selected day with nonzero NLDAS precipitation. Its GEFS
ensemble mean is **7.202084 mm lower** than the reference. This establishes a
substantial difference for that particular issue, day and pair of source
cells; it does not establish general forecast skill or hydrological-model
performance. NLDAS is a gridded reference product, not a direct measurement
of precipitation at the GEFS cell.

GEFS soil is lower than NLDAS in all four selected pairs, by approximately
0.01500, 0.01757, 0.02272 and 0.03263. Four selected days cannot identify a
stable correction or establish seasonal equivalence. The January GEFS values
come from **different issues**; their difference must not be interpreted as
the evolution of one forecast trajectory. No correlation, seasonal statistic,
source adjustment or model-selection result is estimated from these pairs.

The [standalone PNG](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/daily_weather_physical_comparison_20261207_r01/plot_r02/daily_weather_comparison.png)
and [PDF](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/daily_weather_physical_comparison_20261207_r01/plot_r02/daily_weather_comparison.pdf)
show the same four pairs. Hollow GEFS markers identify provisional cache
values. Points are not connected across the unequal calendar gaps. Both
panels retain physical units and explicitly name the two source cells.

## Physical definitions and qualification

For target day d, the comparison uses GEFS initialization d−2 at 00 UTC and
leads 54, 60, 66 and 72 hours. Within each member, four disjoint six-hour
APCP amounts form the UTC-day total; the four instantaneous SOILW values
form the declared right-endpoint soil mean. All 31 daily member quantities
then contribute equally to each ensemble mean. This tests the proposed
historical first-target representation; it does not adopt that history rule.

NLDAS FORA `Rainf` supplies 24 previous-hour amounts ending at d 01 UTC
through d+1 00 UTC. Native kg/m² amounts equal mm; there is no 3,600
multiplier. NOAH `SoilM_0_10cm` supplies d 06, 12, 18 and d+1 00 UTC
snapshots. Dividing kg/m² by 100 converts the 0.1 m layer to volumetric
fraction under water density 1,000 kg/m³. Native units, numerical time
bounds, masks and layer definitions were checked before aggregation.

The selected centers remain distinct: **NLDAS 37.0625 N, −122.0625** and
**GEFS 37 N, −122**. No neighboring-cell substitution, interpolation,
area averaging or empirical rescaling was performed. Equal units and layer
depth do not establish identical spatial support or land-model behavior.

The offline analyzer checks the pinned source/review receipts, all 112
NLDAS subset identities and endpoint definitions, all 496 January GEFS
native point records, member completeness, and daily arithmetic. The separate
GEFS native replay reproduces all retained field values and reconciles all
744 requests; the independent NLDAS review records 4,406 assertions.

October reuse additionally requires the original inventory receipt and exact
Parquet hashes, 248 unique field/member/lead records per target, the expected
units, cell, initialization and valid times, and no fallback or extraction
errors. Its copied descriptors still do not establish native accumulation
bounds or full grid/version provenance. Those two means remain unqualified
as native daily forecasts, even though the cached arithmetic is reproducible.

## Editions, storage and reproducibility

Current NLDAS containers have April/June 2021 creation dates in the independent
review. Those dates neither recover the original editions nor prove that the
underlying numerical values changed. Under the owner's requirement to recover
original editions, these present files are **diagnostic references only**.
Archive timestamps for GEFS are also distinguished from proof of first
publication. The original-edition recovery work must be resolved separately
before an input release can be adopted.

All evidence paths below are beneath
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/`:

| Artifact | Relative path | SHA-256 |
|---|---|---|
| Exact four-row table | `daily_weather_physical_comparison_20261207_r01/summary/daily_comparison.csv` | `6aa56019bc1e285dd3bdf5e9548b579cda58dba66911ccbe17b6123891010719` |
| 124 member-day rows | `daily_weather_physical_comparison_20261207_r01/summary/daily_gefs_members.csv` | `05a9548fff5b1b4fbe286d8c9e680322888650244ced48d3f7a73781e876f668` |
| Cache extraction receipt | `daily_weather_physical_comparison_20261207_r01/cache/receipt.json` | `53475ee879e9f893c939f66d04c25cc7f175fb95385cdcb2ddddcfa2706d8803` |
| Numerical comparison receipt | `daily_weather_physical_comparison_20261207_r01/summary/receipt.json` | `bfa682e0607553b8a736a8ae4fa9413d18be22536a6ca660cefe65eb095645eb` |
| Final plot receipt | `daily_weather_physical_comparison_20261207_r01/plot_r02/receipt.json` | `7eb42ba97195ac2bf361f66e011f06c9ac68a7cd6fcc0ddc00ecb44f12c36fae` |

Each execution retains its source and input freeze. A presentation-only r02
render derives annotation text from the values; its PNG is byte-identical to
the visually reviewed original. The original analysis and its receipts remain
unchanged. The analysis adds **zero network requests and zero source-response
bytes**. The bounded NLDAS/GEFS collection used 52,068,003 source-body bytes;
including the preceding known 22,231,497 gives 74,299,500 bytes under the
stated exclusions for authentication and transport overhead.

The [offline script](../../scripts/summarize_daily_weather_comparison.py)
separates Parquet extraction from plotting so that each can use its existing
Python environment. Reproduce in a **fresh** output directory:

```sh
evidence_root=/data/muscat_data/jaguir26/project1_ucsc_phd_runtime
comparison_root="$evidence_root/daily_weather_physical_comparison_20261207_r02"
analysis_source="$evidence_root/daily_weather_physical_comparison_20261207_r01/plot_r02/summarize_daily_weather_comparison.py"
pipeline_python=/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python

"$pipeline_python" -B "$analysis_source" extract-cache \
  --inventory "$evidence_root/nldas_gefs_reuse_inventory_20261207_r01/receipt.json" \
  --output-root "$comparison_root/cache"

python3 -B "$analysis_source" summarize \
  --nldas-root "$evidence_root/nldas_daily_comparison_20261207_r01" \
  --gefs-root "$evidence_root/gefs_daily_comparison_20261207_r01" \
  --cache-root "$comparison_root/cache" \
  --nldas-review "$evidence_root/nldas_daily_comparison_review_20261207_r01/receipt.json" \
  --gefs-review "$evidence_root/gefs_daily_comparison_20261207_r01_replay/receipt.json" \
  --output-root "$comparison_root/summary"
```

The next scientific step is original-edition recovery and, if separately
approved, a predetermined longer overlap with adequate precipitation-event
coverage. These four days support extraction qualification and identify
specific source differences; they do not justify calibrating a cross-source
relationship or launching reference refits.
