# Expanded GEFS recovery: actual preparation and supervised execution

Observation: **December 12, 2026, 20:01:36 PST**. Baseline main
`b48a1cf87ee8f6d883d04324d3dc6f1a4131bb92`.
This implements the [audited recovery plan](gefs_expanded_recovery_plan_20261212.md)
following the [evening storage-HOLD diagnosis](gefs_expanded_health_20261212_evening.md).
The [bound machine report](gefs_expanded_recovery_execution_20261212.json)
contains exact source, handoff, qualification, test and launch identities,
actual process limits, observed ledger prefixes and user-file preservation.

| Component | Complete at observation | Remaining | Result |
|---|---:|---:|---|
| Closed predecessor handoff | 2,863 complete parent/index records; 5,727 spent queries | 0 handoff tasks | Fresh complete ancestry and raw-record replay PASS |
| Recovery specification | 2,345 parents / 4,689 disjoint queries / 11 groups | 0 planning tasks | Exact inherited-HEAD mode qualified |
| Combined focused tests | **303 passed** | 0 failed or errored tests | 189 prior and 114 recovery checks |
| Actual offline qualification | PASS; real limits and three owner locks | 0 qualification tasks | Process physically closed before launch |
| Supervised recovery collection | **44/4,689 queries settled; 45 started** | **4,645 queries; 11 groups** | Running; one normal in-flight query at observation |
| Whole new metadata domain | **5,771/10,416 queries settled** | 4,645 queries | Inherited costs retained |
| Scientific common-input release | **0/51 accepted bundles** | Joint input and evidence gates | Separate later stages |

## Actual audit and preparation

The new preparation producer independently replayed all **222,659 inherited
attempts / 220,556 distinct method–URL–range keys**, all accepted pilot/month
receipts, the 87 complete February prefix records and the orphan HEAD. The
new domain is **2,344 HEAD + 2,345 index GET**, in exact original residual order.
Every proposed query has zero ancestral attempts. Older failures, retries and
unresolved records remain visible in the inherited evidence.

The live scope is a separate sibling runtime:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_expanded_recovery_20261212_r01
```

The original `gefs_expanded_preparation_20261212_r01` tree remains immutable,
including its overall HOLD and incomplete February directory. New outputs
refer to the inherited data. They do not copy the 2,863 records or retroactively
complete the predecessor's phase. All 24,768 previously qualified native fields
and the article/reference fits remain preserved.

The actual frozen handoff is **2,803,754 bytes**, with a **1,806-byte completion
record**. Before writing, the producer checks a 15 MiB manifest limit, 1 MiB
completion limit and 16 MiB joint limit. The frozen source bundle has a separate
512 KiB admission. Original-scope and new-handoff references remain distinct.

## Resource correction and actual qualification

The implemented prospective policy reserves the new root's finite physical
growth after proving all inherited writers closed and old trees immutable.
It preserves the 30 GiB untouched floor, full uncredited 40 GiB campaign
obligation, 320 MiB scratch, 4 GiB aggregate hard ceiling and every inherited
hard cap. The successor has 160 MiB logical / 192 MiB physical limits; pending
writes and file/directory padding fit inside that physical allowance once.
The closed namespaces' unused logical ceiling is not another live write grant.

The actual qualification's final full check observed **76,660,461,568 free
bytes**, required **75,695,562,752 bytes**, and retained **964,898,816 bytes
(approximately 0.899 GiB) of reserve margin**. All inherited caps and immutable
fingerprints revalidated. Old authorities, caps, spent counters and the old
free-reserve HOLD remain unchanged; no files were removed or campaign credit
awarded. Fresh checks remain active during collection.

The separate qualification process blocked sockets, name resolution and child
launches; it made **zero network requests**. It held the three actual original
exclusive locks, checked the orphan generation and all retained record hashes,
and repeated full resource admission. Its actual limits were **2 GiB address
space, 600/660 CPU seconds, 4 MiB per file and 128 descriptors**. Recorded CPU
was 14.598 user + 3.220 system seconds; lifetime peak resident memory was
1,433,812 KiB. Its exact process physically exited before launch was admitted.

## Actual launch and initial output

Collection launched at **19:59:30 PST**, with worker PID **2763080**, start
ticks **1946843899**, and independent watcher PID **2763081**, start ticks
**1946843914**. Their exact commands and frozen source hash are recorded in the
machine report. The worker's real limits are 2 GiB address space, 14,400/14,520
CPU seconds, 32 MiB per file and 128 descriptors. The overall wall bound is
eight hours, with at most one one-hour monthly group active. The watcher has
600/660 CPU seconds, 2 GiB address space, 4 MiB per file, 128 descriptors and
ten additional minutes for closure/replay.

The first new request was the index GET for the retained control HEAD at lead
72, issued 10 February 2022. It did not repeat the successful HEAD. Its new
parent record reports `inherited_closed_HEAD`, retains the exact ETag/date/size
from the closed ledger, and passes literal index/range checks. The index has
5,813 bytes; its two selected native messages quote 186,126 bytes. No native
GRIB field was downloaded.

At observation, 44 settled requests had consumed **120,601 body bytes and
17,572 header bytes**, with zero uncertain reads. A 45th request was in flight.
Both exact process identities were live and the error log was empty. The
machine report hashes the observed complete ledger prefix, explicitly marking
the source ledger as mutable; it does not mislabel that live file as closed.

The collection retains the inherited **15,773,382 body / 2,293,066 header byte**
debits inside the cumulative 64 MiB / 16 MiB limits. Actual response reading,
durable ledgers and uncertain-exposure charging use the previously qualified
bounded transport. New query and chunk audits support GET-only inheritance
explicitly. No request is automatically retried.

## Automatic closeout and next decision

Each completed group must pass fresh literal-index and request-ledger replay
before its resource witness becomes immutable. Full boundaries recheck old
trees and all inherited caps; intervening checks require the actual owner
locks, live watcher/source witnesses and fresh new-root/free-space measurements.
Launch failures close both owned children. A finite watcher can signal only its
exact worker after deadline; forced closure requires review.

After physical worker closure without forced signals, the independent watcher
blocks network/process access and replays all new chunks. It verifies static
profile fields and the exact closed-chunk domain, actual worker command and
limits, receipts, costs and all **5,208 composed parents / 10,416 field ranges**.
The final accounting must reconcile **5,727 inherited + 4,689 new queries**,
with 227,348 total lifetime attempts and 225,245 distinct keys.

Successful closeout writes `recovery.accepted.json` and `native.quote.json`.
These paths describe intended future outputs at this observation, not existing
success. A HOLD is preserved without automatic restart. The complete exact
native quote grants no GRIB acquisition: separate admission and a small native
pilot precede missing-field qualification and daily aggregation. Historical
source/publication and input-specific evidence and common-reader checks still
precede acceptance of complete input bundles. No model fit was launched.

**Provisional metadata collection/replay ETA: 00:30–02:00 PST, December 13.**
This allows 4.5–6 hours after the actual launch, using recent 3.2–3.4-second
query rates plus boundaries and offline closeout. Revise it after actual new
groups finish. The hard collection deadline is **03:59:30 PST**, followed by
at most ten minutes of watcher closure/replay. Storage changes, service delays
or validation failures can cause an earlier HOLD. This is not an ETA for
complete input bundles or later fitting.
