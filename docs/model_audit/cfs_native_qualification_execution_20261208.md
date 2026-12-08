# CFS qualification: execution and assessment

Date: 8 December 2026, America/Los_Angeles.
Baseline: `1c776fcd0bf43089c7c3e3324dc1fadee3954ee7`.

The approved [qualification plan](cfs_native_edition_qualification_plan_20261208.md)
has been implemented and investigated to its finite access stops. **CFS remains
physically promising but is not qualified for adoption.** Both historical
catalogues and four concrete variable/subset routes were recovered. The first
native-file indicator request returned HTTP429, closing the service before
numerical extraction. This is an access block, not evidence of missing history
or a comparison showing that CFS performs poorly.

No article, reference fit or existing input bundle was replaced. No
hydrological model fitting, parameter selection or full-history retrieval was
launched. The original-NLDAS requirement is unchanged.

## Progress and health

| Stage | Result | Remaining dependency |
|---|---|---|
| A. Preserve references and specify scope | Complete; separate worktree/runtime and verified reference identities | None for this investigation |
| B. Investigate access and editions | Complete finite investigation; early/modern catalogues and four concrete parents recovered | Numerical editions and publication bounds remain unresolved |
| C. Implement and test processing | Complete offline implementation and regression qualification | Real native records are still needed |
| D. Four native probes | First of four indicator requests attempted; HTTP429; zero complete native fields | Legitimate provider access; remaining three indicators and all four fields unexecuted |
| E. Two UTC days | Zero of two qualified | Native mapping, exact intervals, cells, endpoints and source eligibility |
| F. Wet, winter and transition checks | Not triggered | Complete samples and a specific evidence-based extension |
| G. Source assessment | Complete within available evidence; no forced winner | Numerical comparison cannot be made |
| H. Full-history costing | Requirements documented; numerical cost remains unmeasured | A working, verified small-extraction route |

| Capture measure | Final value |
|---|---:|
| Registered phase tasks / stable request keys | 36 / 35 |
| Physical attempts / distinct attempted keys | 30 / 29 |
| Successful / unsuccessful attempts | 21 / 9 |
| Registered tasks left without outcomes | 6 |
| New observed and charged response bytes | 4,025,150 |
| Package-B requests / native fields / qualified daily rows | 0 / 0 / 0 |
| Active requests / reserved bytes | 0 / 0 |
| Verified retained bodies / frozen execution files | 49 / 38 |
| Current-stage preservation checks / prior reference checks | 9 / 60 |

The nine unsuccessful attempts were three refused redirects, two NCEI read
timeouts, three size/length refusals and one HTTP429. A catalogue's single
cap amendment preserved its stable identity and lifetime attempt count.
Registered tasks are not completed requests. The six without outcomes are two
remaining canonical file-list requests, the modern date-filter request and
three native indicator requests. No retry or background acquisition remains
scheduled.

The response-byte figure measures bodies actually read, including the retained
1 MiB partial catalogue. Headers, refused full-file bodies and prior-stage
spending are not presented as new response bytes. Prior evidence remains
read-only and separately accounted. Retained bodies include verified prior
metadata reused from its original capture, rather than duplicate downloads.

## Findings from the actual sources

| Property | Early CFSR candidate | Modern CFSv2 candidate |
|---|---|---|
| Selected-hourly collection | [d093001](https://gdex.ucar.edu/datasets/d093001/) | [d094001](https://gdex.ucar.edu/datasets/d094001/) |
| Complete target-year catalogue | [1993](https://tds.gdex.ucar.edu/thredds/catalog/files/d093001/1993/catalog.html) | [2020](https://tds.gdex.ucar.edu/thredds/catalog/files/d094001/2020/catalog.html) |
| Exact precipitation parent | `prate.gdas.199301.grb2` | `prate.cdas1.202009.grb2` |
| Exact soil parent | `soilm1.gdas.199301.grb2` | `soilm1.cdas1.202009.grb2` |
| Advertised grid | 576 × 1152 Gaussian | 880 × 1760 Gaussian |
| Soil-layer candidate | Native 0–0.1 m volumetric content | Native 0–0.1 m volumetric content |
| Precipitation representation | Mixed averaging intervals | Mixed averaging intervals |
| Native point/cell, phase and daily construction | Unqualified | Unqualified |
| Numerical edition / historical publication / complete history | UNKNOWN / UNKNOWN / UNKNOWN | UNKNOWN / UNKNOWN / UNKNOWN |

The NCSS forms explicitly name
`Precipitation_rate_surface_Mixed_intervals_Average` and describe a
`discontiguousInterval` time axis. Therefore 24 values cannot simply be
multiplied by one hour and added. Actual interval bounds and initialization
references must establish disjoint coverage; cumulative averages require
integration before differencing. The implementation tests that distinction,
but synthetic tests do not validate the archive's actual series.

The soil forms identify `Volumetric_Soil_Moisture_Content_depth_below_surface_layer`
at 0–0.1 m and a regular point time axis. The native temporal operator remains
unverified; coordinate representation alone does not prove instantaneous GRIB
processing. This avoids a proposed layer-depth
approximation, but the total-water parameter mapping, native cell, land mask,
units and required midnight endpoint still need numerical verification. No
GEFS grid dimensions, process identifiers or ensemble conventions were imposed
on the CFS decoder.

The exact parent files have catalogue modification dates of 4 July 2010 for
the early pair and 2 October 2020 for the modern pair. All precede the earliest
study origin, 23 January 2021. This is useful dated-copy evidence; it does not
by itself establish first publication, unchanged numerical editions or the
applicability of NOAA's earlier GRIB metadata correction. The source register
keeps collection publication, parent modification and numerical-edition
identity separate.

All four service pages advertise HTTPServer, OPeNDAP and NetCDF subset access.
Their complete raw parents range from 166,481,344 to 450,646,361 bytes and were
not downloaded. A working HTML form establishes an advertised service, not a
successful numerical subset. Both original NCEI catalogue requests timed out;
no missing-data conclusion follows.

## Implementation and checks

The implementation adds:

- An immutable-manifest collector with stable transport identities, cumulative
  per-request limits, shared host history, paced workers, bounded bodies,
  exact ranges, parent/version guards and conservative interruption accounting.
- Frozen execution that binds the actual entry point, imported dependency and
  loaded manifest. Cancellation settles accounting and stops execution.
- Offline source discovery and evidence assessment, preserving UNKNOWN results
  where a catalogue or dated copy cannot establish an eligible edition.
- GRIB1/GRIB2 observation and explicit physical crosswalks; Gaussian-grid cell
  selection, masks, native units/depths and temporal bounds are checked rather
  than inherited from the GEFS implementation.
- Daily precipitation integration with an ordered interval-coverage check and
  cumulative-mean handling; soil aggregation requires the four declared UTC
  endpoints and consistent physical identity.
- A fixed-first-record probe builder with exact 16-byte indicators and bounded
  message lengths. It does not scan files, invent indices, infer target dates
  or promote diagnostic records into eligible daily values.
- An offline closeout analyzer that verifies retained bodies, source freezes,
  attempt accounting, planned-but-unexecuted scope and protected references.

The connected qualification passed **641 tests** in 87.96 seconds, with zero
failures, errors or skips and no source changes during execution. This includes
241 new CFS checks and 400 connected existing checks. Final publication checks
added two checkout-portability regressions and one Gaussian-grid fixture,
bringing the distinct passing total to **644**. The changed analyzer's 31 tests
passed; the independent Gaussian fixture also passed. Original sources and
qualification receipts were preserved. The actual sources, test files and
invocations are retained. Results and commands are recorded in the
[machine-readable closeout](cfs_native_qualification_execution_20261208.json).
The native decoder tests use generated GRIB1/GRIB2 fixtures, including known
rate/amount calculations, different grid origins, total/liquid mismatches,
wrong layers/units, bitmap behavior, interval overlap plus an equal-duration
gap, cumulative resets, leap days and missing endpoints. Transport tests cover
cached-range revalidation, declared recovery probes, interrupted reads,
concurrent reservations, conservative settlement and frozen execution.

The two previously qualified GEFS means are reused without a new download.
They remain dry examples and cannot validate positive precipitation conversion
or establish CFS–GEFS agreement. There is no real CFS numerical replay to
report; the analysis replay verifies the retained evidence and resource record.

## Decisions made during execution

The [plan's execution addendum](cfs_native_edition_qualification_plan_20261208.md#19-execution-decisions-and-limits)
records the navigation and first-record amendments. They preserve the overall
10 MB metadata and 64 MB conditional numerical allowances. Exact redirect
Locations were followed only through new registered requests. A bounded date
filter was investigated after a 7.8 MB listing was refused; its constraint
semantics were not established and no empty/partial response was treated as
proof of absence.

After more than ten quiet hours, one explicitly registered lightweight
THREDDS recovery probe succeeded. Later numerical access returned HTTP429 at
18:18 UTC on 8 December (10:18 Pacific). The service was closed again; its
consumed recovery authorization was not reset or bypassed. The remaining
native probes and numerical package were not launched.

Peer review also strengthened future execution: cached responses recheck the
parent total and conditional guards; recovery is bound to its registered
metadata probe; a separately supplied manifest cannot bypass its frozen copy;
and KeyboardInterrupt/SystemExit propagate after settlement. A final publication
check also corrected an overly strict checkout-path comparison: an identical
prior execution record may move between checkouts only when its byte count and
SHA-256 remain identical and every other registry entry still matches. Two
regressions verify that relocation succeeds and altered bytes fail. The new
Gaussian fixture derives latitude independently from Legendre roots and checks
the site's native cell/value using spherical distance. These are synthetic
checks, not real CFS values. Original frozen executions are retained; later
amendments do not rewrite them.

## Reproduction and next work

Runtime artifacts are retained at
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_native_qualification_20261208_r01`.
It contains exact manifests, source captures, immutable execution versions,
source/copy-date and NCSS reviews, scope amendments and test logs. Large or
native numerical artifacts are not added to git.

Recompute the final assessment without network access:

```sh
python3 -B scripts/analyze_cfs_qualification.py \
  --runtime /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_native_qualification_20261208_r01 \
  --prior-execution docs/model_audit/stage1_weather_source_qualification_execution_20261207.json
```

Do not resume the stopped requests as an automatic retry. The next finite
package should establish legitimate documented provider access, either through
the supported NCAR/GDEX subset account or a specifically authorized later
recovery informed by service guidance. Earthdata authorization does not imply
NCAR authorization. No external provider message has been sent in this stage.

Once access works, complete the four native probes, retain actual intervals
and grids, qualify two full UTC days, verify an independent point extraction
and offline numerical replay, and then register only the wet/winter/transition
checks needed by those findings. Historical edition/publication evidence must
be resolved independently. A diagnostic current copy can test a decoder but
cannot silently enter historically eligible study inputs.

Only after those gates pass should a measured proposal cover all 10,130
candidate historical days and their endpoint/lag dependencies. The two samples
cannot establish full-calendar coverage, source continuity or full retrieval
cost. Keep the 51 registered study origins and their chronological roles;
source diagnostics do not become new calibration origins. Later bounded
hydrological checks use 2010-to-cutoff subsets, while full 1993-to-cutoff
replacement fits require their separate named approval.
