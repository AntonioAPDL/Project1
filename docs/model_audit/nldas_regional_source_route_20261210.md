# NLDAS regional support and next acquisition decision

Date: December 10, 2026. This extends the preparation work after the working
[Giovanni day interface](nldas_giovanni_interface_pilot_20261210.md). It preserves
all frozen helpers, plans, source records and reference article inputs.

## The NLDAS point conforms to the existing regional rule

The earlier CFS rule selects geometric-nearest precipitation and the nearest
sample-supported soil cell within 25 km of the gauge, fixing the resulting
native cells across time. It defines a regional covariate, not a basin mean.
Applying the same rule on another source's native grid does not require choosing
the CFS cell centre again. Different grids have different native cells.

The [offline conformance producer](../../scripts/qualify_nldas_fixed_regional_rule.py)
enumerated all **103,936** nodes of NASA's documented 224×464 regular grid.
There are 12 nodes within the original 25 km domain. The unique geometric-nearest
node is row 96, column 23, at **37.0625° N, 122.0625° W**, 2.199005342 km from the
original reference gauge. The next-nearest node is 10.405164445 km away.
The coordinate calculation uses the same 6,371.0088 km spherical radius as the
earlier fixed selection. The [NASA README](https://hydro1.gesdisc.eosdis.nasa.gov/data/NLDAS/NLDAS2_README.pdf)
and retained native metadata supply the dimensions, regular spacing and grid
centre convention.

All 98 retained precipitation and 18 retained soil subsets support this node,
including the old January 1993 probe and four complete later diagnostic days.
Therefore the geometric-nearest soil node is itself supported in the samples:
no farther candidate can be the nearest supported node. Missing native subsets
for farther nodes do not prevent that conclusion. There is no need to infer a
static land mask from a soil bitmap or to acquire every farther node.

The actual bound report is
`source_shared_release_20261210_r01/history/nldas_fixed_regional_rule.r01.json`
under the project runtime root. Nine [offline tests](../../tests/python/test_nldas_fixed_regional_rule.py)
passed. They cover the full analytic search, unchanged radius/site/grid,
actual native support, altered source identities and undeclared quantities.
An initial offline write correctly refused the occupied shared packet lock;
after the cloud packet settled, the report was saved once without an HTTP
request. No counters or old clocks were reset.

**Accepted scope:** source-grid conformance of the sampled point to the existing
fixed regional rule, together with the previously established physical quantity
and day operators. A 2.2 km NLDAS node and an 18.2 km early CFS node can satisfy
the same rule. This does not establish uninterrupted support for 30 years,
identical spatial averaging, a basin mean, a historical numerical edition or
forecast skill. Missing later values will be held; the point will not move.

## Historical qualification: proportionate criteria

The provider-supported conversion criterion permits the nominated older hourly
FORA and NOAH prefix to be investigated without recovering obsolete GRIB files.
NASA's reply and README support equality of the corresponding science variables
across the format conversion, with the documented Mosaic exceptions irrelevant
to these two fields. This is positive format evidence.

An adequate historical qualification does **not** require the original converter
executable or a historical checksum for every hour. It can use a provider-backed
statement or release/custody record that identifies the science cohort, its
candidate membership and processing, and an availability bound before the
earliest consuming origin. Source-cohort evidence can cover thousands of days.

The remaining question is precise: **does the consumed 1993–September 25, 2020
science cohort correspond to the edition available by January 23, 2021?**
The present evidence does not affirm that complete correspondence. The provider
explicitly lacks the requested reprocessing provenance. Version 002/2.0 labels
are insufficient to distinguish numerical vintages because the documented
2024 rerun affected both representations. Excluding its 2022–2024 valid period
does not establish the absence of every other change.

The README's July 2020 revision is a document-history observation, not a public
release guarantee for every data file. Retained current CMR records identify
FORA and NOAH 2.0 collection metadata updates on April 11 and June 11, 2021,
respectively; these dates are neither the original publication dates nor a
proof of availability before the first January origin. The approximately
four-day operational cadence is useful context, not a universal historical
maximum delay. None of these distinctions requires demanding impossible proof
against every hypothetical archival event.

For CFS, the 2010/2011 collection publication and sampled pre-2021 parent
modification metadata are useful corroboration. The 2016 NCEI archive request
concerns additional perturbed CFSv2 forecast members, rather than blanket
unchanged editions of the selected-hourly historical PRATE/SOILM1 exports; its
statement about anticipated revisions cannot certify those other inputs.
Current provider-assigned modification records should be evaluated as custody
evidence together with explicit candidate ancestry, rather than rejected solely
for lacking historic hashes. The complete prefix and three stream cohorts
still require the correspondence actually claimed.

These are remaining cohort facts, not a reason to repeat unavailable GRIB
recovery requests. They do not prevent bounded interface and coverage
preparation. NLDAS is now the leading **technical preparation candidate**:
the quantities are clearly defined, the existing spatial rule applies, and the
working time-series service avoids hundreds of thousands of hourly requests.
It has not been adopted as the authoritative historical release.

## January month profile

The owner authorized the preparation work, and the coordinator admitted one
explicit January 2021 interface profile after reviewing the regional-rule
proof and offline tests. This diagnostic month is outside the older-prefix
adoption scope; the experiment neither extends that policy nor changes sources.

The [month adapter](../../scripts/qualify_nldas_giovanni_month.py) reuses the exact
frozen privacy transport and worker through isolated function globals bound to
the new exact tasks, output, comparison and source closure. It never changes
the old module's globals, helper bytes, day plan or earlier request allowance.
The new authority binds both original code and the explicit profile.

| Quantity | Exact UTC range | Expected hourly values | Daily support |
|---|---|---:|---|
| Rainf | January 1, 01:00 to February 1, 00:00 | 744 | 24 hourly amounts per day |
| Soil | January 1, 06:00 to February 1, 00:00 | 739 | 06, 12, 18 and next-day 00 UTC; 124 selected endpoints |

The package permits one private authentication POST and two science GETs,
16/64/64 KiB response-body ceilings, 16 KiB headers each, 360 seconds total,
120 seconds per request, one worker and no redirects/retries/alternate endpoint.
The prospective scientific-body estimate was 32,000 bytes per response; measured
costs are reported below. The retained packet was limited to 512 KiB within the
shared history allocation.

All 56 existing January 1–2 native references are reused: 48 precipitation and
eight soil endpoints. The full month must have the exact UTC calendar, expected
quantity/units/point/resolution, finite nonmissing physical values and all 31
daily partitions. Decimal differences are assessed using the literal reported
precision, retaining the day pilot's conditional rounding interpretation.
The [independent auditor](../../scripts/audit_nldas_giovanni_month.py) imports
no month producer functions and checks every hourly timestamp, all 56 native
comparisons, 62 variable-day partitions and the wire-fragment accounting.

Ten [offline profile tests](../../tests/python/test_nldas_giovanni_month.py)
passed, including original-module preservation, exact counts, missing/duplicate
times, changed point/units, invalid values and a complete synthetic secure
capture followed by independent replay of 1,483 values. The actual pilot was
monitored to its settled disposition, reported below; no full-history or fitting
controller was started by this work.

## Actual month results and immediate recommendation

The January profile completed all **three HTTP requests cleanly**, with zero
uncertain charges. Its independent actual replay returned **PASS** for 1,483
hourly values, all 56 retained native comparisons and 62 variable-day
partitions. There were no missing hourly records or missing required daily
endpoints in this month.

| Request | Charged body bytes | Charged header bytes | Native response retention |
|---|---:|---:|---:|
| Private authentication | 776 | 609 | Intentionally not retained |
| January Rainf | 15,044 | 1,005 | 2,335 gzip bytes |
| January soil | 17,242 | 1,006 | 3,379 gzip bytes |
| Total | 33,062 | 2,620 | 5,714 public native gzip bytes |

Both scientific bodies were below the prospective 32,000-byte estimate. The
January precipitation sum is 200.2335 mm, with nine nonzero days and maximum
79.4454 mm/day. The declared four-endpoint daily soil means range from 0.19405
to 0.324125 as volumetric fraction. These summarize this point/month only and
do not establish basin representativeness or forecast skill.

All retained-reference discrepancies have the same maxima as the one-day
pilot: `1.068115234375e-8` kg/m² for Rainf and `1.52587890625e-6` kg/m² for soil.
They remain `CONSISTENT_WITH_ROUNDING_CONDITIONAL`; neither extraction is
declared bit-identical. Exact source quantity, units, selected point,
resolution, missing-value sentinel and UTC calendars agree with the protocol.

The month packet retains **62,120 bytes**, including its full public gzips,
wire ledger, receipt and independent replays. The receipt has 37,894 bytes and
SHA-256 `b01bd859474824e8993fadca6f667cb116e650200e59b2b06dfd7a6b182c40f8`.
The independent report has 1,114 bytes and SHA-256
`f885055e8a9ea965cb9f8a74111c5118959c078b8574d4913938507c673298f7`.
The separate fixed-regional-rule report has 51,192 bytes and SHA-256
`44dc5fc7e39dcd7ba3cf77d498218c54479b6704a18330a22a215ed2b87de029`.
Prospective plans and authorities are additional preparation bytes outside
those closed-packet totals.

A separate [native-header auditor](../../scripts/audit_nldas_month_native_metadata.py)
also returned **PASS**, independently reparsing both raw CSV headers and checking
DOIs, products, quantities, units, coordinate/resolution, missing sentinel and
exact UTC range against the specified recipe. It then matched those actual
headers to the producer's reported metadata. This supplements the original
frozen numerical auditor without changing its bytes or prior report. Seven
[adversarial metadata tests](../../tests/python/test_nldas_month_native_metadata.py)
passed, including changed identity/units/point/time/sentinel and duplicate-key
refusals. The supplemental actual report has 2,625 bytes and SHA-256
`d62cfa4a7d44b660cec9a7c08a7acb607b5bafabbf874dfdffef113230bcd328`.

**Recommendation:** prioritize NLDAS for subsequent costed technical history
preparation, reusing its accepted source-grid rule, physical definitions and
now-demonstrated monthly interface. There is no reason to wait for unavailable
GRIB recovery or to force a different source's cell centre onto this grid.
The full-prefix proposal should store each native monthly response once,
construct shared physical daily tables and retain compact per-chunk lineage;
it should not repeat the pilot's 56-reference comparison detail in every month.
Measure retained manifests, ledgers and derived tables as well as native gzip
bytes before choosing the full-history allocation. The current root authority
still forbids full-history acquisition and fitting.

One specifically named source-cohort identity/publication question remains, as
described above; additional current-value downloads cannot establish its
historical answer. Resolve it with relevant cohort evidence or a separately
explicit owner decision, preserving the narrower existing policy. The optional
December 1992 precipitation carry-in is also outside the present equivalence
amendment and needs its own declared scope. No source was adopted, and the
article, reference bundles, historical mask records and model fits are unchanged.
