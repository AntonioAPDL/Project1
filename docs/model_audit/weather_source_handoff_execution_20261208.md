# Weather-source evidence and shared-input handoff: execution

8 December 2026, Pacific time. This implements the
[bounded preparation plan](weather_source_handoff_plan_20261208.md), following
the [transition investigation](cfs_transition_stage_execution_20261208.md).
The bounded investigation is complete. Historical source eligibility, complete
input preparation and actual nine-model qualification are **not complete**.
No model was fitted, source adopted, article result changed or full-history
acquisition launched in this stage.

## Outcomes

| Work | Observed result | Consequence |
|---|---|---|
| Targeted NOAA evidence recovery | Both specified documents recovered; 2 requests and 60,709 response-body bytes | Documentary access complete; neither establishes the consumed historical numerical editions |
| Original archive investigation | Accession 30189 concerns perturbed seasonal/45-day forecasts; C00765 identifies CFSR but does not map the selected NCAR parent editions | Exclude the unrelated accession; pursue the identified original-parent route or a scoped provider answer |
| Source evidence | All six older cohort–variable edition/release cells remain UNKNOWN | The 1993–September 2020 production prefix cannot yet become an authoritative input release |
| Finite comparison preparation | 40 source/day/variable rows, 18 CFS selector contracts and 992 candidate GEFS objects | Contracts are prepared, not acquired or historically qualified |
| Monthly-file availability | Three dates conflict with the selected monthly collection's release cadence at their first mapped origins | Preserve the conflict; do not silently move dates, change study roles or assume another operational feed has the same eligibility |
| Actual model consumption | Existing 153 data/feature-design readbacks are distinguished from genuine nine-model fitting and compact-output qualification | A bounded synthetic actual-driver study is specified as the next algorithm check |
| Shared storage | Current acquisition/storage worksheet lacks measured history, scratch and shared-store caps | Full-history acquisition remains held pending an explicit joint peak allocation |
| Preservation and accounting | Existing 137 attempts retained; the new closed ledger has 139 attempts, 9,549,528 charged and 4,830,936 observed bytes | All prior service closures, request histories and reservations remain binding |

The detailed [source report](weather_source_evidence_handoff_20261208.md),
[comparison eligibility report](weather_pilot_eligibility_20261208.md) and
[input/storage handoff](weather_input_release_handoff_20261208.md) contain the
scientific reasoning and reproducible commands. The machine-readable
[execution assessment](weather_source_handoff_execution_20261208.json) binds
the actual runtime reports and tests rather than converting missing evidence
into passing qualifications.

## Decisions and justified refinements

Two specific NOAA accession/lineage records justified a narrow refinement of
the earlier decision to defer general catalogue pages. The preserved collector
was prospectively amended from 40 to 42 package-A documentary identities;
the exact authorization and two-task manifest are bound. Every other ceiling
remained fixed. Both GETs succeeded without retries, redirects or native-data
requests. No followed link authorized a further request.

The complete bodies narrowed the search results substantially. The 2016 PDF
describes a different forecast family. The CFSR landing record supplies archive
identity and a concrete original-accession route, but its collection date,
current metadata modification and general authenticity statement do not prove
that today's selected NCAR exports equal the editions available at the study
origins. Neither finding warrants weakening the existing original-edition
requirement. A conditional follow-up is retained **unsent**; this stage sends
no provider message.

The earlier six-cell evidence covers the prefix ending September 25, 2020.
Eighteen of twenty CFS comparison-variable rows lie outside that scope.
Selectors covering later dates cannot extend the historical proof. Moreover,
the retained NCAR description places monthly-file publication a few days into
the following month. March 1, 2021; July 15, 2021; and January 1, 2022 therefore
fail that named collection's cadence at March 9, July 22 and January 3,
respectively. This is a collection-specific conflict, not a finding about all
CFS operational feeds. The older production prefix has no same-month conflict
at its January 2021 deadline; its edition/release proof remains independently
unresolved.

Actual transition messages continue to support the sampled numerical time,
layer, unit and fixed-point contracts. Repeating their native decoding would
not resolve a documentary edition question. Likewise, unavailable native LAND
and HGT fields are not made an absolute veto on a reasoned regional proxy.
Exact early total/liquid soil ancestry and empirical comparability with GEFS
remain separate scientific questions. A finite current-edition structural
diagnostic cannot silently become a historical alignment-training sample.

## Implementation and checks

The documentary collector freezes fourteen source modules and its campaign
before execution. Its retained executable sources identify what actually ran.
The subsequent `fork_preserved(..., preserved_policy=...)` extension is a
separately tested prospective capability: it explicitly preserves the closed
ABC42 ledger. Default ABC40 callers retain their existing behavior. No second
live fork or repeated GET was needed to test the extension, and future work
must not return to the older ledger to omit the two new attempts.

The eligibility and input assessors execute offline. The latter reuses the
existing readiness evaluator, binds twelve existing consumer/producer files,
and preserves the 51 origins, their 21/3/23/4 study roles, common 1993 calendar,
UTC deadline and physical-member weather averaging. It records its evidence
roots explicitly. Protected user files reside in the main workspace; evaluating
their older preservation receipt against an isolated worktree would introduce
a false missing-file failure. The final replay uses the actual workspace and
verifies those identities without copying or changing user files.

Normalized arrays, design readbacks and compact-export fixtures do not establish
that every actual inference driver handles source-specific masks correctly.
The prepared next study therefore covers N/AL/exAL × U-T1/M-T0/M-T1, complete-data
parity, ragged and all-missing observations, daily propagation, direct-plus-transfer
states, the M-T0 boundary, NWM day 8/9, seven quantile constituents and actual
fit/forecast/export/reload/scoring. It uses short synthetic histories first.
Later real-data diagnostics remain limited to 2010 through a selected cutoff;
full-history replacement fitting still needs its named approval.

The storage worksheet keeps the 40 GB response-body budget distinct from the
40 GiB forecast-retention cap and 30 GiB free reserve. At its dated snapshot,
83.15 GiB available minus the conservative forecast/reserve allocation leaves
13.15 GiB. The estimated historical response bodies alone span 18.90–27.53 GB;
these are neither retained-volume limits nor acquisition authorization. This
precludes claiming that wholesale concurrent retention fits. Measured compact
retention, more storage or serial scheduling can resolve the allocation; no
existing evidence or fits are deleted here.

## Reproduction and next actions

Runtime evidence is retained under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/weather_source_handoff_20261208_r01`.
The machine-readable report identifies the exact source/pilot/input assessments,
frozen capture, preservation baseline and passing test reports. Its read-only
closeout script disables network access, replays both offline assessments and
checks every inherited request after the recorded path rebinding:

```sh
python3 -B /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/weather_source_handoff_20261208_r01/verify_execution.py \
  --repository /data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/weather_source_handoff_20261208 \
  --output /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/weather_source_handoff_20261208_r01/execution_REPLAY.json
```

Use a fresh output name. It does not rerun documentary acquisition or models.
The live GEFS collector is monitored separately; dated status snapshots do not
qualify complete native forecasts or predict the entire acquisition's finish.

The connected and focused suites passed **440 distinct test cases**, with no
failed, errored or skipped cases in the retained final reports. Repeated cases
are counted once, and the preceding stage's 403 tests are not added. The offline
closeout independently replayed both final assessments, verified 34 explicitly
nested identities and all 15 protected identities, confirmed the article's
unchanged clean commit, and compared all 136 inherited exact-request histories
after their recorded path rebindings. Independent scope/accounting reviews
found no substantive remaining issue; the later-date cadence warning and full
request-record equivalence assertion were added during review.

At **9:07 p.m. Pacific on December 8**, the separate GEFS controller and child
were alive with a 25-second heartbeat age. It had completed **32,640 of 173,600
index tasks**; these are not complete numerical forecast paths. The recorded
progress had zero uncertain bytes. The filesystem had about 83.14 GiB free.
No complete-campaign finish estimate is inferred from index throughput.

Proceed in this order: obtain candidate-bound original-parent edition/release
evidence for the precise variable periods; resolve the conditional finite
quantity/support comparison; measure history/scratch/shared-store retention;
then qualify the actual nine consumers using bounded fixtures. Independent
fixture preparation can proceed while source recovery and the GEFS controller
continue. Source adoption, an authoritative common release, parameter selection
and full-history fits remain downstream decisions, with unknown evidence and
failed collection scenarios retained explicitly.
