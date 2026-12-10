# Common-input preparation: implementation and execution

Implementation date: 9 December 2026, America/Los_Angeles. Baseline:
`b81618f0fbbbd4594a149d081a02072663dc60d7`.

This implements the [common-input release plan](common_input_release_next_plan_20261209.md).
The finite preparation package consists of a terminal GEFS auditor, an explicit
mean/control assessment entry point and a first-origin source/dependency packet.
It does not authorize replacement fitting. Historical source eligibility and
an accepted common input release remain distinct from software qualification.

## Scope and decisions

The existing future-weather collector retains its code, deadline, cumulative
ledger, request limits, source objects and single worker. A separate offline
auditor waits for its stopped, settled boundary; it cannot restart collection
or make another attempt at an exhausted request. The legacy handoff assessor
and readiness evaluator remain byte-identical. The new entry point uses the
existing mean/control policy adapter explicitly.

January 23, 2021 remains the first candidate calibration origin. No date is
selected using its forecast performance. Its prospective history requires all
10,130 CFS days through September 25, 2020 and the following 120 GEFS days,
with explicit source requirements for any antecedent carry-in. Preparing that
scope does not adopt CFS or transfer the future campaign's byte allowance to
historical acquisition.

The authority for this preparation is the user's instruction to implement the
plan and make important preparation decisions. The standing requirement for
separate approval of full-data replacement fits remains in force. No fit,
article edit, reference replacement or provider message belongs to this package.

## Evidence and unresolved source requirements

The new runtime root is:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/
  common_input_release_20261209_r01/
```

`preservation.r01.json` binds the starting article, six user files, active
manifest and previous handoff. The reused preservation observer independently
rechecked all 50 protected objects. Its aggregate HOLD refers to the earlier,
failed collector; it must not be interpreted as the state of the currently
running service-recovery collector. The reference identities, article and six
user files are checked separately from that obsolete controller observation.

The mean contract's preservation qualification remains pending. The unchanged
legacy evaluator limits raw evidence references to 4 MiB, whereas a protected
artifact is 91,701,703 bytes and several protected paths belong to the main
workspace rather than the isolated worktree. This package retains the actual
streamed identity checks without substituting metadata receipts for raw file
references or widening that evaluator. A later contract qualification must
represent those large-object checks explicitly.

The bounded provider query in `source_review/provider_reply_query.r01.json`
returned only two previously retained acknowledgement IDs, with no new
technical reply. No duplicate request was sent. Existing evidence therefore
still leaves the six CFS numerical-edition/publication cells and early/modern
soil interpretation unresolved. Collection timestamps and operational model
implementation dates do not fill those gaps.

The gauge packet retains the substantive uncertainty about qualifier `[91]`,
UTC integration endpoints, quality policy and historical publication. The
NWM and GloFAS rows retain their separate reach/grid, issue/version, complete
daily support, historical-edition and publication requirements. A candidate
register is not an accepted source register.

## Execution, verification and current disposition

The three new interfaces are:

| Interface | Purpose | Authority boundary |
|---|---|---|
| [Terminal auditor](gefs_mean_terminal_audit_20261209.md) | Wait for the stopped campaign, independently reconcile lifetime accounting, call its frozen offline replay and verify compact outputs | Explicit root-bound execution; cannot collect, reset or restart |
| [Mean/control assessor](mean_weather_release_assessor_20261209.md) | Assess the actual mean/control lineage, finite candidate scope and source/storage requirements | Read-only assessment; cannot publish a release |
| [First-origin packet](first_origin_source_packet_guide_20261209.md) | Inventory retained evidence and exact first-origin dependencies/cost gaps | Default plan writes nothing; explicit prepare creates only a new packet |

The assessor handles legitimate reuse of a **settled** internal request ID while
rejecting duplicate active IDs. Attempt ceilings apply to the exact URL and
byte range, rather than the number of distinct internal IDs. Tests also retain
the older producer's supplementary response records without losing charges.
New preparation artifacts count against the existing shared retention and
ancillary limits; they do not create a new allowance.

`environment.r01.json` records the qualified Python 3.9.9 environment, ecCodes
2.43.0, NumPy 2.0.2 and the frozen consumer's R/package environment. The
`all9_mapping_spec.r01.json` binds the existing R interfaces and nine model IDs,
their required real-source checks and the previously completed small synthetic
qualification. It expressly records that real first-origin mapping is pending.
No new synthetic fits are needed for these metadata/preparation interfaces.

The command receipts, frozen source identities and observed campaign state are
stored under the runtime root above. All outputs are new preparation artifacts;
no original inputs or fitted outputs are deleted.

The actual offline assessment completed in
`mean_release_assessment.r02.json`. It verified **1,437 bound files** and the
January 23 candidate's actual inherited producer, 448 native fields, 28 daily
rows and saved compact-output identity. It retained the expected source and
historical-storage HOLD, with zero source requests, model fits or controller
mutations. Its captured ledger prefix includes an ordinary in-flight request;
this read-only preparation assessment is not the terminal settled audit.

Actual execution exposed the older root's explicit **4 GiB minus 192 MiB**
retention profile. The new assessor now requires that exact historical profile,
while separately enforcing the current shared 4 GiB cap. It refuses arbitrary
smaller or altered historical allowances. The unsuccessful first request and
diagnostic remain preserved in `mean_release_assessment_failure.r01.json`.

The first-origin packet is `first_origin_source_packet.r02/packet.json`:

| Item | Verified/prepared scope | Outstanding requirement |
|---|---|---|
| CFS history | Complete 10,130-day dependency calendar and six evidence cells | Native parent/edition/publication and soil-export qualification; exact acquisition cost |
| Rolling GEFS | 120 issues; 960 parents; 1,920 fields | Short-lead mean/control qualification and separately budgeted acquisition |
| Retained rolling cache | 16 exact control indexes; 32 fields; 3,080,842 bytes; no cache errors | 944 parent index/range costs unresolved; only eight parents have complete checked parent/index metadata |
| Source-by-origin register | All nine required source rows explicitly represented | All nine remain held; none are qualification receipts |
| Carry-in and historical storage | Dependencies/cap slots explicit | Feature carry-in policy and finite body/attempt/retention/scratch scope unselected |
| Model mapping | Existing nine-model interfaces and qualification bound | Real first-origin mapping awaits qualified consumed sources |

The earlier packet remains preserved. `packet_supersession.r01.json` explains
the correction from exact retained index/range proof to the stricter count of
complete parent metadata, and the fuller reused-helper source binding.
These preparation revisions do not change source values or accept a source.

Final affected verification: **233 tests passed**, including the unchanged
legacy/mean readiness and legacy handoff suites, existing mean preflight, and
the three new interfaces. The final JUnit receipt is
`preparation_qualification_tests.r01.xml`; `software_qualification.r01.json`
binds it, the actual assessments, environment and exact three new source files.
Independent review corrected refusal of unknown ledger charges, same-filesystem
resource enforcement, resource checks throughout waiting and atomic terminal
acceptance. The reviewer reran the 52 terminal tests successfully.

Root launched the frozen terminal auditor at **19:42:36 Pacific**:

| Item | Launch/initial observation |
|---|---|
| Auditor PID | 1009099; detached; phase `waiting` |
| Existing collector | Monitor 998780 / worker 998796; unchanged |
| Coverage | Five complete origins, 45 eligible pending, December 25 held; 1,431 parents / 2,862 native fields at the initial watcher observation |
| Accounting | 3,538 attempts; 258,454,895 charged bytes; zero uncertain charges at that observation |
| Existing collection deadline | December 10, 2026, 18:46:06 Pacific; unchanged |
| Auditor waiting/finalization bounds | At most five minutes / one hour after that same deadline; no extension of acquisition |

`terminal_audit_launch.r01.json`, `terminal_audit_authorization.r01.json` and
`terminal_prelaunch_qualification.r01.json` bind the launch and independent
prefix/ancestor/resource checks. The frozen auditor is
`terminal_audit_source_r01.py` (SHA-256
`f70419daf59ac064f5b5d9b5f3fd3e1cbe1eb3a792c6424e04f071ca60c75815`).
Its live heartbeat is `terminal_audit_r01/status.json`. These dated counts are
not terminal acceptance. The eventual immutable `completion.json` binds the
assessment only after all final output bytes and shared resource obligations
have passed their checks; no PASS sentinel is published before those guards.

## Next acceptance boundary

The terminal auditor must report complete and held origins separately, reconcile
the cumulative ledger, replay retained partial fields and validate each actual
producer's compact outputs. Its result will remain separate from source
acceptance. An incomplete campaign or missing source evidence cannot become an
accepted release by changing a status label.

The first common release can proceed only after its consumed historical
weather, gauge and hydrological-product requirements pass; its historical
recipe has a qualified finite acquisition budget; and its common calendar,
masks and source identities pass the existing all-nine no-fit mapping checks.
Until then, the deliverable is the finite evidence-backed HOLD packet and
ready-to-run preparation interfaces. The subsequent statistical calibration
protocol and named fit approvals remain later stages.
