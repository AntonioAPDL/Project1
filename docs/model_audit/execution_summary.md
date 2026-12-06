# Model audit: execution evidence

Source: `/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/model_audit_20261205_r03`. This report reads existing artifacts only; it does not execute fits or tests. Publication files and reported results are preserved. Missing results remain missing, and a successful process is distinguished from a converged fit.

Latest recorded test evidence on the tested implementation: **659 passing assertions**, 0 failed, 0 errors, 0 warnings and 0 skips, from 12 files with recorded counts. Deterministic gate: **passed**.

35 attempts cover 35 distinct cases. 0 failed/incomplete attempts are retained, including superseded attempts. 0 command logs lack a completed manifest entry. Total recorded wall time across attempts: 1869.2 seconds; maximum recorded resident memory: 7692.3 MiB.

## Corrections established by local references

| Finding | Correction | Affected route |
| --- | --- | --- |
| Univariate seasonal observation loading | [Observe the first coordinate of every harmonic pair in history and forecasts](prediction_findings.md) | N-U-T1 |
| Forecast-member loadings | [Repeat the complete loading per member](core_findings.md) | N-M-T0/T1 |
| Non-diagonal state sampling | [Use the correct Cholesky orientation](prediction_findings.md) | Three Gaussian variants |
| Gaussian forecast distribution and units | [Preserve integrated Student-t forecasts and explicit log1p units](prediction_findings.md) | Three Gaussian variants |
| Observation innovations and projection | [Separate random innovations; retain full gauge loading and cross-covariances](prediction_findings.md) | Gaussian reconstruction |
| Covariance export and one-lead extraction | [Invalidate inconsistent caches and preserve array dimensions](prediction_findings.md) | Gaussian exports |
| Variance moments and returned factors | [Use the IG mean identity; refresh states under returned variance factors](core_findings.md) | N-M-T0/T1 |
| Objective and historical diagnostics | [Identify the partial objective and correct conditioning labels](core_findings.md) | N-M-T0/T1 |
| Latent moments and entropy | [Exact half-order GIG moments and positive-truncated-normal entropy](quantile_audit.md) | AL/exAL univariate and multivariate T0 routes |
| Optional future-covariate padding | [Repeat complete final covariate rows when a path needs padding](quantile_audit.md) | Legacy multivariate T1 truncated-path branch |
| Transformed entropy bookkeeping | [Correct Jacobian sign and returned entropy-field names](quantile_audit.md) | Univariate exAL route |

The [mathematical map](theory_and_code_map.md), [Gaussian derivation](gaussian_theory.tex), [core findings](core_findings.md), [prediction findings](prediction_findings.md) and [quantile findings](quantile_audit.md) state the tested identities and their limitations.

## Approximation comparison

Current tested-source evidence eligible: **yes**. Reference: `analytic_theta_integration_adaptive_log_variance_quadrature`. Measured approximation error on one fixed-model scalar case; not a certification of the adaptive full model.

| Quantity | Integrated posterior | VB | VB minus reference |
| --- | --- | --- | --- |
| theta_mean | 1.0238 | 1.0293 | 0.0054903 |
| theta_variance | 0.050138 | 0.039444 | -0.010694 |
| observation_variance | 0.30999 | 0.30178 | -0.0082139 |

| Predictive quantile | Integrated posterior | VB |
| --- | --- | --- |
| 0.025 | -0.18276 | -0.12995 |
| 0.5 | 1.0269 | 1.0293 |
| 0.975 | 2.2117 | 2.1885 |

VB convergence: yes; update residual: 1.8266e-13; state-variance relative difference: -0.2133. Normalization ratio: 1.

## Controlled synthetic experiments

15 of 15 planned baseline cases have matching completed evidence. Planned repetitions: 5; history length: 90. Discounts are controlled settings, not guarantees.

The table averages paired series equally; SD is between simulated series. Sensitivity cases are excluded. N-U-T1 uses conjugate filtering; its completion flag is distinct from a VB stopping result. Five series cannot establish precise coverage, universal predictive adequacy or superiority.

| Model | Days | Series | Converged | CRPS mean (SD) | 95% coverage | 95% width | Median MAE | Max update residual |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| N-M-T0 | 8 | 5 | 5 | 0.09068 (0.012026) | 1 | 1.0875 | 0.10271 | 7.8088e-08 |
| N-M-T0 | 12 | 5 | 5 | 0.093458 (0.0062687) | 1 | 1.1277 | 0.10956 | 7.8088e-08 |
| N-M-T1 | 8 | 5 | 5 | 0.090048 (0.011021) | 1 | 1.0671 | 0.11156 | 6.2867e-08 |
| N-M-T1 | 12 | 5 | 5 | 0.089663 (0.0059296) | 1 | 1.1025 | 0.10511 | 6.2867e-08 |
| N-U-T1 | 8 | 5 | 5 | 0.13319 (0.006463) | 1 | 1.9716 | 0.11853 | not recorded |
| N-U-T1 | 12 | 5 | 5 | 0.13494 (0.0053542) | 1 | 1.9974 | 0.1218 | not recorded |

## Separate sensitivity experiments

| Case | Days | CRPS | CRPS change from series one | Coverage | Numerical status |
| --- | --- | --- | --- | --- | --- |
| sensitivity/discount_alternative | 8 | 0.086673 | 0.0016067 | 1 | numerical_gate_satisfied |
| sensitivity/discount_alternative | 12 | 0.08739 | 0.00080958 | 1 | numerical_gate_satisfied |
| sensitivity/history_length_prior | 8 | 0.085076 | 1.0259e-05 | 1 | numerical_gate_satisfied |
| sensitivity/history_length_prior | 12 | 0.086584 | 3.6837e-06 | 1 | numerical_gate_satisfied |

These predeclared experiments use the same first synthetic series and do not select a best setting.

## Bounded real-data diagnosis and terminal reference

Authorized observations: 2010-01-01 through 2022-12-25. Scored origin: 2022-05-11; terminal reference: 2022-12-25. Fitting is cold-started; lag construction remains inside this boundary. Scores use empirical predictive-distribution CRPS on log1p discharge.

| Model | Days | Status | Iterations | CRPS | Coverage | Width | Median MAE |
| --- | --- | --- | --- | --- | --- | --- | --- |
| N-M-T0 | 8 | numerical_gate_satisfied | 19 | 0.082777 | 1 | 1.3044 | 0.058129 |
| N-M-T0 | 28 | numerical_gate_satisfied | 19 | 0.084049 | 1 | 1.3022 | 0.070476 |
| N-M-T1 | 8 | numerical_gate_satisfied | 20 | 0.083669 | 1 | 1.2949 | 0.067322 |
| N-M-T1 | 28 | numerical_gate_satisfied | 20 | 0.08551 | 1 | 1.2929 | 0.080267 |
| N-U-T1 | 8 | closed_form_completed | 1 | 0.054029 | 1 | 0.83713 | 0.039418 |
| N-U-T1 | 28 | closed_form_completed | 1 | 0.077455 | 0.96429 | 0.83847 | 0.074124 |

| Input origin | Effective start | End | Rows | Verification end | Cold start |
| --- | --- | --- | --- | --- | --- |
| 2022-05-11 | 2010-01-04 | 2022-05-11 | 4511 | 2022-06-08 | yes |
| 2022-12-25 | 2010-01-04 | 2022-12-25 | 4739 | 2022-12-25 | yes |

Terminal reference: **completed on tested implementation**. Recorded command status: passed; eligible matching command/log: yes. Raw retained terminal summary: `{"S_T": 0.0439, "dates": ["2010-01-04", "2022-12-25"], "n": 4739, "n_T": 4759, "state_mean": [0.271, -0.051, 0.1148, -0.0275, 0.0065, -0.0226, 0.0242, 0.6796, 0.1482, 0.0675, -0.0011, -0.0151, -0.0072, 0.1606, -0.159, -0.0376, -0.0391, -0.2574, 0.3009, -0.1086], "status": "historical_filter_completed"}`.

## Controlled univariate seasonal-loading comparison

Identity checks establish an eligible comparison: **yes**. Preliminary source: `/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/model_audit_20261205_r01`. The preliminary run already includes earlier prediction and covariance corrections. Under the listed identity checks, this compares only restored N-U-T1 seasonal observation loadings at one bounded subset origin; it does not estimate the overall impact on historical publication results or select parameters.

| Days | CRPS before | CRPS after | CRPS change | Width before | Width after | Median MAE before | Median MAE after |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 8 | 0.053796 | 0.054029 | 0.0002336 | 0.85881 | 0.83713 | 0.03343 | 0.039418 |
| 28 | 0.076521 | 0.077455 | 0.00093357 | 0.85917 | 0.83847 | 0.069859 | 0.074124 |

At this origin, restored seasonal loading has slightly higher empirical CRPS at both horizons. This correction restores the stated model; this single forecast does not establish a performance improvement.

| Identity check | Established |
| --- | --- |
| effective_configurations_identical | yes |
| recorded_input_csv_hash_maps_identical | yes |
| actual_input_csv_files_match_recorded_hashes | yes |
| history_dates_and_row_count_identical | yes |
| same_integrated_student_t_prediction | yes |
| both_closed_form_fits_completed | yes |
| preliminary_command_log_and_source_verified | yes |
| final_command_log_and_source_verified | yes |
| nu_source_diff_is_only_seasonal_loading | yes |
| other_recorded_or_reconstructed_dependencies_identical | yes |
| score_metadata_comparable_at_both_horizons | yes |

Reconstructed preliminary NU source SHA256: `5b65e78d4308bb9753c23815f45da4bfea711006eb456d4fb6a349624f865d3e`. Preliminary interruption-decision SHA256: `95b48f368655de34064578e3ad3f9ffb51c66f66b14b6ebf77d3c84d023564f1`. Exact dependency hashes and the interruption decision are retained in the JSON report.

## Numerical status and computational cost

| Case | Command | Numerical status | Iterations | Max residual | Wall seconds | Peak MiB |
| --- | --- | --- | --- | --- | --- | --- |
| synthetic/rep_1/N-M-T0 | passed | numerical_gate_satisfied | 6 | 7.2187e-08 | 24.586 | 562.26 |
| synthetic/rep_1/N-M-T1 | passed | numerical_gate_satisfied | 6 | 6.2867e-08 | 24.127 | 561.92 |
| synthetic/rep_1/N-U-T1 | passed | closed_form_completed | 1 | not recorded | 20.057 | 577.11 |
| synthetic/rep_2/N-M-T0 | passed | numerical_gate_satisfied | 6 | 2.9032e-08 | 26.083 | 562.36 |
| synthetic/rep_2/N-M-T1 | passed | numerical_gate_satisfied | 6 | 2.358e-08 | 24.676 | 562.19 |
| synthetic/rep_2/N-U-T1 | passed | closed_form_completed | 1 | not recorded | 19.901 | 577.59 |
| synthetic/rep_3/N-M-T0 | passed | numerical_gate_satisfied | 6 | 3.4145e-08 | 24.923 | 562.14 |
| synthetic/rep_3/N-M-T1 | passed | numerical_gate_satisfied | 6 | 3.0628e-08 | 24.528 | 562.29 |
| synthetic/rep_3/N-U-T1 | passed | closed_form_completed | 1 | not recorded | 20.407 | 577.69 |
| synthetic/rep_4/N-M-T0 | passed | numerical_gate_satisfied | 6 | 7.8088e-08 | 24.433 | 563.06 |
| synthetic/rep_4/N-M-T1 | passed | numerical_gate_satisfied | 6 | 6.1158e-08 | 24.884 | 562.24 |
| synthetic/rep_4/N-U-T1 | passed | closed_form_completed | 1 | not recorded | 20.806 | 577.7 |
| synthetic/rep_5/N-M-T0 | passed | numerical_gate_satisfied | 6 | 2.9757e-08 | 25.246 | 562.3 |
| synthetic/rep_5/N-M-T1 | passed | numerical_gate_satisfied | 6 | 2.5088e-08 | 26.04 | 562.21 |
| synthetic/rep_5/N-U-T1 | passed | closed_form_completed | 1 | not recorded | 20.463 | 577.61 |
| sensitivity/discount_alternative | passed | numerical_gate_satisfied | 6 | 3.5188e-08 | 25.44 | 562.42 |
| sensitivity/history_length_prior | passed | numerical_gate_satisfied | 6 | 6.2619e-08 | 26.419 | 562.44 |
| real_N-M-T0 | passed | numerical_gate_satisfied | 19 | 8.4823e-08 | 621.23 | 7689.1 |
| real_N-M-T1 | passed | numerical_gate_satisfied | 20 | 7.0561e-08 | 637.24 | 7692.3 |
| real_N-U-T1 | passed | closed_form_completed | 1 | not recorded | 87.841 | 4213.5 |

RSS is process maximum resident memory when recorded; wall time includes startup/compilation. The recorded multivariate objective is a partial proxy, not a complete ELBO.

## Failed, incomplete and superseded attempts

No failed, incomplete or superseded attempts are recorded in this final output directory. The preserved preliminary runs and their interruption decisions are described in the [audit overview](README.md).

## Provenance and protections

Source commit: `81c4bdf62c140289d3565d0959b7f41e7e079676`. Tested implementation SHA256: `c33297ae798ec72484dc88677da8a906b4d3396b66239708538eab10e766df11`. Tested configuration SHA256: `72c6971ec1d3ef913b8754e4737f6fe204b9eeb7c05d92ed988aa0ab404fa69c`. Current numerical implementation SHA256: `c33297ae798ec72484dc88677da8a906b4d3396b66239708538eab10e766df11`. Historical evidence remains attached to its recorded fingerprint if current code changes; current readiness then becomes false. Exact source-file, configuration, input, command and log fingerprints are retained in the JSON report and runtime manifests.

| Protection | Established |
| --- | --- |
| article_verified_unchanged_now | yes |
| runtime_outside_article | yes |
| report_outside_article | yes |

| Article file | Current SHA256 |
| --- | --- |
| appendices.tex | 3044a516c855ce7992f3112d4c14346d97fbc65dedc76d42aca5cf95b9a120eb |
| artifacts/he2_publication_freeze/he2_bayesian_publication_manifest.csv | c2f7cfe3dbfd030a814308e280749093c92d39c9a33c299b3c8d802d82cedeb4 |
| wileyNJD-APA.pdf | f4030687746f5c891614419a7b30e1808d2072711e218c014d8658cddc7f0b62 |
| wileyNJD-APA.tex | 40ce55c5c2b92c060c0f2c9383d64dccdc3a790f512462bdd52cc691df32a87e |

| External theory source | Present | SHA256 | Git HEAD | Working tree |
| --- | --- | --- | --- | --- |
| [source](/data/muscat_data/jaguir26/univ-exDQLM---Ensemble/main.tex) | yes | d53dc4946b7864a84f6967fc1aaf59cc221d886fd1ab213b85259ef6f015b6e4 | 0b511e92037c1ef251bcefb44d84aecdfa963a56 |  |
| [source](/data/muscat_data/jaguir26/exDQLM---Ensemble/main.tex) | yes | ff6c2d276955c5bdc2375a120cc38a74727c3f33cb9363f578b8c8d1875397cf | db1efeb3977d589b2265d8755e8ee50756544066 |  |
| [source](/data/muscat_data/jaguir26/DQLM-and-BQR---Theory/main.tex) | yes | 086f2752ec70cb59df3141bbcba460815d9c7bc54a8e4954a843fe9d88ead1d7 | c4c63c5b351649dd5dd740d1e203c4fc10d8ace9 | ?? main.aux ?? main.log ?? main.out ?? main.pdf |
| [source](/data/muscat_data/jaguir26/NDLM---Ensemble/docs/derivations/main.tex) | yes | 82fc95eb338aac47a8dbf504d99a1c61665c0bc7f730eaf0ea9d254d4ace5439 | e4ad5ec97480a23b50668295f79f2c54bcd0e50b | M REPORT/03_parity_with_exDQLM.md  M docs/derivations/sections/02_joint_density.tex |

## Installed R package snapshot

Capture: 2026-12-06T06:09:55.865785+00:00; label: `snapshot_after_tests`. R: R version 4.5.3 (2026-03-11); platform: `x86_64-redhat-linux-gnu`. Snapshot SHA256: `fe2a6da285866b2f4ccc494e0f356251ae588118312434c127fc730f115984af`.

| Package | Present | Version | Resolved path |
| --- | --- | --- | --- |
| testthat | yes | 3.3.2 | /home/jaguir26/R/x86_64-redhat-linux-gnu-library/4.5/testthat |
| jsonlite | yes | 2.0.0 | /home/jaguir26/R/x86_64-redhat-linux-gnu-library/4.5/jsonlite |
| Rcpp | yes | 1.1.1-1.1 | /home/jaguir26/R/x86_64-redhat-linux-gnu-library/4.5/Rcpp |
| RcppArmadillo | yes | 15.2.6-1 | /home/jaguir26/R/x86_64-redhat-linux-gnu-library/4.5/RcppArmadillo |
| dlm | yes | 1.1-6.1 | /home/jaguir26/R/x86_64-redhat-linux-gnu-library/4.5/dlm |
| exdqlm | yes | 0.4.0 | /home/jaguir26/R/x86_64-redhat-linux-gnu-library/4.5/exdqlm |
| truncnorm | yes | 1.0-9 | /home/jaguir26/R/x86_64-redhat-linux-gnu-library/4.5/truncnorm |
| expint | yes | 0.2-1 | /home/jaguir26/R/x86_64-redhat-linux-gnu-library/4.5/expint |
| numDeriv | yes | 2016.8-1.1 | /home/jaguir26/R/x86_64-redhat-linux-gnu-library/4.5/numDeriv |
| nimble | yes | 1.4.2 | /home/jaguir26/R/x86_64-redhat-linux-gnu-library/4.5/nimble |
| crch | yes | 1.2-2 | /home/jaguir26/R/x86_64-redhat-linux-gnu-library/4.5/crch |
| GIGrvg | no | not recorded | not recorded |
| HyperbolicDist | no | not recorded | not recorded |

DESCRIPTION and available package R database file hashes and UTC modification times are retained in the metadata JSON. This snapshot was captured after tests. Per-case `loaded_environment.json` files separately identify namespaces loaded in those Gaussian studies; a current installed-package snapshot does not reconstruct historical function origins or retroactively prove the namespaces loaded in earlier test processes.

## Remaining limits and refit decision

The local references establish selected identities and measure limited approximation errors. They do not certify the complete dynamic posterior, complete legacy implementation equivalence, full-grid predictive calibration, MCMC agreement, or validity of joint trajectories. Parameter intervals and predictive intervals remain separate targets. No numerical impact on historical article scores is claimed.

Ready to specify the expensive replacement campaign under recorded gates: **yes**. No production publication-refit campaign was executed by this audit.

1. Refit N-U-T1 after restoring the historical and forecast seasonal observation loadings; the old posterior contains no seasonal learning and cannot be repaired by rescoring.
2. Rerun affected multivariate Gaussian fits before replacing results because forecast-member likelihood loadings changed.
3. Regenerate affected Gaussian predictive distributions and rescore; reuse retained sufficient posterior information only where mathematically adequate, otherwise refit.
4. Run targeted univariate and multivariate-T0 AL/exAL fit comparisons after latent-moment/objective corrections, then replace affected production fits.
5. For legacy AL/exAL-M-T1, check whether future-covariate padding was used; its correction requires replacement fits only for affected inputs. Its already-canonical latent formulas alone do not justify replacement.
6. Resolve any failed/incomplete numerical cases before launching the publication replacement campaign.

| Readiness requirement | Established |
| --- | --- |
| deterministic_gate_passed | yes |
| current_numerical_implementation_matches_test_gate | yes |
| current_configuration_matches_test_gate | yes |
| all_expected_test_files_have_matching_counts | yes |
| synthetic_gate_passed_exploratory | yes |
| matching_stage_config_and_implementation | yes |
| all_planned_baseline_cases_completed | yes |
| real_cases_numerically_complete | yes |
| no_unresolved_numerical_cases | yes |
| eligible_terminal_filter_completed | yes |
| eligible_scalar_approximation_converged | yes |
| no_missing_planned_cases | yes |
| no_unrecorded_command_logs | yes |
| article_verified_unchanged | yes |

Regenerate this report without fitting or testing:

```sh
python3 scripts/summarize_model_audit.py --input /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/model_audit_20261205_r03 --output /data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/model_audit_20261205/docs/model_audit --preliminary /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/model_audit_20261205_r01
```
