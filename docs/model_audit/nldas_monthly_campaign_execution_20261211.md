# NLDAS monthly integration: implementation and offline qualification

December 11, 2026, Pacific. Baseline main:
`1f7793d6d57367d715ee5dd7e468519e40d206ac`, merged through PR 62.
Branch: `audit/nldas-monthly-campaign-20261211`.
This implements the [four-stage plan](nldas_monthly_campaign_plan_20261211.md)
using the qualified [single-attempt core](nldas_coalesced_attempt_execution_20261211.md).
Repository history and the associated pull request record integration.

| Work | Actual result | Scope |
|---|---|---|
| Monthly coordinator, capture and independent reader | Implemented | Mandatory injected callbacks; no live collector or resume entry point |
| Focused tests | **136 passed in 35.38 s** | 36 campaign, 33 native-capture and 67 independent-audit cases |
| Coupled fictional qualification | **3 months, 9 fake HTTP attempts, 170 variable–day summaries, 4,065 hourly values** | January 1993, February 1996 and September 1–25, 2020 |
| Full-calendar accounting fold | **333 months / 999 attempt slots** | In-memory fictional acknowledgements; no physical native replay |
| Saved qualification | **90,573 bytes** | 34 embedded small fixture artifacts and 11 source identities |

## Findings and corrections

The calendar, no-retry envelope, transport, framing parser, journal and Decimal
daily operators are reused. Original executed sources remain unchanged. The
campaign selects the previously priced **999-attempt no-retry alternative**;
the 2,331-attempt retry alternative remains unselected. Its 333 authentication
and 666 scientific slots are cumulatively bounded by **49,102,848 body bytes
and 16,367,616 header bytes**. These are prospective abort ceilings, not measured
acquisition costs or permission to retrieve.

The coordinator durably publishes a hash-bound intent before invoking a runner,
charges full exposure first, then independently reconciles settlement. Malformed
or unbound results cannot erase reserved exposure. Months do not reset spending.
The first failure stops progression; there is no retry or inferred restart.
Detached callback arguments prevent mutation of private contracts or earlier
rows. Available failed-month evidence is closed separately. A month counts as
complete only after its valid manifest is durably published.

Each retained complete public response is stored once as lossless gzip, alongside small
intent/journal/safe-header files and one month manifest containing the daily
derivations. History is not copied per cutoff or model. Authentication bodies
and headers never enter the archive. The [native component](nldas_monthly_native_20261211.md)
explains exact known-secret screening and the restricted header subset.

Two reproduced defects were corrected prospectively. The former CSV reader
could ignore a nonblank one-column interior line despite complete expected
hours; strict two-column validation now precedes derivation. Failed reads or
accounting callbacks could also discard observed fragments. A private observation
hook captures successful underlying reads before callbacks without modifying
original transport globals.

Complete decoded entities and incomplete body-wire prefixes are labelled
separately. A prefix never supplies daily data. Partial chunked bodies are
withheld because framing can split echoed known secrets; their charges and
fixed withholding reason remain. Complete decoded chunked entities are supported.
Gzip expansion beyond its explicit cap produces HOLD for prospective repricing,
without raw fallback or treating disk padding as content credit. Cleanup failure
also remains HOLD even when a cleanly settled decoded entity can be retained.

## Actual bounded qualification and independent verification

The [offline driver](../../scripts/qualify_nldas_monthly_campaign_offline.py)
ran after final source freeze under Python 3.9.9 with **512 MiB address space,
120 CPU seconds, 180 wall seconds and a 256 KiB per-file limit**. An audit hook
prohibited network/DNS, subprocesses, `.netrc` and project-runtime access; the
driver additionally refused real sockets. All responses were fictional in-memory
bytes. No provider, credentials, scientific archive or runtime output was used.

The fixture's separate limits were **2 MiB content and 256 KiB scratch**. Its
34 files totaled **60,111 content bytes**, including the 1,250-byte final receipt.
The 33 campaign-referenced files contained native 10,850 bytes, safe headers 786,
journals/intents 12,578 and month manifests 34,647. Closeout remained separately
reserved. These logical counts are not allocated-block measurements or authority
to consume the proposed live storage allocation.

Nine fake operations charged **95,166 body and 585 header bytes**, with zero
uncertainty. Independent replay checked six complete public native responses,
three manifests and nine journals. Rainfall of 0.5 kg/m²/hour yielded exactly
**12.0 mm/day**; upper-0.1-m soil mass of 20 kg/m² yielded **0.2 m³/m³** for each
selected summary. The 85 target dates give 170 variable–day summaries. Parsed
hourly counts include unselected soil-profile hours. All created connections
and streams closed, and temporary files were removed.

The [saved report](nldas_monthly_campaign_qualification_20261211.json) retains
exact bounded fixture bytes and identities. A separate reviewer verified all
11 source identities and 34 embedded artifacts, safely reconstructed only the
absent direct-`/tmp` fixture root, and imported **only the independent reader**
to reproduce the saved replay exactly. Its reconstructed files were then removed.
The reviewer confirmed the daily values, counts, costs and restriction flags;
no blocking issue remained. A new run changes paths/timestamps and hashes,
while exact physical/accounting results should agree.

The independent reader imports neither the new coordinator nor native writer.
Its retention result covers referenced evidence, not an arbitrary-directory
inventory. Coalesced journal reconciliation verifies the durable contract;
separate exact-wire fixtures establish counters without claiming that omitted
TCP fragments can be resummed from disk. Unknown retention remains a charged
lower bound with full unresolved exposure; it never means zero storage.

The separate full-calendar fold simulated **1,332 publications** and produced a
**28,123-byte receipt**, below 32 KiB. Its 9,990 body / 49,950 header bytes are
fictional declarations for state arithmetic. It generated and replayed no physical
native responses and does not qualify 333 months of real science data.

Reproduce the affected tests from the repository root:

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest \
  tests/python/test_nldas_monthly_campaign.py \
  tests/python/test_nldas_monthly_native.py \
  tests/python/test_audit_nldas_monthly_campaign.py -q -p no:cacheprovider
```

The actual bounded driver command was:

```sh
timeout 180 python3 -B - <<'PY'
import resource, runpy, sys
resource.setrlimit(resource.RLIMIT_AS, (512*1024**2, 512*1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE, (256*1024, 256*1024))
resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
def guard(event, args):
    if event in ('socket.connect', 'socket.connect_ex', 'socket.getaddrinfo',
                 'socket.gethostbyname', 'subprocess.Popen', 'os.system'):
        raise RuntimeError('Offline qualification forbids network and subprocesses')
    if event == 'open':
        name = args[0]
        if isinstance(name, (str, bytes)):
            value = name.decode() if isinstance(name, bytes) else name
            if '.netrc' in value or 'project1_ucsc_phd_runtime' in value:
                raise RuntimeError('Offline qualification forbids credential and runtime access')
sys.addaudithook(guard)
sys.path.insert(0, 'scripts')
runpy.run_path('scripts/qualify_nldas_monthly_campaign_offline.py', run_name='__main__')
PY
```

The coordinator saved stdout afterward; that bounded child wrote no runtime
report. An earlier exploratory run was not published as final qualification.
Unchanged previous tests were not rerun or added to the 136-case count.

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `scripts/nldas_monthly_campaign.py` | 19,929 | `74c6570e5cf65241ab2380669fbf5f1a5cf8c0fb70d749524a5a4341594e95a4` |
| `scripts/nldas_monthly_native.py` | 15,243 | `562940311a08d2471abd9e7101a1c0a2433992deace93401477543545e990bb7` |
| `scripts/audit_nldas_monthly_campaign.py` | 32,085 | `e08bd4bb907302c8107a7d5059bdcab924def65af9439623125a0d5f8139691b` |
| `scripts/qualify_nldas_monthly_campaign_offline.py` | 12,703 | `137759e61aedcc969188adc3fd1be859411090ec6530de2ca66f80c4fe838fe6` |
| `docs/model_audit/nldas_monthly_campaign_qualification_20261211.json` | 90,573 | `834861ca8db3b6a8bed6ab637250389d3aaf6348be1ba002fcfc853494055b3e` |

## Preservation, ongoing collection and next gates

Nine preserved source files matched baseline Git bytes in both checkouts. Six
pre-existing user files matched saved identities: **15 distinct objects / 238,808
content bytes** passed. Corrected-3 remained clean at
`b4a0b1f073dfb8658160ca4d98b8d29644b5c701`. The primary `.gitignore` edit and
untracked rejection-audit directory remain the user's existing work. This stage
reused the sparse worktree and did not modify active GEFS sources or grants.

At **20:29:57 Pacific**, GEFS batch 2 was requesting with 118 new attempts; exact
outer/parent/child process identities were live. Accepted progress remained
**265/960**, leaving 695 metadata parents in six batches including the active one.
Active captures remain provisional until closure. The existing conditional
metadata-packet ETA remains approximately **06:15 Pacific, Saturday December 12**;
review is noon and expiry is 13:00 Pacific. This is not an ETA for complete input
bundles. No limit, restart rule, active source identity or scope was changed.

An incremental source-specific mail search after December 11, 19:31:20 Pacific
(`after:1797046280`, same terms/exclusions as the previous correspondence review)
returned zero matching messages and no next page. No message was sent or
scientific requirement promoted.

Before real history preparation, resolve the named source-cohort/publication
and hydrological-source criteria, bind qualified scope and retained reuse,
accept representation/failure rules, and perform fresh cumulative resource
admission across body/header/native/derived/metadata/files/scratch/free space.
A live executor still needs credential integration, finite clock/worker
authority, failure closeout and real qualification. This offline API supplies
no default live transport, credential reader, restart or live grant.

After GEFS metadata closure, reconcile exact missing native fields and price
them. A complete first-origin release and nine no-fit reader checks precede
expansion to all 51 origins. Calibration and full refits remain later decisions.
Article text, fitted results and scientific acceptance are unchanged.
