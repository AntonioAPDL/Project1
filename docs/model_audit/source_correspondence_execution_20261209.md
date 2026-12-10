# Source correspondence: completed independent preparation

Execution began on 9 December 2026 Pacific from main
`81149736dc97f56f4f5271cc1d2c2e275d5070e1` and continued into December 10.
This implements all four tasks in the
[refined plan](source_correspondence_plan_20261209.md).
The existing collection, terminal auditor and deferred metadata watcher keep
their frozen sources and authority. No source is adopted, article input
replaced, model parameter selected or model fit started.

## Findings and their implications

| Task | Actual finding | Consequence |
|---|---|---|
| NWM reach correspondence | Retained v3 reach 17682474 passes 36.6 m from the nominal gauge; bootstrap forecast reach 17684066 passes 5.92 km away | A concrete spatial discrepancy needs version-specific network and archive provenance. It does not prove the earlier archive's reach or justify relabelling it |
| GloFAS fixed cell | All 51 forecast grids and both historical extraction metadata agree on 37.05, -122.05; geographic support is stable across three contextual boundary cases | Retain the location. Native upstream area and routing evidence are still required for catchment correspondence |
| Edition/publication ledger | 101/102 operational implementation chronologies corroborated; one release-day cycle remains uncertain | Retain numerical-edition and publication holds. Documentary implementation dates are not certificates for the consumed historical values |
| Gauge continuation | The previously unattempted January 2021 month was captured in one GET, adding 28 distinct days |43 observed days, 40 numerically complete, 37 passing an unadopted quality candidate; full history/publication remain unresolved |

The detailed guides are [NWM](nwm_reach_correspondence_20261209.md),
[GloFAS](glofas_spatial_correspondence_20261209.md),
[editions/publication](source_edition_evidence_20261209.md) and
[gauge continuation](usgs_unattempted_month_20261209.md).

## What changed after the audit

The initial proposal treated NWM correspondence mainly as missing evidence.
Actual indexed v3 queries found a strictly closer alternative to the saved
bootstrap selection. The final report therefore records a version-scoped
spatial discrepancy. The two reaches have an undirected local connection;
that neither establishes flow direction nor makes the observation locations
equivalent. Source versions 2.0/2.1 and the scalar forecast archive's actual
selected reach remain uncertified. No reach was changed.

The GloFAS check moved beyond distance alone. Its nominal pixel covers about
98.719 km²; intersection with the contextual 274.921 km² basin is 49.085 km².
Those geometric areas are not upstream model drainage areas. The official
pre-v4 upstream-area and LDD products were identified for a later bounded
native subset pilot; they were not downloaded here.

The edition ledger compared actual retrieval dates and selectors with official
correction notices. Two forecast issue dates overlap the June 2021 GloFAS label
incident, but all 51 retained acquisitions occurred in April 2026, using the
`operational` selector. The incident alone does not establish an archive error.
The December 14, 2022, 00 UTC origin falls on the documented v3.4 release date;
its exact implementation cycle remains unknown rather than assigned midnight.
All 408 hydrological numerical-edition/publication criterion instances, the six
CFS numerical-edition cells and six CFS release bounds remain unresolved.

The gauge continuation preserved the failed January 1993 request and consumed
only the original remaining attempt. Combined costs are two unique GETs,
1,287,002 charged body bytes, including 1 MiB old uncertain exposure, and 817
observed header bytes. The new body contains 238,426 wire bytes / 238,106 saved
JSON bytes. The three overlapping days agree. The original campaign's two
attempts are now fully consumed; no further request runs under that allowance.

## Wiring and evidence scopes

The runtime `join_evidence.r01.py` creates two connected outputs without altering
an accepted registry or an old report:

- `source_register_candidate.r05.json`: the same nine required source rows for
  the first calibration origin. New native-support evidence and specific
  remaining requirements are attached. Availability remains false and every
  row remains held; the original publication-evidence lists are unchanged.
- `source_by_origin.r01.json`: all 102 hydrological source/origin rows, joined
  to the version-scoped spatial findings and edition/publication criteria,
  preserving the 51 origin roles and zero accepted source rows.

The candidate register passes the existing deployed `source_register` schema
validator with status HOLD and zero established pairs. This is a component
schema check, **not** a successful whole current-consumer assessment or source
release. The preceding [deployment record](independent_input_qualification_execution_20261209.md)
continues to distinguish the running consumer's old frozen R validator from
the current optional-profile preparation code. No source equality guard or
MAIN-root preservation guard was relaxed.

Gauge 43/40/37 counts describe the combined coverage investigation, including
post-origin dates in the January month; they do not make those dates available
for historical training. The full coverage calendar keeps every historical
publication status UNKNOWN and every source-eligibility bit false. Feature and
statistical settings remain unset, and no new inference test was needed.

## Checks, resources and reproduction

There are **170 distinct passing cases** in the scoped connected suites:
27 NWM, 39 GloFAS, 54 edition-ledger and 50 gauge/coverage cases. The last group
contains 16 new continuation cases and 34 reused unchanged coverage cases.
Thus 136 cases are new in this package. No unchanged inference suites or
model fits were repeated.

Independent reviews reproduced NWM pair metrics, ID-versus-OBJECTID checks,
bootstrap centroid correspondence, GloFAS geographic output and all new gauge
calendar/daily means. The two geometry implementations use the existing
geometry-capable Python 3.9 environment; no package was installed. The new gauge
success fixture initially read its ancestor through a temporary test lock
namespace; its corrected fixture reads the explicitly bound parent ledger.
That correction changed no production code. Earlier stricter-query/geometry
fixture failures and source revisions are retained with their final passing
reports; they are not counted as passing results.

Runtime root:
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01/source_correspondence_20261209_r01/`.

Final principal evidence:

| Artifact | Scope |
|---|---|
| `nwm_source.r02.py`, `nwm_plan.r02.json`, `nwm_final.r02/nwm_audit.r01.json` | Frozen bounded v3 query, selected source receipts and exact findings |
| `glofas_source.r01.py`, `glofas_spatial.r02.json` | Frozen geographic audit and retained native grid proof linkage |
| `edition_audit.r01.json` | 102 criterion rows, 498 bound hydrological identities and 24 CFS input/export identities |
| `gauge_probe.r01/receipt.json`, `gauge_coverage.r01/audit.json` | Original-budget continuation and complete required-calendar audit |
| `gauge_independent_review.r01.json` | Independent native means, overlap, wire accounting and byte-identical calendar replay |
| `source_register_validation.r01.json` | Existing candidate schema validation, stillHOLD |
| `software_qualification.r01.json`, `handoff.r01.json` | Exact commands/identities, deployment, preservation, health and remaining requirements |

The shared resource check reserves this stage's 4 MiB maximum together with the
existing terminal auditor's remaining 16 MiB. It preserves the 4 GiB candidate,
64 MiB ancillary and 16 MiB summary ceilings and the existing free-space guard.
Only compact queried geometry and reports are retained. The 1.42 GB coordinate
pickle and full national geometry are not loaded by the completed audits.
The v3 geodatabase has a before/after component-stat inventory and cryptographic
hashes of queried content; no full 5 GB content identity is claimed.

The diagnostic `spatial_context.r01.png` and `.pdf` visualize the retained
geometry with explicit scope limits; their generator and source identities are
retained alongside them. The map is not added to the manuscript.

The four guides give reproducible commands and refuse output overwrite. Final
source copies and exact test reports are bound by the runtime software
qualification. MAIN deployment, unchanged article and six user files, the 50
protected originals and frozen active jobs are checked in the final handoff.
The new gauge marker is the only addition to the original gauge campaign's
namespace; all its old evidence files remain unchanged.

## Concrete next work

1. Obtain targeted version-specific NWM RouteLink or equivalent authoritative
   records for both IDs: coordinates, gauge mapping, downstream connections and
   upstream areas. Tie the scalar forecast archive to actual native extraction
   metadata before proposing any replacement.
2. Qualify a finite fixed-cell GloFAS upstream-area/LDD subset, including native
   format, object identity, real range/subset support and release scope. Avoid
   a whole-file fallback or a score-based cell search.
3. Let the existing collections and numerical terminal audit finish. Keep the
   exact partial/held outcomes. The existing metadata waiter still depends on
   both parent settlements; this package does not launch a competing inventory.
4. Use the 43-day gauge evidence to design the next separately bounded coverage
   phase and settle the quality/publication requirements. Any modern-API
   migration needs its own parser, qualifier and overlap qualification.
5. Resolve the documented historical-edition/publication questions, then make
   the finite full-history/common-release decision. Calibration and named
   full-data fitting approval follow source acceptance; no replacement fit is
   authorized by this execution record.
