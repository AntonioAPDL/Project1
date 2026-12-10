# Independent input qualification: completed preparation and remaining requirements

Date: 9 December 2026, America/Los_Angeles. Baseline main revision:
`4a31a991dce273a00fd995f236dfc0887c4627f5`.

This implements the three independent preparation tasks in the
[reviewed plan](independent_input_qualification_plan_20261209.md). It does not
adopt an input source, select scientific parameters, fit models, replace
reference results or change the manuscript. The full-data fitting approval
requirement remains in force.

## Outcomes

| Part | Actual result | Interpretation and remaining work |
|---|---|---|
| NWM | All 51 origins have eight complete UTC days for seven members: 2,856 member-days | Numerical support established; reach correspondence, original numerical editions and publication evidence remain separate requirements |
| GloFAS | All 51 origins have 28 complete UTC days for 51 members: 72,828 member-days | Numerical support established; spatial representativeness, original editions and publication evidence remain separate requirements |
| Historical hydrological views | All 540,764 rows across 51 views checked against their registered source components; largest difference 3.55 × 10⁻¹⁵ m³/s | Within the existing 10⁻¹⁰ arithmetic proof tolerance; source matching and approved fill exceptions recorded, rather than inferred from origin labels |
| UTC gauge | Full required 10,979-day calendar inventoried; 15 days have retained native probes, 12 satisfy numerical coverage, nine satisfy an unadopted quality-policy candidate | One new bounded request returned HTTP 503; no additional days were accepted. Full UTC history and quality/publication qualification remain incomplete |
| Feature preparation | Optional dependency checks connected to the existing mean-input builder and all nine model mappings | Actual arrays, source identities, masks, information view, carry-in and scaling are bound; no feature family or numerical specification selected |
| Metadata request accounting | Failed-response exposure is conservatively charged; corrected code frozen before any acquisition | Only the zero-request deferred waiter was replaced. Existing collection and terminal audit remain unchanged |

All **102 hydrological source/origin rows remain held for source acceptance**.
The numerical counts above do not certify historical availability. Missing
qualification evidence is distinguished from a demonstrated unavailable source.

## Gauge execution and its finite stop

The bound plan fixed January 1993 and January 2021 before requesting data. It
reused the existing UTC integration and qualifier-policy implementations, with
two permitted GETs, one worker, no retries, 1 MiB body per response / 2 MiB total,
16 KiB headers per response / 32 KiB total, 4 MiB retained output, and an external
180-second execution timeout plus 15-second cleanup allowance. The shared
resource guard reserved this tranche and the existing terminal audit's remaining
worst-case 16 MiB before acquisition. The collector's own cooperative deadline
was also 180 seconds. The final implementation is stricter than the earlier
240-second proposal.

The first exact request returned **HTTP 503 at 23:23 Pacific on 9 December**.
Its headers specified a 1,206-byte HTML body. That body was deliberately not read;
the full 1 MiB remaining response reservation was charged as uncertain exposure.
The ledger records one attempted GET, 416 observed status/header bytes and no
retry. January 2021 was not requested. No new native response or daily value was
accepted. The before/after coverage calendars are byte-identical. The 503 does
not establish that January 1993 observations are absent.

An independent replay verified the ledger settlement, absence of partial
acceptance, unchanged window results and all 10,979 publication/eligibility rows.
A first local launcher had an incorrect consumer-authorization directory and
failed before plan creation, authorization or HTTP. Its original source and
correction receipt are retained; the replacement used the correct sibling path.
No acquisition was restarted after the actual 503.

The next acquisition decision must preserve this exact request and cost ancestry.
An unattempted January 2021 tranche can be proposed separately; the failed 1993
URL remains held unless a finite, explicitly recorded retry decision is made.
Changing a query solely to bypass the failed-request record is not a remedy.

## Hydrological verification

The [51-origin audit](hydrological_51_origin_source_audit_20261209.md) checks
registered forecast/history arrays, declared chronologies, approved historical
fills and the actual hourly versus three-hourly NWM cadences. It binds 498
retained evidence identities and reuses two independently qualified native-proof
cohorts. It neither executes arbitrary pickle objects nor repeats million-row
archive parsing or GRIB decoding. The final report is `hydrological_sources.r04`.

For NWM, the operational reach 17684066 and historical reach 17682474 still need
independent version-specific correspondence evidence. Six early v2.0 origins
retain the four already approved earlier-issued historical fills, with actual
issue dates and lead exceptions. Later v2.1 origins retain their registered
histories. GloFAS chronology and source components are tabulated separately.
A model-version label alone does not establish the original numerical edition.

Two earlier attempted audits refused an unverified staging-manifest assumption
and overly strict floating-point equality before creating a successful output.
Their records are retained. A later successful intermediate report is preserved,
while the final report additionally pins the reused native proofs to identities
in pre-existing tracked release records. Independent review reproduced its
47 targeted tests and final numerical findings.

## Feature checks and compatibility

The [feature guide](feature_preflight_guide_20261209.md) defines the explicit
optional profile. Existing unprofiled preparation signatures, feature arithmetic
and the 31-member route retain their behavior. Profiled views require exact
preceding precipitation carry-in for antecedent recipes; the contemporaneous
precipitation/soil recipe acquires no unnecessary carry-in requirement.

The checks bind actual input values and response masks, upstream source
identities, the permitted information view, all weather eligibility masks,
feature operators, preceding dates/values, training endpoint, and fitted scaling.
Changed derived inputs or removed required receipts fail at the shared mapper.
Each of the nine model routes carries the dependency identity. The deployed assessment's required source inventory now includes the new R
helper: 27 code files. Its existing frozen-consumer equality guard remains
strict. The previous 26-file version is frozen for old-report reproduction.

A separately labelled real-input diagnostic used only the permitted
2010-onward subset: 4,041 historical rows and 28 future rows. It exercised the
boundary with the existing contemporaneous recipe, all source-eligibility masks
false, no scaling, no inference and no source acceptance. This does not qualify
the old gauge clock, historical weather or a full-history release.

## Corrected metadata waiter

Review found that an unsuccessful HTTP response could have bytes buffered before
the existing wrapper observed them. On each nonclean GET outcome, the qualified
controller now charges the unobserved remainder of its 128 KiB response-body
reservation, and unknown header parsing charges the remaining 16 KiB header
reservation. Already observed or uncertain bytes are subtracted, preventing
double counting. Clean response handling is unchanged.

This justified one departure from leaving every deferred executable unchanged.
The original metadata waiter, PID 1035521, was still waiting and had created no
pilot authorization or acquisition directory. Root captured its waiting state,
stopped only that process, rechecked absence of acquisition, and recorded an
immutable zero-request supersession proof. Its old frozen sources, authorization
and heartbeat remain available. The independently reviewed new validator
requires unchanged tasks, caps, absolute deadline, parents, pilot settings,
scientific flags and historical ledger set; only verified append-only live
prefixes may advance.

The new source pair was frozen in `rolling_gefs_metadata/sources.r03/`. Its
new authorization is `deferred_authorization.r03.json`; launch PID **1048988**
uses `watch_r02`. It still waits for both the original terminal numerical audit
and the older index inventory's successful settlement. It launches no metadata
request while waiting. The original GEFS collector, index controller/child and
terminal auditor were not stopped, edited or restarted. This is not an automatic
retry mechanism for a launched acquisition.

At 23:25 Pacific, the unchanged future GEFS collector reported **19/51 complete**,
one held origin and 31 remaining origins. December 25, 2022 remains held after
its already exhausted native request; no further GET was authorized. The
collector's hard bound remains December 10, 18:46:06 Pacific; the terminal
wait/audit bound remains 19:46:06. These are deadlines, not promises of complete
source qualification. Final live observations are in the runtime handoff.

## Validation, provenance and deployment

There are **258 distinct passing Python cases**: 84 gauge/parser/policy cases,
47 hydrological cases, 79 metadata/controller/watcher cases, and 48 assessment
cases. The three connected R suites passed **77 blocks / 413 expectations**,
with zero failures, errors or warnings. These counts do not add the overlapping
standalone metadata suite or previously completed feature-operator tests.

Runtime root:
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01/independent_input_20261209_r01/`.

The immutable plan, code copies, exact test commands/results, execution receipts,
failed-attempt records and independent reviews are linked through
`software_qualification.r01.json` and the final `handoff.r01.json`. Reproduce the
local source audit using the guide's explicit fresh output. The live jobs consume
frozen runtime sources, not mutable repository paths. The new code was committed and merged in PR 36, at main revision
`135089c34560560cfe14437c51cec1dea82e104e`. Post-merge inspection found a necessary
distinction: the running collector consumes its earlier frozen R validator,
whereas the current file adds the optional feature profile. The deployed
27-file assessment request (`mean_release_assessment_request.r04.json`) correctly
refused `actual_consumer_differs_from_bound_current_code`. No successful
current-code release assessment is claimed; its refusal is retained, and no
equality or root guard was relaxed.

A fresh old-code assessment (`mean_release_assessment.r05.json`) verified the
frozen consumer's candidate lineage and remained HOLD. All 26 source identities
match the retained `common_input_qualification_20261209` checkout. Its preservation
qualification is explicitly blocked because that proof requires the actual MAIN
root. Separately, the deployed MAIN readiness check (`deployed_readiness.r01.json`)
re-read the actual protected originals and qualified their 50-object preservation
snapshot. Its process exits 2 because the requested source-preparation stage
remains incomplete; this is an expected readiness HOLD, not a failed preservation
check. The separately bound `deployed_preparation_readback.r01.json` records exact
identity of the entire old and deployed unprofiled preparation outputs on the
4,041-history-row / 28-future-row subset. The four converter API functions have
identical formals and bodies. Adding the optional profile retains exactly the
same numerical features, observations and calendar, and the receipt revalidates.
All input/code identities are unchanged before and after. These checks are
limited to the named APIs and sample; they do not relabel the new file as the
collector's executed validator. The deployed 27-file source closure is also
frozen separately from the old 26-file closure.

The final handoff binds these three assessment outcomes separately, the deployed
readback, exact six user-file preservation results, unchanged manuscript and
protected-original results. A future consumer using the new preparation source
will need its own explicit frozen-source authorization; this stage does not
replace the running consumer.

## Next work, in order

1. Let the unchanged GEFS collector and existing index inventory reach their
   recorded terminal conditions; retain partial/held outcomes and exact failed
   request history. Let the already prepared offline terminal auditor evaluate
   actual numerical output before calling it accepted.
2. Use the corrected deferred watcher for its finite HEAD/index metadata pilot
   and, only if that passes, the remaining inventory. This gathers current archive
   availability and cost evidence, not original publication editions or native
   historical data.
3. Prepare the next bounded gauge request decision from the 503 receipt and
   remaining calendar. Resolve qualifier-policy impact and publication evidence
   before adopting a UTC response history.
4. Resolve the separately documented weather/hydrological source-edition,
   publication, spatial and temporal qualifications. Prepare a finite full-history
   acquisition/storage plan only after these decisions.
5. When an accepted common source release exists, require its explicit feature
   profile and shared masks for all nine model routes, then settle the separate
   calibration protocol. Full-data replacement fits require the owner's named
   approval and have not been launched here.
