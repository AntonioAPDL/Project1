# NWM scalar archive: feature-selection provenance

**Finding:** the retained code explains how a cached feature selection becomes
the scalar forecast archive. It does **not** prove which feature generated
every historical archived value. Keep this attribution separate from the
version-specific gauge/network correspondence investigation and retain its
hold. This inspection made no scientific request, loaded no pickle and changed
no source, article or fit.

## What the original selector actually does

The original tracked [`forecast_download.py`](../../forecast_download.py) at
Git commit `7fe750e` (before the April 2026 modernization) contains this chain:

| Original source lines | Operation | Consequence |
|---|---|---|
| 144–152 | Read `Project/Input/NWS-Coordinates/saved_data.pkl`; reuse `loaded_data['closest_feature']` | An existing cache bypasses a new site-specific selection |
| 157–170 | Only without the cache, read `NWM_v3_hydrofabric.gdb`, project to EPSG:5070 and minimize reach-centroid distance | This is a candidate-selection algorithm, not a historical network-version crosswalk |
| 228–238 | Download a named `national-water-model` blob and select `ds.sel(feature_id=int(closest_feature))['streamflow'].values.item()` | The selected native coordinate is explicit in the code, but supplied by run state |
| 246–271 | Resume an existing dictionary, skip its existing keys and add `results[blob_name] = value` | The format retains blob name and scalar value; it does not retain per-record feature ID or distinguish earlier selection histories |
| 327–332 | Set September 17, 2018–February 20, 2024 and write `results.pkl` | This documents intended coverage, not a contemporaneous archive execution receipt |

The current modernization preserves that selection precedence: explicit
`--feature-id`, then saved bootstrap, then hydrofabric calculation
([current implementation](../../forecast_download.py), lines 336–344). It selects the native
coordinate at line 369. These are present
implementation facts; they cannot retrospectively certify the old run.

## Notebook evidence supports the mechanism, not a unique original ID

Cells below use zero-based notebook indices and one-based lines within each
cell. The inspected cells have `execution_count = null` and no retained text
outputs that identify the selected feature. No notebook was executed.

- [`download_both_ecmwf_nwm.ipynb`](../../download_both_ecmwf_nwm.ipynb), cell 32,
  lines 12–24 loads the cached `closest_feature`; lines 28–38 contains the
  fallback centroid calculation. Cells 34 and 37 select that variable from
  medium- and long-range native channel outputs. The second notebook version
  has the same selector cell source.
- [`River_Analysis.ipynb`](../../River_Analysis.ipynb), cell 70 has the same
  cache/fallback pattern; cell 71 selects `feature_id=closest_feature`, and
  cells 107/109 use that variable when reading named forecast blobs.
- [`download_nwm.ipynb`](../../download_nwm.ipynb), cell 20, lines 11–13 tests
  one file with literal `feature_id = 17682474`. Cells 18/21 contain another
  nearest-geometry selection. The isolated literal test does not establish
  that the long historical scalar archive was generated with that ID.

The coexistence of these selectors is a reason to require archive attribution;
it is not proof that the archive contains a mixture of reaches.

## Retained recovery evidence and the archive identity

The April 2026 diagnostic
`data_recovery/diagnostics/forecast_download_probe_full80_20260407T013338Z/run/`
under the runtime root retains:

- `provenance/bootstrap_resolution.json`: `feature_id = 17684066`,
  `feature_source = saved_data_pkl`, centroid
  `(-122.03440337217393, 36.99528498056453)`.
- `status/run_summary.json`: 80 new values for June 18, 2019; no pre-existing
  keys; a separate `results_probe.pkl`; zero reported errors.

This is positive attribution evidence for that **80-record recovery probe**.
Its separate output and date do not bind the complete older archive to the
same feature. The recovery bootstrap inventory records the recovered archive
and the 1,415,338,733-byte saved bootstrap pickle. The bootstrap pickle was
not loaded in this investigation.

The retained December 2026 EMOS preparation manifest binds the actual archived
source:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd/data/recovery_bootstrap/
muscat_backup_20260406/results.pkl
bytes: 166592726
SHA-256: 34bf8c085190afcde6afd71a70f2644eb904f923a42d48f624cf86b94159b947
```

That earlier preparation streamed 1,832,084 scalar pairs and verified the
archive hash before and after extraction. Its manifest explicitly describes
17684066 as **declared from the recovery registry**, because the scalar
dictionary contains no reach field. This audit reuses that exact retained
manifest; it checks current file existence/size without rescanning or loading
the archive. The former `/data/jaguir26/muscat_data_backup/...` path is absent
in the current environment; the recovered source above remains present.

[`forecast_nws_eda.ipynb`](../../forecast_nws_eda.ipynb), cell 3, documents
conversion from the dictionary to `Date`, `Ensemble_Number`, `Lead_Time` and
`Value`; cell 5 writes `forecast_data.feather`. It drops the native issue hour
and retains no feature ID. Therefore a Feather export of that schema cannot
restore reach attribution. No currently available Feather file was opened
or assumed byte-identical to the dictionary.

## Exact small-file identities used in this inspection

| Evidence | SHA-256 |
|---|---|
| `git show 7fe750e:forecast_download.py` (14,462 bytes) | `0febb7617e9a53fe881149dc8994579d9ad17040af6e1b0c8d8d7ee1ac0c76c5` |
| Current `forecast_download.py` | `173b195c34caa99e7fe7a15169805208aee99cbb2b208b3ab9cac3a835c52f89` |
| `download_both_ecmwf_nwm.ipynb` | `303bfe31c2ddc88a3a7b4a46b2712ef36060cb88b2016f498da6006385820536` |
| `River_Analysis.ipynb` | `be14a3d647a02c1ce82d53bbd1d89f46c09ecbd54ff502e4eb1135ab5e481170` |
| `download_nwm.ipynb` | `6b7b2ccb3d65c4e30f5619506990d661671f1a4c9b49c488bf329b1d969a360a` |
| `forecast_nws_eda.ipynb` | `a07cc74d74027b7728385e27e25bcdef49521ba32989cc4fd46fd6ebca23f194` |
| 80-record probe `bootstrap_resolution.json` | `7ff067023885f0627324b8b2a7eded0a1c7c49ea59daa5ebb49ca7d17e447633` |
| 80-record probe `run_summary.json` | `7e129b23a10275b0f7c031e84ff6e8e921e31be3871894b9a4493fbc6202b3f0` |
| `emos_nwm_multimodel_20261208_r01/inputs/nwm_features_r01/manifest.json` | `212249256ddc6e167b6e468bad2ac3b6aacaa81a3f1fdec97e01993c2497bcf7` |

The selector cell source in both `download_both` notebooks is
`a0aed3dd2c30355f4518efefeb01cad87932636dd4c5fe0aab33205ff09ca3cb`;
the isolated 17682474 test cell source is
`bf35703b282448f8ae44a802544352dc27b9da38bd8431a48ae57149865634f0`.
Cell source hashes use the UTF-8 concatenation of the notebook's `source`
array, without executing or altering the notebook.

## Next discriminating evidence

1. Reuse the published version-specific gauge crosswalk to establish the
   gauged feature, while preserving its actual patch scope. This does not
   identify the old scalar archive's feature.
2. Seek a contemporaneous original execution record binding the source
   bootstrap/feature ID and archive content identity, including any resumed
   or merged archive generations. The retained modern probe is insufficient.
3. If that record is unavailable, define a finite native-value comparison
   at both candidate IDs across representative issue/version cohorts, using
   already retained native records where possible. Exact matching can
   discriminate candidate reaches for those records; it cannot certify all
   archive records or every later merge. Any new acquisition needs its own
   prospective, bounded package.
4. If unique attribution still cannot be established, treat recovery of a
   version-qualified, explicitly selected point series as a separate input
   task. Do not relabel the existing scalar archive or silently replace its
   values to close the provenance requirement.

See the separate [reach correspondence audit](nwm_reach_correspondence_20261209.md)
for current v3 geometry, gauge versus forecast reach distances and its
explicit historical-version limitations.
