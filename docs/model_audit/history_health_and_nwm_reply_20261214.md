# Historical inputs: completion review, NWM reply and next steps

Observed **December 14, 2026, 12:34 PST**. This supersedes the overnight
completion estimates. The [machine-readable review](history_health_and_nwm_reply_20261214.json)
and [read-only reproduction](history_health_and_nwm_reply_20261214_reproduce.py)
retain the exact evidence paths and numerical diagnostics. This review launches
no collection, adopts no source, changes no observations and starts no fitting.

## Current health

| Component | Completed | Remaining | Interpretation |
|---|---:|---:|---|
| Missing NLDAS precipitation/soil prefix | 331/331 months | 0 | Complete and independently replayed; two previously retained boundary months are additional reuse |
| GEFS preparation | Existing collection complete | 0 scheduled collection units | 821 recent-history days and 1,428 forecast cases; the previously held historical-day overlay remains a separate decision |
| Missing USGS gauge history | 167/335 query windows | 168 windows | Stopped after HTTP 429; no automatic restart |
| Closed batches independently verified | 251/251 | Remaining collection requires new closeouts | 250 successful captures and one correctly recorded failed batch; PASS does not mean complete collection |
| Shared origin views | 51/51 provisional views | 51 scientific bundle decisions | Weather is complete; gauge history and hydrological correspondence remain incomplete |
| Collector and monitor | Both closed | No active job | Waiting alone makes no further progress |
| Calibration / model refits | 0 started | Not launched | Current article and reference results unchanged |

The NLDAS controller completed its work at **01:31:34 PST**. Its independent
final review passed at **01:33:05 PST**, explicitly reporting
`collection_complete=false`. Both processes exited; they did not crash or
silently continue retrying.

The USGS request for **January 2007** returned HTTP 429 at **01:08:01 PST**,
with `Retry-After: 519` seconds. February 2007 was not attempted in that batch.
Thus, the residual is one failed request to repeat deliberately plus 167 windows
never attempted. These can be represented as 84 two-window batches. The old
cooldown has elapsed, but no successor is running. The failed response retains
a conservative **4 MiB uncertain body charge**, not a captured 4 MiB scientific
object. Successful requests, the failed intent and all prior costs are preserved.

Candidate artifacts occupy approximately **47.8 MiB**, with approximately
**21.6 MiB** in the separate control tree. Home has approximately **32.57 GiB
free**, above the campaign's applicable reserve. Storage did not cause this stop.
No new data-filesystem collection or reserve relaxation is proposed.

## What the retained outputs establish

The compact shared tables contain **10,951 weather dates**, continuously from
January 1, 1993 through December 25, 2022: **10,130 NLDAS prefix dates** through
September 25, 2020 and **821 recent GEFS history dates**. All 51 views have zero
missing weather history dates. Physical precipitation spans **0–155.654 mm/day**
and soil water **0.047–0.33275 m³/m³**. Exact table identities, duplicate checks,
nonnegative finite values and every stored physical-to-log(1+x) relation passed.
Adjacent captured gauge boundary records have no conflicts. The two CSVs occupy
924,566 bytes together; native data remain shared by reference.

These checks establish numerical preparation and calendar coverage. They do not
establish weather forecast calibration, comparative skill, historical publication
availability, or complete hydrological model-input acceptance.

The gauge table contains **5,873 queried dates**, of which **5,601** currently
satisfy the strict numerical daily-average rule and **272** do not. It also lacks
5,106 calendar dates because the residual windows have not been collected.
Those two conditions must remain distinct. The 272 include the eight previously
known incomplete recent dates and 264 newly examined older dates.

Native inspection changes the interpretation of the apparent long 1998 gaps:
many days have regular 15-minute observations offset by five or ten minutes
from midnight. They are not all days without observations. Overlapping causes
are **177 missing start-midnight endpoints**, **177 missing end-midnight
endpoints**, **17 days with an internal gap exceeding one hour**, and **51 days
with no points**. Counts overlap and must not be added.

A read-only feasibility calculation used existing neighboring observations to
ask whether linear interpolation at UTC midnight, with bracketing observations
no more than one hour apart and all internal gaps at most one hour, could give
a numerically complete integral. **160 of the 272 dates pass that diagnostic**;
112 still fail. Of those 160, 151 occur in 1998. This is not a quality-approved
repair, an adopted operator, or evidence that the remaining archive will have
only these gaps. No interpolation, imputation, date removal or saved-value
change was performed. Native approval and qualifier eligibility remain separate.

## Cosgrove's reply

Brian Cosgrove replied at **12:11:41 PST on December 14** in the
[existing NWM inquiry thread](https://mail.google.com/mail/u/?authuser=jaguir26%40ucsc.edu#all/1a2762ef01b64f63).
He identifies these dates as the dates operational output began flowing publicly:

| NWM operational version | Public operational start | Registered origins expected by calendar |
|---|---|---:|
| v2.0 | June 19, 2019 | 6 |
| v2.1 | April 20, 2021 | 32 |
| v2.2 | June 28, 2022 | 13 |

The origin counts are our calendar calculation, not his verification of every
archived file. Retain per-file native version checks. He explains that v2.2
was a machine/compiler transition with the model unchanged. This supports
distinguishing operational output editions from a changed hydrological model;
it does not prove byte-identical results, unchanged reach metadata, or complete
retrospective compatibility.

He also distinguishes the v3.0 retrospective, with observation-based AORC
forcing and no stream-gauge assimilation, from real-time operations. His scope
there is v3.0; do not extend that statement to every earlier retrospective
without its own evidence. Operational release dates do not establish the
publication dates of multi-decade retrospective archives or every product's
within-day availability.

He has included **Arezoo RafieeiNasab at NCAR** to address questions 1–3:
historical reach association, authoritative link/gauge rows and applicability
across operational/retrospective editions. Those questions remain unresolved.
In particular, his reply does not select between features **17682474** and
**17684066** for USGS **11160500**. No later reply from Arezoo was found in the
targeted check. No acknowledgement or follow-up email was sent by this review.

## Recommended next work

1. **Prepare a finite, paced gauge successor.** Enumerate exactly the 168
   unfinished windows from saved evidence. Reference all 167 successful windows;
   preserve the failed January 2007 directory and its uncertain charge. Permit
   one deliberate successor attempt for that month, with new receipts, rather
   than overwriting a claimed batch. Account for the additional attempt: the
   original 1,328-slot allocation has only 167 unspent slots, while completion
   now needs 168 attempts. Keep the original campaign costs, shared storage
   obligations and remaining lifetime visible; do not reset them implicitly.
   No NLDAS or GEFS redownload is needed.
2. **Respect the provider's actual quota.** Capture sanitized `Retry-After`,
   `X-RateLimit-Limit` and `X-RateLimit-Remaining` response fields. Use a single
   request stream, a finite schedule and a conservative pace that follows the
   observed allowance. Stop again on a new unexplained failure; do not rotate
   hosts/accounts to avoid limits. A privately configured USGS API key is an
   optional way to obtain a higher legitimate allowance, not a prerequisite
   to all remaining work. The [official USGS instructions](https://api.waterdata.usgs.gov/docs/ogcapi/keys/)
   document higher keyed allowances and quota headers; their example numbers
   are not a measured allowance for this run. Keep a key out of logged URLs.
   Before launch, check finite successor scope, pacing, refusal after expiry,
   existing-data reuse and independent closeout with small offline checks.
3. **Finish collection and replay the union.** Verify every new native series,
   metadata, unit, timestamp, pagination status, daily quadrature and saved
   log(1+x) value. Rebuild a new shared catalog from old and successor records.
   Check complete query coverage, duplicate equivalence, boundary consistency
   and cumulative spending. Do not count the old correctly recorded HOLD as a
   successful acquisition or alter its history. Publish completion only when
   all 335 gauge windows are represented by successful candidate captures.
4. **Set a defensible gauge observation rule.** Review off-midnight cadence
   separately from missing measurements. If bounded boundary interpolation is
   adopted, require genuine bracketing on both sides, no extrapolation, the
   fixed one-hour maximum and preserved native flags. Verify an independent
   integration calculation and exact agreement on days already having actual
   midnight endpoints. Reassess all dates after collection, rather than merely
   accepting the 160-date diagnostic. Preserve genuine missing days. Confirm
   that every model handles missing observations while retaining daily state
   evolution; dropping dates would change the time scale. A different averaging
   rule or missing-observation likelihood requires explicit documentation and
   small controlled checks before fitting.
5. **Complete source matching and release review.** Add Cosgrove's operational
   dates as scoped evidence, preserving the unresolved reach questions for
   Arezoo. Check native versions for all origins, retrospective/forecast reach
   identity, forcing/assimilation differences and the NLDAS–GEFS transition.
   Resolve the held GEFS historical-day choice, gauge eligibility and historical
   edition/publication assumptions explicitly. Provider evidence can be added
   later, but cannot automatically certify unrelated source criteria. Continue
   independent local checks while replies are pending.
6. **Freeze the common inputs before calibration.** Produce one immutable
   physical/log(1+x) release with all 51 views, lineage, missingness/quality
   masks, source versions, transformation order and reproducible model mappings.
   Only then finalize the calibration specification and request the separately
   required approval for replacement full-data fits. No such fit is included
   in this health check.

**ETA:** there is no active collection ETA because no job is running. As a
planning scenario, 168 windows at one request every one to two minutes need
**2 h 48 min–5 h 36 min**, plus verification and closeout. If a qualified
successor started at **13:00 PST today**, a provisional finish would be roughly
**16:00–19:15 PST**, subject to the actual quota, provider responses and no new
data-format obstacles. This is not a promised launch, a measured resumed rate,
or an ETA for final scientific bundle acceptance. The obsolete overnight ETA
must not be reused.

Reproduce this snapshot analysis without network or model execution:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B docs/model_audit/history_health_and_nwm_reply_20261214_reproduce.py
```

The script checks retained table identities and recomputes native missingness
and boundary feasibility. Its 251-batch snapshot is deliberately fixed to this
campaign closeout. It does not retrieve email; the email interpretation above
comes from a separate full-body read through connected Gmail. No new tests are
required for documentation alone; the successful read-only analysis is recorded
in the JSON. Collector changes and launches remain future implementation.
