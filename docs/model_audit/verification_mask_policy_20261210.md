# Verification-outcome quality policy

Date: December 10, 2026. The owner authorized implementation of the preparation
plan and the decisions needed to complete it. This record adopts an outcome
quality policy before model comparisons. It does not adopt historical training
editions, fit models, change the article or replace any original evidence.

## Decision and scientific basis

The primary outcome rule requires the unchanged numerical daily operator and
**Approved** status for every supporting instantaneous observation. Native
qualifiers may be absent, empty, or `REVISED`. `ESTIMATED` and any other qualifier
exclude the affected closed daily interval from the primary outcome mask.

This treats a revision as a corrected record rather than a reason to reject an
otherwise approved observation. The official USGS surface-water revision
procedures describe reanalysis of affected computed discharges, application of
the Revised qualifier and reapproval of the affected period. Approval and the
qualifier therefore convey different information. The USGS API documents
Approved as having completed processing review and describes qualifiers as
additional conditions, including estimated values.
([USGS revision procedures](https://water.usgs.gov/osw/RevisionsGuidance.html),
[continuous-observation schema](https://api.waterdata.usgs.gov/ogcapi/v1/collections/continuous/schema?f=html).)

Excluding estimated values from the primary analysis is this study's conservative
measurement-quality choice; it is not a claim that USGS discredits approved
estimates. Preserve all native flags and outcomes. The earlier
Approved/no-other-flag diagnostic remains a prespecified sensitivity mask,
including its original conservative treatment of empty arrays. No spelling,
case, comma-separated label or JSON-looking string is silently normalized into
an accepted qualifier. Native arrays of strings are interpreted directly, as
documented by the [official USGS Python client](https://doi-usgs.github.io/dataretrieval-python/reference/waterdata.html).

The numerical rule is unchanged: actual UTC-midnight samples at both ends,
finite nonnegative discharge, no interval longer than one hour, and trapezoidal
integration over exactly 86,400 seconds. There is no interpolation at missing
midnights. The midnight sample supports both adjacent days, so an estimated
midnight legitimately excludes both closed daily integrals.

Policy identity: `approved_utc_discharge_allow_revised_exclude_estimated_v1`.

## Existing evidence and results

The policy consumes only the hash-bound verification packet at:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/
  physical_input_readiness_20261210_r01/gauge/verification_r01/
```

It reuses all 25 native archives and the separately reproduced Decimal daily
integrals. The source packet, original candidate masks, original HOLD/PASS
receipts and lossless native records are unchanged.

| Outcome scope | Numerically complete | Primary policy | Earlier strict sensitivity |
|---|---:|---:|---:|
| Distinct dates, of 729 | 721 | 719 | 718 |
| Origin-target pairs, of 1,428 | 1,414 | 1,410 | 1,408 |

The primary rule includes the corrected and approved observations on December
13, 2021. It excludes the numerically complete estimated-observation days
November 21–22, 2022. Eight dates remain numerically unavailable: June 4–5 and
October 19–20, 2021; July 23–24 and August 3–4, 2022. The four missing native
midnights and their bracketing intervals are documented in the
[original qualification notes](verification_gauge_qualification_notes_20261210.md).

| Role | Origins | Primary pairs, days 1–8 | Primary pairs, days 1–28 | Origins complete under primary, 28 days |
|---|---:|---:|---:|---:|
| Calibration | 21 | 168/168 | 582/588 | 18 |
| Separation | 3 | 24/24 | 84/84 | 3 |
| Assessment | 23 | 178/184 | 632/644 | 18 |
| Illustration | 4 | 32/32 | 112/112 | 4 |

These are outcome-availability counts. The 8-day primary total is 402/408 pairs;
the 28-day total is 1,410/1,428. They are not final common comparison counts.
Those additionally require complete, qualified native forecast support and
declared model availability. A model's failure must not silently improve its
denominator. Partial observed origins are retained with explicit target masks;
complete-origin counts are supplementary descriptions. Overlapping target
periods do not provide independent statistical replicates.

## Production and independent verification

The new producer and independent auditor are:

- [prepare_verification_mask_policy.py](../../scripts/prepare_verification_mask_policy.py)
- [audit_verification_mask_policy.py](../../scripts/audit_verification_mask_policy.py)
- [policy tests](../../tests/python/test_verification_mask_policy.py)

The producer first calls the existing independent Decimal/calendar/native-ledger
auditor. It then computes primary flags directly from native samples and proves
that the old numerical and strict sensitivity masks are unchanged. The new
independent policy auditor imports no quality-policy producer functions. It
reinterprets native flags, rebuilds the daily and origin-target masks, and checks
all eight role/horizon summaries, exclusion dates and receipt counters. Native
hashes and exact calendar identities must agree in both paths.

Twenty-five offline tests passed before live execution. They cover revised,
estimated, empty, unknown and misleadingly encoded flags; provisional values;
missing and shared midnights; unreviewed native containers; unchanged original
objects; role/horizon denominators; altered retained bytes; and ambiguous
boolean encodings. A socket guard prevents network use.

```sh
python3 -m pytest -q tests/python/test_verification_mask_policy.py
```

The separately admitted resource authority allowed the following offline
commands. Both have completed successfully and write fresh outputs only:

```sh
python3 -B scripts/prepare_verification_mask_policy.py --write
python3 -B scripts/audit_verification_mask_policy.py --write
```

Outputs belong to the new `source_shared_release_20261210_r01/history/`
allocation, under `verification_policy_r01/`. The three compact CSV tables total
113,972 bytes before their bounded receipts and independent report. They contain
daily outcome policy, all 1,428 origin-target eligibility rows and role/horizon
counts; they do not duplicate the native observations or full model arrays.

For later read-only reproduction, import the producer's `build()` or the
independent auditor's `verify()`. Do not overwrite the exclusive-output packet.
The independent actual replay returned **PASS** for all 25 native archives,
729 dates, 1,428 pairs and eight role/horizon summaries. Both commands recorded
zero network requests and zero fits. The original packet remained unchanged.
The command examples above do not authorize overwriting existing outputs or
writing outside the admitted allocation.

## Scope that remains open

Current approved or revised verification outcomes cannot establish which
historical gauge values were available at a model's information deadline.
This packet never populates training history. USGS describes `last_modified`
as database refresh time; it need not mean the measurement changed and does not
serve as an original publication date. The historical training cohort and its
source-specific endpoint remain separate qualification work.

The new policy resolves the previously pending quality interpretation in
[Stage D1 of the shared-release plan](source_qualification_to_shared_release_plan_20261210.md).
It does not resolve weather editions/publication, spatial correspondence,
forecast support, calibration choices or permission to fit replacement models.
