# GEFS parent recovery and preparation: execution record

9 December 2026, America/Los_Angeles. This implements the
[stage plan](gefs_parent_recovery_plan_20261209.md) from baseline
`b8812fa5ebeaaa295bcb30d1ab9712ebc98ce3ef`. The owner delegated bounded
preparation decisions. Full-history replacement fits, calibration and article
changes remain outside this stage.

## Actual diagnosis

The previous controller stopped at 03:30 Pacific on origin 2021-10-05,
weather issue 2021-10-04 00 UTC, member 15, lead 588 hours. The preserved public
index selects soil water and precipitation beyond the 10,076,160-byte parent.
Both selected field lengths satisfy the existing 2 MiB limit. Raising that
limit cannot resolve this error.

| Observation | Result | Consequence |
|---|---|---|
| Two original-archive HEADs, 10:32:50 a.m. | Both objects match the preserved sizes, ETags and modification times | Stale inventory metadata does not explain the discrepancy |
| One exact parent GET, 10:43 a.m. | HTTP 200; 10,076,160 observed/charged bytes; clean transport and matching metadata | Actual parent contents are available for a bounded native audit |
| Strict native audit | 53 complete messages; next message starts at byte 9,959,532 and declares 265,025 bytes, with only 116,628 remaining | This archived parent is structurally truncated |
| Original native decoders | Every complete prefix message has the expected issue/member/lead; neither required target field occurs in that prefix | No corrected field range can be derived; quarantine is required |
| Two Google mirror HEADs, 10:47:48 a.m. | Same advertised parent/index sizes and ETags, different modification times | No evidence of a usable replacement; no mirror GET performed |
| Independent offline replay, 10:49:09 a.m. | Network connections refused; immutable native audit reproduced byte-for-byte | The quarantine result is reproducible from retained evidence |

The mirror check follows NOAA's
[advertised Google distribution](https://www.noaa.gov/sites/default/files/2023-08/NWS_NODD_Google_GEFS_OfficeHours_Notes.pdf).
Header agreement is not an independent inspection of Google's bytes. The
Google native content was not fetched or qualified.

The original public index, its incorrect offsets, parent inventory and failed
controller receipts remain intact. No member, issue, lead, date, cell or weather
value was substituted. The original all-origin native gate remains closed.

## Evidence, accounting and replay

The immutable diagnostic root is:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/
  gefs_parent_recovery_20261209_r01/
```

Important files are `preservation_baseline.r01.json`, `head_receipt.json`,
`native_acquisition_receipt.json`, `native_audit.json`,
`native_replay_receipt.json`, `native_outcome_assessment.r01.json` and
`mirror_metadata/receipt.json`. Executed source copies are retained in
`sources/`, separately from the unchanged original scientific producer freeze.
The source/test binding and receipts identify the actual files by SHA-256.

Before index resumption, the original campaign's 57,325 attempts and
299,473,744 charged body bytes combine with four diagnostic HEADs and one
10,076,160-byte GET to give **57,330 attempts and 309,549,904 observed/charged
body bytes**, with zero uncertain bytes. All requests are settled. The
diagnostic ledgers are closed; they do not renew an allowance on restart.

The original campaign ledger is preserved as an immutable 61,546,454-byte
prefix. A later index-only continuation may append records, but cannot rewrite
that prefix, the 16 completed index plans or the original failed receipts.
Combined accounting must restore original ledger charges and add the closed
diagnostic expenditure exactly once. The original 40-billion-byte body limit,
1,041,600-attempt ceiling, 1.1-billion-byte index-body ceiling, 40 GiB retention,
one worker, exact-request attempt limit and 30 GiB reserve remain in force.

The command below repeats only the native audit from retained bytes. It does
not repeat the one-time acquisition:

```sh
/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python -B \
  /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_parent_recovery_20261209_r01/sources/gefs_exact_parent_native_audit.py audit
```

An exit status of 2 with the reproduced `quarantined` native result is the
expected scientific refusal, rather than an HTTP failure. The acquisition and
mirror commands refuse a second execution; their exclusive ledgers preserve
crash and failure expenditure.

## Source and capacity assessment

The [historical-input handoff](weather_input_decision_handoff_20261209.md)
records the remaining edition, publication, physical-quantity and source-view
questions. The six CFS cohort-variable numerical-edition/publication cells
remain UNKNOWN, as does exact early total-versus-liquid soil ancestry. The
original-NLDAS requirement remains unchanged. Provider observations are dated
acknowledgment-only records, not technical closure. No external message was
sent during this stage.

The [storage preflight](weather_storage_preflight_20261209.md) measured 81.978
GiB free. The unchanged conservative forecast reservation and 30 GiB reserve
leave 11.978 GiB for additional history, scratch and shared assets. Earlier
history response-body estimates already exceed that residual; acquisition
therefore remains conditional on measured retention/scratch caps or additional
durable capacity. Small-file allocation is measured separately from body bytes.

The existing 51 legacy origin views and shared-input interfaces are reused as
implementation context. They are not promoted to a newly source-qualified v2
release. The completed all-nine synthetic consumer stage is retained rather
than repeated. No real-data fit, parameter search or article-result replacement
was launched.

## Qualified index-only continuation

The [partial-inventory implementation and reproduction guide](gefs_partial_index_inventory_20261209.md)
records the deliberately narrower continuation. Its separately frozen entry is
`scripts/gefs_quarantined_index_inventory.py`, SHA-256
`afcfcf63963c7a154e04f0bba239e71dcbf333ae5d0981ac93b12ab7bac96484`.
The sibling runtime is:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/
  gefs_partial_index_inventory_20261209_r01/
```

Two independent reviews checked task/release semantics and accounting/storage.
The combined offline suite passed **95 cases**, with no failures or skips,
recorded in `connected_checks.r02.xml` in the diagnostic root. It includes a
full synthetic 50 × 3,472-task traversal: 173,600 visited, 173,599 qualified,
one quarantined, 49 complete index origins and one explicitly partial origin
with 3,471 qualified rows. The unchanged native preflight rejects the partial
artifact. Other tests cover exactly-once external accounting, interrupted
requests, cap boundaries, missing quarantine cache, another anomaly, dispatcher
refusal and the explicit partial controller status.

The 16 bound complete plans are reused after identity, task and inventory
checks. Their original cache does not need 55,552 individual response readbacks
on every restart. This optimization makes no native-coverage claim; any future
native route still requires its independent raw-index and message validation.

The live 64-request qualification completed at **11:03 a.m. Pacific**:

| Check | Observed result |
|---|---:|
| Fresh index requests / failed attempts | 64 / 0 |
| Unresolved request IDs / uncertain body bytes | 0 / 0 |
| New charged index bodies | 334,106 bytes |
| Combined lifetime attempts | 57,394 |
| Combined observed/charged source bodies | 309,884,010 bytes |
| Visited / index-qualified / quarantined tasks | 57,386 / 57,385 / 1 |
| Preserved complete origin plans reused | 16 |

The planned request-limit stop is classified
`PLANNED_QUALIFICATION_WINDOW_COMPLETED`; it is not a structural failure.
The closed `window64.receipt.json` binds the source, original ledger delta and
settled totals. The original ledger alone has five fewer attempts because the
external diagnostic ledgers remain separately preserved; the table reports
the combined authoritative total.

After root review, the durable controller was launched at **11:03:52 a.m.
Pacific**, PID 828889. `launch.r01.json` records its exact command and separate
controller authorization. It runs only the index phase, with 30-second
heartbeats and no automatic process restart. Its own status/progress files are
kept in the sibling runtime; the original failed controller remains unchanged.
Both 32 MiB diagnostic and 64 MiB controller/partial-artifact reservations are
included inside the original 40 GiB retention ceiling, rather than granting
additional capacity.

The controller cannot dispatch native extraction or replay, write a complete
index release, change the 51-origin calendar or drop an ensemble member.
Completion means the declared inventory has finished **with quarantine**.
Any further structural discrepancy remains a stop. Collection progress,
qualified numerical paths and source eligibility are reported separately.
The initial live status and preservation result are recorded separately from
the launch receipt; a launch by itself is not a health or completion claim.

The **11:06 a.m. Pacific** health observation confirms both controller and
child alive, a recent heartbeat, 107 new controller attempts with no request
errors, zero uncertainty and one normal in-flight request. Its latest completed
checkpoint records 57,472 visited / 57,471 qualified / one quarantined task,
with 16 complete origin plans reused. These checkpoint and ledger readings have
their own captured timestamps; neither is a final completion receipt.
Combined captured ledger expenditure is 57,501 attempts and 310,437,861 charged
bytes. `health_observation.r01.json` binds the observed ledger prefix and
preservation checks. All 26 protected identities, 16 original plan identities,
the original ledger prefix and the clean article head remain unchanged.
Available space is 88,009,412,608 bytes, above the reserve. No complete index
release exists and no numerical preparation or fit has started.

The source handoff also records a prospective storage-saving investigation:
NOAA's provider mean excludes the control member, so it cannot directly replace
the agreed 31-member weather mean. Mean plus control may offer a consistent
alternative only after participation, field, precision and historical-coverage
qualification. This is a documented next option, without downloads, changed
retention policy or adoption during the present stage.
