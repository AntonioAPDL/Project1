# Adopted study-input scope

On December 17, 2026 (Boston date), the owner answered **“Adopt all four
recommendations (Recommended)”** to the source-scope decision. The
[approval record](../../config/study_input_scope_approval_20261217.json) binds
that response to the exact reviewed proposal. The
[current study-input release](../../config/current_study_input_release.json)
records acceptance separately from the preserved proposal and numerical archive.

| Source decision | Adopted treatment | Retained qualification |
|---|---|---|
| NWM | Reach 17682474 across the prepared versions | Gauge association outside the published v2.1.6 crosswalk is an explicit inference; unchanged routing geometry at every version is not established. |
| GloFAS | Set aside 2022-01-03, 2022-03-04, 2022-03-19 and 2022-04-03 | Later archive generations do not establish unchanged issue-time values. Keep their files and original planned roles. |
| GEFS | Use the documented archive/public-stream reconstruction and existing physical mean/control operators | Preserve the publication inference, previous-day cycle and labelled historical exception; do not claim exact first-publication timestamps or independent proof of every member's participation. |
| NLDAS–GEFS history | Retain unadjusted physical values as a heterogeneous-source predictor | No concurrent overlap, estimated source-bias mapping or equality of soil processes is asserted. |

Previously approved retrospective training histories, labelled NWM gap fills,
quality masks, revision exclusions and the western GloFAS cell as a coarse basin
proxy are preserved. No source value is altered, duplicated or downloaded.

## Accepted input eligibility

| Planned role | Original catalogue | Accepted input scope |
|---|---:|---:|
| Calibration | 21 | 21 |
| Separation | 3 | 2 |
| Assessment | 23 | 20 |
| Illustration | 4 | 4 |
| Total | 51 | 47 |

The excluded dates comprise one separation date and three assessment origins.
The accepted planned assessment origins include seven wet and thirteen dry
origins. All 51 catalogue entries remain recorded; only the 47 retained entries
have accepted primary input scope. Planned roles and their counts do not approve
the calibration protocol, thresholds, numeric priors or fitting budget.

## Reproducible effective-input definition

The adopted release references the existing **base numerical release plus the
retrospective-history policy plus the selected GloFAS spatial overlay**. It also
binds the selected-array manifest, independent readback and existing model-input
checks. The original base release alone contains the earlier GloFAS cell and
must not be substituted for this composite. Models retain the common 1993
history, masks and fixed physical operators through the existing preparation
adapters. The numerical/preparation files keep their original statuses as
historical records; the new adopted-scope manifest governs source acceptance.

`adopt_study_input_scope.py` verifies the approval/proposal identity, derives the
47/51 eligibility register, checks the existing metadata chain and creates an
immutable acceptance record. It checks the selected cell, all origin mappings,
base-release identities and existing PASS receipts without re-extracting or
retesting the source arrays. Actual producers must still verify consumed array
identities at use. The release is a source-scope handoff, not a fitting manifest.

```sh
python3 -B scripts/adopt_study_input_scope.py \
  --approval config/study_input_scope_approval_20261217.json \
  --output /absolute/new/path/release.json
python3 -B -m unittest discover -s tests/python -p test_study_input_scope.py -v
```

Existing output paths are refused. Tests cover the accepted counts, all four
exclusions, approval identity, altered assumptions, evidence corruption and
refusal to invent calibration/fitting permission, new publication proof or data
changes. **Five adoption tests and five packet-compatibility tests pass.** The tests
read small metadata; no model fit or verification score is run.
Execution artifacts are under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/study_input_scope_adoption_20261217_r01/`.

## What advances next

**The source decision is complete; no waiting or further source approval is
needed for this scope.** Proceed to the finite prior/protocol decision: confirm
the predictor menu, lambda, family-specific uncertainty profiles and prior
construction, scoring weights, pooled/seasonal rule, numerical tolerance and
first-job budget. Prepare pre-1993 precipitation carry-in only if P1 is retained.
Then obtain the separately required full-history job approval and qualify the
actual production handoff within that job. Start with Gaussian M-T1 structure
screening if nomination remains open; use exAL M-T1 q.95 for the first demanding
quantile job after structure/profile agreement. Reuse successful candidate fits.

No calibration setting is selected here. No fitting queue is started, production
guard removed, existing result replaced or article file changed.
