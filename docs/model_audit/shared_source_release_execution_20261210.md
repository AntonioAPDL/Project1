# Source qualification and shared-input preparation: execution

10 December 2026, Pacific. Baseline main commit
`34f16ffee1db4db5da581fea1e6f46aa704f253d`.

This implements the [forward plan](source_qualification_to_shared_release_plan_20261210.md)
up to the scientific dependencies actually satisfied. It preserves the previous
execution evidence, article, reference fits, original bundles and live collector.
No calibration or replacement fitting is included. A complete source-qualified
51-origin input release is not yet available.

Frozen implementation worktree:
`/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/shared_source_release_20261210`.
Runtime:
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/source_shared_release_20261210_r01`.
Keep this worktree and earlier frozen worktrees: executed authorities refer to
their exact source paths and hashes. Read-only replays can be run from main;
new writes require the matching bound entry point or a new prospective authority.

## Decisions and completed checks

### Current gauge-associated basin

The one indexed-point POST returned HTTP 200 with complete `catchment` and
`drainageBasin` features for COMID 17682474. These two roles are sufficient:
the process schema does not require `splitCatchment` in every full-basin result.
The response's same-origin job `Location` and `Preference-Applied: wait` describe
a completed synchronous response, rather than an instruction to follow a
redirect. The conservative producer HOLD, original headers, native body and
ledger remain unchanged. A narrow offline consumer and independent replay
establish this interpretation without another request.

The accepted **current gauge-associated upstream context** has geodesic area
**274.895086 km²**. It is valid, includes the independently indexed point and
extends beyond the local catchment. The point is 18.796 m inside its polygon
boundary; that distance is reported without an invented acceptance threshold.
Exact point-trim identity and historical production-network correspondence
remain separate from this current physical-context acceptance.

All 81 retained GloFAS candidates were compared. The frozen cell's native area
is 98.720064 km²; the west candidate's is 295.902144 km². The known contributing
footprints omit and add substantial drainage in both cases, and both have
unresolved missing frontiers. These footprints are diagnostic approximations,
not independently recovered production basins. A closer upstream-area number
does not justify switching the cell or choosing weights. The subsequent
[scoped physical decisions](scoped_geography_and_soil_quantity_decisions_20261210.md)
retain the frozen 37.05°, −122.05° cell as the geographic preparation candidate,
with a drainage-representativeness flag. Exact catchment equality is not a
mathematical prerequisite for correction of a geographically specified predictor.
Native mainstem correspondence and production-map applicability remain separate.
The paired soil claim supports CFS SOILW's documented total-water meaning from
actual early/modern headers and pinned NOAA code; it does not certify their
exact historical parent editions or promote an unsampled transition.

Acquisition: **one POST, 61,553 body-wire bytes, 921 header bytes, zero uncertain
charges**. Native JSON is retained losslessly; new geography retention is
78,300 bytes, including the scoped geographic claim. The [spatial execution record](indexed_gauge_basin_execution_20261210.md)
gives the independent geometry, atlas, HTTP and accounting checks.

### Verification outcomes

The primary rule requires complete numerical UTC-day support, Approved status
for every supporting sample, and empty or `REVISED` qualifiers. `ESTIMATED`
and other unqualified labels are excluded. USGS revision procedures support
retaining approved revisions; revision alone is not evidence of poor quality.
The earlier stricter no-other-flag mask is retained as a sensitivity rule.

Independent replay of all 25 native archives gives:

| Rule | Distinct eligible dates / 729 | Eligible origin–target pairs / 1,428 |
|---|---:|---:|
| Numerical support only | 721 | 1,414 |
| Adopted primary quality rule | 719 | 1,410 |
| Earlier strict sensitivity rule | 718 | 1,408 |

The eight missing numerical days remain masked. No interpolation or boundary
relaxation was introduced. Model comparisons must additionally intersect the
declared native forecast support and report model failures separately; the
observation-quality table is not a final forecast-comparison mask.

The [quality record](verification_mask_policy_20261210.md) includes compact
daily and origin-target tables, role/horizon denominators, immutable lineage
and independent native-flag replay. Its role is verification only, never earlier
training history. Retention: 129,512 bytes; no new acquisition or fit.

### Scoped NLDAS policy consumption

The new [daily-support consumer](scoped_source_policy_consumer_20261210.md)
replays the existing frozen owner-policy adapter. It applies the amendment only
to the two hourly quantities and target dates 1993-01-01–2020-09-25.
The final target's September 26, 00 UTC endpoint is explicitly closing support,
not an additional adopted target day. Pre-1993 precipitation carry-in remains
outside scope. Exact hourly support, duplicates, shifted dates, unsupported
quantities and silent extensions have explicit refusal checks.

This is an implemented consumer of the scoped policy, rather than a rewrite of
the frozen originals-only checker. It does not itself certify physical support,
historical numerical edition or historical publication; the separate physical
evidence below must be consumed with its own scope.

### Efficient weather retrieval

The [Giovanni wet-day experiment](nldas_giovanni_interface_pilot_20261210.md)
completed one private authentication POST and two exact point time-series GETs.
All three returned HTTP 200 cleanly: **2,410 body bytes and 2,611 header bytes,
zero uncertainty**. Authentication credentials, token and private response body
were not retained. Independent replay checks the durable per-fragment charges
and all 28 required endpoints against retained NetCDF subsets.

All 24 precipitation and four soil endpoints agree within their literal CSV
rounding intervals. This is a conditional decimal comparison, not bit identity
or a new historical-edition certificate. Product, variable, native units,
point and 0.125° resolution are explicitly recorded. A subsequent
[grid-rule assessment](nldas_regional_source_route_20261210.md) enumerates all
103,936 native NLDAS nodes and checks 116 retained native subsets. The sampled
point, 2.199005 km from the gauge, conforms to the existing nearest-supported
regional rule on its own grid. Requiring it to equal a CFS grid centre was an
unnecessary restriction. The point remains fixed; full-history missingness and
source-vintage qualification are not inferred from the samples.

The two scientific CSV responses total **1,634 bytes**, compared with
994,028 bytes for the corresponding 28 original 3×3 NetCDF subset responses.
This measured 99.84% body reduction concerns different representations with
their stated precision and metadata. It excludes authentication and older
unmeasured headers; it is not a whole-history throughput or cost guarantee.

NLDAS is consequently the priority **technical retrieval route to investigate**
for the older prefix. This prioritization does not select the study's source.
After the grid assessment, the separately admitted January profile also passed:
744 precipitation values, 739 hourly soil values, 124 selected soil endpoints,
56 independent native comparisons and 62 variable-day partitions. All three
requests were clean: **33,062 body bytes, 2,620 header bytes, zero uncertainty**.
Independent raw-header replay checks product, quantity, units, point and ranges.
Public science responses retain only 5,714 gzip bytes. The complete month packet
uses 62,120 bytes. It is a diagnostic outside the older-prefix adoption scope;
it does not change that scope or constitute a source-qualified history.
The working batch interface removes the need to assume that 283,640 individual
granule GETs are the only practical route. Full-history pricing must retain
shared anchors once, rather than repeat the pilot's 56 native reference records
in every monthly manifest.

### NWM metadata and archive attribution

The published v2.1.6 resource's file inventory was captured: nine files, no
pagination. It advertises a 499,332-byte CSV archive and a checksum, allowing
a small acquisition rather than a national parameter download. The published
archive endpoint uses a canonical URL and delivery route; each observed
redirect is retained and any follow-up has its own reviewed exact authority.
No transport silently follows redirects or repeats an earlier failed packet.

The [complete crosswalk archive](nwm_published_crosswalk_qualification_20261210.md)
was recovered and its published checksum independently
verified. Its 7,994 CONUS gauge rows associate **USGS 11160500 with NWM 17682474**,
and associate **17684066 with the different gauge 11161000**. `nwm_feature_id`
contains the link identifier; this CSV's `feature_id` is an internal row index.
The declared published crosswalk mapping is supported. This does not identify
the full old scalar archive's native feature or certify every v2.0/v2.1 patch.

One 90-second cloud request stopped before completion; its full 614,400-byte
body charge, including 222,880 uncertain bytes, remains spent and its partial
native body is explicitly incomplete. Measured throughput justified one distinct
240-second request. That completed the 499,332-byte object with no uncertainty.
All six NWM requests together charge **1,116,404 body bytes and 4,614 header
bytes**, including that preserved uncertainty. Successful transfer is not a
reason to erase the earlier finite stop.

The independent [archive provenance audit](nwm_scalar_archive_provenance_20261210.md)
also establishes an important limit: the original downloader selects a cached
feature ID and saves only forecast-file names and scalar values. The later
17684066 recovery probe and a notebook's isolated 17682474 test do not certify
the feature ID of the entire historical scalar archive. A crosswalk's gauge
association and the scalar archive's native-feature attribution are separate.

## Resources and monitoring

The prior four-root 64 MiB and fifth-root 32 MiB allocations remain unchanged.
This execution prospectively adds **32 MiB**, counted in a **128 MiB aggregate**:
geography 2 MiB, NWM 4 MiB, history 16 MiB and control 10 MiB. The unchanged
4 GiB candidate cap, physical reserve and older inventory's full reserved
obligation remain enforced. No full-history allocation is implied.

New HTTP work is serial under the existing shared lock. Exact source/plan
bindings, exclusive output, body/header/retention limits, finite clocks,
durable attempt reservations and independent replay apply. Unlaunched
authorities remain recorded when prelaunch review changes a method; spent
attempts are never reset. Scientific request bodies, wire framing, headers,
retention and private authentication accounting remain explicitly distinguished.

The older full-member index inventory and metadata continuation were checked
alive. They were not signalled or restarted. The continuation retains its
December 11, 08:00 Pacific review and noon expiry. The older inventory retains
its own stopping rules; the continuation's deadline is not assigned to it.
Its index-task counts are distinct from completed native forecast candidates
or the 120-day first-origin historical bridge.

At the 15:28 Pacific closeout observation, the latest inventory heartbeat
reported **146,816 / 173,600 index tasks visited (84.57%)**, 41 complete
origins and one quarantined task. The inventory controller, child collector
and metadata waiter were alive. The waiter had started zero additional requests.
These are a dated progress observation, not a claim that all inputs are ready.

## Verification and preservation

All **330 tests in 17 focused suites passed**. They include refusal cases for
incomplete support, changed identities, unsupported quantities, time shifts,
finite request accounting and inappropriate promotion of diagnostic results.
The only warning was a `numpy.ndarray size changed` warning when importing
the installed NetCDF reader. Actual native reads and the independent numerical
replays passed; no binary environment was changed in this preparation.

The combined run can be repeated from this repository with:

```sh
python3 -m pytest -q tests/python/test_{audit_targeted_nwm_capture,capture_canonical_nwm_crosswalk,capture_nwm_crosswalk_cloud,capture_nwm_crosswalk_cloud_slow_profile,capture_nwm_crosswalk_delivery,capture_targeted_nwm_crosswalk,consume_nldas_daily_support_policy,nldas_fixed_regional_rule,nldas_giovanni_month,nldas_giovanni_pilot,nldas_month_native_metadata,qualify_indexed_gauge_basin,qualify_published_nwm_crosswalk,record_scoped_physical_claims,shared_release_resources,verification_mask_policy,nldas_provider_equivalence_policy}.py
```

Independent actual-artifact replay also passed for gauge quality, wet-day and
monthly calendars and values, raw month metadata, current basin geometry,
the NLDAS regional rule, the six NWM captures and the published crosswalk.
The final scoped-policy check retains September 26, 00 UTC solely as closing
support for September 25, with 24 precipitation and four soil endpoints.
Passing that policy check does not pass the outstanding source-evidence tests.

Compact closeout evidence is retained under the runtime's `control/` directory:
`qualification.new_suites.r01.xml`, `actual_evidence.closeout.r01.json`,
`preservation_health.closeout.r01.json` and the separate NWM/policy replay.
The individual execution records linked above identify their native inputs,
source hashes, independent commands and exact scopes. They also distinguish
read-only replay from the original, separately authorized acquisition commands.

All **50 protected objects, totalling 394,047,041 bytes**, were rehashed and
unchanged. The six pre-existing user files were unchanged. The article remains
clean at `b4a0b1f073dfb8658160ca4d98b8d29644b5c701`. New evidence is isolated
from the reference fits and original bundles. Local documentation links and
whitespace checks passed. Git integration is recorded separately in the runtime
so the frozen acquisition authorities and plan do not need rewriting.

## What remains before calibration

| Plan stage | Disposition |
|---|---|
| Evidence and finite acquisition preparation | Implemented; previous source records and limits preserved |
| Current basin | Accepted as current gauge-associated context; historical product correspondence remains separate |
| Observation quality | Adopted and independently replayed; comparison support still needs qualified forecasts |
| NLDAS policy and retrieval feasibility | Scoped consumer implemented; wet-day and month batch interfaces verified |
| NLDAS regional rule | Sampled point conforms; daily operators and January coverage independently checked |
| Historical source recipe | NLDAS is the technical lead; positive cohort ancestry/availability evidence and source adoption still required |
| One complete 1993-based origin | Not acquired or accepted under unresolved source requirements |
| Nine real-origin mappings, then all 51 | Conditional on the preceding complete accepted origin; no fitting implied |
| Calibration and replacement fits | Separate later protocol and named full-data approval |

The earliest complete origin remains January 23, 2021. Its historical GEFS
bridge needs 120 day/issue pairs and 960 mean/control parents before reuse;
the current maximum-nine-parent metadata continuation is only a cost sample.
No model inputs are filled from later verification observations. No historical
edition, missing covariate, carry-in or partial NWM day is silently substituted
to produce a nominally complete bundle.

Once source evidence passes, qualify the historical-prefix/GEFS seam and its
remaining native support, price shared history chunks, acquire the earliest origin, then run
nine no-fit mappings. Expand through version/season boundaries before all
51×9 mappings. The existing typed readers are reused; their current NWM
8×7 complete-support requirement cannot be satisfied with a partial daily bin.

This execution completes the feasible independent preparation while preserving
the exact scientific dependencies of the remaining stages. Input readiness,
approximation accuracy and comparative forecast performance remain distinct.

### Next finite sequence

1. Consume the older inventory's settled result and the finite metadata sample
   when available. Preserve quarantines and uncertain costs; do not equate an
   index listing with native fields or extend the waiter's clock automatically.
2. Seek the missing positive historical cohort evidence for the older NLDAS
   prefix and the candidate's ancestry, with a pre-origin publication bound.
   Provider-supported format equivalence is already accepted within scope;
   daily historical hashes or a recovered deployed executable are not required.
   Reuse the existing CFS/NCAR evidence route if it can establish the required
   facts. Do not repeat failed original-file searches without a new lead or
   relax the agreed information-availability requirement to force completion.
3. Resolve the NWM scalar archive's native reach from retained provenance, or
   qualify new gauge-specific native inputs with declared version applicability.
   Use the crosswalk's supported association without treating it as proof of
   the old archive or of every operational patch. Require complete daily bins.
4. Once those dependencies pass, prospectively price monthly historical chunks
   using shared reference anchors, qualify the historical-prefix/GEFS seam and
   acquire one complete 1993-based origin. Check all nine model readers without
   inference, then expand across seasons and model-version boundaries to all
   51 origins. Keep a single common bundle and explicit support masks.
5. Only after the input release passes should the separately specified
   calibration experiment begin. Numerical calibration choices and full-data
   replacement fits remain outside this preparation and retain their approval
   requirement.
