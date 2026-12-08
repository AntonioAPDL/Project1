# Original NLDAS editions and the next recovery step

Date: 7 December 2026, America/Los_Angeles.

The user selected **recovered original editions only** for older NLDAS history.
The current NetCDF archive remains useful for physical extraction and comparison,
but documented conversion plus an assumed stable history is not an accepted
substitute. Input release and fitting therefore wait for eligible original
numerical editions or a separately agreed source.

## Public archive review

| Route | Evidence | Consequence |
|---|---|---|
| NASA original version 002 GRIB archive | The [August 2024 removal announcement](https://forum.earthdata.nasa.gov/viewtopic.php?t=5831) schedules complete public removal for 1 November 2024. A [March 2025 GES DISC staff answer](https://forum.earthdata.nasa.gov/viewtopic.php?t=5408) confirms removal. | A routine request to the retired NASA path does not recover the originals. This does not establish that internal archival copies no longer exist. |
| NOAA NLDAS archive | The [current public parent listing](https://ftp.emc.ncep.noaa.gov/nldas2/) exposes control_2dvar, ghcnDA_hr5NoahMP, phase1_ctrl_2dvar and rerun_2024. The previous bounded FTP check likewise did not recover the advertised nco_nldas directory. | No eligible original operational path has been recovered. The labelled rerun is not the original edition. |
| NOAA historical landing page | The [NLDAS homepage](https://www.emc.ncep.noaa.gov/mmb/nldas/) advertises retrospective and operational holdings, but does not supply a currently qualified original-data path. | Provider clarification about relocated or offline holdings could add evidence; another retry of the same missing path would not. |
| NSF NCAR d607000 | The [catalogue](https://gdex.ucar.edu/datasets/d607000/) describes a different Noah hydrological reanalysis covering 1948–1998. | Its Noah files are not recovered NLDAS-2 history through 2020; do not substitute by model name. |
| Current NLDAS NetCDF | Native point access succeeds; NASA documents conversion from earlier GRIB data. | Successful access and matching physical quantities do not meet the user's original-edition requirement without the missing archival provenance. |

This initial review establishes unresolved recovery, not worldwide absence of
every original copy. No third-party dataset was downloaded or adopted during
that initial review. The later
[bounded recovery package](weather_archive_recovery_execution_20261207.md)
recovered two original FORA forcing samples from a 2017 Boise State repository
commit. Both match their NASA metadata sizes and POSIX checksums. No original
Noah sample or complete historical pair was recovered. Public web
searches and pages are distinct from the capped direct source-data requests
in the daily-comparison receipts.

## Recovery evidence needed

Begin with a few original FORA and NOAH granules from 1993 and 2020, or original
point extractions whose source editions can be identified. Require the product,
edition, issue/valid interval, variables, coordinates, native time/units and
object/checksum or comparable archival identity. Establish the edition's
publication before the relevant 2021 study deadline.

Only after that small recovery succeeds should a full-history retrieval be
budgeted. For the proposed older-history boundary, the eventual request would
cover 1993-01-01 through the last agreed pre-GEFS day, including any antecedent
carry-in. The boundary itself remains a source decision.

Original numerical editions need not retain the same container if an archival
extraction is demonstrably derived from the identified original edition.
A general statement of format conversion does not establish that provenance.
The user has not authorized an unverified numerical-equivalence assumption.

## Concrete next step

The [provider request](original_nldas_recovery_request_20261207.md)
asks whether NASA or NOAA holds an offline original archive, a relocated
operational archive, or documented original point records. It starts with a
few sample granules rather than a large restoration.

The user explicitly authorized sending that exact request to NASA GES DISC.
It was sent through Gmail to gsfc-dl-help-disc@mail.nasa.gov on 7 December
2026 at approximately 20:28 Pacific. Private sent-message evidence remains in
the runtime record. No NOAA email or public forum post was sent. A provider
response is not itself input qualification: any recovered data still need
native and publication checks.

Meanwhile, independent numerical preparation, compact-output interfaces and
bounded current-source physical comparisons can continue. They do not make
the new historical input release ready.
