# Shared historical acquisition calendar and conservative cost inventory

Subsequent work: the [monthly integration execution](nldas_monthly_campaign_execution_20261211.md) reuses this calendar and the later no-retry storage envelope. It qualifies software with fictional data only. The dated proposal and actual inventory below remain preserved; no full native history or accepted release is implied.

This is a pure offline implementation of the next shared-history preparation
step. It reads the actual [source-aware diagnostic view](scoped_source_evidence_view_20261210.md),
retains the existing source requirements, and prepares calendars, store layout
and cost proposals. It launches no acquisition, creates no accepted input
manifest, supplies no missing value and fits no model.

## NLDAS prefix and hourly support

The compact inventory enumerates **333 monthly chunks**, January 1993 through
the September 25, 2020 target. They contain **10,130 unique daily targets**.
Actual product/quantity IDs remain NLDAS_FORA0125_H.2.0 / Rainf and
NLDAS_NOAH0125_H.2.0 / SoilM_0_10cm. No CFS identifiers are substituted.

For a month with D target days, the precipitation request covers first-day
01 UTC through the midnight after the final target, inclusive: **24D hourly
amounts**. The soil profile request covers first-day 06 UTC through that same
closing midnight: **24D−5 hourly snapshots**, of which **4D endpoints** are
selected by the agreed 06/12/18/next-00 daily operator. Unused hourly soil
snapshots are not extra daily observations.

| Chunk example | Daily targets | Rain hourly values | Soil hourly profile | Selected soil endpoints | Closing support |
|---|---:|---:|---:|---:|---|
| January 1993 | 31 | 744 | 739 | 124 | February 1, 00 UTC |
| February 1996 | 29 | 696 | 691 | 116 | March 1, 00 UTC |
| September 2020 prefix | 25 | 600 | 595 | 100 | September 26, 00 UTC |

Across the complete prefix, these give 243,120 precipitation values, 241,455
hourly soil-profile values and 40,520 selected soil endpoints. Closing support
does not extend the adopted target period. December 4–31, 1992 antecedent
precipitation is recorded separately as an unqualified potential carry-in,
never silently supplied or set to zero. Additional lag requirements depend on
the eventual statistical input specification.

## Prospective source-response envelope

The proposal conservatively permits a fresh authentication request for every
month; authentication reuse is not guaranteed. Each month has two scientific
time-series requests. Proposed response-body caps are 16 KiB for authentication
and 64 KiB per scientific response; each response has a separate 16 KiB header
cap.

| Cost type | Proposed upper bound |
|---|---:|
| Authentication requests | 333 |
| Scientific requests | 666 |
| Total attempts, one per declared request | 999 |
| Response-body wire allowance | 49,102,848 bytes |
| HTTP-header allowance | 16,367,616 bytes |

These are proposal bounds, not a promise that the whole historical service
will succeed or source eligibility will pass. They exclude retries, additional
authentication after failure, new metadata investigations, gauge history,
GEFS history, hydrological-source recovery, CFS alternatives and carry-in.
Private authentication bodies are counted but credentials/tokens are not
retained. Native retention, final output size and temporary peak disk remain
explicitly unpriced rather than being treated as zero. **Fresh full-history
resource and acquisition authority is required before launch.**

## Shared stores and origin views

Store each physical monthly table and its native evidence once per actual
source, quantity and accepted numerical cohort. Source/cohort changes create
new immutable chunks rather than overwriting earlier values. The 51 origin
manifests then reference qualified chunk hashes, native UTC support, quality
masks, information deadlines and the spatial rule. Do not duplicate the whole
historical table for every model or cutoff.

The inventory supplies 51 scope-only manifest drafts, with common history start
1993-01-01, each origin's calendar end, 28 target days and the required NWM/GloFAS
horizons. These are not accepted physical manifests. For **one statistical input
specification**, 51 origins times nine model variants gives **459 no-fit input
mappings**. The 15 source-evidence profiles are not another multiplier, and the
inventory launches neither mappings nor fits.

## Rolling GEFS history

| Scope | Daily issue/target pairs | Mean/control parents before verified reuse | Selected PPT/soil fields |
|---|---:|---:|---:|
| First origin, January 23, 2021 | 120 | 960 | 1,920 |
| All origins through December 25, 2022 | 821 | 6,568 | 13,136 |

Each day d uses its own d−2 00 UTC issue, endpoints 06/12/18/next-00, and leads
54/60/66/72. Source-body/header costs for this expansion remain unpriced. The
calendar identifies 50 potentially reusable first-target days from the already
completed future candidates. **No cost credit is taken** until exact issue,
native parent hashes, quantities, point definitions and support are verified.
The older full-member index visits and the nine-parent metadata sample are
different scopes; neither is counted as completed history.

## Implementation and retained artifact

`scripts/inventory_shared_history_acquisition.py` writes one compact artifact:
`qualified_input_preparation_20261210_r01/release/shared_history_acquisition_inventory.r01.json`.
Its column-indexed monthly and origin rows avoid 333 duplicate source-reference
lists. Shared diagnostic references are retained once. Leap-month, final-seam,
carry-in, source-ID, profile-count and cost checks are offline and reproducible.

The actual inventory was written successfully at **95,398 bytes**, below the
256 KiB report limit. **11 offline tests passed**. Materialization made zero
network requests and did not change source acceptance or launch any history
collector, input mapping or model fit.
