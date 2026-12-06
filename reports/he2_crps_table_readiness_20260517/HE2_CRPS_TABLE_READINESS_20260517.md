# HE2 CRPS Table Readiness Audit

## Decision

The revised-doc CRPS benchmark table should now be refreshed from the current workflow manifest and treated as **paper-final for the current publication snapshot**.

## Why

- All 45 Bayesian table cells have verified publication authority.
- Fifteen Gaussian cells resolve to the corrected full-history campaign, with retained full fits and verified archive copies; thirty quantile cells remain unchanged.
- Active article CSV: `/data/muscat_data/jaguir26/project1_ucsc_phd/Evironmetrics----Corrected-3/artifacts/gaussian_refit_revision/publication_manifest.csv`.
- The publication parity gate reports 45 promoted rows, 0 pending rows, and `final_9_model_benchmark_ready = true`.

## Current Benchmark Source

- Bayesian source: `/data/muscat_data/jaguir26/project1_ucsc_phd/Evironmetrics----Corrected-3/artifacts/gaussian_refit_revision/publication_manifest.csv`
- Note: Verified current 45-row authority: fifteen corrected Gaussian fits and thirty unchanged quantile rows; full Gaussian fits remain retained.

## Family Gates

| Label | Family | Current status | CRPS table gate | Blocking reason |
|---|---|---|---|---|
| `AL-M-T0` | `dqlm_multivar_al_drop` | `promoted` | `ready_final_snapshot` | `none` |
| `AL-M-T0` | `dqlm_multivar_al_drop` | `promoted` | `ready_final_snapshot` | `none` |
| `AL-M-T0` | `dqlm_multivar_al_drop` | `promoted` | `ready_final_snapshot` | `none` |
| `AL-M-T0` | `dqlm_multivar_al_drop` | `promoted` | `ready_final_snapshot` | `none` |
| `AL-M-T0` | `dqlm_multivar_al_drop` | `promoted` | `ready_final_snapshot` | `none` |
| `AL-M-T1` | `dqlm_multivar_al_keep` | `promoted` | `ready_final_snapshot` | `none` |
| `AL-M-T1` | `dqlm_multivar_al_keep` | `promoted` | `ready_final_snapshot` | `none` |
| `AL-M-T1` | `dqlm_multivar_al_keep` | `promoted` | `ready_final_snapshot` | `none` |
| `AL-M-T1` | `dqlm_multivar_al_keep` | `promoted` | `ready_final_snapshot` | `none` |
| `AL-M-T1` | `dqlm_multivar_al_keep` | `promoted` | `ready_final_snapshot` | `none` |
| `AL-U-T1` | `dqlm_univar_al` | `promoted` | `ready_final_snapshot` | `none` |
| `AL-U-T1` | `dqlm_univar_al` | `promoted` | `ready_final_snapshot` | `none` |
| `AL-U-T1` | `dqlm_univar_al` | `promoted` | `ready_final_snapshot` | `none` |
| `AL-U-T1` | `dqlm_univar_al` | `promoted` | `ready_final_snapshot` | `none` |
| `AL-U-T1` | `dqlm_univar_al` | `promoted` | `ready_final_snapshot` | `none` |
| `N-M-T0` | `ndlm_main_drop` | `promoted` | `ready_final_snapshot` | `none` |
| `N-M-T0` | `ndlm_main_drop` | `promoted` | `ready_final_snapshot` | `none` |
| `N-M-T0` | `ndlm_main_drop` | `promoted` | `ready_final_snapshot` | `none` |
| `N-M-T0` | `ndlm_main_drop` | `promoted` | `ready_final_snapshot` | `none` |
| `N-M-T0` | `ndlm_main_drop` | `promoted` | `ready_final_snapshot` | `none` |
| `N-M-T1` | `ndlm_main_keep` | `promoted` | `ready_final_snapshot` | `none` |
| `N-M-T1` | `ndlm_main_keep` | `promoted` | `ready_final_snapshot` | `none` |
| `N-M-T1` | `ndlm_main_keep` | `promoted` | `ready_final_snapshot` | `none` |
| `N-M-T1` | `ndlm_main_keep` | `promoted` | `ready_final_snapshot` | `none` |
| `N-M-T1` | `ndlm_main_keep` | `promoted` | `ready_final_snapshot` | `none` |
| `N-U-T1` | `ndlm_univar_keep` | `promoted` | `ready_final_snapshot` | `none` |
| `N-U-T1` | `ndlm_univar_keep` | `promoted` | `ready_final_snapshot` | `none` |
| `N-U-T1` | `ndlm_univar_keep` | `promoted` | `ready_final_snapshot` | `none` |
| `N-U-T1` | `ndlm_univar_keep` | `promoted` | `ready_final_snapshot` | `none` |
| `N-U-T1` | `ndlm_univar_keep` | `promoted` | `ready_final_snapshot` | `none` |
| `exAL-M-T0` | `exdqlm_multivar_drop` | `promoted` | `ready_final_snapshot` | `none` |
| `exAL-M-T0` | `exdqlm_multivar_drop` | `promoted` | `ready_final_snapshot` | `none` |
| `exAL-M-T0` | `exdqlm_multivar_drop` | `promoted` | `ready_final_snapshot` | `none` |
| `exAL-M-T0` | `exdqlm_multivar_drop` | `promoted` | `ready_final_snapshot` | `none` |
| `exAL-M-T0` | `exdqlm_multivar_drop` | `promoted` | `ready_final_snapshot` | `none` |
| `exAL-M-T1` | `exdqlm_multivar_keep` | `promoted` | `ready_final_snapshot` | `none` |
| `exAL-M-T1` | `exdqlm_multivar_keep` | `promoted` | `ready_final_snapshot` | `none` |
| `exAL-M-T1` | `exdqlm_multivar_keep` | `promoted` | `ready_final_snapshot` | `none` |
| `exAL-M-T1` | `exdqlm_multivar_keep` | `promoted` | `ready_final_snapshot` | `none` |
| `exAL-M-T1` | `exdqlm_multivar_keep` | `promoted` | `ready_final_snapshot` | `none` |
| `exAL-U-T1` | `exdqlm_univar` | `promoted` | `ready_final_snapshot` | `none` |
| `exAL-U-T1` | `exdqlm_univar` | `promoted` | `ready_final_snapshot` | `none` |
| `exAL-U-T1` | `exdqlm_univar` | `promoted` | `ready_final_snapshot` | `none` |
| `exAL-U-T1` | `exdqlm_univar` | `promoted` | `ready_final_snapshot` | `none` |
| `exAL-U-T1` | `exdqlm_univar` | `promoted` | `ready_final_snapshot` | `none` |

## Conclusion

Refresh the article-side manifest snapshot and regenerated TeX table includes from the current workflow manifest.

