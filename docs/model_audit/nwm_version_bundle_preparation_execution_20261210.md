# NWM versions and first-origin dependency preparation

December 10, 2026, Pacific. Baseline main:
`62e548a2e53789d012269fc845b18a776173d8c8` (PR #45).
This implements the independent work in the
[final bounded plan](nwm_version_bundle_preparation_plan_20261210.md).
The article, saved forecasts and model fits remain unchanged.

## Main findings

The earlier six-v2.0/45-v2.1 classification describes registry labels, not
51 independently inspected native versions. The two retained native parents
declare **v2.0 for January 23, 2021** and **v2.2 for December 25, 2022**.
The earlier selector name `primary_v21` is retained as provenance; it does not
override the December file's native attributes. The exact scalar matches at
17684066 remain valid for their two sampled records.

The [primary-document review](nwm_version_primary_review_20261210.md) adds a
useful distinction: NCO documents parameter-file continuity during the v2.2.0
WCOSS2 port, while its separate transition notice warns against assuming
identical forecasts. This supports assessing a v2.1-retrospective/v2.2-forecast
pairing instead of demanding a separate retrospective merely because the
native version number differs. Actual target/patch applicability, numerical
editions and historical publication still need their own evidence.

The v2.0→v2.1 notice reports network and gauge changes. The published v2.1.6
station crosswalk and repeated feature integers therefore cannot establish
the earlier target association alone. A June 2, 2022 study forecast also lies
at an announced WCOSS2 test-reversion boundary; its actual native header
should determine its version, rather than a date-only classification.

The [cached evidence audit](nwm_cached_version_correspondence_20261210.md)
keeps four retrospective extraction receipts, the published crosswalk and
retained v3 geometry within their original scopes. Neither inspected forecast
parent contains native point latitude/longitude or gauge datasets. Its CRS
does not supply reach locations. No additional data object or national
hydrofabric was requested or scanned.

## First-origin preparation and remaining enforcement

The [dependency contract](first_origin_dependency_contract_20261210.md)
reuses the current source view and 95,398-byte calendar/cost inventory. Its
first origin remains January 23, 2021: 10,250 state dates from January 1993,
comprising 10,130 older weather days and 120 recent GEFS days. The latter
require 960 mean/control parents and 1,920 selected fields before verified reuse.
The 333 NLDAS month units are scheduled entries in the retained cost inventory;
the historical prefix has not been acquired or materialized by this work.

The contract describes identity-bound native versions, geographic decisions,
historical/future selectors, asset identities, forecast-fill timing and
version correspondence. Hypothetical proposal checks assess binding
completeness only; even their positive result cannot accept a source or grant
acquisition or fitting permission. Actual accepted physical assets are absent.

All 51 origins and all 11 required source profiles remain held. The intended
459 no-fit mappings are a conditional target; actual real-origin mappings
remain zero. Only two origins have a directly observed native version in this
new evidence. The remaining 49 stay null rather than being assigned from the
old registry or an assumed transition calendar.

The existing qualified loader and nine model routes remain unchanged. Loader
v1 checks accepted source decisions and asset identities, but **does not yet
enforce the new per-version geographic bindings**. A tested enforcement
extension is an explicit prerequisite to any accepted real manifest. The
current source hold precedes physical-asset access; this preparation cannot
be used to bypass it.

The inherited NLDAS body/header estimate remains 49,102,848 / 16,367,616 bytes
for its one-attempt prefix scenario. It is not a whole-bundle quote. Unknown
gauge, GEFS, hydrological-source, retention and temporary-disk costs remain
null. No speculative cache reuse is credited, no old charges are restored,
and no acquisition allowance follows from these estimates.

## Admission, frozen sources and independent work

The new source-bound authority reserves at most 512 KiB each beneath the
existing evidence/control packets:

```text
source_evidence_resolution_20261210_r01/
  evidence/nwm_version_r01/
  control/nwm_version_preparation_r01/
```

This adds **zero** to the previous allocation. The frozen resource helper,
168 MiB aggregate ancillary ceiling, old storage obligations and December 11
noon-Pacific expiry remain authoritative. No spent or expired native-request
authority is reused. Producers bind the new plan, code, configuration and
input identities; exclusive started markers prevent restarting a failed or
completed phase under the same authority.

The cached audit admits 16 MiB of audit-pass evidence/HDF5 callback reads,
256 MiB RSS, 180 seconds and a 64 KiB report. Small source/authority reads,
library loading and inherited resource inspections are separate from that
counter. Its outer local-child limit is 205 seconds, with a five-second hard
kill allowance; this leaves runway beyond the in-process 180-second bound.
An externally killed child would still require explicit local HOLD assessment;
no guaranteed signal cleanup is claimed.

Bibliographic browser/connector inspections supplied the primary review.
Their transfer bytes were unmeasured and are not campaign wire captures.
The implemented offline producers make zero HTTP requests. No scientific
dataset acquisition, new provider message, real model mapping or fit was
launched by this preparation.

The previous NASA inquiry was separately sent, following explicit owner
instruction, at 19:26 Pacific on December 10. Its verified confirmation is
`control/nldas_scientific_inquiry.send.r01.json` in the parent runtime.
The earlier unsent draft and as-of audit snapshots remain preserved. Sending
an inquiry does not qualify a source; assess any substantive reply separately.

## Existing collector and next decision

The existing collector, waiter and finite observer continue under unchanged
sources and authorities. No replacement watcher or automatic restart was
created. The observer's review stops December 11 at **08:00 Pacific**, distinct
from the noon resource expiry. Its current durable reports supersede dated
progress here. The older member inventory has 50 origins; the separate numerical
weather candidates cover 51.

The next acquisition proposal should resolve named dependencies: native-version
coverage beyond the two sampled parents; target-specific v2.0 association and
necessary patch applicability; and the complete source-union edition/publication
requirements. Prefer an explicitly selected study-gauge series where qualified.
If a different location is justified, retain that choice consistently in both
historical and forecast components. Do not relabel the old dictionary or choose
a reach using forecast scores.

Once the source recipe qualifies, price incremental shared-history acquisition,
complete the first real origin, enforce the selector bindings, independently
replay physical support and run the nine real no-fit mappings. Expand through
version/boundary cases to all 51 origins after that first complete case passes.
Calibration and named full-data replacement fitting remain subsequent work.

## Completed execution and checks

Both offline producers completed once under the frozen authority. Their
scientific HOLD results describe unresolved evidence, not execution failures.
Runtime paths below are relative to
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/source_evidence_resolution_20261210_r01/`.

| Output | Bytes | SHA-256 |
|---|---:|---|
| `evidence/nwm_version_r01/cached_version_correspondence.r01.json` | 20,085 | `b37ecad811f643e6208393a831671dfa839d2cd3843829502dd572c24ac9a7a7` |
| `control/nwm_version_preparation_r01/cached_version.independent_readback.r01.json` | 6,199 | `37af28a1bf1bacaba6fda2d7c0c55400ddfd9784f04b4a7e4f9acb5b8904b013` |
| `control/nwm_version_preparation_r01/first_origin_dependency_contract.r01.json` | 22,499 | `85694c860158b5076c0f28c354b0f1c4097a018375e5852718f4bed62cfaa560` |
| `control/nwm_version_preparation_r01/first_origin_dependency_contract.independent_readback.r01.json` | 6,143 | `6a6cdf5a1f28c831af6121c97270d2077df89496a87941531958435c03131ae4` |

The cached audit recorded 9,731,036 audit-pass read bytes, 144,699,392 bytes
peak RSS and 16.626 seconds before its final guarded save. Its independent
readback verified 16 distinct small-file identities and agreement with the
earlier header probe and native comparison, without a second native-value
decode. The dependency record retains 51 held rows, two known native versions,
49 unknown versions and zero accepted origins or real mappings.
Its separate readback checked 14 small-file identities, all origin roles and
source dispositions, null acquisition costs and the durable start marker.
It used independent JSON/hash assertions without calling the producer or
reading native or physical data.

The final affected suites passed **86 tests**, with no failures or skips:
13 resource-control, 21 cached-evidence and 52 dependency-contract tests.
They cover source/authority changes, duplicate or incomplete inputs, missing
native bytes, version and geographic mismatches, forecast-fill temporal
support, independent asset binding, exclusive start/output markers and false
scientific promotion. These tests establish software behavior, not historical
publication facts or forecast accuracy. Previously completed model fixtures
were not rerun because model algorithms and inputs were unchanged.

Reproduce the focused check in the retained execution worktree:

```sh
env PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 /home/jaguir26/python39/bin/python3 -B \
  -m pytest -q tests/python/test_nwm_version_preparation_resources.py \
  tests/python/test_audit_nwm_cached_version_correspondence.py \
  tests/python/test_prepare_first_origin_dependency_contract.py -p no:cacheprovider
```

The original output authorities are single use; the command above reruns
temporary fixtures, not the completed scientific audit. A repeat scientific
packet requires a distinct reviewed output authority and retained inputs.
The execution worktree must remain available because runtime authorities bind
its exact source paths. The repository documentation index links this record,
the final plan and each component guide.

Pre-merge preservation streamed and verified all **50 protected objects**
(394,047,041 bytes), including the six user-owned files. The article remains
clean at `b4a0b1f073dfb8658160ca4d98b8d29644b5c701`. The 20,743-byte verification
record is `control/nwm_version_preparation_r01/verification.premerge.r01.json`,
SHA-256 `b8bcab665be22dc76fc5ef3ef854f48865b6afa889d9b360b357902776ba15d6`.
It binds the test XML and unchanged qualified-loader/input-driver identities.
Integration uses the isolated branch, expected-head pull-request merge and
fast-forward update of the main checkout. A separate runtime integration
receipt records the actual resulting commit and post-merge preservation.
