# Isolated GEFS inventory accounting experiment

The owner authorized this small parallel experiment while the existing metadata
collection and acceptance observer continue. The experiment is confined to the
new `audit/gefs-accounting-prototype-20261211` branch and worktree, based on main
`3aacbd00da3b4d5762ca7ce0008629ac902e9938`. It neither deploys a checker nor changes
the three running sources, their physical worktrees, authorities, root plans,
ledgers, counters, input bundles, article or model fits. No live data tree was
scanned or benchmarked.

The earlier complete qualification measured approximately 7.54 seconds in its
fresh inventory component. That identifies a target, but does not establish
which part of that time a small accounting change can remove. The current
one-pass traversal was already implemented; this experiment targets the
remaining per-entry expansion into multiple accounting groups.

## Exact candidate and reference

The experimental module is
[`gefs_inventory_mask_prototype.py`](../../scripts/gefs_inventory_mask_prototype.py).
It imports only the adjacent, hash-pinned reference inventory:

| File | Bytes | SHA-256 |
|---|---:|---|
| `scripts/gefs_bounded_resources.py` | 40,639 | `5eda49f539a5db28d94070dbfd887d1d97c83747d6976a9b7c7501a6fe83669c` |
| `scripts/gefs_inventory_mask_prototype.py` | 14,214 | `0acc3aacc943ef071e19d872c361675a001ce190573ab4f669a2616d43e64ba0` |
| `tests/python/test_gefs_inventory_mask_prototype.py` | 11,575 | `222997d29384867894e5aaf7e764dc54a7578ee46dcfac13ad8a923e6fa9b7ef` |

The candidate inherits the unchanged constructor and public measurement
interfaces. Its traversal differs only in the accounting block. An AST
comparison checks every statement outside that block, including the exact
fingerprint encoding, canonical/device/alias checks, entry bound, sorted
traversal and before/after mutation checks. No module globals are replaced.

For an entry with active group mask `mask`, the reference updates each group
whose bit is set. The candidate adds its integer metrics once to a bucket for
that mask, then expands the small bucket table after traversal. Every node
initially contributes one entry. A directory that activates measurement roots
has one entry subtracted for each of its `own` bits. Its allocated bytes remain
included; a file root retains its one entry. This reproduces the distinction
between directory-inclusive allocation and the original file-only metrics.

Fingerprint bytes, filesystem observations and refusal behavior stay unchanged.
There is no new proof cache, omitted scan, relaxed quota or resource admission
path. The prototype is not imported by the production checker.

## Verification

The candidate tests cover:

- Every active mask and `own` subset for one through six groups, file/directory
  cases, empty and sparse allocations, against an independent integer oracle.
- A private tree containing all 160 nonempty four-group inherited/root
  activation cases, plus ten deterministic random trees with overlapping
  directory, file, missing and empty roots.
- Exact group metrics and fingerprint bytes; packet charges and legacy
  file-only measurements; dynamic output growth and immutable-tree changes.
- Identical errors for symlinks, broken symlinks, hard links, special files,
  entry limits and changes during a scan.
- The many-unique-mask memory tradeoff and refusal of a changed reference
  source before import.

An independent reviewer additionally compared 15,000 heterogeneous records
across zero, one, five, sixteen and twenty-three groups and confirmed the
unchanged traversal/fingerprint AST. That review found no accounting mismatch.

The final focused command also repeats the existing reference resource tests:

```sh
python3 -B -m pytest -q \
  tests/python/test_gefs_inventory_mask_prototype.py \
  tests/python/test_gefs_bounded_resources.py
```

Result: **66 passed in 8.17 seconds**, comprising 38 prototype cases and 28
existing reference-resource cases.

This is isolated parity testing. It is not qualification of a candidate within
the actual producer's complete 512 MiB process and resource-ownership protocol.

## Bounded measurements

The final experiment ran on December 11, 2026, using Python 3.9.9. The CLI imposes
128 MiB address space, 30 CPU seconds and 1 MiB per-file limits, prohibits DNS
and socket connections; successful runs remove their private `/tmp` tree. It uses no real
data files or production resource roots. The reference source is read only to
verify and import its exact code.

Each case receives one parity pass and one warm-up per algorithm, then seven measured rounds,
alternating A/B and B/A order. CPU and wall times are recorded separately;
the table reports the ratio of median process CPU times. Inputs are identical
within each comparison. The generated-record cases each process 4,096 records
four times per round, including construction and final expansion. Whole-tree
cases use the same 128 files and 137 entries; one is deliberately a favorable
sixteen-group overlap case and the other averages 4.61 memberships per entry.

| Isolated case | Reference CPU, ms | Candidate CPU, ms | Lower CPU time | Reference Python peak, bytes | Candidate Python peak, bytes |
|---|---:|---:|---:|---:|---:|
| Generated: one group per entry | 82.629 | 44.817 | 45.8% | 8,680 | 11,520 |
| Generated: five overlapping groups | 90.664 | 13.959 | 84.6% | 10,472 | 13,312 |
| Generated: all sixteen groups | 1,733.185 | 63.659 | 96.3% | 10,472 | 10,024 |
| Whole private tree: all sixteen groups | 25.832 | 10.935 | 57.7% | 18,540 | 17,316 |
| Whole private tree: heterogeneous groups | 16.893 | 12.922 | 23.5% | 21,417 | 26,674 |

Memory is the `tracemalloc` Python allocation peak during a separate invocation;
generated inputs are prepared before tracing. It is not process RSS, virtual
memory or proof of production memory headroom. The heterogeneous whole-tree
candidate uses 5,257 additional traced bytes. More distinct masks can increase
retained memory: the explicit adverse-cardinality test stores 255 buckets for
eight groups while preserving all totals. Runtime mask cardinality must be
bounded and measured before any later adoption.

The first exploratory run tested only the all-group whole-tree case. A second
bounded run added the heterogeneous case to avoid drawing conclusions solely
from the favorable overlap pattern; the table above records that final run.
The CLI prints all individual CPU/wall samples, medians and memory peaks as JSON
for reproducible inspection:

```sh
python3 -B scripts/gefs_inventory_mask_prototype.py --benchmark
```

After measurement, the untimed reference loader was tightened to reject a wrong
size before opening and to read at most 40,640 bytes. The timed accounting and
inventory code are unchanged; the final tests include that bounded-reader case.

These results concern small generated inputs and cached private directories on
this host. They do not measure the live filesystem, metadata requests, complete
resource callbacks or model fitting. No percentage in this table should be
applied to the earlier 7.54-second inventory measurement or to a forecast-fit
runtime. Filesystem latency, overlap distribution and the full process's memory
behavior can materially change the result.

## Decision and later gate

Retain the candidate as a promising experimental accounting optimization: it
preserves exact totals and fingerprints, and reduces measured CPU time in both
small whole-tree configurations. Do not deploy it or interrupt the active run.

If a later resource protocol needs this improvement, first close and preserve
the current producers, then prepare a separately authorized candidate source.
Measure actual distinct-mask cardinality and allocation bounds; perform a
matched, interleaved complete-check comparison on unchanged evidence with
explicit cold/warm states; repeat the full 512 MiB source/FD/ownership, dynamic
growth, deadline, quota and refusal qualification. Adopt only if complete
callback savings and memory headroom justify it. Retain the current checker
when the gain is negligible or the memory/complexity cost is unfavorable.

No production performance claim or launch authorization follows from this
prototype or its commit.
