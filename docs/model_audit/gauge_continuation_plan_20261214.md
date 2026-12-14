# Gauge continuation and completion of pre-calibration input checks

December 14, 2026. Implements the owner-approved
[health review and next steps](history_health_and_nwm_reply_20261214.md).

The finite successor collects exactly 168 unfinished gauge windows, repeating
the single January 2007 HTTP-429 request deliberately and retaining its earlier
intent, uncertainty and charge. It makes no NLDAS or GEFS requests. All old
successful objects are reused by reference. Original source uncertainty, the
36-hour campaign expiry, storage reserve and protected article/results remain.
The combined allocation explicitly adds one attempt and its 4 MiB / 16 KiB
body/header reservation; counters are not reset.

Use one window per owned batch, rather than two, to enforce at least 90 seconds
between requests. This is a justified refinement of the prior plan: two-window
batches could make consecutive unpaced calls. Inspect actual quota headers;
increase the interval for smaller allowances, wait when the remaining allowance
is zero, and stop on a fresh 429 or other failed/uncertain capture. Never rotate
hosts or retry implicitly. A bounded pilot must pass native replay before the
remaining manifest proceeds. Pin the source checkout used by background jobs.

Keep durable launch witnesses, bounded status publication and an independent
completion monitor. On completion, replay both original and successor batches,
verify exact coverage, aggregate accounting and duplicate boundary agreement,
and publish a new shared candidate catalog. Do not relabel the old HOLD.

The offline completion stage also produces a separate gauge averaging candidate:
linear interpolation only at UTC day boundaries with real bracketing samples
at most one hour apart; no extrapolation, internal gap longer than one hour,
invalid value or invented day. Retain original strict means. Check analytic
linear/constant examples, off-midnight cadence, month boundaries, gaps, native
quality flags, unit conversion and log(1+x). Candidate numerical completeness
does not authorize a training quality policy or certify historical availability.

Record Cosgrove's operational dates as scoped correspondence evidence. Keep
reach mapping, retrospective applicability and numerical equivalence unresolved
where his reply does not answer them. Audit existing model consumers for missing
gauge handling and prepare an explicit readiness report, rather than bypassing
their complete-input requirements. Do not launch models to validate inputs.

Acceptance: every scheduled gauge window has a successful candidate capture;
all native and derived identities replay; physical/log values and UTC calendars
agree; old and new costs remain visible; gaps and unresolved scientific choices
remain explicit. Then freeze a reproducible candidate handoff with all 51 views.
Scientific adoption, the final calibration specification and replacement
full-data model fits are separate later decisions. This package must not claim
those decisions were completed merely because collection succeeds.
