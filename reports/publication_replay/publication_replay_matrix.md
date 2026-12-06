# Publication Replay Matrix

This matrix locks the current manuscript-facing HE2 Bayesian publication lineage
to explicit run roots, compare bundles, score files, and output contracts.

- rows: `45`
- representative lineage rows: `4`

## Source of truth

- `reports/he2_publication_manifest/he2_bayesian_publication_manifest.csv`
- `reports/he2_publication_manifest/he2_bayesian_publication_manifest.md`

## Campaign counts

| Campaign lineage | Rows |
|---|---:|
| `dqlm_multivar_al_drop_p5_production_20260606:canonical_bundle_promoted` | 3 |
| `dqlm_multivar_al_keep_from_exal_winners_20260602:canonical_bundle_promoted` | 4 |
| `exdqlm_multivar_drop_current_relaunch_q50repair_20260602:canonical_bundle_promoted` | 1 |
| `exdqlm_multivar_keep_canonical_grid_20260524:authoritative_winner` | 2 |
| `exdqlm_multivar_keep_partial_authority_refresh_20260623:clean_replay` | 3 |
| `gaussian_correctness_refit_20261205:corrected_implementation_retained_fits` | 15 |
| `he2_table1_targeted_repair_20260612:canonical_bundle_targeted_repair` | 7 |
| `he2_univar_al_exal_scale_repair_20260629:log1p_scale_repair` | 10 |

## Representative rows

| Cutoff | Label | Campaign lineage | Replay environment recommendation |
|---|---|---|---|
| 01/23/2021 | `N-M-T1` | `gaussian_correctness_refit_20261205:corrected_implementation_retained_fits` | Use the corrected source record, retained full fit and verified portable marginal forecast distribution |
| 01/23/2021 | `exAL-U-T1` | `he2_univar_al_exal_scale_repair_20260629:log1p_scale_repair` | Use publication campaign artifacts first; recreate native campaign runtime before fresh reruns |
| 01/23/2021 | `exAL-M-T1` | `exdqlm_multivar_keep_canonical_grid_20260524:authoritative_winner` | Use publication campaign artifacts first; recreate native campaign runtime before fresh reruns |
| 12/25/2022 | `exAL-M-T1` | `exdqlm_multivar_keep_partial_authority_refresh_20260623:clean_replay` | Use exact-input lineage plus authoritative R 4.4 replay for fit-sensitive checks |

## Important note

The `12/25/2022 / exAL-M-T1` row is treated as a publication override. It
no longer points to the earlier `featurecov_cf1` run; it points to the
exact-input discount-grid winner under `set09`.

Full matrix: `/data/muscat_data/jaguir26/project1_ucsc_phd/reports/publication_replay/publication_replay_matrix.csv`
