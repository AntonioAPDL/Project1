# GEFS mean/control qualification: observed results and decision

9 December 2026, America/Los_Angeles. Implements the
[finite plan](gefs_mean_control_plan_20261209.md), with the
[primary-source review](gefs_mean_control_source_review_20261209.md) and
[reference/storage audit](gefs_mean_control_storage_20261209.md).
Baseline main is `707562d9a23c36afdf08797d6e0a1d5711b83631`.

## Decision

The candidate passes the prespecified **conditional numerical** test. For the
six selected days, the provider's 30-perturbation mean plus the corresponding
control uses **93.284% fewer native-message bytes** than all 31 individual
forecasts. It is a promising representation for an ensemble-mean predictor.
It is not an exact reproduction of the decoded individual-member average,
and it cannot recover the individual paths or their dispersion.

Continue toward a separate common-representation decision. Do not change the
existing 31-member contract, adopt a historical weather source, promote a common
input release, or launch calibration/replacement fits from this sample. Actual
all-origin native coverage, derived-feature sensitivity and historical
edition/publication evidence remain independent prerequisites. The article and
existing results were not edited.

## Actual experiment

The sample and bounds were frozen before retrieving candidate values. Six
complete pilot target days cover the first/last day, the transition beyond
lead 384, and the largest/smallest retained forecast precipitation mean. Their
selection used no discharge outcomes or forecast scores. The original pilot's
control and all 30 perturbed forecasts were reused. A mean field is decoded
as a derived product, with participant count 30; it is never assigned an
individual ensemble-member identity.

| Stage | Observed result |
|---|---|
| Retained raw listings | All 22,848 required mean/control parent/index entries for 51 origins found in 612 rehashed XML pages; metadata coverage only. |
| Frozen candidate indices | 30/30 qualified; exact 60-field plan totals 5,818,572 native bytes. |
| Native fields | 60/60 qualified: 54 mean fields with count 30 and six controls, including the quarantined case and final-origin early/late probes. |
| Selected reference messages | All 1,488 hashes/lengths checked and fields independently re-decoded; values agree with the preserved point table. |
| Endpoint comparisons | All 48 pass the strict, declared decoded-input/float32/encoding bound. |
| Complete-day comparisons | All 12 pass; every constituent endpoint must pass too. |
| Structural probes | Six valid mean/control combinations; no complete individual-member reference or numerical parity claim. |
| Offline replay | Exact analysis replay passed at 12:57:58 p.m. Pacific with network refused. |
| Automated checks | 119 focused cases passed, zero failures/skips. The storage component also passed its 22-case focused/existing suite (overlapping cases are not additional independent tests). |
| Acquisition accounting | 90 attempts, 90 completions, 5,978,908 observed/charged bytes, zero retries/errors/uncertain bytes. |
| Preservation | All 50 protected identities and the original campaign ledger prefix unchanged. |

Index acquisition closed at **12:54:38 p.m. Pacific**; native acquisition
closed at **12:56:30 p.m.** Each phase had an exclusive start marker, separate
review authorization, frozen source identities and its own closed receipt.
The 64 MiB lifetime body allowance, 128 MiB retention allowance, one worker,
two-attempt request limit and unchanged 2 MiB field cap were respected. Old
member-collector source files and its running controller were not modified.

## Numerical interpretation

The physical candidate is `(30 M + C)/31`, where M excludes the control C.
For the same C, its difference from the individual-member mean is exactly
`30/31` of the difference between M and the 30 perturbed members' mean.
Daily precipitation sums four disjoint six-hour accumulations; daily soil
averages four instantaneous right endpoints. Exact rational arithmetic checks
this cancellation and the commutation of the linear operations. Transformations
are not applied before physical averaging.

| Quantity | Soil moisture (m³/m³) | Precipitation (mm) |
|---|---:|---:|
| Endpoint strict checks | 24/24 | 24/24 |
| Exact endpoint equality | 0/24 | 1/24 |
| Largest absolute 31-member endpoint difference | 0.000419353 | 0.0483871 |
| Largest endpoint difference / strict bound | 0.432927 | 0.499990 |
| Largest absolute daily difference | 0.000193547 | 0.116129 |
| Exact complete-day equality | 0/6 | 0/6 |

The strict bound was not widened after observing values, and the broader
common-latent-input diagnostic did not rescue any failed strict check. All
sampled messages use integer complex packing with spatial differencing. The
supported full-bin/reference-error bound and declared float32 arithmetic
scenario establish conditional compatibility; they do not identify the
historical producer's exact executable or prove actual member participation
from metadata alone.

Do not describe these differences as negligible without a predictor-level
assessment. On February 20, precipitation changes from **1.796774 to 1.912903
mm/day**, a **0.116129 mm / 6.46%** increase relative to the retained individual
mean. The largest relative daily soil difference is approximately 0.0811%.
Log transformations, standardization and interactions can alter the practical
effect. Model equivalence and predictive effects were not tested.

An independent calculation, importing no candidate arithmetic helper, used
exact rational sums and a different `math.fsum`/member-first daily order. It
agreed with all 48 endpoint and 12 daily results. The preserved daily table
reproduces exactly for soil and within 8.88e-16 mm for precipitation. This is
additional arithmetic verification, not a second independent forecast study.

## Measured cost and remaining gates

For exactly the same six pilot days and variables, the retained individual
native bodies total **138,327,530 bytes**. The new mean bodies total
**4,619,940 bytes**; their already-cached controls total **4,669,914 bytes**.
Thus a mean/control representation totals **9,289,854 bytes**, a **93.284%**
native-body reduction. These totals exclude indexes, receipts, filesystem
allocation, all other origins and the rolling historical bridge. The 60-field
experiment itself downloaded 5,818,572 native bytes plus 160,336 index bytes.
Reused controls consume existing storage rather than new download bytes.

The read-only 12:58 p.m. preservation review found approximately 81.76 GiB
available, above the joint conservative 70.125 GiB allocation. Candidate
retention was approximately 12.69 MiB before the independent replay artifacts;
subsequent verification records remain subject to the same 128 MiB cap. These
observations do not grant full-history retained/scratch capacity.

The independent index controller remains running with one known quarantined
individual-member parent and no native-extraction or complete-release
authorization. Its 12:55:45 p.m. checkpoint recorded 65,024 visited tasks,
65,023 qualified, one quarantined and 17 complete origin plans, out of 173,600.
Its state is a dated observation, not a frozen scientific release dependency.
Valid mean/control fields at the quarantined issue/lead do not repair p15 or
make the original 31-member release complete.

Proceed in this order:

1. Specify the proposed scalar predictor representation explicitly: derived
   physical mean, control inclusion, precision, native evidence retention and
   member-level capabilities. Keep the original contract until that decision
   is recorded; do not describe the candidate as lossless member compression.
2. Check the fixed intended transformations, training-only standardization,
   interactions and near-zero precipitation behavior using the preserved
   reference. Freeze practical acceptance criteria before extending the sample;
   numerical packing compatibility alone is insufficient.
3. Before any all-origin campaign, calculate exact index-derived native costs,
   retained/scratch/shared capacity, cumulative spending including this closed
   experiment, and failure handling. Qualify every consumed mean/control field,
   its count, physical support and availability. Keep failed origins explicit.
4. Resolve the historical CFS numerical-edition/release and early soil-quantity
   questions against actual evidence. Preserve the recovered-original-NLDAS
   requirement. Provider acknowledgments and current access do not close these
   gates. Any alternative assumption requires a recorded scientific decision.
5. Only after source, representation, coverage and storage qualification,
   assemble/replay the shared 1993-based origin views. Rolling history requires
   its own distinct daily issues; a long forecast from one issue is no substitute.
   Retain the existing nine-model synthetic qualification. Calibration and
   full-data replacement fits remain later stages with their existing gates.

This stage completes its finite experiment and reproducible analysis; it does
not leave a numerical pilot running or claim the eventual input collection is
ready.

## Evidence and reproduction

Runtime root:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/
  gefs_mean_control_qualification_20261209_r01/
```

| Artifact | SHA-256 |
|---|---|
| `manifest.json` | `33824ca57c8654e27ecaca63fc141b294c22e41f3d72aede2be05ea8847f337d` |
| `indices_plan.json` | `890a7f26d0642f7f922b082cf301720eaa0760f7b4ebfbeabe9e7f9de2041c3b` |
| `native_plan.json` | `d96b22ebadd8b05f0b5806eb260f3747f10da8914f41f58e4b4a9b345c3bd4d9` |
| Closed `requests.jsonl` | `ff21b497e85f21aa35bd4bb06cc2cc5767914713ee2237cc337adaed066e1c41` |
| `analysis.json` | `2f576f24ece93cd95964af3336b83ac4d26c689a798bad1390f0ed21ae77d744` |
| `independent_replay.py` | `9bddf02bac5a03f3519decd5c502588431248a285c3576e89847369d84acbe2c` |
| `independent_replay.r01.json` | `b7c7344ea410098f07621f3ca51c73aae5273ed8a9043b323803bbd88aeaa90f` |

The directory also retains source copies, per-phase authorizations/receipts,
native/index response evidence, the preservation baseline,
`connected_checks.r02.xml`, `replay_receipt.json` and independent review
artifacts. Earlier failed development test reports are preserved separately
and are not the final verification result. The frozen manifest binds all
three executed modules and the original qualified accounting/transport.
`root_closeout.r01.json` separately records the preservation, ledger,
article-head, live-controller and capacity verification at 1:00:50 p.m.
Pacific. The independent replay script rechecks arithmetic and artifact
identities without importing the candidate arithmetic helper; it does not
claim a second independent native decoder or tolerance derivation.

Using the original GEFS environment, run the frozen collector with `verify`
or `replay` for offline verification. `replay` refuses network and checks the
retained result exactly; it creates no fresh download allowance. The acquisition
phases cannot be restarted because their exclusive markers already exist.
From the repository root, run:

```sh
/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python -B -m pytest -q \
  tests/python/test_qualify_gefs_mean_control.py \
  tests/python/test_gefs_mean_control_math.py \
  tests/python/test_gefs_mean_control_reference.py \
  tests/python/test_gefs_mean_control_transport.py
```

For independent arithmetic replay, use `python3` with the runtime's
`independent_replay.py --output` and a **new** output path. The retained result
is immutable; a rerun must not overwrite it. The audit/reference script and
source-neutral documentation make no HTTP requests by default.
