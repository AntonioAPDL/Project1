# Eligibility of the finite CFS–GEFS weather comparison

8 December 2026. This stage prepares a source-specific eligibility matrix and
unlaunched native request contracts. It makes no external request, fits no
model, changes no article result and adopts no source. The result is **HOLD**.

The crucial distinction is between advertised product coverage, successful
numerical extraction, and historically eligible numerical editions. The
retained modern selectors advertise both variables through December 2026 and
cover all required endpoints for the nine proposed dates. That permits
preparing exact controls; it does not prove which original editions were
available before the study cutoffs.

## Scope of the existing six historical cells

The six CFS cohort-variable cells concern the proposed common prefix
**1993-01-01 through 2020-09-25**, including the following midnight dependency.
They remain UNKNOWN for numerical edition and release bounds. Even if those
six cells were later qualified, their scope would not automatically extend to
the later CFS fields proposed as diagnostic comparators.

Nine of the ten comparison dates below fall after that prefix. This includes
the already extracted September 30 example and all five 2021–2022 dates.
They need evidence identifying their own candidate numerical editions,
covered variables/periods, revisions and publication bounds. A general modern
collection name, advertised endpoint range or successful 2011 transition
extraction cannot supply those missing bounds.

| Comparison date | First applicable study origin | Origin role | CFS older-prefix scope | GEFS common 31-member contract |
|---|---|---|---|---|
| 2020-09-25 | 2021-01-23 | Calibration | Within the requested, still unresolved prefix | UNKNOWN: d−2 issue is 2020-09-23 00 UTC |
| 2020-09-27 | 2021-01-23 | Calibration | Outside | Candidate |
| 2020-09-28 | 2021-01-23 | Calibration | Outside | Candidate |
| 2020-09-29 | 2021-01-23 | Calibration | Outside | Candidate |
| 2021-02-28 | 2021-03-09 | Calibration | Outside | Candidate |
| 2021-03-01 | 2021-03-09 | Calibration | Outside | Candidate |
| 2021-07-15 | 2021-07-22 | Calibration | Outside | Candidate |
| 2021-12-31 | 2022-01-03 | Separation | Outside | Candidate |
| 2022-01-01 | 2022-01-03 | Separation | Outside | Candidate |
| 2020-09-30, already extracted | 2021-01-23 | Calibration | Outside | Existing numerical day reproduced |

The first applicable origin is the earliest registered study origin on or
after the target date. Its information deadline is **23:59 UTC on that
origin**. This date mapping does not establish that the candidate data edition
was published by then. It also does not convert technical comparison dates
into additional hydrological calibration origins. In particular, the two
year-end dates first fall under a separation origin and must not become a
bias-correction sample merely because their values can be downloaded now.

There is a more specific availability conflict for **March 1, July 15 and
January 1**. Their first applicable origins—March 9, July 22 and January 3—fall
within the same month as the target. The bound NCAR description states that
the selected-hourly files are grouped monthly and are unavailable until a few
days into the subsequent month. Accordingly, use of this **named monthly
collection at those first origins fails its documented cadence**. Six CFS
source-variable rows record that conflict. Their overall original-edition
eligibility remains UNKNOWN; this is not a claim that every CFS feed was
unavailable. The page points to a separate complete six-hourly collection for
current-month data, which would need its own edition and publication evidence.

A labelled current-edition numerical diagnostic is different from a model
training input available at the historical origin. Neither later acquisition
nor changing to a later comparison origin silently resolves that distinction.
Any later-origin remapping must explicitly retain the intended study roles.
December 31 to January 3 is already in the following month, so it has no
same-month conflict but still lacks an accepted release upper bound.

This cadence issue does **not** affect the proposed production CFS prefix:
its latest target is September 25, 2020, and its earliest study origin is
January 23, 2021. Its original numerical editions and actual release bounds
remain unresolved for the separate reasons documented in the six-cell audit.

September 25 is retained as the previously specified CFS-only pre-splice
diagnostic. Its d−2 GEFS issue precedes the existing recipe's first qualified
GEFSv12 00 UTC issue, September 24. No 31-member request is generated for it.
This is an unqualified version/member contract, not a claim that NOAA lacks
every forecast for that date. Investigating an older-version forecast would
require a separately specified product and member inventory.

## Prepared finite contracts and physical definitions

The executable handoff contains **40 source/day/variable rows**: ten dates,
two sources and precipitation/soil separately. Each row records collection,
planned initialization times, first applicable origin and role, information
deadline, advertised coverage, numerical evidence, edition/publication state
and missing requirements.

For the nine new CFS dates, **18 exact native selector contracts** are prepared.
The actual retained provider JSON rows, row digests, parameter, level, grid and
six-hour product definitions are independently revalidated. All four required
valid endpoints—including the next midnight—must lie within the advertised
coverage. Controls preserve native GRIB output and the fixed modern point
`(258,1163)`; no interpolation, regridding or alternative-cell search is added.

Precipitation requires four disjoint six-hour average rates, integrated across
the UTC day. Soil requires four instantaneous 0–0.1 m right endpoints. Native
initialization/reference times and valid endpoints remain separate. The
declared six-hour product implies prospective reference times at 00, 06, 12
and 18 UTC and valid endpoints at 06, 12, 18 and next-day 00 UTC. The returned
headers must establish those relationships. Monthly parent membership cannot
be inferred from a filename or copied from another month.

For the eight remaining new GEFS candidate dates, the manifest contains
**992 object contracts**: eight d−2 00 UTC issues × 31 members × four endpoints
at f54/f60/f66/f72. They would provide 1,984 selected precipitation/soil fields.
Amounts are summed within member; soil endpoints are averaged within member;
then both predictors use arithmetic means of all 31 members on their physical
scales. Existing inventory, exact ranges, timestamps and native members must
be qualified before use. A planned URL is not an existence or publication
claim.

The prior native evidence is reused without repeating expensive decoding for
this date/scope-only change. Its immutable report, executed source identities
and numerical proof bindings are verified. The existing September 30 day
passes the recorded numerical operator checks, while source eligibility and
total-versus-liquid soil comparability remain UNKNOWN. The one observed soil
difference is descriptive; neither it nor the proposed finite technical
sample establishes seasonal bias, equivalence or an empirical correction.

## Reuse, resources and launch dependencies

The immutable rolling-history snapshot still requires **821 GEFS daily
issues**, with five complete native days qualified and 816 remaining in that
snapshot. The separate future campaign prepares **51 study-origin paths**.
Later leads from one future issue cannot replace a rolling sequence of d−2
issues. New immutable receipts may eventually add reusable objects, but this
handoff neither reads nor hashes a changing controller status or lifetime
ledger as fixed scientific evidence.

The existing finite proposal is retained: one worker, at most 384 MiB of GEFS
source-response data and 32 MiB of CFS source-response data, 1 GiB retained,
and a 30 GiB free-space reserve. These are proposed stop limits, not a launch
authorization or a guarantee that every request will fit. The older full
rolling-history estimate, approximately 19.51 GB at the measured median, is
kept separate and is not a new budget. A combined resource check must account
for the active future campaign's remaining storage obligations.

Before any new acquisition:

1. Identify the applicable numerical editions and publication bounds for each
   comparator period/variable, or record a separately authorized diagnostic-only
   exception that leaves historical eligibility UNKNOWN. The older six cells
   cannot substitute for the later comparator evidence.
2. Settle the intended soil quantity and fixed spatial interpretation; retain
   explicit unresolved total/liquid ancestry rather than infer it from a
   parameter label or native bitmap.
3. Register exact requests and prospective response reservations against the
   preserved service, attempt, retention and free-space history. HTTP 429 and
   exhausted exact-request histories remain binding. No automatic subset POST
   retry or global/whole-parent fallback is introduced.
4. Validate actual parent, reference/valid times, intervals, layer, point,
   members and complete daily support after any acquisition. Missing support
   does not authorize member, date, issue or cell substitution.
5. Keep the finite technical sample separate from choosing a source correction,
   estimating seasonal bias, fitting models or releasing authoritative inputs.

## Reproduction

The implementation is
[`weather_pilot_eligibility.py`](../../scripts/weather_pilot_eligibility.py),
with meaningful date, scope, selector and stale-evidence rejection checks in
[`test_weather_pilot_eligibility.py`](../../tests/python/test_weather_pilot_eligibility.py).
It accepts only six explicit hash-bound evidence references; manual PASS,
replacement dates and mutable-controller parameters are rejected.

Actual request and report:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/
  weather_source_handoff_20261208_r01/pilot_eligibility/
    request.r01.json
    assessment.r02.json
```

```sh
python3 scripts/weather_pilot_eligibility.py \
  --request /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/weather_source_handoff_20261208_r01/pilot_eligibility/request.r01.json \
  --output /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/weather_source_handoff_20261208_r01/pilot_eligibility/assessment.REPLAY.json
python3 -m pytest -q tests/python/test_weather_pilot_eligibility.py
```

Choose a fresh output filename. The final r02 handoff adds a primary-anchor-bound
monthly-cadence diagnosis to the preserved initial r01 result. It contains
18 metadata-covered CFS contracts, eight candidate GEFS days and launch
disposition HOLD. Its 21 focused tests pass. It makes zero network requests and
starts no fits.
