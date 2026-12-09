# Historical weather source decision: execution and next steps

The bounded [plan](cfs_source_decision_plan_20261208.md) is implemented. Its
scientific outcome is mixed: **a fixed regional soil definition and sampled
daily construction are supported; complete historical source eligibility is
not yet established**. No source was adopted, full-history acquisition or
calibration launched, model fitted, or article result changed.

This assessment continues workflow main `3e5f123` and preserves article main
`b4a0b1f`. The article's EMOS addition remains authoritative. Earlier source
reports remain immutable snapshots rather than being rewritten to match the
latest interpretation.

## What the investigation established

| Requirement | Current outcome | Evidence and consequence |
|---|---|---|
| Fixed regional soil definition | Supported for bounded investigation | Early native point `(169,762)`, modern `(258,1163)`; same pre-existing nearest soil-supported rule within 25 km. It is a regional covariate, not a complete basin mean. |
| Independent physical context | Four observations completed | USGS elevations: early nearest 187.811 m; northern early alternative 682.884 m; modern 254.656 m; contextual basin centroid 243.256 m. They support a geographic judgment, not an elevation-matching test or a basin mean. |
| Full daily operator at the recommended points | PASS for two sampled dates | Reused and independently replayed the older fixed-point days: January 1, 1993 soil mean 0.307600 and September 30, 2020 mean 0.142150. Existing precipitation bytes and operators were preserved. |
| Sampled native field and time definitions | PASS | Four actual native messages and retained provider documentation agree on PRATE averaging and SOILW 0–0.1 m instantaneous states. Exact old frozen/liquid export lineage remains a separate limitation. |
| 2011 archive and operational dates | Documented and distinguished | Continuation starts January 1, 2011; operational handoff is March 30 at 12 UTC. Neither establishes numerical transition continuity by itself. |
| Historical numerical editions and their publication | UNKNOWN | Collection publication and current parent modification dates are corroboration, not sufficient candidate-bound release evidence. |
| Native LAND/surface HGT | UNKNOWN | Selected-hourly products omit these static fields; the finite full-archive selector attempt did not return complete usable JSON. No static subset was submitted. |
| Rolling recent GEFS history | Five complete days reproduced | 5/821 required days, all 31 members and 1,240 native fields independently decoded. Remaining 816 days are not qualified; uninventoried objects are not demonstrated absent. |
| CFS–GEFS compatibility | UNKNOWN | A wider eligible wet/dry and transition sample is needed before adopting the fixed splice. |
| Complete historical input release | HOLD | A dedicated complete-period source-eligibility assessment must cover every consumed day, study role and information deadline. Four sampled parents cannot satisfy this gate. |

The detailed components are the [spatial assessment](cfs_regional_soil_assessment_20261208.md),
[edition/publication assessment](cfs_historical_edition_assessment_20261208.md)
and [rolling-history assessment](weather_history_bridge_qualification_20261208.md).
The source definitions remain 1993-01-01 as the common start and 23:59 UTC on
each issue day as the information deadline.

## Decisions and justified changes to the previous plan

Retain the early 18.2 km soil-supported point. It is a defensible fixed regional
predictor candidate based on its declared geometry, independently decoded soil
support and physical context. The northern alternative has more approximate
basin overlap but lies farther from the gauge and substantially higher in the
terrain. Overlap alone does not justify replacing the pre-existing rule. A
reasoned regional definition does not claim that one point reproduces a basin,
and missing native LAND/HGT are not silently supplied by USGS terrain values.

The latest upstream daily check used early `(168,761)`, but an older fixed-cell
stage already checked `(169,762)`. The deeper review recovered and freshly
reproduced that earlier proof. Consequently **no repeated download is needed
for those two existing selected-point days**. The mean 0.363675 belongs to the
northern early point and is not transferred to the selected point.

Fix historical GEFS `d−2` 00 UTC with endpoints f54/f60/f66/f72 and arithmetic
physical means across all 31 members as the next *candidate* history rule.
Each historical day uses its own issue. This matches the first-target
representation of the future `T−1` issue rule, without claiming equal errors
at all future leads. The rule is recorded for qualification, not production
adoption. One shared history should serve all origin-specific views; do not
store 51 complete copies or treat increasing leads from one issue as daily
rolling historical forecasts.

The retained September 30, 2020 example illustrates the need for compatibility
work: CFS soil is 0.142150 and rolling GEFS soil is 0.051879. Both daily
arithmetic checks pass, but their different model/spatial supports give a
substantial discrepancy on that date. One day does not identify a stable
adjustment, justify direct concatenation, or establish a source failure.

The 2011 source review resolves product-level temporal meaning without demanding
an original deployed executable or a separate old checksum for every day. A
provider statement covering an identified numerical cohort, processing history
and release bounds can be adequate. The owner's original-edition requirement
remains unchanged; an unverified archive-stability assumption is not adopted.

## Conditional stages correctly left unlaunched

The executable [readiness assessment](../../scripts/cfs_source_readiness.py)
combines explicitly hash-bound reports, checks 148 evidence identities and
separates numerical, geographic, historical edition, publication and coverage
outcomes. Five gates pass; unresolved gates remain UNKNOWN rather than being
converted to successful stages. All three downstream dispositions are HOLD:
new temporal pilot, full-history preparation and complete input release.

Accordingly no new static jobs, additional temporal pilot, full-history
collector or hydrological fit was launched. The prepared nine-target GEFS
pilot remains finite and gated. Static-field inputs and negative tests are
implemented so later actual records can be checked without changing the
candidate definition. Eligibility from this evaluator never launches or adopts
anything automatically.

## Actual capture and transport outcomes

| New source activity | Requests | Observed wire body bytes | Charged body bytes |
|---|---:|---:|---:|
| Official CFS documents | 11 | 847,742 | 847,742 |
| Fixed USGS elevation queries | 4 | 886 | 886 |
| GDEX full-archive selector metadata | 2 | 2,097,152 | 4,194,304 |
| Total bounded source investigation | 17 | 2,945,780 | 5,042,932 |

The first GDEX request returned HTTP 200 with a 2,992,217-byte declaration,
exceeding the original 1 MiB limit; it was refused before body reading. A
prospective 4 MiB amendment preserved its stable URL identity, original attempt
and two-attempt lifetime limit. The second attempt observed 2 MiB on the wire
before a transport failure; its complete 4 MiB reservation remains charged.
The secret-safe boundary released no complete raw response, so the capture
ledger's accepted/retained-body observation counter does not include those
withheld wire bytes. Both counters are preserved; they must not be added twice.
There is no complete metadata cache and no inferred selector. The modern
metadata request was not made after the required early response failed.

The latest GDEX capture preserves all prior accounting: 107 lifetime attempts,
9,469,896 charged bytes, no active requests or reservations, and the closed
THREDDS host with its consumed recovery. Neither an endpoint bypass nor a fresh
ledger was used to obtain another attempt. Independent terrain and document
ledgers remain separate. All numerical weather observations in this stage are
reused retained records, not new weather downloads.

The existing **GEFS forecast** campaign is separate from the rolling-history
inventory. It stopped on a remote connection closure. One explicit continuation
was made only after verifying unchanged frozen sources, settled accounting,
no active controller or service stop, disk reserve and a remaining exact-URL
attempt. The previously failed request succeeded and seven tasks advanced;
a different index request then failed before headers/body. The controller
correctly stopped again. It is now **stopped**, not running or complete.

The frozen transport really disables automatic retries; the exception phrase
“Max retries exceeded” does not establish hidden retries. The ledger has
24,739 attempts, 24,736 completed index tasks of 173,600, seven completed
remaining-origin index sets, zero pending requests, zero uncertain bytes and
no HTTP429. Neither throttling, an unavailable object nor a connection-pooling
defect has been established. No repeated resume loop was introduced. Original
and frozen code, resource ceilings, data receipts and scientific inputs remain
unchanged. See the retained manual decision and prior-status snapshot.

## Ordered next work

1. Recover candidate-bound cohort/release evidence. The [prepared provider
   questions](cfs_provider_evidence_questions_20261208.md) specify products,
   parent names, corrections, dates, water definition and static selectors.
   They have **not been sent**. An authorized provider response or equivalent
   recovered release evidence should update the existing manifest; additional
   generic catalogue browsing cannot by itself close this gate.
2. Qualify GEFS transport separately before another long continuation. Preserve
   the ledger and frozen sources; test stale connections, interrupted bodies
   and lifetime accounting offline. A prospectively frozen diagnostic can use
   at most 20 new index requests with an explicit fresh-session variant, the
   same identities/budgets, and a stop on first error. This diagnostic is a
   next-stage proposal, not an executed or approved new long campaign.
3. Once source gates pass, qualify the fixed-grid 2011 transition and the finite
   seasonal/CFS–GEFS comparison. Use physical/calendar criteria established
   before looking at hydrological scores. Examine wetting/drying, occurrence,
   amounts, definitions and discontinuities. Any adjustment relationship needs
   a sufficiently broad eligible pre-assessment sample and its own stated rule.
4. Only after those decisions, budget and prepare full history with complete
   day-by-day support and source eligibility. The rolling GEFS requirement is
   101,804 native objects; measured remaining source-body cost is approximately
   18.90–27.53 GB, median 19.51 GB. This excludes retained metadata and retries.
   Combine its storage needs with the separate forecast campaign and maintain
   the reserve; do not launch it under the forecast controller's allowance.
5. Release one verified common bundle with origin-specific views and compact
   provenance only after complete-period checks. Parameter selection and all
   model variants follow later, under the separate calibration protocol and
   replacement-fit approval requirement.

## Reproduction and preservation

Runtime evidence is retained outside Git at
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_source_decision_20261208_r01`.
The final combined request binds the spatial r05 report, edition r03 report,
history r03 snapshot, explicit decisions and the original fixed-cell day proof.
The analysis source freeze contains 26 modules. Individual component reports
give exact raw-source replays; combined evaluation verifies the bound outputs
and their nested evidence. Network and DNS access were disabled for the final
combined evaluation and the connected qualification tests.

```sh
python3 /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_source_decision_20261208_r01/final_analysis_sources.r01/cfs_source_readiness.py \
  --request /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_source_decision_20261208_r01/combined_readiness_request.r01.json \
  --output /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_source_decision_20261208_r01/combined_readiness.user_replay.json
```

Use a fresh output name. The original request, raw responses, failed attempts,
scope amendments, source hashes, native replays and test logs remain retained.
Nine initial identities were verified unchanged, including the user-owned
`.gitignore`, article authority/EMOS manifest and previous CFS state, journal and
native/replay reports. Article revision and clean working tree were verified.
User-owned untracked notes and all reference fits were preserved. No secrets
are stored in these repository reports.

Validation completed with **1,565 unique passing tests**, zero failures, errors
or skips: 1,544 connected qualification cases with sockets/DNS disabled, and
21 additional offline readiness cases. The deterministic frozen combined
replay also passed. These tests verify interpretation, arithmetic, accounting
and decisions; they cannot replace missing historical release evidence.
The [machine-readable execution record](cfs_source_decision_execution_20261208.json)
binds both JUnit reports and the final evidence snapshots. Stage retention is
approximately 119 MiB and free space approximately 83.7 GiB, above the stated
30 GiB reserve. Scientific input and article preservation checks passed.
