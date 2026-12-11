# Final GEFS origin: explicit composite-to-reader adapter

December 10, 2026. This is an offline numerical interface qualification for the
December 25, 2022 forecast origin. It does not accept historical source editions
or publication timing, assemble a complete model-input release, change the
article, or fit a model.

The [completed supplement](gefs_held_origin_completion_20261210.md) has its own
`gefs_held_origin_composite_numerical_proof_v1` schema. The older versioned
converter accepts `gefs_future_mean_origin_candidate`; those schemas are not
interchangeable. The old converter and completed acquisition records remain
unchanged.

## New interface and unchanged numerical checks

The new [Python adapter](../../scripts/prepare_composite_weather_summary.py)
checks the real composite proof, completed execution, original and supplemental
authorities, original manifest/catalogue, retained parent records and independent
native replay. It independently replays the two settled durable ledgers and
compares their spending with the retained counters. It verifies 224 distinct
ordered parents, 448 variable/role/lead slots and exact membership of 188
inherited and 36 supplemental parent records. The supplemental ledger must
contain exactly its 72 inventoried native requests, without duplicates. Changed
files, wrong origin/kind, incomplete records, changed source identities or
promoted capability flags refuse conversion.

The adapter writes a new, explicitly named
`gefs_composite_mean_weather_input_view_v1` plus
`gefs_composite_retained_native_provenance_v1`. Their records are projections
of the existing composite evidence; neither impersonates an older completion
schema. The original composite proof and all source paths remain bound by the
new profile. The new view is supplied only through the explicitly reviewed
composite entry point.

The [R entry point](../../scripts/prepare_composite_weather_summary.R) uses the
unchanged `vws_numeric_engine` from the frozen versioned converter and its
unchanged original numerical oracle. Their source hashes are pinned. The
existing expression-parity check still runs. This reuses the original native
metadata, range/cache, fixed-node, unit, calendar, daily composition and
conditional numerical-bound checks. Native GRIB decoding is not repeated.

The numerical engine writes its ordinary unqualified typed summary and receipt;
the outer composite profile/readback additionally identifies the actual new
Python/R adapters and real composite ancestry. The engine's converter identity
therefore denotes the reused numerical engine, while the outer receipt denotes
the actual new entry point. The input view's kind remains explicit throughout.

The persisted RDS is read again by the actual typed weather validator. The
readback requires 28 rows, 17 daily columns, 448 native-field references and
identity of all 56 physical means and 56 conditional bounds with the retained
producer table. These bounds remain conditional representation error bounds;
they are not forecast uncertainty or member spread.

## Execution limits and preservation

The new conversion allocation is 4 MiB within
`qualified_input_preparation_20261210_r01`. Exclusive paths prevent a second
execution from overwriting the first. A shared resource lock is held for initial
retention and compact closeout, and released during the offline R work. Only one
R child is launched, with a 180-second deadline and an 8 KiB combined output
bound. It uses `/usr/bin/Rscript --vanilla` and the previously qualified R/package
environment evidence. A failed or interrupted conversion is preserved; there is
no automatic retry, source request, alternate native decoder or fitting path.

Composite acquisition costs remain 30,469 attempts and 2,224,640,572 charged
response-body bytes, with zero uncertain body bytes. The old transport did not
measure raw HTTP-header bytes, and the adapter does not relabel its body count
as total traffic. This new adapter makes zero requests and starts zero fits.
Source adoption, source-edition and historical-availability qualification,
fitting authorization and common-input-release acceptance remain false.

## Tests and reproduction

Twenty-one new Python tests passed before the first conversion. Their finite
synthetic files are explicitly provenance fixtures, not invented native GRIB
data. They check schema/origin refusals, missing/duplicate and wrong-role
records, changed native/source/ledger identities, changed independent ancestry,
preserved uncertainty, unsettled or excessive ledger charges, child timeout and
bounded output, and exclusive output refusal. The actual numerical checks use
the already qualified, unchanged numerical engine; the actual final-origin
conversion supplies its retained native evidence.

```sh
python3 -B -m pytest -q tests/python/test_prepare_composite_weather_summary.py
python3 -B scripts/prepare_composite_weather_summary.py \
  --proof /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/physical_input_readiness_20261210_r01/gefs/completion.json \
  --verification /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/physical_input_readiness_20261210_r01/control/gefs_forecast51.verification.json \
  --run-receipt /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/physical_input_readiness_20261210_r01/gefs/run.receipt.json \
  --r-environment /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_service_recovery_20261209_r01/consumer_r01/r_environment.json \
  --output /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/qualified_input_preparation_20261210_r01/conversion/final_origin_r01 \
  --repo-root /data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/qualified_input_preparation_20261210
```

The second command requires the admitted new allocation and an unused output
path; it is not a command to rerun an executed packet. Exact executable source
identities, real readback result and elapsed time are recorded in the exclusive
conversion profile and execution receipt. The combined execution record reports
actual completion separately from this interface specification.

## Actual offline result

The single admitted conversion completed **PASS**. The qualified R child took
**4.507 seconds** and reached **142,620 KiB peak resident memory** (about
139.3 MiB, measured with `getrusage(RUSAGE_CHILDREN)`). Its actual environment
matched the retained qualification: R 4.5.3, digest 0.6.39 and jsonlite 2.0.0.
The actual persisted reader passed all 28 × 17 daily entries, 448 native-field
references, 56 physical means and 56 conditional numerical bounds. It made no
network requests, repeated no native decoding and started no fits.

The exclusive conversion directory retained **2,215,682 bytes**, within its
4 MiB allocation. The compact separate process-measurement proof retained
another 844 bytes in the control allocation. The execution receipt records
success without replacing any original or supplemental acquisition receipt.

| Actual artifact in the new runtime | Bytes | SHA-256 |
|---|---:|---|
| `conversion/final_origin_r01/execution.receipt.json` | 1,023 | `ea7f89f0745220a6585e94a645da0c6c01896a59ca7a6314bd5b477762a99e15` |
| `conversion/final_origin_r01/readback.json` | 5,471 | `989b4c9485c28d255c025b0d011fe5c604c2653597c65f03e84ba2f0f99db533` |
| `conversion/final_origin_r01/typed/weather_summary.rds` | 21,748 | `4e6ef90c8faa1ebdc5f5e91507a61f66192021726d9a9544ccb8c314c43195fe` |
| `control/composite_conversion.measurement.r01.json` | 844 | `e26cb4fde52c14bdf5a9b5c23f0c9eb8e53b380a87f9ee3098bfd5b63aeaf0dd` |

This closes the final-origin composite-schema-to-typed-reader gap. Historical
source edition/publication qualification and the complete common input release
remain held under their separate requirements.
