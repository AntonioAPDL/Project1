# GEFS historical exception recovery: actual results and handoff

December 13, 2026, Pacific. Implements the
[refined plan](gefs_exception_recovery_plan_20261213.md), starting from main
`9a9583fa130e52793385310d38e3065820563ae7`. The
[execution receipt](gefs_exception_recovery_20261213.json) binds the actual
requests, source snapshots, independent checks and held overlay.

## Findings and current decision

**Eight of the nine exceptional parents are resolved by identical earlier
Google Cloud generations. A complete one-day predecessor candidate is ready
for the remaining historical target.** Current article inputs, the authoritative
GEFS catalog, scientific source decisions and model fits remain unchanged.

| Component | Actual result | Consequence |
|---|---|---|
| March 6, 2021 history; March 4 issue | Eight Google parent generations were created on March 4, 2021; all 16 selected native messages are byte-identical to the retained S3 messages | Retain the original numerical values; later S3 dates need not imply later numerical editions |
| February 6 history; February 4 mean at 72 h | Current Google generation was created August 16, 2023; its complete inspected version listing yielded no earlier eligible generation | This route does not resolve the two selected February messages |
| S3 version recovery | All nine exact-key listings completed; each parent has only its current null version in the inspected listing | No recoverable earlier version was returned by this public route |
| Earlier-issue pilot | Both target days passed native qualification using the preceding 00 UTC issue, with 32 messages total | February has a complete fallback; March's candidate is retained as a pilot, but is unnecessary after recovery |
| Held overlay | Changes February 6 history only; all 51 views pass; all 1,428 forecast cases remain identical | Ready for source review without copying the catalog or changing reference results |

The Google metadata dates for the eight recovered parents run from
**March 4, 2021, 03:58:32.957 to 04:13:42.814 UTC**. Subsequent range reads were
bound to those exact generations, and selected-message SHA-256 hashes matched
the old catalog. These are direct object-generation and numerical-equivalence
facts. Historical public-access permissions and full source adoption remain
separate claims; this evidence alone does not qualify all 51 scientific bundles.

The bounded recovery does not establish that no other February copy exists
anywhere. Its negative result concerns the inspected S3 and Google listings.

## The proposed one-day change

The fixed rule retains d-2 issues when their consumed support is supported by
eligible object evidence, and investigates the immediately preceding d-3 issue
for the unresolved day. It does not use river observations or model scores.
For February 6, the candidate is the **February 3, 00 UTC** issue, with endpoints
**78/84/90/96 hours** instead of 54/60/66/72 hours. Both variables and both roles
were checked over the entire UTC day, at the same 37 N, 122 W cell.

| February 6 quantity | Existing historical value | Verified predecessor candidate |
|---|---:|---:|
| Precipitation, mm | 0 | 0 |
| Soil water, m³/m³ | 0.24450 | 0.24325 |
| log(1 + precipitation) | 0 | 0 |
| log(1 + soil water) | 0.218733843 | 0.217728919 |

The numerical difference does not establish an effect on fitted forecasts.
The rule is justified by eligible issuance and source support, not by the size
or direction of this difference. Precipitation is summed over four disjoint
six-hour accumulations; soil uses four right endpoints. The 30-perturbation
provider mean and control are combined as `(30*mean + control)/31` before the
physical daily operation and log1p. The retained mean representation does not
prove actual participation by every member at every point.

The held overlay replaces one historical record and its 16 source messages;
its total unique field count remains 35,184. Fifty later origin histories
consume that day. All forecast views, all 1,428 origin/target forecast cases,
every other historical date and the recovered March 6 values remain unchanged.
Using the recovered March-generation evidence plus the February candidate
leaves **zero unsupported object-date fields in this provisional GEFS route**.
That is an object-evidence result, not complete scientific source acceptance.

## Execution, adaptations and checks

The first projection requested `timeFinalized`, listed in Google's object
documentation. The endpoint returned nine explicit HTTP 400 responses stating
that the field selection was invalid. Those responses are preserved; they are
not interpreted as missing data. The corrected continuation omitted that field
and inherited all earlier request identities, charges and the original lifetime.
It used reported object-generation creation dates and did not infer an
unreported finalization date. A final one-object versions probe checked the
remaining February parent. No successful native field was downloaded again.

| Verification or resource | Actual outcome |
|---|---:|
| Archive requests, including query failures | **116**, within the 128-request bound |
| Status counts | 59 × 200; 48 × 206; 9 × 400 |
| Conservative body reservations | **6,576,282 bytes** |
| Observed entity bytes | **4,530,013 bytes** |
| Conservative header reservations | **3,801,088 bytes** |
| Uncertain body reservations | **0** |
| Candidate native fields independently redecoded | **32** |
| Earlier mirror messages independently hash-matched | **16** |
| Focused tests | **27 passed** |
| Existing GEFS origin views independently checked | **51**, all pass |
| Separate preview-loader integration | **51 views**, 50 historical slices change, 1,428 forecast cases identical |

The final independent reader imports no new acquisition driver. It replays
every intent/outcome, checks cumulative spending and unique requests, verifies
source snapshots, parent HEAD and native GET bindings, rereads native bytes,
redecodes both days and recomputes the daily quantities using exact rational
arithmetic. It separately verifies Google generation-bound byte identities,
the version-list outcomes and the one-day overlay. The original API failure,
corrected continuation and remaining-version probe stay individually traceable.

A first diagnostic comparison selected an older forecast with the same valid
date instead of the historical row. The overlay itself already selected the
historical role correctly. The comparison selector was corrected, the original
diagnostic retained, and regression tests now require historical-role selection
and refuse ambiguous history. The final table above uses February 4/March 4
historical issues. No input catalog was altered by the diagnostic correction.

All active collection processes in this package finished. There is no overnight
job to wait for. Raw parent files were not downloaded; only metadata, indexes
and selected native ranges were retained. The package occupies approximately
5.7 MiB, inside its 16 MiB cap and the enclosing 32 MiB control namespace.
Fresh home-space checks preserved the 30 GiB floor. The six user files, prior
receipts, article HEAD and reference fits are preserved.

## Reproduction and prepared consumer

The retained root is:

```text
/home/jaguir26/project1_ucsc_phd_history_readiness_20261213_r01/gefs_exception_recovery_r01/
```

The final handoff uses `independent_readback.r02.json`,
`candidate_overlay.r02.json` and `overlay_consumer_checks.r02.json`. Earlier
diagnostic/readback/overlay files are preserved development evidence, not the
final handoff. The three acquisition drivers and their source snapshots record
the exact completed campaign and repair. **Use read-only replay for verification;
do not rerun acquisition.** Future requests must qualify one supported metadata
projection before applying it across a scope; the corrected helper has a
regression test against the refused field.

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
python3 -B -m unittest discover -s tests/python -p test_gefs_exception_recovery.py -v

PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
python3 -B docs/model_audit/gefs_exception_recovery_20261213_reproduce.py \
  /home/jaguir26/project1_ucsc_phd_history_readiness_20261213_r01/gefs_exception_recovery_r01
```

The shared [preview loader](../../scripts/gefs_history_overlay.py) reads the
overlay and base catalog once; origins reuse the same compact records. It checks
the exact native-day reference and independent readback, refuses promotion or
scope expansion, and returns `technical_preview_only=true`. It is prepared for
subsequent input-release review, not an accepted model-input route.

## Remaining work and exact next actions

1. Carry the eight recovered original generations and the one-day held overlay
   into the next source review. Resolve or explicitly document the historical
   public-availability basis before scientific adoption. No further GEFS bulk
   collection is indicated by this package.
2. The fresh provider search returned only the already assessed December 10
   NASA recovery answer. The separate NLDAS scientific-cohort, NOAA NWM and NCAR
   CFS inquiries have no new substantive reply; the USGS historical-edition
   inquiry is sent. No new external message was sent here. The NCAR alternative
   does not block an independently qualified NLDAS primary route.
3. The NLDAS prefix still needs **331 months / 993 proposed request slots**;
   the gauge training history still needs **335 windows / 10,188 dates**. Their
   source-specific collection decisions, qualified live transport and fresh
   physical admission remain prerequisites. The prior owned NLDAS worker is
   offline and is not relabelled as a qualified live collector. Once eligible,
   run a first missing-month/window pilot, verify it and measure throughput
   before launching the exact residual. **1,328 slots / 334 candidate batches
   remain planning quantities, not running jobs.**
4. Complete one real shared origin and all nine model mappings, then expand
   through version/season boundaries to all 51 bundles. Keep the common 1993
   start, UTC intervals, actual issued forecasts and physical-then-log1p weather
   paths. Current complete scientific acceptance remains **0/51** because
   other source/history criteria are still held.
5. Freeze the accepted input release before selecting parameters or launching
   replacement fits. The latter retain the owner's separate approval requirement.
   No manuscript, calibration specification, statistical algorithm or fit was
   changed in this stage.

Primary interpretation: [NOAA's partner notes](https://www.noaa.gov/sites/default/files/2023-08/NWS_NODD_Google_GEFS_OfficeHours_Notes.pdf)
identify the operational mirror separately from reforecasts. [Google's object
metadata documentation](https://cloud.google.com/storage/docs/json_api/v1/objects)
distinguishes creation from metadata updates, while [generation semantics](https://cloud.google.com/storage/docs/metadata#generation-number)
identify object replacements. These support the scoped generation interpretation;
the 2023 partner notes do not prove public access at a 2021 cutoff.
