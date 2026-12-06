The fifteen Gaussian full-history refits, predictive checks, retained archives and corrected article verification are complete.

All histories begin on 1987-05-29 and use the same origin-specific inputs as the quantile models. Lower CRPS is better; the difference column is corrected minus previous. Scores are the 28-day quantile-grid approximation on log1p discharge.

| Origin | Model | N | Iter. | Fit min | Total min | Peak GiB | Max residual | Old CRPS | New CRPS | Difference |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 20210123 | N-M-T0 | 12,294 | 24 | 30.28 | 33.83 | 2.40 | 2.6e-07 | 1.843329 | 0.775742 | -1.067587 |
| 20210123 | N-M-T1 | 12,294 | 26 | 32.43 | 36.08 | 2.41 | 2.3e-07 | 3.214902 | 0.586797 | -2.628105 |
| 20210123 | N-U-T1 | 12,294 | 1 | 1.40 | 2.14 | 1.09 | conjugate | 0.335917 | 0.165212 | -0.170705 |
| 20211112 | N-M-T0 | 12,587 | 32 | 41.38 | 45.12 | 2.30 | 2.6e-07 | 0.380232 | 0.121549 | -0.258682 |
| 20211112 | N-M-T1 | 12,587 | 30 | 39.00 | 42.94 | 2.31 | 2.3e-07 | 0.890963 | 0.125099 | -0.765864 |
| 20211112 | N-U-T1 | 12,587 | 1 | 1.45 | 2.14 | 1.10 | conjugate | 0.170589 | 0.072369 | -0.098219 |
| 20211221 | N-M-T0 | 12,626 | 55 | 65.63 | 69.42 | 2.31 | 2.6e-07 | 0.659635 | 0.506340 | -0.153295 |
| 20211221 | N-M-T1 | 12,626 | 53 | 65.73 | 69.47 | 2.32 | 2.6e-07 | 3.043623 | 0.337800 | -2.705823 |
| 20211221 | N-U-T1 | 12,626 | 1 | 1.42 | 2.14 | 1.09 | conjugate | 1.193440 | 0.262412 | -0.931028 |
| 20220511 | N-M-T0 | 12,767 | 28 | 36.90 | 40.71 | 2.34 | 2.6e-07 | 0.670138 | 0.081099 | -0.589039 |
| 20220511 | N-M-T1 | 12,767 | 28 | 35.22 | 38.97 | 2.34 | 2.3e-07 | 0.868198 | 0.081477 | -0.786722 |
| 20220511 | N-U-T1 | 12,767 | 1 | 1.40 | 2.00 | 1.09 | conjugate | 0.150771 | 0.075334 | -0.075437 |
| 20221225 | N-M-T0 | 12,995 | 34 | 44.53 | 48.71 | 2.38 | 2.5e-07 | 0.644042 | 1.244395 | +0.600353 |
| 20221225 | N-M-T1 | 12,995 | 55 | 71.42 | 75.32 | 2.38 | 2.3e-07 | 3.888629 | 1.033869 | -2.854760 |
| 20221225 | N-U-T1 | 12,995 | 1 | 1.43 | 2.34 | 1.10 | conjugate | 2.499680 | 0.929719 | -1.569961 |

Fit and total times have different scopes; peak RAM is the GNU time process measurement. Exact definitions, per-run paths and SHA-256 hashes are in [closeout.json](closeout.json).

Corrections restored the intended Gaussian observation loadings, covariance calculations, variance moments and predictive distributions. All fifteen actual 4,096-draw caches have passed independent Monte Carlo sensitivity checks and exact portable-distribution replay. Full fits remain retained alongside hash-verified archive copies. The 1625 recorded files in all fifteen previous Gaussian run directories also retain their original paths, sizes and SHA-256 hashes.

Evidence categories remain separate: 659 assertions belong to the prior bounded audit; 215 targeted assertions support this refit preparation. These partly overlap and are not added. The latest final article suite reports 180 tests. The three earlier subset fits and repeated portability fixtures are not additional publication refits.

These repairs do not guarantee improved scores or establish accuracy against a full-model posterior. Main-branch or remote publication status is not inferred from completed scientific verification.

Key evidence (full hashes):

- [source_freeze.json](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/multimodel_v8_he2_gaussian_correctness_refit_20261205_r01/control/source_freeze.json) — `66fc3530729d37b801d3e415b4aab761519e845cc082015fddfef456b8c65c9c`
- [all_accepted.actual_cache.json](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/multimodel_v8_he2_gaussian_correctness_refit_20261205_r01/control/mc/all_accepted.actual_cache.json) — `6fba62bdd5e14ed97fb5c57d9d1b50e597a2a834eb5cd65e4059c6e54e816187`
- [status.json](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/multimodel_v8_he2_gaussian_correctness_refit_20261205_r01/control/portable_forecasts/status.json) — `843df5c9c09fac828203ffeeada7da2d89724de14a3c7b0a50067dc891579378`
- [archive_manifest.json](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gaussian_full_fit_archives/gaussian_correctness_refit_20261205_r01/archive_manifest.json) — `9674f2c6ce0a656127a99cdfb269b02e33e326f390f750937164327e95032c98`
- [source_manifest.json](/data/muscat_data/jaguir26/project1_ucsc_phd/Evironmetrics----Corrected-3/artifacts/gaussian_refit_revision/source_manifest.json) — `6b804c7277753e8afe5be2a76edda8014220b479d9737ffe7f813fbd13d2033e`
- [claims.json](/data/muscat_data/jaguir26/project1_ucsc_phd/Evironmetrics----Corrected-3/artifacts/gaussian_refit_revision/claims.json) — `9877e34135beeb049c9838f07ad7e0d22363ed419d8936335355b8f57cdf2ee8`
- [final_tests.log](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/multimodel_v8_he2_gaussian_correctness_refit_20261205_r01/control/article_followup/root_review/final_tests.log) — `9221eaa45c9640f51e520714fa17e01b0a02ba1212d8697117df2ac568858262`
- [package_build_summary.json](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/multimodel_v8_he2_gaussian_correctness_refit_20261205_r01/control/article_followup/build/package_build_summary.json) — `e49ae330fe6b8af1e54a908accb54a5bc3bc98d96cf16d3c654421f2d7b20b21`
