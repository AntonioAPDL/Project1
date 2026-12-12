# Prospective acquisition limits for the first origin

December 11 follow-up: see the [historical acquisition readiness supplement](historical_acquisition_readiness_20261211.md). It incorporates completed gauge diagnostics, preserves both inherited NLDAS alternatives and corrects acquired-point scenarios for repeated monthly boundaries. The pilot rows below describe the original prospective snapshot and do not instruct repetition of completed requests. Executed sources, snapshots and their original authorities remain preserved.


The [offline builder](../../scripts/prepare_first_origin_acquisition_envelope.py)
turns the retained [price snapshot](first_qualified_bundle_pricing_20261210.md)
into conditional acquisition policies for January 23, 2021. It does not acquire
data or issue execution permission. All eight components and the real bundle
remain held.

## Component decisions

| Component | Proposed next stage | Limit and interpretation |
|---|---|---|
| NLDAS precipitation and soil prefix | Select one policy after scientific qualification | Preserve the 333-month, 999-attempt proposal; a separate retry alternative is priced below. No repeated month probe. |
| UTC gauge history | Resolve retained quality questions and coverage locally, then qualify a bounded older month if needed | One January 1993 page, at most 10,000 features, one request, 8 MiB body and 16 KiB headers; no retry or automatic pagination. It need not complete that month and cannot establish cadence for all history. |
| Recent GEFS precipitation and soil | Reconcile the existing metadata follow-on and exact cache/request inventory, then consider one seam day if needed | September 26, 2020 from September 24 at 00 UTC, f54/f60/f66/f72, mean/control. Eight HEADs, eight index GETs and sixteen field GETs: 32 attempts, 17 MiB body and 512 KiB headers. No retries. |
| Future GEFS precipitation and soil | Qualify retained support and enumerate missing requests | No repeat pilot; full incremental request/storage limits remain unknown. |
| Historical NWM | Resolve historical reach/version correspondence and enumerate eligible retained history, gaps and necessary requests | No invented complete-history price. |
| Forecast NWM | Qualify correct reach, edition and complete eight-day/seven-member support | No repeat of the three native-header observations. Missing acquisition remains unpriced. |
| Historical GloFAS | Qualify geographic/edition/publication scope and retained chunks | No invented complete-history price. |
| Forecast GloFAS | Qualify retained native support and any necessary provider delivery | No repeat of the existing first-origin native capture; no unqualified reuse credit. |

The gauge pilot has one worker, a 300-second request window and 30-second
cleanup allowance. Its prospective retention/scratch limits are 12/4 MiB.
The optional GEFS pilot has one worker, 1,200 seconds plus 30 seconds cleanup,
256 MiB RSS and 24/4 MiB retention/scratch. These are proposed stopping limits;
they are **not admitted under the existing offline allocation**. Exact URLs,
query parameters, editions, response bounds and native selectors need a fresh
reviewed execution authority before either can run. Reconcile retained material
first; a completed successful request is not repeated to use a new budget.

For GEFS, each field GET has a 1 MiB body cap and each index GET a 128 KiB cap;
all 32 requests have a 16 KiB header cap. Parent HEAD generations/ETags,
index identities, parent sizes and complete GRIB messages must correspond.
Check issue/lead, grid, quantity, soil layer and UTC operators independently.
An oversized field or incompatible support stops the scope; there is no
whole-file fallback. The policy does not imply that every required message
will fit. The 31-member historical quote is not used for this mean/control
route, whose physical-scale mean is `(30*perturbed_mean + control)/31`.

## NLDAS alternatives

These are alternatives, not additive allowances. Neither renews the old
proposal or constitutes permission to retrieve the prefix.

| Policy | Attempt cap | Body cap (bytes) | Header cap (bytes) |
|---|---:|---:|---:|
| Inherited no-retry specification | 999 | 49,102,848 | 16,367,616 |
| One retry per failed scientific request, with separate fresh authentication if needed | 2,331 | 103,661,568 | 38,191,104 |

For `M=333`, there are `2M` scientific requests. The retry alternative reserves
another `2M` scientific attempts and up to `2M` fresh authentication attempts,
in addition to the original `M` authentications: `7M` attempts overall.
Authentication itself has no retry; its failure stops that branch. Successful
fields are reused. Authentication responses have 16 KiB body caps, scientific
responses 64 KiB, and all attempts 16 KiB headers. More redirects, submission,
polling or authentication than the declared inventory permits require review
rather than an implicit allowance.

The proposal reserves scientific bodies, bounded safe headers, an aggregate
8 KiB ledger/metadata allowance per attempted request, 128 KiB derived output
per month, 256 KiB fixed control including 32 KiB closeout, and 256 KiB scratch.
Maximum event count and per-event size are additional constraints, not
permission to exceed the aggregate ledger allowance. A bounded/coalesced
logger must be implemented and tested; the existing fragment logger is not
assumed to fit. Authentication bytes remain charged even when private bodies
and secret headers are discarded. Credentials are not exported as evidence.
Retained file counts, provisional block padding, actual filesystem allocation
and concurrent scratch must pass fresh admission. Compression gives no cap
credit.

## Accounting and reproducibility

The builder reads only small JSON/code identities. It checks the held schema,
eight distinct components, calendar, inherited NLDAS amounts, seven distinct
prior expense groups, uncertainty and unreleased 40 GiB storage obligation.
It verifies the frozen producer and locally imported producer have identical
content, rechecks every consumed identity and counts those repeated reads.
No large ledger, pickle, RDS, GRIB or feature array is opened. The prior expense
snapshot excludes later charges; the separate boundary receipt continues to
account for its two requests and 67,100 total response bytes.

Full-component costs remain `null` where inventory is absent, and whole-bundle
totals remain `null`. Zero recommended repeat-pilot requests do not mean zero
outstanding cost. Cache credits stay zero. Old spent charges, reservations
and expiry clocks remain unchanged. Preparation expiry is December 11 at noon
Pacific; later acquisition needs its own finite window and joint storage
admission rather than extending that clock.

Reproduce the proposal without saving or requesting source data:

```sh
python3 -B scripts/prepare_first_origin_acquisition_envelope.py --pricing /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/source_evidence_resolution_20261210_r01/evidence/nwm_loader_r01/first_bundle_pricing.r01.json
```

The timestamp and canonical source paths are execution-specific. Input/source
hashes, formulas and scoped decisions permit comparison between runs.
Check the new implementation with small fictional metadata:

```sh
python3 -B -m pytest -q -p no:cacheprovider tests/python/test_first_origin_acquisition_envelope.py
```

The final suite passed **38 tests**, covering malformed scope, unknown costs
replaced by zero, changed old limits, duplicate/overlapping ledgers, invalid
uncertainty and tampered producers. It exercises builder/CLI behavior, enforces
socket refusal, checks bounded file access and includes final identity rereads
in the metadata byte count. Existing model/pricing suites were not repeated
because their code is unchanged.
