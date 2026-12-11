# Source-aware input loader version 2

This adds NWM version and geographic enforcement to the existing input-only
loader. The original loader, shared input preparation, nine model mappings and
model algorithms remain unchanged. The extension is tested with temporary
fictional evidence and held real-source requests; **no real source is accepted,
physical data acquired, model fitted or article changed**.

The preceding
[dependency contract](first_origin_dependency_contract_20261210.md) identified
this missing software check. Its generic implementation can be prepared before
provider replies or collector settlement. Applying it to an accepted real
manifest still requires the actual source decisions, physical support and
independent readback. Passing these software tests does not supply those facts.

## Public entry points and source hold

[qualified_origin_inputs_v2.R](../../R/calibration/qualified_origin_inputs_v2.R)
provides `qoi_v2_load_origin()`, `qoi_v2_validate_nwm_binding()` and
`qoi_v2_map_nine()`. Source the existing shared-input and version-1 loader
modules first. Sourcing the new file performs no I/O.

A request must be `qualified_origin_input_request_v2`, schema 2; its reviewed
manifest must be `qualified_origin_information_view_v2`, schema 2. The source
view retains the existing `scoped_source_evidence_view_v1` format. Source
qualification runs **before opening the manifest, NWM selector documents or
physical assets**. All currently held study origins therefore remain refused.

This version supports the existing precipitation/soil profile with the complete
eleven-profile NLDAS-prefix/GEFS source union, allowing additional registered
profiles. An incomplete or unsupported source recipe is refused. A CFS recipe
or another physical input scheme requires an explicit later extension rather
than an implicit change in source meaning. The 1993 state-calendar start and
T 23:59 UTC deadline are preserved.

In addition to the version-1 manifest fields, version 2 binds the exact direct
regression settings and two identity references: `nwm_binding` and
`nwm_independent_readback`. The manifest, request and accepted source decisions
must agree. Every accepted source decision and its evidence enter the final
hash recheck, including gauge, weather and GloFAS decisions.

## Required NWM evidence and physical metadata

The future materializer must supply these additive records:

| Record | Required binding |
|---|---|
| `nwm_origin_source_binding_v2` | Study site 11160500, origin, exact shared-history and NWM-forecast asset references, historical components, forecast selector and correspondence decision |
| Geographic decision | Native version, feature, study gauge, role, eligible origins and independent evidence references |
| Native-version scope evidence | Actual version, dataset/field, component IDs, role, eligible origins, full consumed target scope and independent evidence references |
| Historical/forecast correspondence decision | Every selected component, origin, exact asset references and selector-metadata hash; this permits justified pairing of different native versions |
| `nwm_independent_asset_selector_readback_v2` | Exact binding and assets, observed physical-array hashes, observed selector hash, separate producer/reader source identities and native/daily-replay evidence |

The historical and future accepted source decisions must separately bind the
same `nwm_binding` reference through `nwm_asset_selector_binding`. Component
IDs alone cannot substitute for exact correspondence of the selected arrays
and native selectors. Repeated feature integers or nominal registry versions
do not replace qualified geographic and production-version evidence. One
adequate cohort decision may cover many dates; individual native headers for
every origin are not an imposed requirement.

Each component declares its native dataset, `streamflow` field, positive native
feature ID, actual model version, physical units `m3 s-1`, UTC daily operator,
asset role and target support. Historical components distinguish retrospective
data from labelled earlier-issued forecast fills. Their selected targets must
partition January 1993 through T without gaps or overlaps. The issued forecast
must identify its issue time, seven named members and exactly T+1 through T+8.

Forecast fills declare one target day, aware UTC issue/valid timestamps,
consistent native lead and exception label. Their issue precedes the deadline.
Valid times belong to the declared target's native support. Closing midnight
is allowed only with the explicit closing-endpoint operator; valid support is
not incorrectly required to precede the information deadline.

The physical RDS assets carry an additive `nwm_selectors_v2` attribute. The
forecast attribute equals the qualified forecast selector. History supports
either an exact origin-specific selector list or a
`nwm_shared_history_selector_inventory_v2` with `selectors` describing the full
shared asset. Selected historical components must match every inventory field
and evidence reference; only their target intervals may be restricted to an
origin's consumed prefix. Thus different cutoffs can reference the same
physical history asset without copying it. Geographic or numerical cohort
changes still require different properly qualified source components.

Selector metadata use the JSON-decoded named-list representation retained in
the binding. The independent reader hashes that representation and the
observed NWM physical arrays with the declared
`R_digest_sha256_serialize_v2` encoding. The history-array hash covers only the
physical prefix consumed through T, before the separately bound availability
and quality masks. Future rows in a shared history file do not enter that
hash or the model's inputs. Physical-asset file hashes still bind the full
immutable shared object. No metadata hash alone proves native correctness:
the independent native/daily evidence and actual asset attributes are also
required and checked.

All metadata reads are bounded at 2 MiB per file and 32 MiB per cached closure.
Shared evidence is read once per load and rehashed before return. Duplicate
keys, ambiguous scalar types, nonfinite values, changed identities and
conflicting references are refused. These bounds apply to small provenance
documents, not national arrays or additional source downloads.

## Nine-model path and validation

The new mapping path reopens and revalidates the complete version-2 request,
then calls the unchanged `shared_model_inputs()` for all nine variants.
It does not relabel a version-2 manifest as version 1, change global bindings
or use the version-1 real-input mapping path. Prepared-array mutations are
refused. All variants retain the same weather feature identities and issued
product identities; direct effects remain active, including M–T0. Mapping
confers no permission to run inference.

[check_qualified_origin_inputs_v2.R](../../scripts/check_qualified_origin_inputs_v2.R)
has `fixture` and `origin` modes. The fixture uses the existing **48-state,
nonconstant deterministic** weather/discharge data and the nine input mappings.
It also submits all **51 actual held origins** with inaccessible native-metadata
and physical-file canaries. Each must stop at source qualification. RNG state
is checked unchanged and only a compact report is retained.

The focused unit tests use explicitly fictional 15-/16-day origins in January
1993, avoiding decades of fabricated observations. Two origins share the exact
same history-file reference while selecting different prefixes. Other tests
cover source/evidence changes, wrong versions/features/gauges/roles, source-union
omissions, physical metadata/value disagreement, temporal support, types,
duplicate keys, revalidation and nine-route consistency. Fictional acceptance
documents remain temporary test fixtures and are never real scientific records.

```sh
Rscript --vanilla -e 'testthat::test_file("tests/R/test_qualified_origin_inputs_v2.R", reporter="summary")'
```

The root execution record supplies actual test totals, frozen identities,
resource admission and bounded fixture-run results. The conditional real bundle
and its accepted-source validation remain subsequent work.

## Completed bounded execution

The new module and input-only driver were frozen before use at SHA-256
`c305466cb7f7bff1059f0bfa9c13805526fd0a22cb8d150b477fc34fbc2890df`
and `842c09a293c47c2df815be30acf36bcd21374f74d9bc24e4eb5b6540e1332dde`.
The final focused checks passed **120 expectations in 12 V2 test blocks** and
**45 expectations in nine affected V1 blocks**, with zero failures, errors,
skips or warnings. The consolidated test record explicitly leaves elapsed time
unreported because the completed standalone tests did not retain it; passed
tests were not repeated for formatting.

At **21:38 Pacific on December 10**, the root-authorized bounded R child
completed once with return code zero. It checked nine synthetic mappings on
48 nonconstant states, unchanged RNG state and all 51 actual held-origin
canaries. Those canaries opened zero native-selector metadata or physical
assets. The R child reported **4.686 seconds**; peak child RSS was
**79,171,584 bytes** under the 2 GiB limit. No real origin was accepted or
mapped, no scientific request was made and no inference ran.

Runtime `source_evidence_resolution_20261210_r01/control/nwm_loader_release_r01/`
retains `execution.r01.json` (2,829 bytes) and `loader_fixture.r01.json`
(24,307 bytes, SHA-256
`c44a6d5aa84314a3e111d4870341b946964c6c0233f7e394f4aaee076a589bf6`).
A separate standard-library readback checked **42 small bound files**, the
18-source/14-input authority closure, eight driver source references, exact
V2 module/driver identities, all origin roles, nine shared mapping identities,
the zero-access canaries and false acceptance/fitting flags. It verified the
nonconstant and RNG conditions as mandatory assertions in the exact bound
successful driver, without repeating that child or the R tests.

The readback passed and is retained as
`loader_fixture.independent_readback.r01.json` (13,691 bytes, SHA-256
`d1f8da2db468c2cd6fa030defee205c46d6c0fbe2acabaaaa742b5c7f4ddcffd`).
This completes generic software enforcement and bounded interface verification;
actual accepted input manifests remain conditional on the scientific evidence
and physical-source requirements described above.
