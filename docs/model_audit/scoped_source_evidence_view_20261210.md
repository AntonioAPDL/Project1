# Source-aware evidence view and finite NWM attribution preparation

This implements the evidence-view stage of the
[qualified-input forward plan](qualified_input_release_forward_plan_20261210.md).
It references the unchanged 22-group register, 102 hydrological source-origin
rows and 408 criterion instances. It does not create another readiness system,
adopt a source, or infer full-history eligibility from sampled numerical checks.

## Reader interface

The immutable output is
`qualified_input_preparation_20261210_r01/release/source_evidence_view.r01.json`
under the shared runtime base. Its kind is `scoped_source_evidence_view_v1`.
The named `profiles` object contains 15 profiles: the required 11-source union
for an NLDAS-prefix/issued-GEFS recipe and four separate CFS alternatives.
`origin_roles` preserves all 51 registered roles. The required profile IDs are
listed under `recipes$nldas_prefix_gefs_recent$required_profile_ids`.

Every profile separates:

- Actual `provider_dataset_id`, `native_field_id`, role and covered scope.
- `physical_status`, `attribution_status`, `numerical_edition_status` and
  `publication_status`.
- Complete consumed support, identity-bound evidence and source-acceptance
  decisions.

The NLDAS profile uses **NLDAS_FORA0125_H.2.0 / Rainf** and
**NLDAS_NOAH0125_H.2.0 / SoilM_0_10cm**. It does not rename NLDAS quantities as
CFS. The scoped prefix covers target days 1993-01-01–2020-09-25, including the
final September 26 midnight support. Pre-1993 antecedent precipitation remains
outside the amendment. CFS `d093001` and `d094001` retain their actual IDs and
distinct unresolved cohort requirements.

The current view is deliberately diagnostic: top-level and every profile's
`accepted_for_model_inputs` are false, complete-consumed-support flags are false,
and accepted-source-decision lists are empty. Descriptive sample/physical
statuses are not globally `QUALIFIED`. A real loader must refuse before reading
physical assets. A future accepted view requires positive, identity-bound
`qualified_source_cohort_decision_v1` records with ACCEPTED disposition, root
review, exact profile/native-product IDs, consumed origin/date/role coverage and
nonempty evidence references. A manual boolean alone is insufficient.

## Required source union: positive facts and exact remaining questions

| Input | Positive retained evidence | Remaining source question |
|---|---|---|
| Historical UTC gauge | Actual station/parameter, strict subdaily-day arithmetic, three short historical months and two-day modern/legacy interface agreement | Complete historical support; source-specific historical quality; numerical revisions and publication by each origin. Later verification truth is a separate role. |
| NLDAS precipitation prefix | Scoped provider-equivalence policy, actual Rainf identifiers/units, fixed regional rule, wet-day and month retrieval/operator checks | An identified older-prefix numerical cohort and defensible pre-origin release bound; complete native history and seam. |
| NLDAS soil prefix | Actual SoilM_0_10cm mass/depth convention, conversion, four-endpoint operator and regional support | Same historical cohort/revision/publication questions, including closing endpoint; no automatic pre-1993 extension. |
| CFS prefix alternative | Sampled native parameter/operator, regional candidate and product-level total-versus-liquid distinction | Three cohort memberships, exact parent/export lineage and edition/publication evidence; transition not promoted. |
| Recent historical GEFS precipitation/soil | Five retained complete daily diagnostics; explicit d−2 issue rule | Full 821-day support, provider-mean interpretation and object/cohort edition/release evidence. A nine-parent metadata sample is not the complete bridge. |
| Future GEFS precipitation/soil | All 51 numerical candidates, 22,848 native fields, independent composition proof | Source/edition/publication scope and provider-mean membership evidence; numerical completion alone is insufficient. |
| NWM history | Version-specific retrospective/issued-fill recipe and explicitly labelled approved exceptions | Native feature attribution, version/patch and publication for every consumed component. |
| NWM future | Two disjoint 28/23-origin proofs preserve 51 complete source-UTC, raw-scale 8×7 matrices | Attribution of the entire scalar archive and each relevant generation; two reported point matches cannot certify the whole archive. |
| GloFAS history/future | Native 51-origin numerical proofs and accepted fixed geographic preparation candidate with drainage flag | Historical/operational numerical cohorts and publication; December 14, 2022 release-cycle ambiguity remains explicit. Candidate geography is not proven native mainstem identity. |

## Finite positive-evidence research and proportional stopping rules

Primary research is confined to the missing source claims above. Do not require
an exact first-publication instant when an authoritative, sufficiently early
upper bound for the consumed numerical cohort would answer the question.
Likewise, original deployed binaries and per-day historical checksums are not
universal scientific requirements. A provider-supported processing/revision
cohort can be adequate. Conversely, generic collection age, a shared institution
or a modern access date cannot certify all consumed bytes.

The bounded research checked the primary USGS availability/provisional
statements, NOAA's GEFSv12 archive notice, NASA's NLDAS product/reprocessing
information and the existing NWM/GloFAS evidence. These support product context
and identify the precise limits below; they did not yield a new complete
historical-source acceptance.

- **Gauge:** USGS distinguishes approved/provisional data and explains that
  values can change after rating-curve review. Its usual publication cadence
  is not a station-specific proof that current revised subdaily values were
  available at each study origin. Seek actual publication/revision evidence;
  do not repurpose the accepted later-outcome mask as training-vintage evidence.
  [USGS historical availability](https://waterdata.usgs.gov/iv-data-availability-statement/),
  [USGS provisional-data explanation](https://water.usgs.gov/provisional.html).
- **NLDAS/CFS:** use the actual older-prefix cohort and existing provider
  correspondence. The known 2022–2024 rerun is outside the prefix, but that fact
  alone does not establish absence of other revisions. The NASA format-
  equivalence amendment retains separate historical edition/publication gates.
  The finite next evidence request concerns this named remaining scope; it is
  not another general search for inaccessible originals.
  [NASA model-data description](https://ldas.gsfc.nasa.gov/nldas/nldas-2-model-data).
- **GEFS:** NOAA identifies the September 2020 v12 transition and distinguishes
  operational forecasts from retrospective reforecasts. Preserve those stream
  identities. A matched parent generation/ETag, provider-controlled storage
  timestamp and documented release stream are potentially useful positive
  evidence for a publication upper bound, with their exact scope and
  assumptions reviewed; missing first-publication time alone is not a failure.
  Retained metadata must first be assessed rather than automatically promoted.
  [NOAA operational/reforecast distinction](https://www.psl.noaa.gov/forecasts/reforecast2/teleconn/).
- **NWM/GloFAS:** reuse the existing implementation chronology, actual source
  selectors and cohort register. Close only named product/version/date claims.
  Same gauge correspondence, numerical value equality and publication remain
  different facts. The existing GloFAS common process code cannot uniquely
  identify its minor system versions.

If a specifically named repository/metadata source cannot provide the missing
fact, record that finite result. The next step is a clearly stated source-
assumption or scope decision, or an explicitly qualified alternative; it is
not an automatic indefinite generic search. No external message is sent by
this implementation.

## NWM: recovered positive two-record evidence

The earlier scalar archive audit correctly held whole-archive attribution.
This investigation additionally recovered its compact
`nwm_pilot/remote_scalar_controls.json`. It records two exact scalar/native
matches for feature **17684066**, with generation-pinned parent metadata:

| Parent | Generation | Reported storage modification | Reported scalar |
|---|---|---|---:|
| `nwm.20210123/medium_range_mem1/nwm.t12z.medium_range.channel_rt_1.f003.conus.nc` | 1611424199012168 | 2021-01-23 17:49:59 UTC | 0.5699999872595072 m³/s |
| `nwm.20221225/medium_range_mem1/nwm.t12z.medium_range.channel_rt_1.f001.conus.nc` | 1671992086862640 | 2022-12-25 18:14:46 UTC | 0.9999999776482582 m³/s |

This is positive evidence **reported by the retained native control execution
for those two records**. The report includes native integers, scale/offset,
feature indexes, range hashes and exact equality. Its 60 ranges reserve
3,932,160 response-body bytes; prior header bytes were not measured. The source
helper kept range blocks only in memory. No matching range bodies or body
pointers were recovered from the recorded pilot tree, so a fresh independent
native HDF5 re-decode has **not** been claimed. The old report and its hash are
retained as execution evidence with this limit.

The new `control/nwm_native_attribution_probe_manifest.r01.json` records both
actual filenames, generations, ETags, lengths and ranges. It proposes comparing
**17682474 and 17684066** in those same objects, retaining shared metadata/chunks
once and explicitly distinguishing equal-value ties. It does not guess a
filename or unpickle the 1.83-million-pair archive. New scientific requests
require a separate prospective package, because the second feature's extra
chunk cost is not yet measured. Two discriminating records would still not
certify every archive generation, merge or historical gap-fill component.

## Reproduction and checks

`scripts/build_scoped_source_evidence_view.py` writes the compact release view
and finite NWM manifest under the new resource guard. The view binds prior
reports by their exact identities rather than copying the full register or
native archives. Its implementation and tests perform no network requests,
pickle loading, source adoption, article edits or fitting. The reader integration
must preserve that separation when genuine source decisions later arrive.

The actual view was written successfully at 36,188 bytes; the two-parent NWM
manifest occupies 13,518 bytes. **12 offline tests passed**. These include real
retained evidence identities, exact native product IDs, role/count preservation,
the source-UTC NWM proof scope, refusal of changed native-control descriptors,
and preservation of every independent source-acceptance requirement. The new
research and materialization made zero scientific requests.
