# Calibration preparation: next-stage execution

Date: 7 December 2026, America/Los_Angeles.

Follow-up: the [historical-input qualification record](historical_input_qualification_execution_20261207.md)
contains the later source-access investigation, improved NWM documentation,
approved UTC gauge feasibility checks and recent-history inference requirements.
The counts and receipts below describe this preceding stage.

This continues the [direct-plus-transfer implementation](direct_regression_transfer_execution.md)
and [calibration study plan](calibration_validation_plan.md). The current work
qualifies inputs and compact forecast records before selecting settings or
fitting models. The article, reference fits and released 51 input bundles
remain unchanged. The accompanying [evidence index](source_readiness_next_stage_20261207.json)
records the dated captures, checks and remaining gates.

## Completed work and remaining decisions

| Stage | Current evidence | Next requirement |
|---|---|---|
| Direct regression plus transfer | Opt-in implementation across all nine variants; earlier bounded theory/implementation checks retained | Numerical priors and discounts remain unselected |
| Existing input preparation | All 51 manifest identities checked; 18 sample CSV identities and 31-member means independently checked | Prepared files do not establish historical publication availability |
| GEFS issue timing | Dated NWS production notice and three independent local timestamp checks identify delayed extended-range members | Qualify the accepted previous-day issue candidate, retaining the agreed study deadline |
| Previous-day feasibility | All 20,832 required archive entries present across three origins; native sample and separate-date contract checked | Complete all-origin native extraction and historical publication qualification before replacement input release |
| Long historical weather | GEFS reforecast access gaps and NLDAS physical definitions, revisions and access routes documented | Establish one eligible 1993-start historical recipe, its recent dates and compatibility with GEFS |
| Historical discharge and gauge | Existing matching and source identities preserved | Qualify daily intervals, original availability and recent endpoints independently |
| Compact forecast records | New exports distinguish saved summaries from plotting support and promote actual direct-model identity | Qualify the complete fit-to-compact producer separately before expensive runs |
| Settings and calibration | Chronological design, candidate families and compact scoring already specified | Agree finite settings, approximation method, scoring/tie rules and budget after inputs are fixed |
| Full-history pilots and refits | No runs launched by this stage | Explicit approval of named cases and resource limits; reference replacement remains a separate decision |

## GEFS timing decision and its implementation boundary

The NWS [GEFSv12 implementation notice, Sections E-2 and E-3](https://www.weather.gov/media/notification/pdf2/scn20-75gefs_v12_changes.pdf)
states that the extended 00 UTC run is produced in four groups, with leads
390–840 hours generated up to 21 hours after the 384-hour products. Local
records for the three sample origins have next-day timestamps for members
0 and 25–30 at leads 390–696. Archive ingestion and original dissemination
are distinct, but initialization alone cannot qualify these full paths by
23:59 UTC on the same day. The first affected study target is T+16.

The user subsequently agreed to **develop and qualify the previous day's
00 UTC GEFS issue**. This keeps the study decision at T 23:59 UTC, all 31
members, and the target intervals T+1 through T+28. It does not select a new
historical weather source, authorize fitting or approve replacing released
inputs before qualification is complete.

For this candidate, weather initialization is T-1, separately from the
hydrological study origin T. The first target requires native endpoints
54, 60, 66 and 72 hours; the last requires 702, 708, 714 and 720 hours. Each
member therefore requires 112 six-hour endpoints. A complete origin requires
3,472 native files containing both weather variables, their indexes, 868
member-days and 28 arithmetic means. The older same-day contract ends at
696 hours and remains unchanged. Renaming an older run's origin would give
incorrect lead identities.

The initial metadata probe inspected members 0, 25 and 30 at lead 720:

| Study origin | Weather initialization | Latest retained timestamp among six sampled objects/indexes | Before T 23:59 UTC? |
|---|---|---|---|
| 2021-01-23 | 2021-01-22 00 UTC | 2021-01-23 02:22:23 UTC | Yes |
| 2021-06-07 | 2021-06-06 00 UTC | 2021-06-07 02:24:37 UTC | Yes |
| 2021-10-20 | 2021-10-19 00 UTC | 2021-10-20 02:25:10 UTC | Yes |

Every listing returned exactly the requested GRIB and index keys and was
untruncated. A subsequent full inventory checked **6,944 required files/indexes
per origin**, across all 31 members and 112 endpoints: all 20,832 entries were
present, with no retained timestamps after the corresponding deadline. This
checks complete required archive coverage for those three origins, not native
values for every endpoint or original first dissemination. A 12-task native
probe checked both fields at leads 54 and 720 for members 0 and 25 at each
origin. A fresh bounded repeat independently decoded surface/layer metadata
and retained all 24 selected GRIB messages. All sampled numerical values were
identical to the first probe. Sparse native probes do not produce a qualified all-member mean or
an eligible historical soil recipe. Detailed candidate qualification is recorded separately in the
[prior-cycle report](gefs_prior_cycle_qualification_20261207.md).

## Historical weather: what the access investigation establishes

The [archive review](weather_archive_access_update_20261207.md) distinguishes
public GEFS reforecasts for 2000–2019 from the authors' full 1989–2019 archive
on NOAA HPSS. Public access and eligible editions for 1993–1999 remain
unestablished. A nonempty `2020/` directory containing a 2010 initialization
does not fill the calendar-2020 gap. No source is selected merely because it
comes from the same institution.

NLDAS remains a candidate for the long history, with FORA total precipitation
and NOAH total 0–10 cm soil water. NASA documents a 2012 precipitation-method
change and reprocessing of August 2022–March 2024. Current access does not
recover the original late-2022 editions. Its old aggregate data service now
returns **HTTP 410**, with a retirement notice; entering credentials would not
restore that service. Current public collection discovery instead identifies
FORA `C2033151148-GES_DISC` and NOAH `C2069246977-GES_DISC`, version `2.0`.
Exact eligible granules, hourly point access and any recent-history bridge
remain unqualified.

The [local inventory](source_qualification_local_inventory_20261207.md) initially
identified a NWM v2.1 documentation gap for June/October histories. The later
[discharge source audit](historical_discharge_clock_qualification_20261207.md)
locates October 19 public-access instructions before the October origin and an
actual streamflow object timestamped in May 2021. The latter does not prove
June public access or unchanged editions. Replacing weather alone would not
resolve gauge and discharge publication or interval questions.

## Reproducibility and bounded retrieval

The versioned [metadata capture script](../../scripts/capture_historical_source_metadata.py)
reads a named specification and creates a fresh immutable directory. It retains
the exact specification and script, UTC request times, response headers,
bounded bodies and SHA-256 identities. Redirects are not followed. Diagnostic
HTTP error documents remain unresolved evidence rather than successful sources.
Partial reads are charged; when a transport failure does not expose the bytes
consumed, the entire permitted read allowance is conservatively charged.

The first capture hit a deliberate 1 MiB document bound. It was preserved, and
a fresh capture with a 3 MiB per-document bound retained the full primary
manuscript. This is a documented retrieval adjustment, not evidence that the
archive was unavailable. Old and new script versions remain beside their
receipts; later code changes do not replace those captures.

Reproduce the metadata requests from the repository root, using a new directory
for each specification:

```sh
python3 -B scripts/capture_historical_source_metadata.py --specification config/historical_source_metadata_20261207.json --output-root NEW_DOCUMENT_CAPTURE
python3 -B scripts/capture_historical_source_metadata.py --specification config/historical_source_prior_cycle_probe_20261207.json --output-root NEW_CYCLE_CAPTURE
python3 -B scripts/capture_historical_source_metadata.py --specification config/historical_source_nldas_access_probe_20261207.json --output-root NEW_ACCESS_CAPTURE
python3 -B scripts/capture_historical_source_metadata.py --specification config/historical_source_nldas_discovery_20261207.json --output-root NEW_COLLECTION_CAPTURE
python3 -m pytest -q tests/python/test_historical_source_metadata_capture.py
```

Exit status 2 reports unresolved requests, such as a retired endpoint; inspect
the retained receipt rather than treating it as a failed model fit. A current
HTTP date, object modification time or collection revision date is never
automatically converted into historical publication approval.

The independent [compact-output report](compact_capability_update_20261207.md)
records 342 passing synthetic assertions and its reproduction command.
New records use schema v2; v1 records remain immutable and readable against
their declared source identities. Saved endpoint summaries do not claim a
qualified parameter-plot reader. All nine finalizers bind actual direct-model
identity, while conflicting requested and actual specifications are rejected.
This does not change fitted values or qualify a full production campaign.

The final Python check ran **75 passing tests**: 16 for bounded metadata
capture and 59 for the previous-day weather contract, aggregation, native
layers, retention and transfer guards. Known direct-HTTP response bodies
totalled **20,070,562 bytes**, including repeated captures/probes and the
reviewer's reported supplemental reads, below the 100,000,000-byte ceiling.
This count excludes HTTP/TLS overhead and separate browser-tool transfers.

## Order of the following work

1. Finish the accepted previous-day GEFS qualification, preserving initialization,
   study-origin and target-date identities separately. A bounded native sample
   checks extraction only; all-origin preparation needs complete coverage and
   an explicit measured transfer/storage budget.
2. Present the historical weather recipe and recent-history rule with concrete
   eligible dates, physical definitions, source revisions and unresolved
   assumptions. Resolve source access and discharge/gauge timing in parallel.
   Keep available gauge history rather than truncate everything to soil latency.
3. Implement an agreed versioned input release and qualify direct/transfer
   features and unavailable-date transitions across all nine variants. The
   current input reader deliberately accepts the original historical source
   IDs; it must not be bypassed by relabelling a new source.
4. Agree lambda/features, discount profiles, initial and covariance priors,
   direct-coefficient prior scales, and the scale/skewness approximation. The
   structured factor's synthetic-only guard remains in force. Candidate values
   in the older plan remain proposals, including epsilon 365; it is not a
   literal year of observed innovations.
5. Qualify the complete compact producer, freeze candidate IDs and numerical
   eligibility/scoring rules, and request approval for named timing pilots.
   Measured costs then determine the calibration and assessment budgets.
6. Run only the approved chronological campaign, freeze selection before
   assessment, and review replacement of article results separately.

There is no fitting completion ETA at this stage: the history recipe,
production route, numerical settings and authorized pilot costs are not yet
fixed. Source preparation progress is reported independently of model-run
progress.
