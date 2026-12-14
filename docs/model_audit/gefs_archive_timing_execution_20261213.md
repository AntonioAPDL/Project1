# GEFS archive dates and historical gauge editions: execution and next actions

December 13, 2026, Pacific. Implements the
[targeted evidence plan](source_timing_execution_plan_20261213.md) after the
completed numerical input checks. The
[execution receipt](gefs_archive_timing_20261213.json) retains exact input,
output, code, test and private contact-receipt identities.

## Result

The complete retained GEFS metadata has been reconciled. **All forecast fields
have object timestamps before their consuming cutoff. Nine historical objects
have later timestamps and need a scoped resolution.** A timestamp exception
does not establish that the numerical values changed. This audit neither
accepts those editions nor substitutes different inputs.

| Component | Reconciled support | Object dates after cutoff |
|---|---:|---:|
| Forecast precipitation | 11,424 fields; all 51 origins, 28 days | 0 |
| Forecast soil water | 11,424 fields; all 51 origins, 28 days | 0 |
| Recent historical precipitation | 6,568 fields; 821 daily targets | 9 |
| Recent historical soil water | 6,568 fields; 821 daily targets | 9 |
| Unique combined support | 35,184 fields; 17,592 parent objects | 18 fields / 9 parents |

The historical and forecast domains share 800 fields, already counted once in
the combined total. All 35,184 fields have retained metadata links; 35,166
(99.949%) have dates no later than their earliest consuming deadline. No object
timestamp precedes its stated model issue. Five parent ETags have a multipart
suffix; all five are among the exceptions. No ETag is treated as a universal
whole-file MD5 checksum.

The minimum forecast timestamp margin is **77,040 seconds (21 h 24 min)**.
This concerns retained object dates, not verified historical public access.
The current archive's metadata cannot by itself establish when public
permissions were granted, the exact first publication time, or the deployed
model executable. Those are distinct claims, not reasons to discard the
positive object-date evidence.

## Exact historical exceptions

The [nine-object table](gefs_archive_timing_exceptions_20261213.csv) gives full
URLs, ETags, sizes, modification dates and earliest affected origin.

| Historical target | Weather issue | Objects | Recorded modification dates (UTC) |
|---|---|---:|---|
| 2021-02-06 | 2021-02-04 00 UTC | Perturbed mean at 72 h | April 6, 2021 |
| 2021-03-06 | 2021-03-04 00 UTC | Mean and control at 54, 60, 66, 72 h | March 24 and April 7, 2021 |

Each parent supplies one precipitation and one soil field. A field's governing
deadline is the earliest origin that actually consumes it, accounting for
historical reuse and history/forecast overlaps.

| Origin | Historical fields with dates after that origin's deadline |
|---|---:|
| 2021-02-07 | 2 |
| 2021-02-22 | 2 |
| 2021-03-09 | 18 |
| 2021-03-24 | 10 |

The 32 affected field/origin uses above involve 18 unique fields, not 32
different fields. The other 47 origins have no such date exception. This
does not mean 47 complete scientific input bundles have been accepted: other
source-history and publication criteria remain unresolved.

## What was checked

The producer joins every catalog field to an accepted historical manifest or
retained forecast provenance. It checks field identity, variable, native hash
and byte count, parent URL, range, size, ETag, UTC modification time, issue,
lead, ensemble role and all origin consumers. The historical native-generation
verification is inherited from the previously accepted numerical packets;
no raw GRIB body was decoded again. Forecast payload hashes are matched anew
to the retained range receipts and catalog.

The evidence categories remain explicit: 22,848 fields have retained range-GET
headers; 1,902 have explicit retained HEAD headers; two have exact closed HEAD
events checked against their hash-bound ledger; 10,414 have frozen parent
records; 18 have previously bound retained parent identities. These counts
describe receipt formats, **not** the distribution of the date exceptions.
Index-file dates are never substituted for GRIB-parent dates.

All **22 focused tests passed**. The separate read-only reader imports no
producer or model code and independently verifies all **29,301 input document
identities, 35,184 joins, 17,592 parent rows and 102 origin/role rows**. It
confirmed the same 18 exceptions. Producer and final independent replay took
33.7 and 30.1 seconds, respectively, under unchanged 768 MiB memory, 180 CPU
second and 300 second wall limits. Their file-read totals were 480,886,989 and
453,225,264 bytes, within the 512 MiB bounds.

The complete evidence packet occupies about **14.53 MiB allocated** within the
16 MiB stage limit; the enclosing control namespace remains below 32 MiB.
There were no new scientific-data requests, native-body copies, model fits,
source promotions or article edits. All six protected user files and the clean
article HEAD `b4a0b1f073dfb8658160ca4d98b8d29644b5c701` were verified unchanged.
The original source view r03 is retained unchanged. A separate partial-evidence
claim links these new facts to its four GEFS profiles without qualifying its
scientific status fields.

Qualification initially refused two older receipt representations, then the
first expanded-output construction exceeded the memory limit. Explicit receipt
handling and row-wise compression fixed the producer. The independent reader
also needed compact row storage to avoid retaining all expanded source JSON
at once. Those failed attempts produced no accepted packet or scientific
changes; the final independent replay passed within the original limits.

## USGS inquiry

The owner explicitly instructed sending the
[prepared station-specific inquiry](usgs_training_vintage_inquiry_20261213.md)
to the California Water Science Center's verified public contact. It was sent
on December 13, Pacific, and Gmail returned a SENT receipt. The exact prepared
text is preserved; its original preparation status describes the earlier stage.
The private delivery receipt stays outside Git.

The question concerns station 11160500, discharge parameter 00060, historical
subdaily values and approval/revision records needed to distinguish data
available at 2021–2022 cutoffs from later editions. No additional NASA, NOAA
or NCAR reminder was sent. A reply must be evaluated for its actual station,
parameter and period; it cannot authorize fitting or silently alter the agreed
availability policy.

## Next actions and decision rules

1. **Resolve the nine exact GEFS objects.** First seek retained or independently
   archived copies, preserving original issue, field, cell and daily definition.
   Compare selected-message hashes and decoded physical quantities; a matching
   name or grid alone is insufficient. Provider-supported evidence that a later
   archive copy preserves the earlier issued values can resolve numerical
   equivalence, but any historical availability claim still needs its stated
   basis. A later timestamp alone is insufficient to declare the values wrong.
2. **Use a narrow fallback only if recovery fails.** Prepare a fixed rule for a
   complete earlier-issued GEFS forecast at those historical targets, together
   with its extra lead and timing evidence. Qualify both variables and the full
   daily support in a bounded pilot before changing the recipe. Do not silently
   interpolate, substitute a different soil layer, use another generation, drop
   unfavorable origins, or decide from river forecast scores. The existing
   input arrays remain intact while alternatives are assessed.
3. **Resolve historical source evidence in parallel.** Assess the pending NLDAS
   scientific-cohort response under the already agreed provider-supported
   equivalence criterion. Assess the new USGS response for available editions
   and revision periods. Continue the scoped NWM correspondence and GloFAS
   numerical-generation/publication reviews using their existing evidence;
   do not restart the complete GEFS collection or redo completed model checks.
4. **Prepare missing histories once their collection prerequisites pass.** The
   older NLDAS prefix still needs 331 months (993 proposed request slots), and
   the gauge history needs 335 windows (10,188 missing dates). The combined
   1,328 request slots / 334 candidate batches are planning quantities, not
   running jobs; they exclude any newly designed GEFS recovery requests.
   Collection requires a qualified live callback, immutable source decision,
   fresh storage admission and a small pilot. Require full numerical support
   for final bundle acceptance, not as a circular prerequisite to collection.
5. **Accept bundles before calibration.** Reconcile all history, gauge,
   hydrological products and issued covariate paths for each origin. Keep the
   shared 1993 start, UTC definitions, physical averaging followed by log1p,
   common nine-model interface and chronological evaluation protocol. Freeze
   the common bundle identities before parameter selection. Replacement
   full-data fits retain the owner's separate approval requirement.

At the 22:30 PST check, `/data` had 69.75 GiB free and `/home/jaguir26` had
32.74 GiB free. This is not storage admission for a new collection. No new
collection or fitting job was launched in this stage, and zero of 51 complete
scientific model bundles are accepted. Provider response dates have no reliable
ETA. Waiting alone will not execute the missing-history jobs.

## Reproduction

The accepted local packet is:

```text
/home/jaguir26/project1_ucsc_phd_history_readiness_20261213_r01/gefs_source_timing_r01/
├── audit_r01/summary.json
├── audit_r01/fields.jsonl.gz
├── audit_r01/input_references.json.gz
├── audit_r01/parents.csv.gz
├── audit_r01/origins.csv
├── independent_readback.json
├── gefs_timing.scoped_claim.json
└── unit_tests.log
```

From the repository root:

```sh
python3 -B -m unittest discover -s tests/python -p test_gefs_archive_timing.py -v
python3 -B docs/model_audit/gefs_archive_timing_20261213_reproduce.py /home/jaguir26/project1_ucsc_phd_history_readiness_20261213_r01/gefs_source_timing_r01/audit_r01/summary.json
```

The producer is `scripts/audit_gefs_archive_timing.py`. Its
`--output-directory` must name a fresh directory inside a separately admitted
empty evidence namespace; do not duplicate the full packet inside the already
occupied 16 MiB namespace. Read-only replay is sufficient to verify this result.

Primary interpretation: [AWS system-defined metadata](https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingMetadata.html)
distinguishes object creation/modification from public availability and notes
the multipart upload-initiation exception. [NOAA's GEFS system description](https://emc.ncep.noaa.gov/emc/pages/numerical_forecast_systems/gefs.php/)
documents the September 23, 2020 operational v12 implementation; it does not
identify every archived object's deployed executable. [USGS revision guidance](https://water.usgs.gov/osw/RevisionsGuidance.html)
documents revisions to approved records, motivating the station-specific
question. These are documentary sources, not recovered historical data editions.
