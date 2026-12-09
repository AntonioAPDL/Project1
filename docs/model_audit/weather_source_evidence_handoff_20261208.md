# Historical weather: targeted original-source evidence and handoff

This stage continues the [completed transition investigation](cfs_transition_stage_execution_20261208.md). Its purpose is to locate identifiable archive provenance, rather than repeat the earlier general source audit. The article, fitted models and reference input bundles remain preserved. Current numerical extraction success and historical source eligibility are separate conclusions.

## Targeted research and bounded retrieval

Four official-domain search queries were run once, covering NCAR CFSR corrections, NOAA/NCEI processing history, the January 2011 continuation, and CFS soil-water export definitions. The exact queries, returned candidate URLs, exclusions and byte/hash identities are retained in the runtime discovery record. The search tool returned a combined result list; it did not identify which individual query produced each result. The record preserves that limitation.

Two new named records were selected for finite body retrieval:

| Record | Specific potential value | What it cannot establish by itself |
|---|---|---|
| [NCEI archive submission questionnaire, dated 2016-03-17](https://www.ncei.noaa.gov/archive/atrac/export/2016-03-17T14-17-02.pdf?id=30189) | A dated producer/archive accession, submission scope, processing history or update policy for the operational CFSv2 continuation. | Identity between that accession and the selected NCAR parent files, or numerical stability of the currently served data. |
| [CFSR collection metadata, C00765](https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.ncdc%3AC00765) | An official lineage/accession anchor and any explicit release or revision information. | A candidate-bound edition merely from collection age, coverage, or a general constant-model description. |

The existing NCEI product page, known-issues document and NCAR selected-hourly page were already among the 22 retained sources and were not proposed for another download. Monthly products, seasonal reforecasts, NARR soil metadata and UFS Replay variable names do not establish the provenance of the consumed CFSR/CDAS hourly fields. A general RDA/GDEX platform migration announcement also cannot establish unchanged decoded values for these particular parents.

The [capture runner](../../scripts/source_evidence_capture.py) permits only these two exact HTTPS URLs, sequential GET requests, at most 1 MiB and 30 seconds per response, no automatic retry, no redirect following and immediate stop after a failed request. Its frozen source set and manifest are verified before execution. The inherited capture starts from the completed transition history of 137 attempts; it does not receive a fresh ledger. The prospective amendment changes only the package-A logical identity ceiling from 40 to 42. Attempt, byte, worker and retention limits and service closures remain unchanged. A shared 30 GiB disk reserve is required. No provider message is authorized by this preparation.

Both requests completed without retry: **2 attempts and 60,709 charged/observed bytes**, ending at **139 cumulative attempts and 9,549,528 charged bytes**, with no active request or reservation. The PDF contains 5,792 bytes and the metadata HTML 54,917 bytes. Their full response identities, derived text, source freeze and unchanged six-cell assessment are bound in `source_evidence/evidence_handoff.r02.json` under the stage runtime. Search previews were used for discovery; the following assessment uses the actual retained bodies.

The PDF is an archive **request for perturbed seasonal and 45-day CFSv2 forecasts**, not the analysis-selected hourly history consumed here. Its `v2` label, approximate May 2016 proposed release and expectation of no revisions belong to that other product. They close none of our edition/release gates. This product distinction was not apparent from the broad search preview and was resolved by reading the complete document.

The C00765 response is an official **HTML metadata rendering**, not an ISO XML download. It identifies the CFSR collection, a January 2010 publication date and coverage through March 2011; update frequency is unknown, and its lineage points to the CFSR article. Its archive-authenticity statement concerns records accepted by NCEI. It does not certify that present NCAR parents are identical to those records. The page links a concrete [NCEI original reanalysis archive](https://www.ncei.noaa.gov/data/climate-forecast-system/access/reanalysis/), which was not fetched. The retained text establishes collection identification, without closing a consumed-parent edition or release bound.

The two-record investigation is complete. All six edition/release cells remain UNKNOWN; no source was adopted. The latest source history is the 139-attempt, package-A-42 capture. A later collector must preserve that history and amendment explicitly; the earlier fork helper's original package-A-40 contract cannot silently be used to bypass these new records. The runner's 25 offline tests passed, including scope, freeze, retained-identity, failure-stop and interrupted-campaign guards.

The subsequent prospective helper extension now supports that preservation
through an explicit `preserved_policy=SOURCE_EVIDENCE_POLICY` choice, with the
exact amended authorization and manifest checked before copying. The original
ABC40 default is unchanged. This was tested with synthetic forks; it was not
part of the already executed frozen capture and caused no new live request.

## Acceptance by variable and period

The [six-cell assessment](source_evidence_next_stage_20261208.md) remains the starting point. Each numerical-edition and historical-publication gate remains UNKNOWN until evidence identifies the consumed processing cohort, variable/date coverage, relevant corrections and an adequate release bound. Accounting cohorts may be subdivided when revisions require it. A documented storage or lossless compression migration can preserve a numerical edition; interpolation, rounding or replacement analyses require a separate scientific decision.

For the shared January 1993–September 25, 2020 prefix, a valid release bound before **January 23, 2021, 23:59 UTC** can cover all later study origins. A release published in 1993 is unnecessary. Neither a collection publication year nor a current directory timestamp, by itself, binds the present decoded values to such a release. Identifying a producer's original collection also does not automatically identify the NCAR conversion/export lineage.

The proposed small comparisons extend beyond that shared prefix. A response restricted to September 2020 cannot qualify the later CFS diagnostic fields:

| Proposed CFS target dates | First applicable origin/deadline | Additional requirement |
|---|---|---|
| September 25 and 27–29, 2020 | January 23, 2021, 23:59 UTC | Identify the 2020 continuation edition and its release before the deadline. September 25 remains CFS-only until its earlier GEFS version/member contract is established. |
| February 28 and March 1, 2021 | March 9, 2021, 23:59 UTC | Identify these later CFS parents and release bounds, including the midnight endpoint after each target day. |
| July 15, 2021 | July 22, 2021, 23:59 UTC | Establish the later processing cohort and publication of the required records. |
| December 31, 2021 and January 1, 2022 | January 3, 2022, 23:59 UTC | Establish cross-year parent provenance and availability; preserve the origin's registered separation role. |

The later [eligibility audit](weather_pilot_eligibility_20261208.md) additionally
establishes a **monthly-collection cadence conflict** for March 1, July 15 and
January 1 at those first origins. Edition evidence alone cannot make those
monthly files available before the following month. A different qualified feed
or an explicit alternative diagnostic-use scenario would need its own evidence;
the origin and role are not silently changed.

These are retrospective diagnostic deadlines, not permission to use later-issued data in calibration. A small current-edition structural diagnostic requires its own limited exception if historical eligibility is still unresolved. It cannot become an eligible comparison or an alignment-training sample by relabelling its purpose.

## Soil definition, terrain and transition provenance

The eight actual transition messages passed their encoded initialization, six-hour interval/endpoint, layer, units, grid and fixed-point contracts. The early collection shows process 82; the January and both March continuation samples show 197. There is no observed March process-code change in these exports. Operational timing and process identifiers therefore cannot independently identify an original parallel/operational stream or a numerical release.

The modern January/March exports use `gdas` basenames. Those names identify the actual subset exports and must be retained as such. They are not evidence that an original `cdas1` monthly parent contains the messages. Original monthly-parent membership and producer-stream ancestry remain UNKNOWN until an actual parent/export receipt or authoritative mapping establishes them. No filename is repaired or substituted to manufacture that mapping.

Pinned NOAA source evidence distinguishes total volumetric SMC from liquid SLC and exports them separately, corroborating the modern SOILW interpretation. It does not certify the deployed lineage of the older CFSR parents. The exact early total-versus-liquid ancestry therefore remains a separate, meaningful scientific question. Metadata from NARR or UFS Replay cannot close it.

Native LAND and surface HGT would strengthen the fixed regional support assessment. Their absence alone is not an absolute veto: the regional-cell interpretation already has explicit native coordinates, finite soil support, geometric basin context and independent USGS terrain context. Demonstrated ocean support or incompatible terrain/quantity would require reassessment. A soil bitmap is not an independent LAND observation, and USGS elevations are not native model orography. No universal requirement for unavailable static fields is introduced.

The single retained common day shows a soil discrepancy at different spatial supports. It cannot establish systematic bias, quantity equivalence or a defensible correction. Further eligible days and an explicit estimation/evaluation design remain necessary before learning an alignment.

## Finite next decision

Assess any technical reply to ticket DATAHELP-6314 against the exact variable/period and parent identity. A partial answer closes only its stated coverage. The captured records do not bind the consumed files; the next documentary need is an actual original-file/accession mapping, with a release bound and migration history. A conditional follow-up is prepared in runtime as `source_evidence/provider_followup_unsent.r02.txt`. It includes the newly observed 2011 export-name distinction and the later diagnostic dates, and explicitly excludes the unrelated perturbed-forecast accession. It remains unsent; remove answered questions before proposing any follow-up. Do not restart general discovery or send a duplicate request without explicit authorization.

If original editions cannot be established, retain UNKNOWN and present the concrete alternatives for a recorded decision: recovery through an identified original archive, a separately qualified alternative source, or an explicitly changed retrospective-data assumption. The existing requirement for recovered original NLDAS editions is unchanged. No source assumption is silently weakened to permit a launch.

The forecast GEFS campaign continues independently. Its 51 long forecast paths are not the separate rolling historical series. Full-history acquisition, a shared input release, calibration and replacement fits remain subsequent stages with their own eligibility and joint storage decisions.

## Reproduction

The final evidence report is kind `weather_source_evidence_handoff`, schema 1,
SHA-256 `c1c76fa01b14be90d95e60f3249e525f9a29cf2c7a1cdb2c52c9abe8353457d9`.
It binds the complete capture receipt, retained bodies, derived visible text,
explicit links, previous six-cell evidence, actual transition observations and
conditional unsent follow-up. Its direct identity and accounting replay passed.
The capture receipt records 139 cumulative attempts and no active/reserved work.

The targeted runner tests are offline:

```sh
python3 -B -m pytest -q tests/python/test_source_evidence_capture.py
```

Read-only evidence verification uses the existing recursive identity verifier;
it neither retrieves a document nor executes the capture runner:

```sh
python3 -B - <<'PY'
import hashlib, json, socket, sys
from pathlib import Path
def denied(*args, **kwargs):
    raise RuntimeError('Network forbidden during evidence replay')
socket.create_connection = socket.getaddrinfo = denied
sys.path.insert(0, str(Path('scripts').resolve()))
from cfs_source_readiness import verify_nested
p = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/weather_source_handoff_20261208_r01/source_evidence/evidence_handoff.r02.json')
assert hashlib.sha256(p.read_bytes()).hexdigest() == 'c1c76fa01b14be90d95e60f3249e525f9a29cf2c7a1cdb2c52c9abe8353457d9'
d = json.loads(p.read_bytes())
verify_nested(d, set())
assert d['capture_complete'] and len(d['six_cell_states']) == 6
assert d['source_eligibility'] == 'UNKNOWN' and not d['source_adopted']
assert d['model_fits_started'] == 0
print('Retained evidence verified; historical eligibility remains UNKNOWN.')
PY
```
