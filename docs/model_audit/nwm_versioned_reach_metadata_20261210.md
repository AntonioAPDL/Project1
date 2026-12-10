# Bounded NWM production-network metadata discovery

## Scope and refined decision

This is the first metadata-only step in Stage B of the
[source qualification plan](source_qualification_next_plan_20261210.md).
The preceding [reach audit](nwm_reach_correspondence_20261209.md) established a
specific discrepancy in retained v3 geometry; it did not identify the historical
v2.0/v2.1 gauge crosswalk or the native reach of every saved scalar forecast.
This step preserves both reach candidates, 17682474 and 17684066, and answers
what the original NOAA parameter location currently makes discoverable.

The exact independent metadata requests are:

| Request | Fixed URL | Body reservation | Header reservation |
|---|---|---:|---:|
| Current catalogue | `https://www.nohrsc.noaa.gov/pub/staff/keicher/NWM_live/NWM_parameters/` | 64 KiB | 16 KiB |
| Provider README | `https://www.nohrsc.noaa.gov/pub/staff/keicher/NWM_live/NWM_parameters/README.txt` | 16 KiB | 16 KiB |
| Current update metadata | `https://www.nohrsc.noaa.gov/pub/staff/keicher/NWM_live/NWM_parameters/nwm_parameter_update.json` | 16 KiB | 16 KiB |
| Advertised older catalogue | `https://www.nohrsc.noaa.gov/pub/staff/keicher/NWM_live/NWM_parameters/old/` | 64 KiB | 16 KiB |

The four request-specific body maxima sum to **160 KiB**, narrower than the
plan's 256 KiB body envelope. All four still share that original cumulative
ceiling, 64 KiB of headers and **384 KiB total retained output**, including
source/test snapshots, plan, authorization, raw responses, ledger and receipts.
There is one worker, no retry or redirect following, and a 180-second deadline.
Root supervision must add the external 180-second timeout and 15-second cleanup
bound. A failed URL remains a recorded failure; independent fixed URLs may still
be attempted within the existing allowance. A transport, accounting, identity,
retention or deadline boundary stops the packet.

The metadata packet does **not** retrieve a tarball, native NetCDF header,
feature-ID vector, model array, pickle, national geometry table or discharge
sample. A catalogue suffix advertises a container; it does not demonstrate its
internal dimensions, indexes, compression, chunks or production edition. Those
remain explicit requirements for a separately costed packet.

## Implementation and safeguards

`scripts/qualify_nwm_versioned_reach_metadata.py` imports the previously qualified
unbuffered `WireReader` into a **private module namespace**, changes only that
private instance's per-request limits and binds its original source SHA-256.
The running collectors' files and module globals are untouched. Native status
and header bytes are bounded before HTTP parsing; body accounting includes
chunk framing. Header bytes and decoded metadata bodies are retained separately.
Compressed, ambiguous, oversized or unexpected binary/native responses are
refused. A raw TCP fragment is handled by the qualified reader's exact-read loop.

Every request begins with a durable, fsynced reservation. Actual settled charges
include uncertain exposure. Non-clean responses retain the unused body
reservation; incomplete header parsing retains its unused header reservation.
If a process stops before settlement, `reconcile_ledger` charges the open request
at its full reservation. Intermediate byte counters remain in memory, rather
than generating an unbounded ledger for tiny TCP fragments. A permanent
single-use marker and exclusive output names prevent automatic restart.

All new source packets take the same nonblocking `packet.lock` for their whole
execution. Before execution and before each request, the real frozen shared
resource auditor reserves the **16 MiB terminal allowance plus this packet's
remaining retained allowance**. Both common preparation roots remain counted.
The existing approximately 3.9 MB resource manifest is checked/read by its
original qualified auditor; the new metadata reader's 1 MiB source-file limit
does not incorrectly reject that inherited manifest. No shared cap is increased.

A source-bound plan and a distinct root network authorization are both required.
Authorization binds the exact code, requests, output, limits, expiry and external
supervision. The user instruction authorizes preparation; this packet never
confers authority to fit, adopt a source or change the article.

## Interpretation and next evidence

The [NOAA provider README](https://www.nohrsc.noaa.gov/pub/staff/keicher/NWM_live/NWM_parameters/README.txt)
advertises channel/gauge definitions in `RouteLink_NHDPLUS.nc.gz` and describes
v2.0 applicability, while warning that contents differ between versions. The
current catalogue or current update file cannot therefore bind an unsuffixed
archive to every historical production date. A version in a filename is a lead
for investigation, rather than an original numerical-edition certificate.
Development or alpha material remains unqualified.

The fixed applicability pilots remain:

- v2.0: January 23 and April 8, 2021;
- v2.1: April 23, 2021 and December 25, 2022.

Shared static records may cover multiple pilots only after their unchanged
production applicability is established. The next decision is whether the
captured metadata identifies a standalone RouteLink or genuine provider subset
with a finite, qualified access method. Seek `link`, `to`, available upstream
links, `gages`, coordinates/CRS, length, stream order and waterbody association
for both IDs and their short directed connecting chain. Obtain accumulated
upstream area separately if absent. DAP index constraints do not automatically
provide filtering by link ID.

Native forecast attribution is later work. It requires candidate ID values at
verified array positions and exact issue/member/lead identity. A newly retrieved
instantaneous sample is not comparable with a saved daily average. Neither
network connectivity nor an isolated numerical match settles the archive's
identity. Any later change in reach needs its own evidence, bounded recovery and
scientific decision; old values are never relabelled.

## Reproduction and execution record

The offline tests use the actual HTTP parser with synthetic unbuffered sockets;
real socket creation is forbidden. They cover framing, chunk overhead, preparse
header limits, service/redirect holds, partial charges, deadlines, single-use
execution, authority refusal, unchanged helper globals, ledger interruption,
metadata interpretation and the inherited large-manifest resource preflight.

```sh
python3 -B -m pytest -q tests/python/test_qualify_nwm_versioned_reach_metadata.py
```

The packet runtime is:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01/source_qualification_20261210_r01/nwm_r01
```

The frozen packet was authorized and executed on **December 10, 2026,
08:38 UTC** (00:38 Pacific), under the external 180-second timeout. All four
requests settled and the shared packet lock was released. The implementation
source remains byte-identical to its frozen copy. A later repository test
cleanup removed one trailing space; its Python syntax tree is identical to
the executed frozen test, whose original byte identity remains retained.

| Endpoint | Actual result | Interpretation |
|---|---|---|
| Current catalogue | HTTP 200; 754 body bytes | Advertises unsuffixed and v2.1 tarballs and the older catalogue; no linked object requested |
| README | HTTP 200; 1,900 body bytes | Confirms advertised RouteLink/gauge definitions and version-content warning |
| Update metadata | HTTP 200; zero body bytes | Empty response, held as unusable JSON; no numerical-edition inference |
| Older catalogue | HTTP 404 | This advertised URL failed; historical availability elsewhere is unresolved |

Actual charges were **68,190 body bytes**: 2,654 observed and the conservative
65,536-byte reservation for the unconsumed HTTP 404 body. Observed native
headers totalled **1,316 bytes**; no header exposure remained uncertain. No retry,
redirect following, linked download, array retrieval or model fit occurred.

`analysis.r01.json` replays all response identities, native header statuses and
lengths, parsed metadata and durable ledger costs without another HTTP request.
The README response's March 2021 Last-Modified value is retained as a current
object header, not accepted as proof of original publication or unchanged
production contents. All four applicability pilots remain unknown.

The finite step is complete: **two nonempty original-provider documents were
verified, one empty update and one unavailable URL were documented, and source
eligibility remains held**. The next bounded decision is to qualify actual
standalone RouteLink or subset access, object identities and production-edition
applicability; discovering only tarball links does not justify an automatic
archive download. Immutable `receipt.r01.json`, raw response files and
`capture/requests.jsonl` preserve the full attempted scope. The targeted suite
has **39 passing offline tests**.
