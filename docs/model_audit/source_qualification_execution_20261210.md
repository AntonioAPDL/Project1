# Source qualification: completed work and bounded continuation

December 10, 2026, Pacific. Implementation began from main
`5aa1cdf2660e7ebcefb277ab570a6ba30417c6eb` and follows the
[reviewed plan](source_qualification_next_plan_20261210.md).
The user authorized preparation and necessary decisions. The article, original
inputs and reference fits remain unchanged. No source adoption, statistical
parameter selection or model fitting occurred.

## Results and actual limits

| Component | Completed evidence | Interpretation and remaining work |
|---|---|---|
| Modern USGS interface | Two retained days, 97 readings each; all 194 timestamps and values exactly match the legacy responses. Independent Decimal integration and raw reread agree | Interface qualification passes; adds zero coverage days. Full history, historical publication and the legacy `[91]` meaning remain held |
| NWM production metadata | Four declared GETs: catalogue and README captured; update endpoint empty; advertised older directory returned 404 | Useful production-file discovery. Current unsuffixed/version-labelled archives are not yet certified for the required operational versions or the saved scalar archive's reach |
| GloFAS initial native packet | Attachment metadata and native HEAD captured; missing required strong ETag stopped the packet before any native GET | This is an access/identity limitation, not a demonstrated hydrological mismatch. Do not use the anomalous 1970 Last-Modified as historical evidence |
| GloFAS revised coherent capture | Implemented, qualified and placed in a finite capacity queue | Current-byte capture can proceed once capacity fits; complete responses are hashed in memory, with only bounded spatial evidence retained. No historical-edition acceptance follows automatically |
| Source evidence organization | Same 408 hydrological criteria organized into 22 shared closing groups; all 51 roles preserved | Cohorts organize the investigation, rather than certify an unchanged numerical edition |
| Readiness and wiring | Conservative 51-origin × nine-required-source matrix; reconstructed first-origin candidate passes the existing component schema with HOLD and zero established pairs | These are not 459 complete native bundles or an accepted current-reader release |

At the dated **01:09 Pacific** monitor observation, future GEFS had **25/51
origins collected, 25 pending and one held**. Older rolling-history inventory
had visited **102,144/173,600 index tasks**. These are collection/inventory
counts, not accepted model inputs; indices do not establish native coverage.
The live files below supersede these dated progress figures.

The substantive result is positive for the gauge interface and useful for
identifying the exact remaining source questions. A complete common input
release is still unavailable. The scientific holds were preserved rather than
converted into apparent success by software checks.

## Gauge: successful overlap after an evidence-based parser correction

The first metadata GET identified the unique Instantaneous/Points discharge
series `81fdf73e98614040959b5c3b2dcc7423`, parameter `00060`, in `ft^3/s`.
The modern provider uses statistic `00011`; the initial adapter had too narrowly
required the legacy code. Its stopped receipt, raw response, original source
and request charges remain preserved.

The corrected continuation used only two previously unattempted observation
URLs. It did not repeat metadata or restart the legacy campaign. Cumulative
costs are **three GETs, 102,975 body-wire bytes and 3,210 header bytes**, with
zero uncertain exposure. The original four-request, 304 KiB body, 64 KiB header
and 512 KiB retained limits remain unchanged. The final USGS package used
342,615 B at its completed independent review.

Both days have complete quarter-hour support including their UTC boundaries:

| Day | Readings | Daily mean, m³/s | Current/legacy numerical differences |
|---|---:|---:|---:|
| January 1, 1993 | 97 | 9.753088883635417 | 0 |
| January 20, 2021 | 97 | 0.41099248135531247 | 0 |

Modern samples are Approved with null other qualifiers. The early legacy
encoding includes `[91]`; modern omission does not explain or approve that old
code. Quality-policy adoption and historical numerical/publication evidence
remain separate. The combined 43 observed / 40 numerically complete / 37
unadopted approved-only day counts therefore remain unchanged.

The [USGS guide](usgs_modern_overlap_20261210.md) gives raw-response identities,
actual request accounting, independent integration and the next finite coverage
proposal. Its 68 new cases pass; the separately reused 50 existing gauge cases
are not counted as new work here.

## NWM: targeted metadata discovery, no reach substitution

The current catalogue and README advertise RouteLink/gauge information and
warn that contents differ across versions. The update endpoint returned an
empty body, and the advertised `old/` route returned 404. That particular route
failed; it does not establish that original production files no longer exist.

Four exact requests charged **68,190 body bytes**: 2,654 observed plus 65,536
conservatively retained uncertain exposure for the stopped non-success
response. Headers charged 1,316 B. Independent ledger/native-header replay
agrees, and all attempts settled. No linked archive, native array or full
geometry was downloaded.

The earlier v3 discrepancy remains: historical reach 17682474 is much closer
to the gauge than bootstrap reach 17684066. Production v2.0/v2.1 mapping and
actual archive attribution remain unresolved. No saved value was relabelled.
Next qualify the exact production parameter editions and their access cost
before retrieving a versioned gauge/network subset or forecast fingerprints.
The [NWM guide](nwm_versioned_reach_metadata_20261210.md) records selectors,
bounded output, 39 passing tests and these limitations.

## GloFAS: preserve the stopped packet and qualify a stronger alternative

The initial packet resolved upstream-area attachment version 1 and a
21,642,012-byte object. Two requests charged **2,044 body bytes and 1,758
header bytes**, without uncertainty. The server omitted ETag and returned an
implausible 1970 Last-Modified. The old controller correctly stopped before
native range acquisition. Its 58 tests and independent execution replay pass;
the old authority is consumed and unchanged.

The revised [coherent-response guide](glofas_coherent_response_20261210.md)
documents the explicit change in approach. Each static file is obtained in a
single complete, version-pinned response and hashed in memory. Only actual CDF
headers, coordinate evidence, the fixed scalar and a predefined 9 × 9 regional
subset are retained. Complete native files are not saved to disk. This removes
the need to infer object identity from the bad timestamp or an absent ETag.
The hash identifies currently captured bytes; it is not a historical release
certificate.

The revised authority carries the first two requests forward. It permits at
most three additional GETs within **five cumulative attempts, 32 MiB cumulative
body bytes, 80 KiB headers, 128 KiB new packet retention, 128 MiB working/peak
memory and 300 seconds of acquisition plus 15-second cleanup**. LDD must fit
its exact metadata size within the remaining cumulative allowance; the earlier
8 MiB estimate is explicitly superseded before authority. Unsupported formats,
framing, dimensions or capacity yield HOLD without retry. Independent fresh
global-sized decoding peaked at 104,160 KiB RSS.

The decoder has 20 frozen cases plus two focused cumulative-boundary checks;
the queue has eight targeted cases. Independent reviews verified source
identities, coordinates, orientation, accounting, memory and the pre-egress
remaining-byte limit. A contributor on the region boundary or adjacent unknown
cell does not establish routing closure; cycles/malformed codes are rejected.
Any physical drainage-area interpretation follows the actual capture and is
kept separate from source-edition/publication acceptance.

The source-bound queue polls locally at most once per minute. Its 8 KiB
preallocated, consumable output reserve is counted inside the 128 KiB packet
and protects bounded child-log/status closure. It can launch the native worker
once, never restart it, and cannot start if the 300-second timeout plus cleanup
does not fit before **December 11, noon Pacific**. A child exit is distinguished
from the scientific receipt; an absent receipt or nonzero child is held.

## Resources, preservation and monitoring

Independent review caught an inherited resource-profile omission: the first
root helper counted only one preparation root. The second contains 18,354 B.
Both are now explicit; the correction is retained without rewriting the older
snapshots or running authorities. Current hard limits remain 4 GiB candidate,
64 MiB ancillary, 16 MiB summaries and the existing free-space guard.

Acquisition guards retain the terminal auditor's 16 MiB allowance until an
atomic completion, stopped original owner and stable measured output establish
closure. Actual written bytes remain counted. Releasing unused allowance does
not accept a held numerical/source result. Bounded local reports and the
initially reserved 16 KiB observer continue under actual hard-cap checks; they
perform no acquisition. The full candidate was checked in memory with a
reproducible digest rather than written when its joint capacity check failed.

Two resource preflights stopped before their proposed operations: an overly
large combined future reservation and full candidate materialization. No HTTP
was started by either refusal. This is the intended behavior under limited
headroom. Root reporting is explicitly bounded at 320 KiB, counting retained
source revisions, corrections, reviews and preservation records.

The original controllers, terminal auditor and metadata waiter retain their
sources, ledgers, deadlines and request histories. In particular, no third
attempt was made for the held December 25, 2022, GEFS request. The future hard
bound is December 10 at 18:46 Pacific; terminal/metadata finalization is bounded
at 19:46. If older inventory finishes later, a fresh finite metadata handoff
must inspect prior expenditure and both settled parents. No deadline or
allowance is silently reset.

A local-file-only observer runs until **December 11, noon Pacific**, records
freshness and progress, and makes no HTTP, restarts or automatic metadata
launches. The separate GloFAS queue owns only its declared static capture.

Runtime root:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01/source_qualification_20261210_r01/
```

| Live or immutable artifact | Purpose |
|---|---|
| `scope.r01.json`, `scope_revision.r02.json` | Original authority and explicit refinements |
| `offline_handoff_r01/cohort_matrix.r01.json` | 22 closing groups, same 408 criteria and CFS dependencies |
| `offline_handoff_r01/origin_readiness.r01.json` | Conservative 51-origin/nine-source readiness, all held |
| `usgs_r01/capture.r02/receipt.json` | Completed modern overlap and cumulative costs |
| `nwm_r01/receipt.r01.json` | Completed finite metadata discovery |
| `glofas_r01/receipt.json` | Stopped ETag-dependent native packet |
| `glofas_coherent_r01/queue.status.json` | Live capacity/native-launch state; execution state is not source acceptance |
| `glofas_coherent_r01/receipt.json`, if produced | Actual revised native outcome and inherited costs |
| `local_handoff_observer_r01/status.json` | Live source-collection observation and metadata next action |
| `source_register_validation.r02.json` | In-memory candidate digest, exact reconstruction inputs and existing component-schema HOLD |
| `storage_closure_correction.r01.json` | Two-root accounting correction |
| `preservation_check.r01.json` | Streamed verification of all 50 originals / 394,047,041 B, unchanged article and six user files |
| `final_software_qualification.r02.json` | All 232 affected repository cases pass; exact command, source identities and captured pytest output |
| `handoff.r01.json` | Final deployment, preservation and live-health summary |

Source revisions and failed guards remain available; the Python 3.9 observer
`Z` timestamp parsing issue was fixed before its final r04 launch. The earlier
unused frozen revisions remain distinct. Large archives were not unpickled,
national geometry was not rescanned, and unchanged inference tests/fits were
not repeated.

The final combined pytest command passed **232 cases in 17.35 seconds** across
the eight affected files. The earlier unittest-only driver correctly refused
overall success when pytest-style modules yielded zero collected cases; that
driver report remains retained as failed verification, not counted as passes.
A final one-space test formatting cleanup has an identical Python syntax tree;
the executed test snapshot retains its original identity.

## Next decisions after the pending stages

1. Read the actual queued GloFAS result and classify native support, routing
   closure and geographic interpretation separately; do not infer success from
   a finished process or an accessible attachment.
2. Qualify production NWM reach/gauge mapping and actual scalar archive
   attribution before any correct-reach recovery proposal.
3. Close cohort-bound editions/publication and CFS soil/export/latency questions.
   Existing provider acknowledgments supply no technical answers. Preserve the
   requirement for original NLDAS editions; an alternative needs its own case.
4. After applicable source gates pass, cost finite historical extraction, build
   one complete origin and execute the actual current readers. Keep the
   `actual_consumer_differs_from_bound_current_code` guard intact; old producer
   proof is not a new reader execution receipt.
5. Expand eligible origin views without duplicating shared history. Only then
   finalize calibration rules and request separately named replacement fits for
   all nine variants. Keep current article/results and fits until that stage.

This completes the feasible independent preparation package and installs its
bounded continuation. It does not claim that every scientific hold or the
entire pre-calibration input release has been completed.
