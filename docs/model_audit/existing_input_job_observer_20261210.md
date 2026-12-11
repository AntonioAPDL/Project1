# Finite independent observation of the existing input jobs

December 10, 2026. This new observer reads the existing individual-member index
collector and historical-metadata waiter. It performs no HTTP, starts no child
process, signals no process and changes no existing source, authority, ledger,
deadline or reservation. Source adoption and fitting permission remain false.

## Scope and clock

The [observer](../../scripts/observe_existing_input_jobs.py) has its own reviewed
profile, authority, exclusive output directory, owner lock and persistent
started record. It cannot restart an executed output. It checks the three known
PIDs against their recorded command lines and Linux process start ticks, so a
reused PID cannot masquerade as the original owner.

Its local polling interval is 300 seconds and its stop is **December 11, 2026,
08:00 Pacific / 16:00 UTC**. The existing waiter's separate noon expiry remains
unchanged. If the older collector or an existing pre-review metadata child is
still active at the observer's review bound, the observer records a scoped HOLD
and exits. It does not terminate that process or extend observation until noon.
Later read-only assessment needs its own prospective output authority.

The observer holds only its own ownership lock during waiting. It never holds
the shared scientific-packet lock through sleep or a ledger replay. Full shared
resource guards run at admission and when writing new immutable reports;
cheap latest-status replacement stays inside the separately admitted 192 KiB
observer ceiling within the new 4 MiB control allocation. Peak pending-file
bytes are included in its local cap. A real 32 KiB cleanup file is preallocated
inside that ceiling before observation. A final HOLD consumes that reserved
space without a new resource admission, so a later guard failure cannot itself
prevent the bounded error receipt. This does not renew a clock or permit new
work after review. The new allocation preserves all older
reservations and the original candidate/free-space limits.

## Independent terminal checks

The older inventory contains **50 origins**, not the complete 51-origin study.
Expected terminal counts are 173,600 visited tasks, 173,599 qualified tasks,
one quarantine, 49 complete origin plans and 16 reused bound plans. The observer
verifies each source-bound origin plan against the original 50-origin
configuration, its complete member/lead calendar and declared parent paths.
It preserves the one explicitly partial October 5, 2021 plan and its member-15
f588 truncation proof. It does not create native values or a complete-index
release.

Both old collector processes must be stopped. Their final controller and phase
receipts must identify a successful index-only phase, unchanged source binding
and false native/source/fitting permissions. An independent streaming ledger
calculation requires closed accounting, respects every lifetime cap and adds
the five diagnostic attempts / 10,076,160 body bytes exactly once. Uncertainty
is retained. Successful settlement does not automatically release the old
storage reservation.

Development inspected a finite 167,921,645-byte boundary of the actual older
ledger. It contained only `request`, `response_headers`, `body_charge`,
`request_complete`, `transport_recovery_decision` and `request_error` events.
The frozen Budget writer's `interrupted_request_bound_charge` and
`interrupted_request_settled` forms are also explicitly supported. Unknown
future accounting events stop independent acceptance; they are not ignored or
treated as zero. No `budget_restored` or `interrupted_request_recovered` event
was present at that inspected boundary.

## Existing metadata sample

The existing waiter alone may launch its previously authorized one-parent
pilot and at most eight-parent follow-on. The observer launches neither.
When the waiter's immutable receipt appears, it takes precedence over the
older mutable status file. The observer checks actual phase authorities,
source/plan identities, parent scope, durable HEAD/index-GET charges, method
allowlists, limits, exact selected index intervals and preserved native bounds.
The sample ceiling remains nine parents / 18 attempts, distinct from the
960-parent first-origin historical dependency.

Failed pilot receipts are inspected even when the supervisor never wrote its
sample-summary receipt. Their observed and uncertain charges remain visible.
An existing run without a closed receipt cannot be described as NOT_RUN. A
successful pilot must have its independent interface assessment before an
inventory phase is accepted. A successful sample still does not authorize
native GRIB retrieval or certify historical edition/publication eligibility.

All exposed UTC request, receipt and child-start fields are checked against
the existing bounds. The frozen metadata schemas do not currently expose an
actual child-start timestamp. Consequently, where that field is absent the
report states that start-time support comes from the bound prelaunch guard;
it does not invent a measured start time. Any explicitly recorded child start
must precede 08:00 Pacific. The original authority and guard sources remain
byte-bound and unchanged.

## Reports and tests

New output belongs to
`source_evidence_resolution_20261210_r01/control/terminal_observer_r01/`:
`started.json`, bounded latest `status.json`, conditional `terminal.audit.json`
and `metadata.audit.json`, and an immutable final `receipt.json`. An error,
changed source, missing closure or review deadline gives an explicit HOLD.
No process-restart or acquisition path exists in this program.

Focused [tests](../../tests/python/test_observe_existing_input_jobs.py) use
temporary, explicitly synthetic records. They cover ownership/PID reuse,
review closure, terminal flags, full 50-origin task cardinality, the quarantine,
wrong denominators, old and metadata accounting, pending/excess/uncertain
charges, failed pilot costs, selected native interval arithmetic, exposed
clock violations, changed identities and single-use output. They make no HTTP
requests or writes to existing job runtimes.

All 36 focused tests passed before source freeze. The cleanup test deliberately
fails the resource guard during a terminal-report write and verifies that the
reserved final receipt still records HOLD and the original error, without a
second admission or an overwritten artifact.

Before launch, the coordinator reviews the exact profile/source identities and
admits the observer under the new resource authority. The `propose` command
only prints a prospective profile; it neither saves an authority nor launches
observation. The combined execution record separately identifies the actual
launch and latest durable disposition.
