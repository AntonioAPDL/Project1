# Historical collection runtime: actual qualification and next actions

December 13, 2026, Pacific. Baseline main
`d22519b51baa07a8c1d68ad41f874d2017135141`. Implements the
[finite runtime plan](history_live_runtime_plan_20261213.md); the
[handoff receipt](history_live_runtime_20261213.json) binds sources, actual
qualification, independent replay, tests and both residual schedules.

**The live-capable collection implementation is now tested through real local
HTTPS. Actual provider collection remains held on historical-source evidence.**
No source was adopted, actual provider request issued, real credential read,
model fitted or article changed in this package. There is no active package job
to wait for; pending provider responses are external evidence, not running fits.

| Work | Actual status | Remaining |
|---|---|---|
| GEFS numerical preparation | Previously complete; no collection repeated | Scoped source review and the held February 6 predecessor decision from the [exception recovery](gefs_exception_recovery_execution_20261213.md) |
| NLDAS runtime | Exact monthly Session, private credential snapshot and source/space checks exercised through local TLS | Reviewed historical science/availability, then one real missing-month pilot |
| Gauge runtime | Exact residual window, native retention, quality handling and UTC integration exercised through local TLS | Historical training-edition evidence, then one real missing-window pilot |
| Scientific collection source canaries | Both actual component views refuse before worker artifacts, private loading or spawning | Evidence-supported component review; current statuses are preserved |
| Full history | Four NLDAS boundary fields and 27 gauge objects remain references | **331 NLDAS months / 993 slots; 335 gauge windows / 10,188 queried dates** |
| Accepted scientific bundles | **0/51** | Shared real history, remaining source matching and final physical verification |

## Implementation and boundaries

The new [runtime](../../scripts/history_batch_runtime.py) wraps the unchanged
`prepared_history_batches`, monthly Session, native parser, gauge transport and
independent accounting. It reuses the prior owned-worker credential and
identity-aware process cleanup helpers. Older producers, receipts and pinned
worktree paths are untouched. Both components consume the same frozen residual
preparation, rather than constructing a different historical calendar.

The runtime handles **one explicit batch of at most two residual months/windows**.
It has no bulk loop, retry, pagination, resume, source adoption or fitting route.
NLDAS boundaries already retained are refused. Prior spending remains literal
in every derived plan; a new batch does not reset it. Both full finite schedules
are saved by reference: **166 NLDAS + 168 gauge candidate batches**, containing
**1,328 proposed request slots**. These are planning quantities, not launches.

Only the chosen component's profiles are checked. Physical, attribution,
numerical-edition and publication statuses must be reviewed as `QUALIFIED`,
with nonempty hash-bound evidence and the exact dataset, field, unit, role and
fixed point required by the queries. No eligible real view exists yet. This
code checks reviewed declarations and identities; it does not establish their
scientific truth. Do not make a view eligible by changing status strings alone.
Full consumed native support is evaluated after collection; complete eleven-
profile bundle acceptance is not a circular prerequisite to prefix acquisition.

Provider mode uses ordinary certificate-verified HTTPS at the three existing
Earthdata/Giovanni/USGS hosts, without a URL or CA override. The separate fixture
mode connects only to 127.0.0.1 with an explicit temporary CA; its positive view
is explicitly fictional and refused in provider mode. The private loader runs
only in the admitted NLDAS child, after repeated source/time/space checks.
Authentication responses remain memory-only. Arbitrary child diagnostics go to
DEVNULL; errors use fixed categories. The public request contains a credential
path, never its contents.

The supervisor pins its interpreter and local Python dependency closure before
child entry. It owns one new POSIX process group and preserves the unreaped
leader witness until bounded TERM/KILL cleanup. Independent CPU, memory, file
and real wall limits apply. Source/time/resource admission is repeated before
connection construction, connect and send; closeout has its separate deadline.
Exclusive output publication prevents overwriting an earlier attempt. A zero
exit means process completion and still requires independent artifact replay.

The old adapters retain their historical internal `OFFLINE_SELECTED_SCOPE_COMPLETE`
and false acquisition flags. They are preserved producer semantics, not a claim
that no socket was used in this new qualification. The outer report explicitly
records `loopback_tls`; provider service qualification remains false. Similarly,
the gauge's older `UNKNOWN` per-day publication fields remain unknown: transport
success cannot confer historical training permission.

## Actual checks and output analysis

The [qualification driver](../../scripts/qualify_history_tls_runtime.py) ran
**seven real owned children** against an actual temporary HTTPS server. It used
fictional hourly data and private canaries, without reaching NASA or USGS.

| Scenario | HTTPS operations | Verified outcome |
|---|---:|---|
| NLDAS February 1993 | 3 | Basic authentication, parsed token, two Bearer queries; one complete independently replayed month |
| Gauge February 1993 | 1 | Native JSON retained; **28 UTC daily means** match the linear analytic answer |
| Authentication failure | 1 | HTTP 401 holds the batch; no science request follows |
| Truncated authentication response | 1 | Holds; unobserved body remainder retains its reservation |
| Gauge pagination | 1 | Complete first native response retained; batch holds without following the next link |
| Stalled response | 1 | Real parent wall limit ends the owned child; published intent remains charged |
| Supervisor SIGTERM | 1 | Scoped interruption handler cleans/reaps the owned child; published intent remains charged |

All seven process witnesses were reaped; no qualification child remained. The
actual held-source canaries separately checked the two NLDAS profiles and the
one gauge profile. **30 focused tests passed in 3.44 seconds**, covering scoped
source refusal, wrong product/depth/point, reference mutation, fixture/provider
separation, retained-boundary selection, certificate settings, finite limits,
space and duplicate-output refusal, plus independent artifact tampering.

The [separate reader](../../scripts/audit_history_tls_runtime.py) imports neither
new producer. It restored only **86 public fixture files / 160,987 bytes**, checked
all identities, replayed the old independent monthly/accounting readers and
analytically checked gauge means. It then removed the temporary restoration.
It also refused both simple hash mutation and a hash-consistent private canary
reflection. Fictional credentials and private TLS keys are not retained in the
replay artifact.

The nine local operations account for **599,856 HTTP body bytes and 33,910 HTTP
header bytes**, including **49,133 uncertain body bytes / 32,768 uncertain header
bytes**. These are conservative HTTP accounting values, not total network traffic
including TCP/TLS overhead. Each interrupted request with only an intent retains
the full 16 KiB authentication body and 16 KiB header reservation. Process
completion does not erase expenditure; absence of a child result is not zero cost.

Two development corrections are retained and documented. An initial 8 MiB test
allocation was smaller than the gauge adapter's existing conservative pre-window
reservation, so it correctly refused before sending. The fixture allocation was
raised to the already bounded **16 MiB** runtime maximum; a regression test
preserves the refusal at 8 MiB. The first independent analytic check used the
exact SI conversion, while this repository deliberately uses **0.0283168466**
for ft³/s to m³/s. The reader now tests that same explicit rounded conversion;
no numerical operator or existing input was changed. Earlier incomplete fixture
reports are development evidence, not the final qualification.

## Resources, reproduction and preservation

The final evidence root is:

```text
/home/jaguir26/project1_ucsc_phd_history_readiness_20261213_r01/history_live_qualification_r01/
```

It contains `qualification.final.json`, `independent.readback.json`, the test
log/XML, both exact schedules and `handoff.json`. At closeout the package used
approximately **1.2 MiB allocated**, below its 8 MiB subcap; the complete control
namespace used approximately **21.6 MiB allocated**, below 32 MiB. The new and
previous home checkouts together use less than their 128 MiB allowance. Fresh
home free space remained about **32.7 GiB**. Runtime admission preserves the
30 GiB floor plus the entire prospective 2 GiB history, 320 MiB scratch and
128 MiB checkout obligations; it claims no reserved capacity against other users.
No data-filesystem history growth, evidence deletion or old reserve change was
needed. All six protected user files and the article HEAD are preserved.

Read-only reproduction of this retained package:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B \
  docs/model_audit/history_live_runtime_20261213_reproduce.py
```

Fresh fictional qualification, if a new implementation change warrants it:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python3 -B scripts/qualify_history_tls_runtime.py > /absolute/new-qualification.json

HISTORY_TLS_QUALIFICATION=/absolute/new-qualification.json \
  PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest \
  tests/python/test_history_batch_runtime.py tests/python/test_history_tls_readback.py \
  -q -p no:cacheprovider
```

The fixture CA is intentionally new on each reproduction, so hashes/process IDs
and dates differ; compare verified outcomes. The driver uses at most 16 MiB of
temporary fixture content on home and removes it. The old 73 owned-worker and
136 monthly tests were not rerun or counted again. The parent relies on bounded
local filesystem/admission operations; SIGKILL, host failure and escaped process
groups remain outside its cleanup guarantee, as in the reused supervisor helpers.

## Exact next stage

1. Assess substantive NASA/USGS historical-science evidence when received. The
   known NASA file-recovery answer supports a format-equivalence route, not the
   entire cohort/publication decision. No new external email was sent. NOAA
   matching and the NCAR alternative remain separate reviews; neither is a
   prerequisite to independently eligible NLDAS/gauge collection.
2. Prepare a reviewed source-specific collection view and a fresh public runtime
   configuration. Preserve exact first selections: **NLDAS index 1, February
   1993**, and **gauge index 0, February 1993**. Use explicit real private-path
   loading only for NLDAS and a bound gauge analysis context. Refresh deadlines
   and physical admission; the saved handoff is not a reusable launch ticket.
3. Run each real pilot once, independently replay raw/derived data and accounting,
   inspect actual cadence/pagination/quality and measure provider throughput.
   A local TLS rate cannot supply a credible full-history ETA. If a provider
   response fails, preserve its attempt and prepare a separately justified
   residual rather than retry implicitly.
4. Expand over the saved finite schedules after pilot qualification. Reuse all
   successful historical objects; archive native bytes once and derive compact
   common tables. Complete one actual shared origin and nine no-fit mappings,
   then boundary/season cases and all 51 scientific bundles. Preserve the common
   1993 start, UTC support and physical-then-log1p quantities.
5. Freeze the accepted input release before calibration and replacement fitting.
   Full-data replacement fits retain the owner's separate approval requirement.
   No current article, parameter-selection protocol or reference result changes
   follow from this runtime qualification.
