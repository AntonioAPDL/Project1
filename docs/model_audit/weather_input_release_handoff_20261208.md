# Shared input release and storage handoff: 8 December 2026

The existing input builders, source-neutral R adapters and weather-to-refit
contract provide the appropriate foundation. This stage audits their boundary
and prepares the next handoff; it does not build a competing data pipeline.
There is no newly qualified complete input release. Complete native histories,
origin-specific source editions/publication evidence, UTC gauge/product
eligibility and actual nine-model consumption remain necessary.

The read-only [assessor](../../scripts/weather_input_release_handoff.py) calls
the existing [readiness evaluator](../../scripts/check_weather_to_refit_readiness.py)
directly. It binds twelve existing producer/consumer source files and eight
evidence documents, preserves the 51-origin role map, and records the controller
as an immutable snapshot. It makes no request, fits no model, changes no
controller, and cannot promote a source or publish an input release. A
successful execution means that the preparation assessment completed; its
release disposition remains **HOLD**. Future release qualification continues
through the existing contract and a complete numerical/replay assessment.

## Audit of the existing implementation

| Existing component | What is already available | Qualification still needed |
|---|---|---|
| `prepare_calibration_inputs.py` | Exact 51-origin/21 calibration/3 separation/23 assessment/4 illustration calendar, common 1993 start, hashes, verification separated from fitting resolution, atomic completed catalogue | Its older `data_qualified` label expressly does not certify UTC equivalence or publication vintages. It writes some per-origin history CSVs; reuse its calendar/resolution checks without repeating that storage pattern for the new release |
| `check_weather_to_refit_readiness.py` | Evidence-bound source-by-origin register, explicit decisions, source/versioned-release/mask/compact dependencies, named later run plans | Current source and versioned-release qualifications are incomplete. User decisions already made in conversation must be recorded with their actual authority and evidence, rather than interpreted as absent authorization or silently fabricated |
| `shared_inputs_v2.R` | Complete daily state calendar; explicit gauge/NWM/GloFAS masks; physical weather members; prior-day 00 UTC cycle; shared features and direct-regression routes for all nine variants | It deliberately returns driver integration and mask-inference qualification false. Arrays containing missing observations do not establish correct likelihood counts, latent updates or covariance propagation |
| `shared_product_forecasts_v2.R` | Physical NWM 8-day/7-member and GloFAS 28-day/51-member arrays; structural NWM absence after day 8; separate physical and transformed member means | Native temporal/version/publication checks and actual driver consumption; ensemble likelihood weighting remains a later statistical decision |
| Gaussian/quantile issued-input adapters | Strict legacy catalogue, source availability and direct-model interfaces; six quantile variants share the Gaussian input boundary | Qualified connection from the new source-neutral view/masks into the actual filters and variational updates. Existing finite-data loaders do not qualify missing-observation inference |
| Compact v2 adapters/finalizers/producer handoff | Explicit actual model identity; seven quantile constituent identity checks; small forecast export/reload/score/plot interfaces | Actual bounded fit → forecast → seven-constituent synthesis where applicable → export → reload → score for all nine; an export of supplied forecasts is not this qualification |

The retained R catalogue exercise checks **153 legacy data/feature designs**
(51 origins × three recipes), explicitly with fitting readiness false. It is
neither nine-model fitting nor a qualification of masked inference. Existing
compact fixtures also do not certify exact restart, unrestricted resynthesis or
parameter plotting. These distinctions are preserved in the new assessment.

The CFS transition and spatial samples, GEFS pilot and current forecast
collector have their own numerical scopes. The older shared-preparation status
is retained as a dated baseline; its earlier zero-CFS count is not reused as a
current claim. The new pilot-eligibility assessment and current combined source
readiness report are separately hash-bound as context. Neither is a full-history
release. In particular, completed **index** tasks/origins in a running controller
are never counted as complete native forecast paths.

## Shared physical collection and origin views

Continue with the four established layers in the
[shared-input preparation plan](shared_input_preparation_20261208.md):

1. Store each accepted physical historical source/version segment once, with
   numerical edition, units, location/grid, temporal support, original release
   evidence, approved gap-fill exceptions, masks and native lineage. Distinct
   retrospective versions are distinct assets; do not merge them merely to save
   space. Preserve the approved earlier-issued NWM exceptions with their exact
   issue times/leads.
2. Store small origin views that select those assets by identity. Retain a
   complete daily state calendar from **1993-01-01 through T**, the **T 23:59 UTC**
   information deadline and source-specific eligible observations. A UTC daily
   aggregate dated T ends after that deadline; its value must not become an
   available historical observation simply because its date is T. Covariates
   require an explicit complete eligible path; a response mask cannot repair a
   missing regressor. Verification has a separate role and is not opened by
   fitting resolution.
3. Cache derived features once per physical view and feature specification.
   Scaling/carry-in/lag/interaction choices remain separate identities. Reuse
   the existing feature builder and ordered feature matrices across N/AL/exAL
   and U-T1/M-T0/M-T1. Direct regression remains additional to transfer; M-T0
   retains direct regression when forecast transfer is removed.
4. Store study roles and eventual numerical/statistical settings separately.
   The present 21/3/23/4 role map is preserved. Later protocol changes must not
   change or duplicate unchanged physical values.

Weather forecast views retain all **31 actual GEFS member paths** and their
arithmetic means on the physical scale before nonlinear transformations. The
agreed forecast cycle is **T−1 00 UTC**, with 28 UTC targets and native endpoints
f54 through f720. This is distinct from the proposed historical rolling d−2
bridge and its separate qualification. Discharge product transformations remain
explicit: the existing model-scale ensemble mean averages `log1p` of members;
it must not be silently replaced by `log1p` of a physical ensemble mean.

Before a release can become authoritative, validate every selected source and
origin against complete native coverage/replay, eligible source editions and
publication evidence, accepted UTC gauge quality/missingness, product versions
and actual interval support, then resolve all views atomically. A sample,
inventory, finite-valued table or immutable hash alone is insufficient. The
existing source-origin and versioned-input qualification receipts remain the
governing records. This metadata handoff does not synthesize those receipts.

## Next bounded nine-model qualification

Prepare a named synthetic fixture package before adapting any production
driver. No fixture or model run was launched by this stage. Reuse the existing
R preparation/driver/compact interfaces and the previously tested model theory;
add only missing consumption/mask connections after their explicit review.

| Fixture comparison | Required result |
|---|---|
| Complete data, identical controls and seed | Existing and opt-in paths agree in state moments, innovations, objectives and predictions under a stated numerical tolerance |
| Gauge missing, either product missing, all observations missing, internal/trailing gaps | Only eligible observations enter likelihood/latent factors and source-specific counts; all daily states still evolve; no fabricated response |
| Direct plus transfer; M-T0 T/T+1 | Ordered features, direct coefficient states/readout/evolution and cross-covariances agree; forecast transfer alone is removed in M-T0 |
| NWM forecast day 8/day 9 | Its structural absence is handled without observations or invented members on days 9–28 |
| U quantile forecast innovations | Recursive historical discount evolution remains the agreed rule |
| N/AL/exAL × U-T1/M-T0/M-T1 | All nine consume the same physical view and recipe; each quantile variant retains all seven separately identified constituents and nondecreasing synthesis |
| Actual compact producer | Bounded fit/forecast/export/reload/score succeeds with truthful method, effective-control, input, seed and numerical-status identities; retention does not change inference or RNG traversal |

Use synthetic fixtures first. Any later real-data model diagnostic uses only
**2010 through its selected cutoff**; full-1993 calendar/hash validation does
not require fitting. Freeze expected comparisons and tolerances before results
are inspected. Numerical method and prior/calibration choices remain subsequent
decisions, and full-history model runs still require their named approval.

## Joint storage assessment

The actual [assessment r04](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/weather_source_handoff_20261208_r01/input_handoff/assessment.r04.json)
binds a filesystem snapshot with **89,284,190,208 available bytes** (about
83.15 GiB). The running GEFS forecast campaign retains its unchanged **40 GiB**
retention limit and **30 GiB** free-space reserve. Its **40,000,000,000-byte
response-body budget** is a different quantity.

The retained historical bridge cost file estimates **18,902,183,040 to
27,530,345,088 response-body bytes**, with a median extrapolation of
19,514,750,976 bytes. This estimate excludes retries and retained metadata/native
CSV overhead. It is **not a retained-storage cap or acquisition authorization**.
Historical acquisition needs its own path, source/configuration binding,
accounting, retention and peak-scratch limits; it must not extend the running
forecast controller's scientific task list.

The conservative worksheet reserves the full forecast allowance plus the free
margin: 75,161,927,680 bytes. This leaves 14,122,262,528 bytes in the snapshot
before new history/scratch/shared assets. Keeping every estimated history
response in addition to this reservation would not fit even at the low body
estimate, before extra overhead. This is a conditional storage conflict, not a
proof that compact daily history cannot fit.

Do not subtract the controller's *retained upper bound* as though it were a
measured lower bound: that could under-reserve future needs. The current safe
worksheet can double-count already allocated forecast bytes. A later tighter
preflight can replace that conservatism with a separately verified measurement
and stable accounting. Before another full acquisition, select and measure
retention/scratch/shared-store caps, then check their joint peak plus the 30 GiB
reserve on the actual filesystem. Alternatives are verified smaller retained
representation, more storage, or serial scheduling. No existing native
evidence is deleted or discarded under this handoff. Separate filesystems need
separate capacity checks and reserves.

## Prospective preservation of the latest documentary lineage

The latest closed source-evidence capture retains the specifically authorized
42-key package-A policy. The existing
[`fork_preserved()`](../../scripts/run_cfs_fixed_day_campaign.py) helper now
accepts an explicit `preserved_policy=capture.SOURCE_EVIDENCE_POLICY` for a
future collector. Its default remains the original A/B/C 40-key policy; no
existing caller silently selects the amendment. The exact last amendment,
original 40-key subset, authorization/manifest identities and bounded scope are
checked under the parent locks before copying. All counters, request lifetimes,
service closures, journal entries and response identities remain preserved;
the receipt records the actual selected policy.

This is prospective fork support, not an executed new capture. The actual
documentary runner's earlier source freeze remains unchanged. Ten new fork
tests and 22 existing documentary-policy tests passed, followed by all 18
existing fixed-day campaign tests. They cover explicit opt-in, old-default
compatibility, changed or out-of-scope authorization, attempted counter resets,
cache rebinding, journal continuity, active operation locks and existing service
stops. Only synthetic fixtures exercised this new opt-in; the change made no
live fork or additional request.

## Reproduction and verification

The immutable [request](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/weather_source_handoff_20261208_r01/input_handoff/request.r02.json)
contains all evidence and code identities, the controller snapshot and measured
filesystem context. It binds the final pilot-eligibility r02 report, including
its monthly-cadence findings; the dated controller/filesystem snapshots are
preserved rather than presented as new live measurements. The final r04 execution disabled socket creation,
connection and DNS before importing the assessor. No network or credential was
used. Earlier requests and assessments remain preserved separately.

The report records the exact resolved `evidence_roots`. The final assessment
uses `/data/muscat_data/jaguir26/project1_ucsc_phd` as its repository evidence
root, because that actual workspace contains the protected user files named
in the existing preservation receipt. The assessor itself remains identified
by its source in the isolated worktree. Earlier r01–r03 used the isolated
worktree as the evidence root, which lacked those untracked protected files
and had a different `.gitignore`; their preservation HOLD was a context error,
not evidence that the user's originals changed. With the correct root, the
existing reference-preservation qualification passes. Source, complete-native
and input-release gates remain HOLD. No old contract or receipt was rewritten.

```sh
python3 -B scripts/weather_input_release_handoff.py \
  --request /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/weather_source_handoff_20261208_r01/input_handoff/request.r02.json \
  --repository-root /data/muscat_data/jaguir26/project1_ucsc_phd \
  --runtime-root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime \
  --output /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/weather_source_handoff_20261208_r01/input_handoff/assessment_REPLAY.json
PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest -q -p no:cacheprovider \
  tests/python/test_weather_input_release_handoff.py \
  tests/python/test_weather_to_refit_readiness.py
```

The connected run passed **77 tests**, including **31 new handoff cases**.
Coverage includes broken source/configuration bindings, omitted consumer code,
wrong calendars/roles, duplicate/nonfinite JSON, index/native progress confusion,
metadata that must not promote a release, all-nine routing/constituents, GB/GiB
differences, missing/invalid storage caps, one-byte overcommit, incorrect
filesystem scope and execution with networking disabled. No model/data result,
manuscript or existing scientific configuration changed.
