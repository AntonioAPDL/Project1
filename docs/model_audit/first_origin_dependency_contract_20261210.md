# First-origin dependencies and future NWM selector requirements

This offline preparation reuses the completed
[shared-history calendar and cost inventory](shared_history_acquisition_inventory_20261210.md)
and the current diagnostic source view. It creates a compact dependency record,
not an accepted input manifest. No physical table is read, source accepted,
download made, model mapped on real inputs or model fitted.

## Scope retained

The first candidate remains **January 23, 2021**, with a **23:59 UTC** information
deadline and state dates beginning **January 1, 1993**. Its 10,250 state dates
comprise 10,130 NLDAS-prefix targets and 120 recent GEFS-weather targets. The
recent segment requires 960 mean/control parents and 1,920 selected fields
before verified reuse. Full gauge day T remains unavailable at that deadline.
The initial weather profile uses precipitation and soil without pre-1993
carry-in; choosing a later lag or antecedent feature requires additional
explicit dependencies.

The retained calendar still has 51 origins and nine model variants: **459
prospective no-fit mappings per statistical specification**. Actual real-origin
mappings remain zero. The contract references the existing calendar instead of
copying its monthly tables and decades of dates. All eleven required source
profiles remain held. The older CFS-specific first-origin packet retains its
historical meaning; its superseded NLDAS policy and nine-source candidate must
not be presented as the current default eleven-source NLDAS recipe.

## NWM requirements exposed by the audit

The two retained parent headers identify **v2.0 on January 23, 2021** and
**v2.2 on December 25, 2022**. Those observations cover only those parents.
Calendar-based labels do not assign a native production version to every
forecast, and a v2.1-labelled registry cannot override a native v2.2 header.
Likewise, two scalar matches at feature 17684066 do not qualify the location
of the full archive or establish correspondence to study gauge 11160500.

The machine-readable future-selector specification requires:

- Separate retrospective, labelled forecast-gapfill and issued-forecast
  components, with actual native model versions, field/dataset selectors,
  positive native feature IDs and daily support.
- Identity-bound geographic decisions covering each component's version,
  feature, role, study gauge and consuming origin. Matching integer feature IDs
  alone is insufficient; different IDs can be permissible when an adequate
  correspondence decision establishes their meaning.
- A separate identity-bound retrospective/forecast correspondence decision
  naming every selected component.
- Independently selected history and forecast asset hashes, retained native
  version evidence, complete historical support and exactly eight forecast
  target days. Gap fills retain their issue, valid time and exception label.
  Their aware UTC clocks and native lead must agree. A closing midnight is
  permitted only under an explicitly declared closing-endpoint operator;
  later next-day instants do not belong to the historical target's support.

The optional proposal checker checks these proposed bindings using only small
JSON evidence. A complete fictional proposal returns
`BINDING_SCHEMA_COMPLETE_NOT_SOURCE_ACCEPTANCE`; it still has false acceptance
and fitting flags. Missing, changed or inconsistent evidence returns a HOLD.
Supplying a proposal with its own asset hashes cannot establish independently
selected assets. The present preparation has no accepted physical assets and
therefore cannot turn a proposal into an input release.

The existing
[qualified loader](../../R/calibration/qualified_origin_inputs.R) already checks
the source union, accepted source decisions, asset identities and common model
inputs. **Version 1 does not enforce the new per-version NWM geographic
bindings.** It remains unchanged. A small, reviewed enforcement extension is a
mandatory release dependency after the actual geographic/version scope is
resolved; accepted real manifests are not ready yet. Existing nine-model
synthetic and constructor results are retained rather than repeated here.

## Acquisition costs and order

The inherited NLDAS proposal covers 999 requests with response-body and header
bounds of **49,102,848** and **16,367,616 bytes**. It is a proposal for the
333-month prefix, including authentication. It is not the price of the entire
bundle and is not fresh acquisition authority. Gauge, recent/future GEFS,
NWM and GloFAS acquisition needs, native/derived retention and temporary disk
remain explicitly unpriced. Unknown costs remain `null`; no hypothetical cache
credit is deducted. Prior request charges and storage reservations remain.

The dependency graph puts source and NWM correspondence qualification before
acquisition admission, materialization before complete-support certification,
and independent physical replay plus loader enforcement before an accepted
origin manifest. Nine real no-fit mappings follow that manifest. Calibration
and named full-data fitting approval remain later decisions.

## Reproduction and verification

[prepare_first_origin_dependency_contract.py](../../scripts/prepare_first_origin_dependency_contract.py)
defaults to a read-only summary when called with `--inventory`, `--view` and
`--reach-review`. Use the retained 95,398-byte acquisition inventory, latest
source view and new cached-version audit identified by the execution record.
Optional `--proposal` inspects a proposed selector document. Pair it with
`--selected-assets` to bind a separately reviewed asset-selection document and
its independent metadata evidence. Omitting that evidence intentionally keeps
the proposal held. Each selector also requires an identity-bound native-version
evidence document covering its complete component scope; a nominal version
string or two sampled headers cannot replace that requirement. Output requires
both `--output` and a separate exact `--authority`; it is confined to the
already admitted offline preparation suballocation and original noon-Pacific
expiry on December 11. Existing artifacts are never overwritten.
The exact shared phase authority, helper and all input identities are checked
again before writing. A durable single-use start marker remains after failure,
preventing an automatic restart under the same output authority.

Focused tests use temporary, explicitly fictional evidence. They check the
unchanged calendar and source union, false acceptance flags, null costs,
acyclic dependency ordering, conflicting native versions, wrong gauge/feature,
changed assets, missing/changed decisions, incomplete dates, malformed JSON,
bounded local reads and absence of network calls. Positive fictional scope
documents are test fixtures only and are not retained as scientific evidence.

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -B -m pytest -q \
  tests/python/test_prepare_first_origin_dependency_contract.py
```

The root execution record reports the actual frozen source, retained artifact,
resource authority and independently checked result. This document describes
the implemented contract; it does not assert that conditional input preparation
or model fitting has occurred.

## Actual execution and independent readback

The source was frozen before execution at SHA-256
`d3ded8b0f04b60d6a0ade2a6ef6e26af1255e1e9226c7b46d4294ea796fb83fd`.
Root materialized the local contract once at **19:52 Pacific on December 10**,
under the shared offline authority. Its single-use start marker is retained.
The artifact is `control/nwm_version_preparation_r01/first_origin_dependency_contract.r01.json`
under runtime `source_evidence_resolution_20261210_r01`: **22,499 bytes**, SHA-256
`85694c860158b5076c0f28c354b0f1c4097a018375e5852718f4bed62cfaa560`.

An independent standard-library readback checked **14 small bound files**,
the exact authority/start-marker/source relationships, all 51 origin rows and
their roles, all eleven unchanged source dispositions, first-origin dependency
counts, two observed native versions and 49 unknown versions, null acquisition
costs, zero reuse credit and the unimplemented geographic loader requirement.
It passed without repeating the producer or reading native/physical data.
The 6,143-byte result is
`control/nwm_version_preparation_r01/first_origin_dependency_contract.independent_readback.r01.json`.
The focused suite passed **52 tests**, including a check against the actual
retained inventory and current source view, with no failures or skips.

No selector proposal or independent physical-asset selection was supplied.
Every origin and source therefore remains held. No accepted manifest,
acquisition, real-origin mapping or fit was created by this execution.
