# Historical source evidence and GEFS recovery: execution

This implements the [final bounded plan](gefs_recovery_source_plan_20261208.md)
following workflow main `30f85e2`. Historical source eligibility, transport
qualification and numerical preparation are reported separately. The article,
reference fits, model settings and original scientific producer modules remain
preserved. No hydrological fit, source adoption or new rolling-history campaign
is part of this execution.

## Source evidence

The explicitly authorized request was sent once to NCAR GDEX at
`datahelp@ucar.edu` from the user's connected UCSC mailbox. The exact approved
body, authorization and Gmail SENT receipt are retained outside Git. Sending
the request does not qualify any historical source edition.
NCAR's automatic acknowledgement created ticket `DATAHELP-6314`. The retained
sanitized acknowledgement contains no technical edition/release evidence;
private notification-action links were omitted. No follow-up message was sent.

The [cohort evidence report](cfs_cohort_evidence_plan_20261208.md) organizes three
source cohorts and two variables into six explicit coverage cells. All remain
UNKNOWN for original numerical edition and historical publication. The 22
retained source bodies, 14 documentary claims and four native sample bindings
were reverified offline without another source request. A finite named NOAA
NCEI alternative is documented, without starting another generic archive search
or relaxing the original-NLDAS requirement.

The deeper audit identified a necessary distinction for prospective transition
checks: operational handoff refers to initialization/production time, whereas
valid endpoints can follow it. Monthly parent membership also cannot be
inferred from a universal filename convention. The new
[time-contract helper](../../scripts/cfs_cohort_time_contract.py) preserves
reference time, valid interval and observed parent provenance separately.
Four actual retained month-crossing observations passed; December 2010 and
March 2011 transition examples remain explicitly labelled test fixtures.
The existing frozen classifier and its unaffected 1993/2020 assessments were
preserved. This prepares the next gated pilot without claiming unobserved
native transition evidence.

## Transport implementation and checks

The new [transport extension](../../scripts/gefs_transport_recovery.py) uses
one fresh public HTTP session for each actual request. Implicit library retries,
redirects, credential/proxy inheritance and response decoding remain disabled
by the original public opener. The original payload, durable Budget, source
headers, complete-response checks, exact ranges, cache publication and native
decoding remain authoritative.

One explicit retry is available only for a narrowly classified transient GET
failure and only when an unused attempt remains under the existing two-attempt
lifetime cap. Attempts and conservative body charges survive restarts. TLS,
HTTP-status, source/header/length/range-validation and cancellation failures do
not obtain this retry. HTTP429 preserves the original service stop. A failed
retry terminates the operation; there is no process restart loop.

The [runner/controller](../../scripts/qualify_gefs_transport_recovery.py) freezes
the amendment separately and imports the actual original frozen producer graph
using its original decoder environment. It holds the original controller lock
and original campaign lock as appropriate; an unrelated concurrent owner
cannot silently acquire the same campaign. The old controller status and run
history remain unchanged. Qualification and new controller status have their
own external runtime records.

Validation passed **328 unique tests**, with zero failures, errors or skips:
207 connected transport/producer tests, 18 runner tests and 103 connected
source/time-contract tests. These include actual original Budget/fetch/cache
fault cases, interrupted-body charges, restart and lifetime limits, exact
native-range behavior, source identity errors, terminal service stops,
intentional window limits and controller phase/lock behavior. Connected tests
ran with network access disabled. Independently reviewed code had no material
blocking findings. Repeated cross-review tests are not added to the unique
test count.

The actual original producer graph, all 50 registered origins/inventories and
decoder environment were also verified in a frozen, sockets/DNS-disabled
invocation. The original campaign ledger prefix and source bindings were
preserved. A successful index diagnostic does not establish that all later
native requests or the complete campaign will succeed.

## Live qualification and controller

All three live windows passed:

| Window | New HTTP attempts | Validated new objects | Failed attempts | Application retries |
|---|---:|---:|---:|---:|
| Initial | 20 | 20 | 0 | 0 |
| Intermediate | 200 | 200 | 0 | 0 |
| Sustained | 1,000 | 1,000 | 0 | 0 |
| Total | 1,220 | 1,220 | 0 | 0 |

The windows consumed 6,319,667 response-body bytes. Lifetime attempts advanced
from 24,739 to 25,959 and cumulative body charges from 129,284,271 to
135,603,938 bytes, with zero uncertain bytes. All 1,220 response receipts and
their retained payload hashes were independently verified after qualification.
The bounded retry behavior was exercised in fault tests; no application retry
was needed during these live windows. These results qualify the chosen
transport procedure without identifying the cause of the earlier closures or
guaranteeing error-free completion of the remaining campaign.

Each window counts actual wire attempts, including retries, against the same
original ledger. A deliberate window-limit exception is classified as a
successful bounded stop only when the prescribed attempt count is reached and
every attempted request's final state is complete. A genuine failure at that
limit remains terminal. Existing accepted responses are read and validated
from cache rather than downloaded again.

After those acceptance checks, the new durable controller was launched with
PID `607745`, initially supervising index child `607746`. It runs the existing
indices -> exact-cost native preflight -> native -> offline replay chain and
was observed running in the index phase. Native and replay completion are
pending; this is not a completed forecast release. It retains one worker,
original cumulative source/index/retention limits and the 30 GiB free-space
reserve. It records a heartbeat every 30 seconds and stops on a terminal error.
No source, numerical configuration or allowance was changed by qualification.
The machine-readable execution snapshot records its observation time.

For the amended execution, live controller health is
`gefs_recovery_20261208_r01/controller_status.json`; phase output is in
`controller_indices.log`, `controller_native.log` and `controller_replay.log`.
The collector still writes its original campaign's `progress.json`. The old
`precalibration_20261208_r01/gefs_campaign_controller_r01/status.json` is a
preserved closed-run record, not the health source for the amended controller.
Repository execution snapshots describe their stated observation time; read
the new live status and heartbeat for subsequent progress.

## Reproduction and retained evidence

Runtime:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_recovery_20261208_r01/
  preservation_baseline.json
  prior_requests.jsonl
  prior_status.json
  source_binding.json
  sources/
  offline_binding.r01.json
  validation_binding.r01.json
  stage20.receipt.json
  stage200.receipt.json
  stage1000.receipt.json
  qualification_acceptance.r01.json
  qualification_journal_delta.r01.jsonl
  controller_launch.r01.json
  controller_status.json
  source_evidence/coverage_report.r03.json
  source_evidence/boundary_observation_replay.r01.json
  source_evidence/send_authorization.json
  source_evidence/sent_receipt.json
```

The validation binding hashes all new implementation/test sources, JUnit
reports, source-evidence reports and original-producer verification. The
preservation baseline binds eleven user/article/source identities and a closed
26,547,403-byte ledger snapshot. Large downloaded objects remain in the
existing campaign, with hashes and source metadata in their original receipts.
The new runtime does not create a fresh download allowance.
Ledger identities in phase receipts describe fixed byte prefixes of the
append-only journal. Verify their stated byte count and hash; the full live
journal legitimately grows afterward. The preserved initial journal and a
compact qualification delta permit reconstruction of those acceptance
prefixes without copying the complete journal for every window.

Use the original GEFS Python environment for producer verification and live
execution; a different decoder environment is intentionally refused. Existing
phase receipts are immutable and must not be overwritten to restart a failed
stage. Component reports provide offline evidence replay commands. New code
defaults to an offline plan and requires explicit execution.

## Remaining scientific gates

Assess the NCAR response against the six cohort/variable cells if and when it
arrives. Partial evidence qualifies only its explicit coverage. Historical
edition/publication, actual 2011 native transition, seasonal/CFS–GEFS
compatibility and complete-period support remain separate requirements before
historical source adoption and a common model-input release. Qualifying the
forecast transport permits independent preparation while those source questions
remain open. Calibration and replacement fits retain their later approval
requirement.
