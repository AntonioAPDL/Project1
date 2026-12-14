# Paced gauge continuation: implemented qualification and monitored execution

December 14, 2026, Pacific. Implements the refined
[continuation plan](gauge_continuation_plan_20261214.md), following the
[midday health review](history_health_and_nwm_reply_20261214.md).
The [read-only reproduction](gauge_continuation_20261214_reproduce.py) and
[dated execution snapshot](gauge_continuation_20261214.json) bind the current
artifacts. The current article and reference fits are unchanged.

## Implementation and justified refinements

The collector now has a separate finite gauge-successor permission. It retains
the original December 15 **12:35:30 PST** expiry, unresolved source view,
previous native objects and 4 MiB failed-response uncertainty. It explicitly
allows 168 successor attempts, including the deliberate January 2007 repeat.
The combined post-original-retention campaign ceiling is **1,329 attempts**,
one above the predecessor's 1,328. Body/header ceilings increase by exactly
4 MiB / 16 KiB. Earlier 7 NLDAS and 27 gauge requests remain separate preserved
prior expenditure; neither those costs nor original campaign costs reset.

The exact unfinished domain is gauge indices **167–334**, inclusive. No NLDAS,
GEFS, completed gauge or alternative scientific-source request is scheduled.
The failed predecessor directory is preserved. Successful successor units
have distinct directories and receipts.

The prior proposal of 84 two-window batches was refined to **168 single-window
owned batches** so that every request can be paced independently. There is at
least **90 seconds between requests**. Valid quota headers can increase the
interval; an exhausted remaining quota imposes a one-hour wait. HTTP failures,
redirects, uncertain capture, pagination, expiry or resource failure stop the
continuation without automatic retries. The provider did not expose quota
headers in the first successful responses, so a measured allowance is not
claimed. No API key was requested, read or placed in a URL.

Running sources are pinned in the sparse checkout at commit
`13090c3`, under:

```text
/home/jaguir26/project1_ucsc_phd_worktrees/gauge_continuation_20261214/
```

All **41 local Python modules** in the import closure are frozen, including
function-local imports. This covers acquisition, native replay, export and the
candidate averaging calculation. The original pinned producer is untouched.
The new candidate tree shares the original 2 GiB prospective retained envelope,
32 MiB control cap, 30 GiB home reserve, scratch and checkout obligations.
The legacy complete-input adapters and scientific acceptance checks are not
relaxed. The shared missing-observation consumers remain the intended route.

## Actual qualification

**83 focused Python checks passed in 15.06 seconds.** They cover the inherited
owned/TLS runtime, old permission behavior, exact successor scope and expiry,
forbidden source/training promotion, combined allowance, quota pacing, analytic
constant/linear integration, offset midnight samples, invalid observations,
extrapolation and long gaps. These are bounded unit/runtime checks, not a
calibration study.

The real January 2007 pilot (index 167) completed at **13:13:21 PST** in
**3.8952 seconds**. Its single request returned 200 and independently replayed
31 UTC daily values. Accounted response body/header costs were
**1,474,455 / 1,085 bytes**, with **zero new uncertainty**. The previous failed
attempt and its conservative charge remain visible.

An actual old-plus-pilot export probe passed without provider requests. It
produced **10,951 weather days, 5,904 gauge query days, 5,632 numerically complete
gauge days and all 51 provisional views**, with no boundary conflicts. Its
separate averaging table reproduces **160 potentially recovered days / 112
still incomplete days** from the earlier 272-date diagnostic. Native objects
were referenced, not copied. Its compact tables and receipt are retained under
`union_export_probe/` in the successor tree.

The Decimal averaging implementation is checked against an independently
coded float calculation that clips and integrates the original measurement
segments at day boundaries. Their completeness decisions and all newly complete
means agree within `rtol=5e-14`, `atol=1e-12`. Strict complete days retain their
existing values. The alternative is a **candidate averaging table**, not an
adopted historical training-quality policy. Approval and qualifier signatures
are retained; genuine gaps are not filled.

## Model-consumer audit

The earlier Gaussian and quantile consumer qualifications already cover daily
state evolution with source-specific missing observations, observed-only
variance/latent counts and no response filling. The original source evidence
was freshly checked: **22 Gaussian** and **21 quantile frozen source references**
remain intact. Some current preparation/diagnostic wrappers differ from the
December 8 snapshot, so the old qualification alone was not treated as a fresh
test of current code.

Three current R suites were therefore run under the existing one-worker lock,
one BLAS thread and a 180-second outer bound:

| Current suite | Result | JUnit expectation records |
|---|---|---:|
| Shared input calendars, masks and nine-route preparation | Pass | 180 |
| Gaussian missing-row arithmetic, covariance and variance-count references | Pass | 470 |
| Quantile missing-row, latent-count, initialization and diagnostic behavior | Pass | 39 |

There were no failures, skips or stderr messages. These **689 expectation
records are not 689 model experiments**. The tests use small synthetic arrays;
no real-data model, calibration sweep or replacement fit was run. No new
Gaussian or quantile algorithm was introduced. Do not route the new masked
history through an older complete-input adapter merely to avoid its refusal.

## Background execution and automatic closeout

The real pilot passed before the residual background controller and independent
monitor were launched. Both are alive at the execution snapshot, and the first
subsequent February 2007 window has also passed. Use the reproduction command
for current counts; the dated snapshot does not assert permanent live status.

Candidate root:

```text
/home/jaguir26/project1_ucsc_phd_gauge_continuation_20261214_r01/
```

The directory contains the bound permission, source closure, exact process
witnesses, append-only progress, per-window configurations/receipts and native
archives, `health.latest.json` and `monitor.latest.json`. Stdout and stderr have
separate bounded files. There is one active provider worker; each batch has
finite CPU, address-space, file, review and cleanup limits. A fresh free-space
check precedes each request. No existing artifact is deleted to continue.

On successful collection the controller automatically:

1. Replays all 251 predecessor closeouts and 168 successor closeouts, preserving
   the old HOLD, and verifies exactly 335 distinct successful gauge windows.
2. Reconciles cumulative costs, native identities, strict daily values,
   calendar coverage and adjacent boundaries.
3. Writes a new shared candidate catalog, compact physical/log(1+x) tables and
   all 51 weather/gauge origin views.
4. Writes the separate boundary-interpolation candidate and its independent
   numerical comparison, including all remaining missing dates.
5. Publishes `completion.json`. The separate monitor then repeats the union
   replay, checks table identities and writes `independent.final.json`.

No collection-complete flag is published after a partial/held run. A failed
successor will remain held for inspection rather than restart itself. Historical
publication/edition facts, source adoption, model readiness and fitting
authorization remain separate from numerical collection completion.

## Cosgrove's reply and final input decisions

The [scoped correspondence record](nwm_operational_reply_20261214.json) records
the operational public starts for v2.0, v2.1 and v2.2, and the corresponding
**6 / 32 / 13 expected calendar assignments** for the registered origins.
It is linked to the exact Gmail message. Its scope is operational version
timing, not every file's numerical edition, within-day latency, historical
retrospective publication or reach identity. The base source view was not
rewritten while running code was bound to it. No new external email was sent.

Arezoo's reach/retrospective reply remains pending. Meanwhile the independent
local work can finish: archive completion, averaging/quality assessment,
source-transition checks, fixed calendar, common observation masks and one
reproducible candidate release. Final scientific acceptance must explicitly
resolve the NWM reach, retrospective/forecast correspondence, historical
edition/publication assumptions, gauge eligibility and held GEFS historical-day
choice. Those decisions cannot be inferred from a successful download or test.
The final calibration specification and replacement full-data fitting still
require their separate decisions and the owner's fitting approval.

With a 90-second cadence and no additional hold, the current continuation should
finish collection and replay around **17:20–17:45 PST on December 14**. This is
conditional on provider and storage continuity, and is not an ETA for final
scientific acceptance. Use live progress to revise it rather than reusing the
superseded overnight estimate.

Read-only reproduction (no credentials, provider calls or fits):

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B docs/model_audit/gauge_continuation_20261214_reproduce.py
```
