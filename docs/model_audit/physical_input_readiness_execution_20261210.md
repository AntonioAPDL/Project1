# Physical correspondence and common-input preparation: execution record

Date: 10 December 2026, Pacific. Repository baseline:
`0c7fdbeccc6056c36bdd92510bc3ff731762082b`.

This record accompanies the frozen
[implementation specification](physical_correspondence_and_input_readiness_plan_20261210.md).
It distinguishes completed numerical preparation from physical-source and
historical-availability qualification. The subsequent explicit NLDAS decision
below supersedes the originals-only requirement in that specification within
its stated scope. The frozen launch document and old machine-readable evidence
remain unchanged so their executed authorities can still be verified.

No calibration, model fitting, reference-result replacement or manuscript change
is part of this work. All nine models still require an accepted common physical
input release. Full-data replacement fits require the owner's separate approval.

## Decisions implemented

NASA's response closes the original-file recovery request: its recovery route
cannot supply the original GRIB files. The provider supports science-variable
equivalence of the NetCDF conversion to the corresponding GRIB edition, but
does not supply historical reprocessing provenance, checksums or release dates.
The [provider assessment](nldas_provider_response_assessment_20261210.md)
preserves these separate conclusions and the original decision in force when
that assessment was captured. No private correspondence is copied into Git.

The owner then explicitly selected **provider-supported equivalence** for the
fixed **1993-01-01–2020-09-25** prefix. The amendment covers hourly FORA `Rainf`
and hourly NOAH `SoilM_0_10cm`, representing total precipitation and total
0–10 cm soil water. It supersedes original-file recovery only. Physical
definition/support, historical numerical edition and publication by the cutoff
remain required and unresolved. Monthly/climatological collections, liquid-only
soil water and dates outside the prefix are excluded. No source is adopted.

The [policy adapter](../../scripts/nldas_provider_equivalence_policy.py) verifies
the exact question/answer and unchanged original contract, prior decision and
provider assessment. It emits a versioned effective-policy view; it does not
rewrite the protected contract or silently change the legacy readiness checker.
Its receipt timestamp is the time of recording, not an invented user-message
timestamp. Runtime receipts are `provider/equivalence.owner_decision.json` and
`provider/effective_policy_view.json` under the preparation root below.

The preserved legacy readiness check still evaluates its original contract;
its old rejection counts are not recomputed decisions under this amendment.
The combined preparation handoff explicitly reads the verified amendment and
reports the three remaining scientific requirements. New production readiness
will need an explicit versioned consumer of that policy when source evidence
is ready. Recorded-helper paths are intentional execution bindings; relocating
the writer to main requires a new matching authority, while readback can use
the recorded, hash-checked adapter without rewriting earlier receipts.

This prevents a repeated wait for unavailable files while retaining the evidence
needed to justify the actual numerical edition. CFS remains an independent
candidate. The two routes are not silently combined or selected using assessment
forecast performance.

## Completed preparation and remaining limits

| Component | Completed evidence | What it does not establish |
|---|---|---|
| Gauge diagnostic months | January 1993, January 2010 and December 2022: 93/93 days numerically complete; 92/93 pass an unadopted approved/no-other-flag diagnostic | Complete 1993 history, original publication, adopted quality policy or absence of revisions |
| Gauge native qualifier encoding | Lossless offline representation adaptation for 18 records with array-valued qualifiers in the retained January 2010 response; original HOLD and native body preserved | Scientific meaning of those flags, or legacy qualifier 91 |
| Gauge calendar and model interfaces | Three no-fit synthetic cases exercise the actual nine model input mappers, dates through T, unavailable observations and T+1 forecast start | A qualified real-data release or acceptance of the legacy history-to-origin bridge |
| GloFAS regional evidence | Independent 81-cell area/routing atlas: 49 valid routing cells and 32 native missing cells; all candidates reported | Selection of a new river cell, closed physical catchments, actual production static-map edition/coupling or historical numerical edition |
| NWM archive investigation | Ranked small, version-specific metadata routes; published v2.1.6 gauge crosswalk and native source path identified | Production v2.0/v2.1 reach identity, reach attribution of archived scalar forecasts or historical release evidence |
| NLDAS provider response | Original recovery is unavailable; corresponding-edition format equivalence supported; explicit scoped owner amendment recorded | Edition/publication qualification or permission to acquire the complete prefix |

The [atlas](retained_river_correspondence_20261210.md) reuses the retained native
9×9 region and a canonical grid-index join. It replays the retained regional
values and coordinate vectors without another download or whole-file native
decoding. Only the frozen cell's nominal footprint intersects the retained
gauge-linked channel segment. Its model upstream area is approximately
98.72 km², compared with the browser-reviewed gauge-area context of about
274.54 km². The west cell's 295.90 km² does not establish that it represents the
gauge mainstem. Native pits, unresolved missing support, contributing areas and
nominal cell footprints are reported separately. A closer area alone does not
select a cell. The retained NWM v3 geometry is contextual evidence, not a
certificate for earlier operational networks.

The [NWM investigation](nwm_targeted_metadata_options_20261210.md) recommends a
small published v2.1.6 gauge crosswalk before attempting a national parameter
archive. It also identifies an OPeNDAP dataset whose conflicting version
provenance must be resolved. No scientific source was downloaded in that
investigation and its proposed provider request remains unsent.

The [gauge report](usgs_contrasting_months_20261210.md) records two new requests:
2,948,580 body wire bytes and 2,170 header bytes, with zero uncertain charges.
January 2010 required a separately versioned offline qualifier adapter using
the already retained native body; no redownload or automatic retry occurred.
The retained raw representation is authoritative. The one observed 30-minute
interval satisfies the unchanged maximum-one-hour daily integration rule.

Full-history gauge costs are scenarios, not a launched acquisition: 10,979
days, 361 monthly chunks, about 32.4 MB lossless gzip at dense 15-minute cadence,
97.2 MB at five minutes or 486.2 MB at one minute. Headers, logs and derived
tables are additional. One-minute months require a different bounded window
or qualified pagination. Source eligibility and quality decisions remain
separate from these numerical/storage measurements.

## Finite acquisition packets

The final GEFS origin has a separate, explicitly admitted supplement rather
than an automatic restart of the exhausted collector. Retained indices identify
exactly **36 incomplete control parents / 72 fields / 6,867,267 native body
bytes**, with no new index requests. Each key gets at most one new attempt;
the previously exhausted key's third composite attempt is explicitly disclosed.
The original ledger, attempt limits and timestamps are preserved. The
[supplement report](gefs_held_origin_completion_20261210.md) describes numerical
replay and the separate source-eligibility hold.

That supplement finished at **13:38 Pacific**. Its exact 72 native GETs consumed
6,867,267 body bytes, with zero new index GETs or uncertain body charges.
The independent union proof inherits the earlier actual 22,776-field replay
and adds the last origin's 448 fields, of which 376 overlap: **22,848 unique
fields across all 51 registered origins**, with exactly 72 additional fields.
It separately replays both durable ledgers and checks the old ledger unchanged.
The inherited and supplemental composite has 30,469 request attempts and
2,224,640,572 charged body bytes; these include earlier index response bodies
and exclude unmeasured GEFS HTTP headers.

The last origin's 448 fields were also decoded using the exact interpreter
bound by the earlier terminal qualification. Its ecCodes Python wrapper is
2.46.0, while the supplemental worker used 2.45.0; both use native ecCodes
2.43.0, Python 3.9.9 and NumPy 2.0.2. All decoded values agreed, and an
independent literal Fraction calculation reproduced all 56 daily means. This
is demonstrated cross-environment agreement for that scope, rather than an
unsupported claim that the worker environments were identical. The proof is
`control/gefs_forecast51.verification.json`. All forecast-source acceptance and
actual current-reader release gates remain held.

A single full-resolution split-request gauge-basin diagnostic is separately
bound to its exact source, limits and expiry. The API request parameter does
not prove that its returned geometry is a scientifically qualified split
basin. Geometry validity, connected components, area and differences from the
retained unsplit reference must be evaluated from the retained response.

The admitted request settled with **HTTP 502** at **13:39 Pacific**. Its complete
190-byte response body was retained losslessly, with 894 header bytes and zero
uncertain charges. This supplies no new basin geometry. The one-attempt packet
is spent; no redirect, retry or fallback was followed. The prior unsplit context
and unresolved physical boundary remain explicit. A future acquisition needs a
new, justified scope after service assessment, rather than an automatic restart.

Primary implementation research reproduced the same missing-option error and
identified a documented, different prerequisite: retrieve the indexed river
point before attempting full upstream delineation. The
[separate hydrolocation plan](gauge_hydrolocation_diagnostic_plan_20261210.md)
preserves the earlier request and explains why another raw-coordinate POST
would repeat already retained evidence. The exact deployed service revision is
unproven, so the code diagnosis is qualified accordingly.

The admitted **one-GET** diagnostic returned HTTP 200 and passed independent
native/ledger/coordinate replay. Its indexed point,
`[-122.07206598651383, 37.04449687040729]`, is **37.233 m** from the retained
station coordinate. COMID `17682474` and reachcode `18060015000026` agree with
the station linkage; measure is `10.869113984156387`, compared with retained
`10.445`. Distance and measure differences are reported without an invented
acceptance threshold. This current-network point is not a drainage basin or a
certificate for historical NWM production networks.

The new response consumed 726 body wire bytes and 882 header bytes; both
December 10 geography requests together consumed **916 body bytes and 1,776
header bytes**, with zero uncertainty. These are a dated subtotal, not a reset
of earlier campaigns. Source and basin qualification remain held. A prospective
split POST using the indexed coordinate and all required inputs is recorded
but **was not authorized or executed**. It needs a separately reviewed exact
scope and must distinguish full upstream drainage from a local split.

A separate verification-only gauge packet prepared the union of forecast
target dates without waiting for the 1993 training history. Its immutable role
is later observed outcomes, never training covariates or historical-as-of
observations. This role distinction does not adopt a quality policy or permit
an earlier origin to consume a later observation.

The [verification-only plan](verification_gauge_preparation_plan_20261210.md)
uses 24 new requests and the retained December 2022 archive, preserving
729 distinct UTC dates and 1,428 origin-target pairs. All outputs prohibit
training use. Prelaunch review added explicit 32 KiB monthly receipt bounds
and preserved a 32 KiB final-receipt reserve, including a compact HOLD for
unexpectedly large opaque quality metadata. The first source authority was
never launched; its unchanged plan/authority and unlaunched review receipt are
preserved. The reviewed worker uses `verification.plan.r02.json`,
`verification.authorization.r02.json` and the explicit
`resource.authorization.r02.json`. These retain the same 4 MiB gauge allocation
and aggregate counters; no earlier attempt allowance was reset.

All **24 new requests** finished; the independent replay checked **25 native
archives** including reused December 2022, all shared boundaries, literal
Decimal integrals, daily masks, provenance and exact origin-target references.
The result is **729 target dates, 721 numerically complete days, 718 days under
the unadopted quality candidate, and 1,414/1,428 numerically eligible pairs**.
The quality candidate leaves 1,408 pairs. The producer correctly reports
`VERIFICATION_CAPTURED_WITH_NUMERICAL_GAPS`; the independent replay reports
PASS for the calculation and masks, not complete observation coverage.

| Role | Registered origins | Numerical pairs / expected | Unadopted quality-candidate pairs |
|---|---:|---:|---:|
| Calibration | 21 | 582 / 588 | 581 |
| Separation | 3 | 84 / 84 | 83 |
| Assessment | 23 | 636 / 644 | 632 |
| Illustration | 4 | 112 / 112 | 112 |

Four absent UTC-midnight samples explain all eight unavailable days: June 4–5
and October 19–20, 2021; July 23–24 and August 3–4, 2022. Three brackets are
30 minutes; the October bracket is 75 minutes and also exceeds the existing
one-hour maximum. The agreed rule requires actual midnight readings. No
interpolation, tolerance relaxation or substitute observation was applied.
Three other numerical days have opaque native flags; their values and masks
remain separate. The [qualification notes](verification_gauge_qualification_notes_20261210.md)
give exact timestamps, affected origins and flag encodings. A later analysis
must fix a common verification mask across methods and adopt its quality rule
before comparison, rather than choose a rule from model scores.

The packet consumed **33,141,151 body wire bytes and 26,040 header bytes**,
with zero uncertain charges. Complete compressed native archives are retained
once, with one daily table and compact origin-target references. The 31 reused
December dates overlap the earlier 93-day pilot scope; the handoff keeps these
scopes separate. Neither scope establishes the complete 1993 training history.
Runtime evidence is `gauge/verification_r01/receipt.json` and
`control/verification_gauge.independent_replay.json`.

## Resource accounting and reproducibility

Runtime root:
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/physical_input_readiness_20261210_r01/`.

The old four-root **64 MiB** ancillary allowance remains unchanged. This stage
prospectively admits a separate **32 MiB**, counted in the same **96 MiB**
five-root aggregate. Its allocations are gauge 4 MiB, GEFS 24 MiB, atlas 128 KiB,
geography 512 KiB, provider 32 KiB and control 3 MiB + 352 KiB. The complete
unspent old allocation and new allocation are reserved against the unchanged
4 GiB candidate cap and physical free-space requirement. The older forecast
inventory's 40 GiB obligation is not released based on its completion percentage.

Every new HTTP packet has exact source/plan bindings, exclusive output,
finite wall-time/attempt/body/retention bounds, no automatic retries and
the existing shared packet lock. Gauge/geography additionally have explicit
header bounds; GEFS header bytes remain unmeasured. Existing collectors, frozen sources and
metadata priority are not modified. Per-packet cost types are explicit: the
GEFS inherited transport measures body charges, while the new gauge/geography
transports separately account for body wire framing and HTTP headers. These
figures must not be presented as one homogeneous whole-wire total.

Root verification passed **264 targeted Python tests** for the initial changes
and inherited transports, plus a final **99 tests** for subsequent policy,
verification-only, independent-replay and combined-summary additions. Earlier
intermediate test counts describe overlapping checkpoints and should not be
added again.
The subsequent indexed-location helper passed **27 tests**; the final affected
handoff/location suites passed **58 tests**, including the new point-capture
reporting case. These checkpoints overlap.
Three new day-T R test cases passed without fitting. The relevant existing
shared-input, product-forecast and mean-weather R suites also passed.
`qualification.python.json`, `qualification.day_t_R.json` and subsequent
qualification receipts bind commands/results to this execution.

Before integration, all **50 protected objects / 394,047,041 bytes** were
rehashed against the existing preservation gate. The original article stayed at
`b4a0b1f073dfb8658160ca4d98b8d29644b5c701`. The owner's modified `.gitignore`
and six untracked rejection-audit files are outside the implementation commit.

The completed compact handoff is
`preparation_handoff_r01/readiness.json` with its companion `readiness.csv`.
It records 51 numerically complete forecast origins, the verification masks,
both geography dispositions and the amended NLDAS criterion. Its overall status
is `PREPARATION_PROGRESS_SOURCE_RELEASE_HELD`, with zero accepted common input
releases and zero fits. This is the current preparation snapshot; the linked
older job progress is explicitly dated rather than presented as live health.

## Next scientific gates

1. Use the completed 51-origin GEFS proof, preserved geometry failure and
   verified indexed river point. Review the exact snapped-point split method
   before another geometry acquisition. Do not count previously retained
   partial fields twice or equate numeric coverage with source acceptance.
2. Use the completed verification-only tables and independent replay, keeping
   numerical and quality masks separate. Fix a common comparison mask before
   scoring; do not merge later verification observations into training history.
3. Resolve the actual river cell/reach, physical weather quantities and
   historical edition/publication evidence by source cohort. Reuse provider
   evidence that genuinely applies; do not demand a historical checksum for
   every daily value as a new blanket requirement.
4. Price and admit a shared history only after its source recipe passes. Retain
   immutable compressed chunks once, compact physical series and per-origin
   role/availability views rather than duplicating full histories 51 times.
   Resolve any pre-1993 feature carry-in explicitly; the new NLDAS amendment
   does not silently extend to dates before its fixed start.
5. Qualify one actual origin through all nine readers without fitting, then
   expand incrementally to all 51 registered origins with their unchanged roles.
6. Set the calibration protocol and numerical settings later, using calibration
   origins only. Obtain named approval before any full-data replacement fit.

The next physical/evidence tasks have specific exit criteria:

| Input or interface | Next bounded investigation | Required decision before shared-history preparation |
|---|---|---|
| Gauge | Review current-vintage outcome masks separately from training publication evidence; use the measured month costs to specify a chunked training-history proposal | Adopt an explicit quality/edition rule and source-specific publication endpoint; later outcomes never enter earlier training views |
| Historical precipitation and soil | Assess the two amended NLDAS variables for fixed support, units/UTC operators, historical edition and cohort release evidence; continue the separate CFS quantity/lineage investigation | Choose one justified physical history recipe or explicitly documented seam; neither NASA conversion equivalence nor a present archive suffices alone |
| Future precipitation and soil | Reuse the complete GEFS numerical tables and preserved native lineage | Close issue/version/publication evidence for the consumed forecast cohort, preserving the previous-day 00 UTC deadline and stated mean/control representation |
| NWM | Qualify the small published v2.1.6 gauge crosswalk and its native parent before any national archive; resolve the forecast reach as well as the gauged reach | Demonstrate the actual operational network/patch and scalar-archive reach mapping; do not transfer a v3 or alpha mapping to v2.0/v2.1 by assumption |
| GloFAS | Resolve gauge-position basin and mainstem/static-grid support using retained routing evidence and a validated delineation method | Select or retain a physically justified cell with explicit missing-support and production-edition treatment, independently of model scores |
| Common release | Build one source-qualified physical history plus origin view, then exercise the actual nine input consumers without fitting | Date/schema/value/provenance and source-specific unavailable-response checks all pass before incremental expansion |

Each new source packet should specify the exact missing fact, existing evidence
to reuse, request allowlist, native/retained costs, finite expiry, independent
replay and explicit stopping disposition. It should extend the existing
22-group cohort register and per-origin view, rather than create another
competing readiness system or controller. Unknown evidence stays scoped to its
actual cohort; it does not erase completed numerical checks elsewhere.

The older full-member index inventory and its finite metadata continuation
remain independently controlled. A task is an index visit, not a native
weather parent: **173,600 inventory tasks**, **960 parents / 120 days** in the
first-origin historical metadata dependency, and **821 d−2 target/issue pairs**
in the full historical GEFS bridge are different units. The latter corresponds
to 6,568 mean/control parents before reuse. The waiting continuation is only a
maximum-nine-parent / 18-attempt metadata sample. Its existing review is
11 December at 08:00 Pacific, with final expiry at noon Pacific. It must not
restart or silently extend when the older inventory remains unfinished.
