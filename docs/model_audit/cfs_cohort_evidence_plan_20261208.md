# Historical CFS cohort evidence: execution and acceptance plan

The retained evidence has been audited again and organized into **three source cohorts and two variables**. The current result remains UNKNOWN for original numerical editions and their availability before the study origins. This stage verifies and prepares the evidence needed for a defensible decision; it does not adopt CFS, relax the original-NLDAS requirement, acquire full history, fit models or change the article.

The common candidate prefix comprises 10,130 daily targets from January 1, 1993 through September 25, 2020. Its final soil endpoint is September 26 at 00 UTC. An identifiable numerical release available by **January 23, 2021 at 23:59 UTC**, the earliest origin, would satisfy the availability deadline for this shared prefix at every later origin. The historical values need not have been published in their observation year. The proposed September splice remains a candidate until the separate CFS–GEFS compatibility and complete-support checks pass.

## Completed work

The existing [historical-edition evaluator](../../scripts/cfs_historical_edition_assessment.py) was run against the original immutable manifest with both sockets and DNS disabled. All **22 retained source bodies**, three PDF derivatives, four sampled native message bindings and 14 documentary claims were verified. Source identities were unchanged before and after the audit; the original gates and candidate results were reproduced exactly. No new network or native-data request was made.

The explicit provider request was sent by the parent task only after the user's instruction to send it. The approved original six-question body, authorization and successful send receipt are retained. This subtask copied that approved body without alteration and sent no duplicate. The recipient is `datahelp@ucar.edu`; message/thread identifier is `1a258ab7f8fe052b`. No provider reply has been assessed by this subtask.

Runtime records are under:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/
  gefs_recovery_20261208_r01/source_evidence/
    coverage_report.r03.json
    coverage_matrix.r01.csv
    existing_evaluator_replay.r01.json
    boundary_observation_replay.r01.json
    provider_request.txt
    authorized_email_body.txt
    send_authorization.json
    sent_receipt.json
```

The compact coverage report binds the actual evidence paths and full SHA256 digests, approved request and receipt. The original manifest is
`cfs_source_decision_20261208_r01/edition_publication/evidence_manifest.r01.json`,
SHA256 `13ad0ca8087e5a02fcf3e8c586e42e5283018eb2775d5014614daf757cce963a`.
The original assessment is `assessment.r03.json`, SHA256
`40574cfb348f4503c975f5e53313dda34ef0b9818a27ec837391d3fdb25f75ee`.

## Exact coverage matrix

PASS in the processing column refers to product documentation, not a complete numerical edition or every day of native support. The modern September sample does not establish January–March 2011 native headers.

| Cohort and variable | Defined processing and existing sample | Original numerical edition | Release bound before earliest origin | Evidence still needed |
|---|---|---|---|---|
| C1: 1993–December 2010, d093001 PRATE | Average rate and NCAR filtering documented; January 1993 native sample passes. | UNKNOWN | UNKNOWN | Identify the corrected numerical/processing cohort, coverage and release, including the February 2010 distribution and interval-metadata notices. |
| C1: d093001 SOILM1 | Instantaneous 0–0.1 m volumetric field documented and sampled. Early total-versus-liquid export ancestry remains unresolved. | UNKNOWN | UNKNOWN | Bind the original field/export definition, numerical cohort and release to the covered parents. |
| C2: January 2011 continuation before operational handoff, d094001 PRATE | General modern processing documented; no native transition sample. | UNKNOWN | UNKNOWN | Identify the actual continuation stream, its averaging/grid processing, corrections, numerical edition and release. |
| C2: d094001 SOILM1 | General instantaneous-state definition documented; no native transition sample. | UNKNOWN | UNKNOWN | Establish actual grid, layer, water-phase/export definition, numerical edition and release for this continuation. |
| C3: continuation at/after the handoff through September 25, 2020, d094001 PRATE | Modern processing documented; September 2020 native sample passes. | UNKNOWN | UNKNOWN | Identify the numerical/processing cohort and revisions across the consumed period, with an adequate release bound. |
| C3: d094001 SOILM1 | September 2020 layer/operator sample passes; pinned NOAA export code corroborates total-water interpretation. | UNKNOWN | UNKNOWN | Bind the field/export definition and identifiable numerical cohort to their covered periods and release history. |

The deadline applies to the candidate numerical edition, not the publication date of a generic collection description. Current catalogues report July 2010 modification dates for the two January 1993 parents and October 2, 2020 dates for the September 2020 parents. All precede the earliest origin, but no candidate-bound release evidence has yet been accepted. DataCite's collection publication years, 2010 and 2011, establish old collections without identifying their current numerical editions.

The source identifiers in the JSON matrix link each cell to actual retained provider documents: NOAA's hourly-series definition; NCAR's early and modern processing FAQs; the two collection descriptions; NWS implementation notice 10-55; NOAA's 2011 known-issues document; the sampled parent catalogues; and the existing native observation report. The soil cells additionally retain the pinned NOAA exporter and conversion mappings. These sources are reused rather than requested again.

## A necessary correction to transition handling

The March 30, 2011, 12 UTC operational implementation is an **initialization/production boundary**. It is not a universal valid-time boundary. A six-hour forecast initialized at 06 UTC may be valid at noon while still preceding the announced handoff. Native reference time, valid endpoint and averaging interval therefore need separate fields.

There is a second boundary issue: the early selected-hourly collection includes its January 1, 2011 midnight endpoint. December 31 daily integration and right-endpoint soil aggregation can require a next-month midnight value. A simple rule rejecting every early-source value dated January 2011 is too strict.

The new, prospective [time-contract helper](../../scripts/cfs_cohort_time_contract.py) separates these quantities. It validates supported short-forecast times and physical temporal operators, classifies announced operational timing by reference UTC and leaves actual stream ancestry, edition, availability and adoption UNKNOWN. It does **not** assume that all monthly parents are partitioned by initialization month or by valid month. Parent membership must be established from the actual retained file/message receipt. Adjacent-month boundary candidates are not rejected merely from a plausible filename convention.

Four retained native observations were independently bound by message range and SHA256 and passed this helper:

| Actual observed parent | Initialization UTC | Valid endpoint UTC |
|---|---|---|
| prate.gdas.199212.grb2 | 1992-12-31 18:00 | 1993-01-01 00:00 |
| soilm1.gdas.199212.grb2 | 1992-12-31 18:00 | 1993-01-01 00:00 |
| prate.cdas1.202009.grb2 | 2020-09-30 18:00 | 2020-10-01 00:00 |
| soilm1.cdas1.202009.grb2 | 2020-09-30 18:00 | 2020-10-01 00:00 |

These observations demonstrate real month-crossing membership for those exact files. They do not establish a universal monthly partition or supply observed December 2010/March 2011 transition headers. The latter cases are explicitly labelled prospective fixtures in the new [tests](../../tests/python/test_cfs_cohort_time_contract.py).

The earlier frozen classifier and assessment remain unchanged. Their actual January 1993 and September 2020 classifications are unaffected. Before a native 2011 pilot, use the new time distinction and independently bound parent membership; do not reuse a valid-time-only label as evidence of operational stream identity.

## Acceptance of a provider response

Review the response against each of the six cells, rather than accepting an archive-wide assurance without scope. Record exact period, variable, stream/grid, processing/corrections, numerical edition, release-time precision, transformations and exceptions.

| Response or recovered evidence | Disposition |
|---|---|
| Authoritative statement identifies a numerical/processing cohort, its covered fields/periods and release no later than the deadline | PASS for those cells only. A cohort statement can suffice without daily historical checksums or a deployed executable. |
| Documented migration changed locations, names, storage or lossless compression while preserving decoded fields | Treat container differences separately from numerical edition; retain the migration statement and any provided integrity records. |
| Conversion changed values through rounding, interpolation, analysis revision or reprocessing | Identify the altered edition and release date. Do not call it the recovered original edition. A reconstructed-equivalence route requires an explicit methodological decision and predefined tolerance. |
| Only part of a period or one variable is covered | Qualify the supported portion and retain exact gaps. No interpolation of provenance across a missing cohort. |
| Same institution/model family, current modification date or collection issue year only | Keep edition/publication UNKNOWN. |
| A known candidate edition became available after the relevant origin | FAIL for that origin; do not relabel the edition or valid date. |
| Response is undated, contradictory or cannot identify the numerical cohort | Keep the affected cells UNKNOWN and prepare one precise unresolved-question list. No automatic follow-up message is sent. |

The exact hour of an old release is unnecessary when an authoritative upper bound lies safely before January 2021. The existing offline evaluator accepts candidate-bound provider cohort statements, release manifests or historical receipts. It must not be supplied invented version identifiers or a manually asserted unchanged-history assumption just to obtain PASS. Provider evidence must cover the actual consumed history, not only the four demonstration parents.

## Finite alternative if NCAR cannot establish lineage

Use **one alternative institutional route: NOAA NCEI's original CFSR/CFSv2 time-series holdings**, already advertised in the retained NOAA product page. Its body identity is SHA256
`b2b601482f763e8a89403d8ac44c0f1abfc228398a557c7d013dd59db98ba459`.
The exact advertised HTTPS landing pages are:

- [CFSR original time-series holdings](https://www.ncei.noaa.gov/oa/prod-cfs-reanalysis/index.html#time-series/).
- [Operational-analysis time-series holdings](https://www.ncei.noaa.gov/oa/prod-cfs-operational-analysis/index.html#time-series/).

The existing NOAA correction notices establish that identifiable early distributions existed, but do not bind every present NCAR parent to those distributions. The potentially closing evidence is a dated NCEI cohort/release record or original-file provenance that covers the required variables and periods and identifies an edition available before January 2021. An ordinary current directory listing is insufficient.

Any future access must be registered against prior service and attempt history. Earlier NCEI catalogue calls timed out; the NCAR THREDDS host remains closed. This plan does not reset those histories, substitute a new hostname to evade a closure or authorize full-file retrieval. Start from the already advertised archive route only if a specific missing evidence item can be obtained. No additional generic documentation request is proposed now: another broad product page would not close the numerical-edition gate.

If a viable NCEI original cohort is identified, compare a predefined small native sample with the NCAR candidate only after mapping their documented record filtering. NOAA originals can contain spin-up or duplicate records excluded by NCAR; whole-parent byte equality is not the acceptance criterion. Numerical agreement corroborates the mapping but cannot alone establish publication availability.

If neither provider nor this named archive can establish an eligible cohort, retain UNKNOWN and present an explicit choice: defer the affected preparation under the original-edition requirement, narrow the study to demonstrably supported coverage, or approve a clearly defined reconstruction assumption. Do not silently change the study's historical-information assumption. Qualifying an alternative CFS route does not mean original NLDAS editions were recovered.

## Verification and next order

The new time helper passed **41 tests**, covering month-crossing endpoints, January continuation, the two sides of the March initialization boundary, malformed/naive times, offsets, spin-up and unsupported leads, interval inconsistencies, unknown parent membership and preserved UNKNOWN source-eligibility states. Its connected run with the existing 62 edition tests passed **103 cases**. Four real retained boundary observations also passed, with no network access. No additional tests were added solely to mirror this documentation matrix.

```sh
python3 -m pytest -q tests/python/test_cfs_cohort_time_contract.py

python3 scripts/cfs_historical_edition_assessment.py \
  --manifest /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_source_decision_20261208_r01/edition_publication/evidence_manifest.r01.json \
  --output /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_recovery_20261208_r01/source_evidence/existing_evaluator.user_replay.json
```

Next, assess any response against this matrix while completing the independent bounded GEFS transport qualification. Once the applicable source gates pass, qualify the actual 2011 native transition and the predefined seasonal/CFS–GEFS compatibility sample. Full-history acquisition and a common input release follow only after those checks, complete support and a combined storage budget are settled. Model calibration and replacement fits remain later stages.
