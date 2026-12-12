# Finite NLDAS session: implementation and actual offline qualification

December 11, 2026, Pacific. Baseline main
`2b20532a6d18983c1c6dc78a7035122d7caf472b`, merged through PR 63.
Branch: `audit/nldas-acquisition-preflight-20261211`.
This implements the [three-stage plan](nldas_session_plan_20261211.md), reusing
the [qualified monthly components](nldas_monthly_campaign_execution_20261211.md).
The associated pull request and Git history record integration.

| Item | Actual result | Interpretation |
|---|---|---|
| Injected session adapter | Implemented | Authentication lifecycle, fresh eligibility checks, deadlines and closeout; no default real transport or credentials |
| Focused verification | **44 passed in 14.82 s** | 33 adapter cases and 11 independent lifecycle cases; previous 136 unchanged cases not rerun or added |
| Actual fictional execution | **3 months / 9 fake HTTP attempts** | Three credential callbacks, three Basic requests and six Bearer requests with the correct month's parsed token |
| Physical fixture replay | **6 public responses / 170 variable–day summaries / 4,065 hourly values** | January 1993, leap February 1996 and final-partial September 2020 |
| Actual held-source canary | **Zero credential, publisher or factory calls; zero session artifacts** | Both current NLDAS numerical-edition/publication criteria remain UNKNOWN |

## Audit findings and implemented behavior

The previous fictional runner supplied independent hardcoded authorization
strings. The new [Session adapter](../../scripts/nldas_monthly_session.py) tests
the actual Basic-to-token-to-Bearer handoff. It calls only explicitly injected
credential, connection, source/resource and durable-publication callbacks. It
reuses the existing campaign, journal, token parser, native capture and strict
daily operators without editing their executed bytes.

Construction performs no credential, gate or publication I/O. `step()` or `run()`
performs initial source/resource/clock checks before constructing the campaign
or loading credentials. `READY` in an unstarted report means preflight has not
run; it is not scientific acceptance or a live grant. The source callback concerns
the two prefix products' acquisition eligibility, not an already complete
eleven-profile model-input bundle. Final physical completeness and model-input
acceptance still require independent native replay and the existing loader.

Each month loads credentials in memory, authenticates once and uses its parsed
token for rain and soil. Authentication response bodies are removed from the
memory-only result before the campaign receives its safe report/journal. Private
state is dropped at month completion, failure and close; this does not claim
secure memory erasure or deletion of copies retained by an external caller.
There is no refresh, retry, resume, default `.netrc` access or live command line.

Review identified and corrected a concrete late-egress gap: checking only the
parent review clock could permit connection creation after the separate
120-second request lifetime was consumed by a slow callback. The adapter now
checks both clocks after slow gates/factory work and before connect, send and
derivation. Remaining injected-clock lifetime is translated into the unchanged
transport's real monotonic domain. Read-only scope/deadline properties and deep
callback-context copies prevent accidental reconfiguration through those APIs.

The review deadline ends new work; a distinct hard deadline bounds reserved
closeout. Closeout checks resource/time conditions while allowing existing
failure evidence to be published after source eligibility is lost. Connection
cleanup remains unconditional. A late factory refusal closes an object already
constructed but not yet returned to the core. Cleanup failure is reported using
fixed nonprivate categories. The connection proxy preserves the inherited
response constructor and optional-connect behavior.

The adapter reuses the actual 256 KiB fixed-control pool, preserving its 32 KiB
closeout reservation, rather than assuming a larger allowance. Final publication
receives an explicit maximum incoming allocation. A stored session receipt is a
**prepublication snapshot**: its self-identity and own publication byte count are
`null`, not a zero-storage assertion. The successful outer report supplies the
actual identity and byte count. Failed publication without a valid identity
remains unknown and retains the full reserved exposure.

## Actual run and saved evidence

The [offline driver](../../scripts/qualify_nldas_session_offline.py) completed
with exit 0 after final source freeze. It reused the previous fictional monthly
CSV/publication fixtures and independent daily reader. Temporary retained
content was **60,899 bytes in 34 files**: the 33 campaign-referenced files total
58,861 bytes, and the final session receipt adds **2,038 bytes**, counted once.
Nine fake operations charged **95,148 body and 585 header bytes**, with zero
uncertainty. Their private fictional authentication bodies differ from the prior
qualification, so the two reports' body totals are intentionally distinct.

All nine created connections and streams closed. The independent reader checked
six public responses and all 170 summaries, including exact fictional rainfall
of **12.0 mm/day** and soil water of **0.2 m³/m³**. These are 85 dates with two
variables; hourly-profile counts include unselected soil hours. All fixture
artifacts and the final outer report were screened for their known private
canaries. Final session private state was empty, and the temporary root was removed.

The real held-source check read only the explicitly named **50,956-byte**
`source_evidence_view.r02.json`, SHA-256
`1c0e12e963266b65a68c748823551e5deba6038ccd920d4f76c927de292fe594`,
under a 128 KiB bound and unchanged identity check. Both FORA Rainf and Noah
SoilM_0_10cm still have UNKNOWN edition/publication status. Their canary stopped
before campaign construction, credentials, publication, connection creation or
session directory creation. No actual source criterion was promoted.

The [95,049-byte report](nldas_session_qualification_20261211.json) embeds all
34 small fictional artifacts, thirteen source identities, exact role/scheme
checks, the held-source result and independent replay. Injected positive gates
exercise control flow only; they are not provider statements or resource grants.
Replay concerns referenced artifacts, not a directory-wide storage inventory.
New timestamps/temporary paths change hashes, while exact numerical and accounting
results should agree. The complete 333/999 metadata fold remains the previous
qualified result; it was not repeated or relabelled as a physical history test.

An independent reviewer verified every source/artifact identity, safely recreated
only the absent direct-`/tmp` fixture root and imported only the independent
monthly auditor to reproduce the saved replay exactly. The reviewer also checked
the actual small source-view identity, held canary, authentication assertions
and prepublication/outer-closeout accounting. The reconstructed root was removed;
no blocking issue remained.

Actual confinement was **512 MiB address space, 120 CPU seconds, 180 wall
seconds, 256 KiB per-file limit, 2 MiB temporary fixture content and 256 KiB
scratch**. A Python audit hook prohibited network/DNS, subprocesses, `.netrc`
and every runtime file except the named small source view. The driver additionally
refused real sockets. It wrote no runtime output, read no scientific archive or
real credential, and started no fit. The coordinator saved stdout afterward.

Reproduce the focused tests:

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest \
  tests/python/test_nldas_monthly_session.py \
  tests/python/test_nldas_monthly_session_independent.py -q -p no:cacheprovider
```

The actual bounded driver command was:

```sh
timeout 180 python3 -B - <<'PY'
import resource, runpy, sys
resource.setrlimit(resource.RLIMIT_AS, (512*1024**2, 512*1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE, (256*1024, 256*1024))
resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
allowed = '/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/source_evidence_resolution_20261210_r01/evidence/source_evidence_view.r02.json'
def guard(event, args):
    if event in ('socket.connect', 'socket.connect_ex', 'socket.getaddrinfo',
                 'socket.gethostbyname', 'subprocess.Popen', 'os.system'):
        raise RuntimeError('Offline session forbids network and subprocesses')
    if event == 'open' and isinstance(args[0], (str, bytes)):
        name = args[0].decode() if isinstance(args[0], bytes) else args[0]
        if '.netrc' in name or 'project1_ucsc_phd_runtime' in name and name != allowed:
            raise RuntimeError('Offline session forbids credentials and unlisted runtime input')
sys.addaudithook(guard)
sys.path.insert(0, 'scripts')
runpy.run_path('scripts/qualify_nldas_session_offline.py', run_name='__main__')
PY
```

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `scripts/nldas_monthly_session.py` | 16,475 | `1efa90b7b344e168d54e85912d8e98d25f2179094fc4a3849ac619a81106ddd5` |
| `scripts/qualify_nldas_session_offline.py` | 11,928 | `67523290fbf94c843d555a741262c2b1019a837cd16b2338283c1b28d8e1b46c` |
| `docs/model_audit/nldas_session_qualification_20261211.json` | 95,049 | `f352cf3e2a2947819b1b0d30658a911c98bd13eccd81178a11aa7ac3aa79b39a` |

## Preservation, collection health and next dependencies

Thirteen preserved source files matched baseline Git bytes in both checkouts;
six user files matched their saved identities: **19 distinct objects / 318,768
content bytes** passed. Corrected-3 remained clean at
`b4a0b1f073dfb8658160ca4d98b8d29644b5c701`. Both active GEFS source identities
matched their recorded hashes. The primary user's `.gitignore` edit and untracked
rejection-audit directory remain preserved. The existing sparse worktree was reused.

At **20:52:19 Pacific**, GEFS batch 2 was progressing with **166 new attempts**;
exact outer/parent/child identities were live. Accepted progress remains 265/960,
leaving 695 metadata parents across six batches including the active one.
Captures remain provisional until closure. Do not treat the earlier 06:15
planning estimate as a refreshed guarantee: observed batch-2 pacing is close
to its finite child limit. Reassess after closure; the existing noon review and
13:00 Pacific expiry on December 12 remain unchanged. This is metadata progress,
not completion of model-input bundles. No controller was restarted or modified.

A source-specific incoming mail search after **20:30 Pacific**
(`after:1797049800`, same source terms/exclusions as the prior review) returned
zero matching messages and no next page. No external message was sent.

Next, close positive NLDAS cohort/publication evidence, independently qualify
retained reuse and enumerate exact missing requests. Keep seven already spent
boundary requests alongside any 993-slot residual proposal; a new policy does
not erase old expenses. Old resource helpers' expired grants remain unchanged.
Fresh joint storage/scratch/free-space admission and a source-bound finite live
grant are still required. Arbitrary injected callbacks cannot be interrupted
by this in-process adapter; owned worker/process limits and real live credential
wiring must be qualified for that admitted scope before acquisition.

Once GEFS metadata closes, reconcile its exact missing native fields and price
them. Preserve unknown whole-bundle costs. One complete first-origin physical
release and nine no-fit checks precede all-origin expansion. Calibration and
replacement full-data fits remain later decisions. No article, scientific
source acceptance or reference result changed in this stage.
