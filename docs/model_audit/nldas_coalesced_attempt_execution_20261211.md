# NLDAS attempt accounting: implementation and actual qualification

December 11, 2026, Pacific. Baseline main
`cb779b1514c75a56accf43836558bd45011aba09` (PR 61).
Implementation branch: `audit/nldas-attempt-journal-20261211`.
This implements the [bounded offline plan](nldas_coalesced_attempt_plan_20261211.md).
The associated pull request and repository history record integration.

| Item | Actual result | Interpretation |
|---|---|---|
| Accounting/cleanup component | Implemented using unchanged NLDAS transport code and a new bounded journal/outer cleanup | One attempt only; no full-history collector |
| Focused tests | **110 passed in 4.47 s**: 50 adapter/journal cases and 60 independent replay cases | New affected tests only; previous suites not added to this count |
| Actual bounded synthetic qualification | **8/8 passed**, exit 0; saved stdout 22,669 bytes | No provider request, credentials or scientific-data input |
| Existing GEFS collection, 20:02 Pacific | 265/960 accepted; batch 2 live; 695 records in six batches remain | Active captures remain provisional until full batch closure |

## Audit findings and corrections

Two independent source reviews agreed that this is the smallest useful next
implementation. The former transport's durable event count grows with response
fragmentation. Callback exceptions during final accounting can also bypass its
cleanup. Local fake-socket probes reproduced both an unclosed connection and
an HTTP response constructed before `getresponse()` returned. Existing executed
sources and their captures were preserved.

The new component coalesces wire charges into fixed-size counters and persists
at most three bounded records. It synchronizes a fresh reservation file and
parent directory before connection construction, reserves settlement space,
binds an immutable exact public task and refuses attempted reuse. Independent
outer cleanup tracks responses from construction and attempts all response and
connection closes even when another fails. Cleanup failure remains a HOLD;
it does not overwrite an otherwise valid wire settlement.

Review tightened URL parsing so blank duplicate/extra query arguments,
semicolon parameters, whitespace/control characters and oversized URLs cannot
bypass the exact point/product/month contract. An earlier exploratory synthetic
run preceded these final selector checks; the saved qualification was rerun
after the final source change. No executed runtime source or prior receipt was
rewritten. Journal headers are empty objects: arbitrary provider values,
payloads, private authorization and exception text are omitted.

The [component explanation](nldas_coalesced_attempt_20261211.md) gives the API,
contract and remaining responsibilities. In particular, HTTP accounting,
scientific response success, native retention and source adoption remain
separate. A framed HTTP 500 has accurate accounting but passes no scientific
criterion. The independent auditor checks the durable reservation/settlement
contract; it cannot resummate TCP fragments deliberately omitted from disk.
Exact synthetic HTTP fixtures separately check those counters.

## Actual synthetic run and retained output

The [offline driver](../../scripts/qualify_nldas_coalesced_attempt_offline.py)
ran under the existing qualified Python interpreter with **512 MiB address
space, 60 CPU seconds, 90 wall seconds and 64 KiB per-file limit**. An audit
hook prohibited network/DNS, subprocesses, `.netrc` access and all project-runtime
file reads/writes. The driver additionally refused real socket creation. It
created only seven temporary fixture journals, totaling 5,649 content bytes,
and removed them after replay. The coordinator saved the final stdout in the
repository as the [qualification report](nldas_coalesced_attempt_qualification_20261211.json).

| Synthetic case | Independent disposition | Body/header charge, bytes |
|---|---|---:|
| Content length, three-byte entity | SETTLED, clean | 3 / 38 |
| Chunked entity with trailer | SETTLED, clean | 28 / 47 |
| Interim HTTP 100 followed by final response | SETTLED, clean | 3 / 63 |
| Private authentication payload | SETTLED, clean | 42 / 39 |
| Framed HTTP 500 | SETTLED, clean accounting only | 3 / 57 |
| Truncated entity | SETTLED, unclean | 65,536 / 38 |
| Settlement callback refused | HOLD_AMBIGUOUS | 65,536 / 16,384 |
| Reservation callback refused before connection | HOLD_AMBIGUOUS | 65,536 / 16,384 |

The last case has no created connection. Its conservative independently supplied
attempt-mark witness retains exposure; it is not described as an observed
network transfer. Maximum journal size was **875 bytes**, below the 8 KiB
aggregate and 1 KiB per-event limits. The chunk fixture's three-byte entity has
28 body-wire bytes; the separate unit fixture has a different trailer and 30.
Those distinct exact wire lengths are preserved. Every created fixture stream
and connection was closed; separate close-failure tests verify HOLD behavior.

The saved report contains exact sanitized journal bytes, independently supplied
request contracts and replay results. It binds five source files, including
the original transport and wire reader. New run timestamps and journal hashes
will change; exact framing arithmetic and dispositions should agree.

An independent reviewer read the persisted report without importing the driver,
core or auditor. All five source hashes, eight journal contracts/hashes and byte
limits, literal-fixture costs, uncertainty charges and permission flags matched.
No blocking issue remained after the final URL-parser corrections.

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `scripts/nldas_coalesced_attempt.py` | 14,413 | `4a554218b2be12b9552158847b16365c49d434c5f5751d04b9119a569c167cd0` |
| `scripts/audit_nldas_coalesced_attempt.py` | 8,497 | `d562a381d3d5cae960383e8f0e55cfdb4ad23d6be5e44868043e6f9accd7a3b5` |
| `scripts/qualify_nldas_coalesced_attempt_offline.py` | 6,487 | `0c69715ac459a373d4687abdcba51c037c27481821c8a1d7d7855a4a42b6acef` |
| `tests/python/test_nldas_coalesced_attempt.py` | 18,040 | `d27eeac83effae624d0227aea79b2a61afd77d343cbc94dc713f1a8f59046eb4` |
| `tests/python/test_audit_nldas_coalesced_attempt.py` | 9,416 | `7b5021ddd7ea4ec7c918f41b621daa62081bf9ff4c7800ac3e73cd81c3ae90da` |
| `docs/model_audit/nldas_coalesced_attempt_qualification_20261211.json` | 22,669 | `8e2a964c90cb2b8f9c651a0ac2763493ef7ea5b587439b47096cefd4f11b75c6` |

## Preservation, collection health and remaining work

Seven original source files were checked against baseline Git bytes in both
the primary and working checkouts. The six existing user-edited files were
checked against the saved preservation baseline. All **13 objects / 215,898
bytes passed**. The nested Corrected-3 article remained clean at
`b4a0b1f073dfb8658160ca4d98b8d29644b5c701`; the primary checkout retained only
the user's pre-existing `.gitignore` edit and untracked rejection-audit directory
before integration. No new worktree or large output was created.

At 20:02 Pacific, the existing GEFS outer, parent and batch-2 child identities
were live. Batch 1 remained independently closed with zero uncertainty charges;
batch 2 had started 55 requests. Its fixed progress records govern later status.
The finite controller, limits, review/expiry and background operation remain
unchanged. The existing conditional metadata-packet ETA remains approximately
**06:15 Pacific, Saturday December 12**; review is noon and expiry 13:00 Pacific.
These counts do not represent complete model-input bundles.

An incremental research-mail search after December 11, 19:31:20 Pacific
(`after:1797046280`, same source-specific terms and exclusions as the previous
[mail record](parallel_source_evidence_review_20261211.json)) found zero new
matching messages and no next page. No new email was sent and no scientific
source criterion was promoted.

Next, integrate the core into the finite monthly executor with lossless public
native/header retention including failure evidence, cross-month budgets and
successful-field reuse, explicit authentication/retry ancestry, derived-output
limits and complete closeout. Qualify that executor offline before fresh joint
admission and real acquisition. In parallel, use closed GEFS metadata for exact
missing-native pricing and resolve the named provider/source criteria. A complete
first-origin bundle and its nine no-fit mappings precede expansion to all origins.
Calibration settings and replacement full-data fits remain later stages.
