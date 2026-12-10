# Retained NWM and GloFAS inputs across 51 forecast origins

## Purpose and authority

This offline audit expands the first-origin investigation to all 51 registered
origins, from January 23, 2021 to December 25, 2022. Numerical support, spatial
identity, numerical editions, historical source matching and publication
eligibility are separate criteria. A numerical pass does not qualify a source
for a reconstruction of information available at its historical cutoff.

No downloads, source substitutions, model fits or article changes are performed.
The existing article inputs and reference results remain unchanged. The
information deadline is 23:59 UTC on each origin day, as previously agreed.

## Findings

| Criterion | NWM | GloFAS |
|---|---|---|
| Forecast-origin coverage | 51/51 | 51/51 |
| Future UTC numerical support | 8 days × 7 members at each origin | 28 days × 51 members at each origin |
| Verified member-days | 2,856 | 72,828 |
| Native temporal operator | Arithmetic means of the retained UTC sample grids; 3-hourly for six v2.0 origins, hourly for 45 v2.1 origins | Native 24-hour means, labelled by the actual UTC interval start |
| Native-source comparison | Exact identities of two prior independent restricted-parser proof cohorts; small arithmetic comparisons replayed | Exact identities of two prior independent native GRIB proof cohorts, requests and cached matrices checked |
| Reach or grid | Operational ID 17684066 and historical ID 17682474 remain declared identities requiring independent correspondence evidence | Prior fixed-cell coordinate/index and numerical mapping verified; basin representativeness is a separate unresolved criterion |
| Numerical operational edition | Declared chronology only | Declared chronology only; `operational` requests and process identifiers do not alone certify numeric editions |
| Original publication by cutoff | Unknown | Unknown |
| Accepted source release | Held | Held |

The existing numerical histories were checked against four unique registered
physical source components, without retaining another copy of those histories.
All **540,764 history rows across the 51 views** have the expected calendar and
NWM/GloFAS source IDs. Their physical values agree with the components within
**3.552713678800501 × 10⁻¹⁵ m³/s**, below the retained independent arithmetic-proof
tolerance of 10⁻¹⁰ m³/s. Tiny differences arise from existing CSV serialization.
These histories are numerical source views, not accepted historical UTC and
publication-eligible observation masks.

NWM's six early origins use the v2.0 historical component. Each retains the
four explicitly approved earlier-issued fills: March 11, 2019 and March 15–17,
2020. The issue dates, cycles and two-, three- and four-day leads are preserved.
The v2.1 histories retain no such earlier-issued exceptions. Both components
retain actual forecast-fill versions, including fills predating the origin's
operational version. Thus the registered matching policy does not mean that
all historical fill rows use the origin's forecast version.

The GloFAS declared chronology comprises nine v2.2 origins, ten v3.1, 27 v3.2,
three v3.3 and two v3.4. The historical component is v2.1 HTESSEL consolidated
for nine early origins and v3.1 LISFLOOD consolidated for 42 later origins.
These names describe the retained matching recipe. Their equivalence to the
corresponding operational numerical editions remains to be demonstrated.

## Reproduction

Run from the repository using Python 3; no optional numerical decoder or
pickle execution is needed:

```sh
python3 -B -m pytest -q tests/python/test_audit_hydrological_origin_sources.py
python3 -B scripts/audit_hydrological_origin_sources.py plan
```

An explicit audit requires a fresh output child of the named runtime stage:

```sh
python3 -B scripts/audit_hydrological_origin_sources.py audit \
  --output-dir /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01/independent_input_20261209_r01/hydrological_sources.r05
```

Do not overwrite a prior run. The completed implementation run is
`hydrological_sources.r04`, containing:

- `audit.json`: 859,926 bytes, SHA-256
  `8ecb97d5e1592f25965ebf41bc4e38fd877da8bda2a8ef3687c2701fd9460bc8`;
- `source_by_origin.csv`: 19,958 bytes, SHA-256
  `41beea83e9a422799e26c890716570c71f3b17ae3ca227b16609934f1941bc5c`.

The report binds the actual producer, reused helper code, 498 retained evidence
identities and every origin's history/forecast matrices. Native archives are
stream-hashed. The 1,832,084-pair scalar NWM archive is not reparsed or
unpickled; GloFAS GRIB field values are not decoded again. The previous independent
proofs are reused only after their code, source identities and finite scopes
are checked, including receipt hashes pinned by the two pre-existing tracked
release records. No million-row source file is copied into the output. The report
has a 4 MiB JSON bound and refuses existing output directories.

The first two attempted executions refused their assumptions before creating
output: an earlier staging manifest differs from the final manifest, and exact
binary floating-point equality is too strict for a CSV round trip. Separate
failure records preserve these findings. The final run checks both manifests
and their exact matrices, and reports the observed arithmetic tolerance.

The targeted suite has **47 passing tests**. It covers both NWM cadences,
complete and incomplete final days, shifted clocks, date-only substitutions,
missing/duplicate members and dates, chronology boundaries, changed arithmetic
proofs, physical-history matching, approved exceptions, publication separation,
offline operation and exclusive output placement.

## Remaining evidence and next decisions

1. Establish the version-specific network correspondence between the two NWM
   reach IDs from native network metadata or retained download selection records.
   The scalar archive itself contains no reach ID.
2. Establish numerical-edition identity and original release/access evidence
   for each historical component and operational forecast source. Current file
   modification times and issuance dates do not establish original publication.
3. Map GloFAS `operational` requests and generating-process identifiers to the
   actual numerical editions. Keep hydrological model and historical component
   labels distinct from that missing certificate.
4. Extend the existing sampled historical UTC interval evidence to complete
   source histories and determine eligible historical endpoints. A numerical
   history ending on day T is not proof that its daily interval had finished and
   been published by T at 23:59 UTC.
5. Combine those results with gauge and weather qualification before accepting
   the first common input bundle. Do not launch model fitting from this report.

These requests are recorded in the JSON. No new provider message was sent.
