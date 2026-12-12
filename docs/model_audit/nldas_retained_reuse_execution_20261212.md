# Actual retained-boundary reuse preparation

December 12, 2026, Pacific. Baseline main
`896d393a1177ca6ea95a2a40a6408a14d76699aa` (PR 67).
Branch: `audit/nldas-retained-reuse-20261212`.
This implements the [audited plan](nldas_retained_reuse_plan_20261212.md), using
the unchanged independent native/calendar and historical ledger readers. It
closes the exact-reuse preparation dependency in the
[owned-worker handoff](nldas_owned_worker_execution_20261211.md).

## Implemented result

The new [stdout-only producer](../../scripts/prepare_nldas_retained_reuse.py)
binds the actual January v1 HOLD, January v2 continuation and September v2
captures. It verifies four lossless native responses, exact public queries,
physical metadata, complete hourly support, existing daily operators and all
seven spent requests. No network, credentials, native acquisition, source
adoption, model fit or article change occurs.

| Item | Actual result |
|---|---|
| New focused tests | **57 passed in 64.66 seconds**: 15 implementation and 42 independent cases |
| Frozen actual run | Exit 0; **7.470 seconds**, 361,922 stdout bytes, zero stderr |
| Named evidence | **40 distinct references / 480,233 bytes**, with final identity rereads |
| Retained physical support | **4 public fields / 2 months / 56 dates / 112 variable-day summaries / 2,678 hourly values** |
| Preserved spending | **7 attempts / 60,797 body bytes / 5,849 header bytes / zero uncertainty** |
| Conditional residual | **331 months / 10,074 dates / 993 requests**: 331 authentication and 662 science |
| Scientific disposition | Numerical editions and publication remain UNKNOWN; actual reuse authorization is false |

The [actual machine-readable proposal](nldas_retained_reuse_20261212.json)
has SHA-256 `3c3b779fa0f6ea63b8f54bfe4d61334b29921cc59749db34e97b0b09ff1c13e7`.
It retains source/query identities and compact daily-result digests, rather
than another copy of the native CSV or daily history. Its exact ordered
993-request list has canonical JSON SHA-256
`bb9c014a91584e18e639722eba2f90cfbec18ee6cb67bcaffb432eddd08e03ad`.
Distinct content is not a count of total physical reads: validation and final
rereads deliberately revisit the small named inputs. No directory inventory is
used and no cache credit is transferred into a live grant.

## Audit findings and corrections

The original v2 boundary verifier includes a previous-packet directory measure;
calling it wholesale would not supply the narrow bounded-read contract needed
here. The new producer instead reuses its pure independent daily reader and the
existing pure fragment-ledger reconciler through an explicit fixed-reference
adapter. Existing transport, campaign, Session and worker source bytes remain
unchanged; their earlier test counts are not added to 57 or rerun.

The January original run remains HOLD. Its complete precipitation entity combines
with the continuation's soil entity only in the new conditional technical proof.
The continuation must refer to the exact old plan, authority, receipt and native
descriptor. September also retains its superseded, unexecuted v1 provenance.
UTC start/finish chronology, exact task schemas and status/privacy fields are
checked independently of a matching descriptive product name.

Before the inherited ledger replay, strict JSON rejects duplicate keys,
nonfinite numbers and nonstandard overflow; typed checks reject boolean costs.
All seven clean HTTP-200 closures require positive body/header charges. Science
entities must match the complete legacy Content-Length and settled body charge.
Bounded single-member gzip decoding checks both stored and decoded identities;
strict CSV checks every nonblank row before the existing daily derivation.
Symlinks, aliases, ambiguous references, changed final identities and promoted
source flags are refused with a fixed nonprivate category.

The source view still holds both older-prefix profiles. Identical product IDs,
point and calendar do not establish unchanged numerical editions or original
publication. The four daily digests establish reproducible technical support
only. Corresponding-edition format equivalence and the unassessed boundary-native
parity retain their earlier separate scopes. No current archived value becomes
historically available merely because this proposal verifies it.

## Accounting and physical interpretation

| Scope | Requests | Body bytes | Header bytes |
|---|---:|---:|---:|
| Three preserved boundary executions | 7 spent | 60,797 actual | 5,849 actual |
| New conditional residual | 993 proposed | 48,807,936 ceiling | 16,269,312 ceiling |
| These scopes combined | **1,000 potential total** | 48,868,733 actual + ceiling | 16,275,161 actual + ceiling |

The residual excludes both successful boundary months and preserves their extra
January authentication. It is not the entire project's lifetime expenditure.
The original all-new 999-slot proposal is unchanged; it cannot absorb a thousand
scoped attempts by relabelling them. Future fresh authority must bind all
applicable prior spending and the exact residual explicitly.

The actual independent physical replay before producer execution reproduced
January precipitation of 452.6683 mm and September precipitation of 0.021 mm.
Four-snapshot soil means range from 0.21925 to 0.3249 and from 0.064875 to 0.0686,
respectively. These are wet/dry diagnostic summaries at the fixed candidate
point, not performance scores, source-selection criteria or edition evidence.
All target endpoints are present; September 26 at 00 UTC closes September 25.

## Verification and reproduction

The combined new tests are:

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest \
  tests/python/test_nldas_retained_reuse.py \
  tests/python/test_nldas_retained_reuse_independent.py -q -p no:cacheprovider
```

They cover altered native/ledger/query/cost/ancestry/source seams, gzip bounds,
duplicate/nonfinite JSON, aliases/hardlinks, final identity changes, compact
output, exact residual partition and absence of execution authority. One early
independent test used a `Path.hardlink_to` method absent in the available Python;
that fixture was corrected to `os.link`. No actual-evidence substitution was
needed to obtain a passing run.

The frozen actual producer ran under **512 MiB address space, 120 CPU seconds,
1 MiB per-file output and a 180-second outer wall limit**. An audit hook refused
network/DNS, subprocesses, credentials and all file writes. The coordinator saved
stdout afterward, outside the restricted child, to the repository report above.
This is a trusted read-only program qualification, not a sandbox for hostile
native code. Reproduction, from the repository root, is:

```sh
timeout --kill-after=5s 180s python3 -B - <<'PY'
import os, resource, runpy, sys
resource.setrlimit(resource.RLIMIT_AS, (512*1024**2,)*2)
resource.setrlimit(resource.RLIMIT_CPU, (120,)*2)
resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2,)*2)
def guard(event, args):
    if event in ('socket.__new__', 'socket.connect', 'socket.connect_ex',
                 'socket.getaddrinfo', 'socket.gethostbyname', 'subprocess.Popen',
                 'os.system', 'os.exec', 'os.posix_spawn'):
        raise RuntimeError('READ_ONLY_QUALIFICATION_REFUSED')
    if event == 'open' and isinstance(args[0], (str, bytes)):
        name, mode, flags = os.fsdecode(args[0]), args[1], args[2]
        if ('.netrc' in name
            or isinstance(mode, str) and any(c in mode for c in 'wax+')
            or isinstance(flags, int) and flags &
               (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND)):
            raise RuntimeError('READ_ONLY_QUALIFICATION_REFUSED')
sys.addaudithook(guard)
sys.path.insert(0, 'scripts')
runpy.run_path('scripts/prepare_nldas_retained_reuse.py', run_name='__main__')
PY
```

The proposal binds seven explicit code files. Original physical source paths
matter: running from another checkout changes those source references and report
bytes. Compare the new bound identities, exact numerical/accounting results and
ordered request digest rather than claiming every reproduced report has the
saved byte hash.

Independent actual readback imported no new producer. It rehashed all 40 inputs
and seven code references, replayed the four bounded entities and daily digests,
reconciled the three ledgers and January ancestry, and reconstructed all 993
canonical residual requests. The four gzip objects total 10,312 bytes and decode
to 58,469 bytes. All counts, charges, ordered-request digest and false permission
flags agreed; final input rereads passed. No blocking issue remained.

| New frozen source | Bytes | SHA-256 |
|---|---:|---|
| Producer | 21,938 | `3e7e7eaf8c55530e2e54a00b1ad23acb776efb034604a76f24447e10183cee84` |
| Implementation tests | 14,075 | `163dbc8c6434a399c9d0158c0f51435c14adbe04f9199b6ad307802310c7dbfa` |
| Independent tests | 13,307 | `b08b3862d34aa9033fc60ac50cb762189e8504d9adf9315d30ba6b921d74593f` |

## GEFS closure and next steps

The initial 00:34 live observation in the plan was superseded by an actual
resource closure at 00:36 Pacific. Batch 4 recorded
`Prospective metadata free-space reserve does not fit`, exited 2 and preserved
61 provisional parents and 123 requests. Parent closeout retained completed
batches 1–3 and forbade later batches. The guardian sent no signals. Its final
HOLD also records that its normal top-level parent-receipt reader did not accept
the preallocated cleanup wrapper; the contained parent error remains available.
No source hash changed and no collector was restarted.

See the separate [closed-prefix diagnostic](gefs_capacity_partial_closeout_20261212.json)
and [next-stage plan](input_preparation_continuation_plan_20261212.md). The old
metadata ETA is withdrawn. Source evidence, a newly qualified partial handoff
and fresh resource admission precede further acquisition. A complete first
physical bundle and nine no-fit mappings still precede expansion and calibration.

The new standalone [closed-prefix reader](../../scripts/audit_gefs_capacity_partial_closeout.py)
passed **24 focused tests in 0.26 seconds**. Its actual bounded run exited 0 in
**0.258 seconds**, with **113,714 stdout bytes and zero stderr**. Report SHA-256
is `023f8d10f66698e67efedbf91b5e932007eccc29cc387c8aac86bc68fc3253ff`.
It checked 149 explicit input identities, including final rereads, charging
7,608,634 bytes of actual input reads below its 16 MiB total. It imports no
producer and does not inventory directories, replay the earlier 211,000-request
ancestry or reopen native GRIB archives.

The readback independently summed 1,906 events / 123 settled unique requests,
335,753 body and 49,086 header bytes, with zero uncertainty. It checked 61 parent
records, 61 index payloads and 122 selected precipitation/soil ranges, keeping
the last settled HEAD as a virtual journal-derived candidate. Prior acceptance
remains 521; the extra 61 are conditional and no certificate was issued. The
conditional 755-query residual has canonical list-plus-newline SHA-256
`cdf4c085a40a25be0ce08b11b4b8bb83a752ad1a8f52d194fcd8057e853f4753`.
All seven recorded producer/observer process witnesses were closed. Numerical
range checks do not establish historical publication or model-input acceptance.

A separate standard-library-only readback imported neither new program. It
verified all 149 input identities (3,783,298 distinct bytes), manually reconciled
the 1,906 ledger events and 123 requests, checked every retained record/index
binding and range offset, and rebuilt the exact 755-query residual from the
bound plan and manifest. The extra records comprise 31 mean and 30 control
parents. All closure, uncertainty, cost and false-permission claims agreed.
No blocking issue remained.

Reproduce only these new checks:

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest \
  tests/python/test_audit_gefs_capacity_partial_closeout.py -q -p no:cacheprovider
timeout --kill-after=5s 180s python3 -B - <<'PY'
import resource, runpy
resource.setrlimit(resource.RLIMIT_AS, (512*1024**2,)*2)
resource.setrlimit(resource.RLIMIT_CPU, (120,)*2)
resource.setrlimit(resource.RLIMIT_FSIZE, (256*1024,)*2)
runpy.run_path('scripts/audit_gefs_capacity_partial_closeout.py', run_name='__main__')
PY
```

The standalone entry installs its own read-only audit hook; the coordinator
captures stdout afterward. Its fixed input/reference checks, total-read limit,
process closure and false authority flags still apply. New timestamps and the
checkout's source path change report bytes on reproduction.

| Additional frozen source | Bytes | SHA-256 |
|---|---:|---|
| Closed-prefix reader | 27,811 | `db15d3f24d41a11f82a08b01185cd7ac09610a601cc160ca97d59086014968a2` |
| Closed-prefix tests | 6,904 | `a0d3dfec9b71fbae2f6181cd55cd05b8591f8208ed2f7f7a8de3594cea631e69` |

The [continuation plan](input_preparation_continuation_plan_20261212.md) records
the two completed non-pruning Git compactions, exact object preservation and
measured physical-space observations. That maintenance does not confer a new
request grant. The current collector is stopped, not waiting in the background.

## Preservation and integration

All six pre-existing user files retain their initial byte identities, totaling
74,999 bytes. The primary `.gitignore` edit and untracked rejection-audit directory
remain preserved. Corrected-3 is clean at
`b4a0b1f073dfb8658160ca4d98b8d29644b5c701`. Bound original runtime/source identities
were rechecked by the independent readers; no original receipt, authority,
ledger, result or model source was rewritten. No external message was sent.

The existing sparse worktree holds only the eleven explicitly reviewed new or
updated code/test/document/report files for this stage. Commit/push and pull
request integration record the exact implementation; local main is advanced
by fast-forward while preserving the user's files. No force push, reset, stash,
full refit or article replacement is part of this work.
