# Bounded metadata for the advertised NWM parameter archives

## Purpose and scope

This implements the next access-cost gate in the
[overnight source preparation plan](overnight_source_preparation_plan_20261210.md).
The preceding [four-request discovery](nwm_versioned_reach_metadata_20261210.md)
captured the NOAA catalogue and README, an empty update response and an
unavailable older-directory URL. Its receipt, source identities and charges
remain immutable. This is a distinct, finite follow-on packet, not a reset of
that allowance.

The new requests are **HEAD only**:

| Object advertised by the retained NOAA catalogue | Exact URL |
|---|---|
| Unsuffixed parameter archive | `https://www.nohrsc.noaa.gov/pub/staff/keicher/NWM_live/NWM_parameters/NWM_parameter_files.tar.gz` |
| Archive labelled v2.1 | `https://www.nohrsc.noaa.gov/pub/staff/keicher/NWM_live/NWM_parameters/NWM_parameter_files_v2.1.tar.gz` |

The packet records current object size, content type/encoding, advertised byte
ranges, ETag, Last-Modified, Date and service/redirect headers. No response body
is read, including for an error. A very large HEAD Content-Length describes a
possible GET entity; it does not authorize that GET or consume a body allowance.
Neither a suffix, current timestamp nor a byte-range advertisement establishes
the archive's numerical edition, original release, internal members or a method
for selecting two river reaches.

Both candidate reaches, **17682474** and **17684066**, remain unchanged. Production
applicability remains **UNKNOWN** for the fixed January 23 and April 8, 2021,
v2.0 pilots and April 23, 2021, and December 25, 2022, v2.1 pilots. No source,
input bundle, statistical parameter, fit, reference result or manuscript is
changed by this packet.

## Finite resource and execution contract

| Constraint | New packet maximum |
|---|---:|
| Exact independent HEAD attempts | 2 |
| Response bodies read | 0 B |
| Native headers | 16 KiB per response; 32 KiB cumulative |
| All packet output | 128 KiB |
| Durable ledger | 8 KiB |
| Reserved closing receipt | 16 KiB |
| Concurrency | One worker |
| Packet elapsed time | 120 seconds |
| Socket/read timeout | At most 30 seconds, bounded by remaining packet time |
| External supervision | 120-second timeout; at most 15 seconds for cleanup |

All material retained inside the packet directory counts toward its 128 KiB
ceiling, including plans, source snapshots or tests if the root places them
there. Root preparation files outside that child have their own allocation
and remain part of the shared resource profile. No national archive, array,
pickle, geometry dataset or full ID vector is acquired or copied.

The exact prior discovery costs are four attempts, **68,190 B charged body**
(including 65,536 B uncertain exposure) and **1,316 B headers**. The receipt
reports the new and cumulative costs separately: at most six attempts and
34,084 B headers across this ancestry, with the prior body charge preserved.
It does not infer that these are all NWM requests ever made elsewhere.

The producer imports only the unchanged, previously qualified `WireReader`
class through a private AST extraction. Its body cap is zero. It does not
import or modify other collectors' global limits. Native status/header bytes
are bounded before HTTP parsing and retained for an independent, offline
header interpretation. Ambiguous selected headers, oversized/incomplete
headers, accounting or identity errors stop the packet. A normal non-200,
redirect or rate-limit response is retained as a held endpoint; the other
declared independent HEAD may proceed. No redirect, retry, GET, Range request
or whole-file fallback is implemented.

A durable fsynced reservation precedes each attempt. An interrupted request or
truncated settlement record retains its full 16 KiB header reservation. Every
new request takes the shared overnight `packet.lock` and calls the root's bound
admission guard immediately before reservation, with another deadline check
immediately before HTTP send. The guard must include all preparation roots,
remaining existing-producer growth, the applicable terminal allowance and this
packet's remaining output allocation. A single-use marker prevents replay of
a used invocation. A missing final receipt, nonzero worker exit or unsettled
ledger remains HOLD; it must not be treated as a successful metadata capture.

At implementation, shared acquisition headroom was negative while the terminal
reservation remained. This packet is prepared for root-controlled admission;
its implementation alone does not authorize an immediate network launch.

## Root integration and offline reproduction

Owned producer and tests:

```text
scripts/qualify_nwm_parameter_archive_headers.py
tests/python/test_qualify_nwm_parameter_archive_headers.py
```

The declared output directory is:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/overnight_input_preparation_20261210_r01/nwm_headers_r01
```

The Python API is:

```python
plan = module.plan()  # Construct after freezing the actual executable source.
result = module.execute(plan_path, authorization_path, guard=bound_root_guard)
replay = module.replay(output_root / "receipt.json")  # No HTTP or new output.
```

The root may place `nwm.plan.json` and `nwm.authorization.json` in the parent
preparation directory. It supplies a checked guard source identity, an aware
expiry, the exact source/plan/limit/output identities, explicit two-HEAD
authority and external timeout/cleanup bounds. The API never creates its own
network authorization, installs a supervisor, restarts a used packet or obtains
an alternate source. There is deliberately no direct network-execution CLI.

```sh
python3 -B -m pytest -q tests/python/test_qualify_nwm_parameter_archive_headers.py -p no:cacheprovider
python3 -B scripts/qualify_nwm_parameter_archive_headers.py plan
python3 -B scripts/qualify_nwm_parameter_archive_headers.py replay /absolute/path/to/receipt.json
```

The offline fixtures prohibit real sockets. They exercise the actual HTTP
parser, huge HEAD Content-Length without body reads, held independent endpoints,
interim responses, duplicate/invalid fields, incomplete and oversized native
headers, conservative interrupted accounting, deadline/admission refusal,
single-use and lock contention, exact ancestry, false-acceptance refusal and
replay against altered evidence. They do not test model fits.

## Interpretation and the following gate

An actual execution report must distinguish attempted HEADs, fully captured
headers, usable size observations, and held endpoints. Current ETag/Last-Modified
values are retained as current metadata, never promoted to original publication
evidence. A successful offline replay establishes that the receipt agrees with
its retained headers and ledger; it does not accept the source.

Use the observed sizes to decide whether an independently documented standalone
RouteLink or provider subset is feasible. Ordinary compressed tar/gzip is not
random-access NetCDF. Missing access or production-edition evidence requires
a precise remaining question or separately bounded alternative-access proposal,
not an automatic national download. If a later method is qualified, obtain the
two IDs and finite directed connection with native gauge association, coordinates,
CRS, topology and accumulated upstream area. Validate the forecast `feature_id`
positions separately from RouteLink positions before any native attribution
pilot. Historical edition/publication and final source eligibility remain
separate subsequent gates.
