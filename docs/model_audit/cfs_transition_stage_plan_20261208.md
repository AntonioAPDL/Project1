# Historical weather transition qualification

This stage continues the [cohort evidence plan](cfs_cohort_evidence_plan_20261208.md)
and [historical bridge qualification](weather_history_bridge_qualification_20261208.md).
Its baseline is workflow commit `cf8692eb0297e0cf56fe8a861209f23c390de735`.
The owner has authorized implementation of the bounded investigation. The
article, reference fits, model specifications and study-origin roles remain
preserved. Full-history acquisition, calibration and replacement fits are
outside this stage.

## Questions and order

1. Reassess retained source evidence and the response to NCAR ticket
   DATAHELP-6314 against the six variable–period cells. Subdivide cells if
   revisions require it; do not assume each accounting period has one edition.
   A cohort statement must identify the consumed numerical/processing edition,
   coverage and availability before the applicable origin. The common CFS
   prefix requires availability by January 23, 2021, 23:59 UTC. Publication in
   each observation year is unnecessary. A current directory or collection
   publication year alone does not meet this requirement.
2. Prepare and qualify a minimal actual transition extraction. Retain the
   fixed early and modern regional soil definitions; observe native grids and
   stream attributes rather than infer them from an operational date.
3. Reassess soil quantity, land support and terrain evidence. Native LAND/HGT
   and early total-versus-liquid ancestry remain separate questions. Independent
   USGS terrain evidence cannot be relabelled as native model terrain. Missing
   native static fields alone do not invalidate the already reasoned regional
   interpretation; demonstrated physical incompatibility requires reassessment.
4. Prepare the existing finite seasonal/transition diagnostic and independently
   reproduce available overlap values. Run further eligible comparisons only
   after their source and physical prerequisites pass. A small current-edition
   diagnostic may establish numerical behavior, but not historical availability.
5. Issue a bound decision report and conditional full-history handoff. Keep
   unsupported stages on HOLD, with exact evidence needed to advance.

## A bounded exception for structural transition diagnostics

The earlier combined-readiness report holds new temporal jobs pending edition
and publication evidence. Preserve that report. This stage permits a narrower,
prospectively recorded exception: small current-edition native extracts may
answer structural questions while provider evidence is pending. The exception
does not qualify an edition, approve historical comparisons, change a source
recipe or authorize full-history acquisition.

The initial target is eight native messages: PRATE and top-layer soil at each
of the following specified initialization/valid-time pairs.

| Initialization UTC | Valid endpoint UTC | Question |
|---|---|---|
| 2010-12-31 18:00 | 2011-01-01 00:00 | Early collection/year boundary |
| 2011-01-01 00:00 | 2011-01-01 06:00 | January continuation |
| 2011-03-30 06:00 | 2011-03-30 12:00 | Before announced operational handoff |
| 2011-03-30 12:00 | 2011-03-30 18:00 | At announced operational handoff |

The service may export surrounding records. Freeze exact controls, geographic
boxes, maximum returned records, raw-file/body limits and selection predicates
before submission. The diagnostic retains at most sixteen returned messages;
extra or duplicate records prevent an eight-sample qualification and cannot
become an unregistered extension. Validate actual initialization, interval, endpoint,
quantity, level, grid, point support and GRIB identity. Classify announced
operational timing by initialization, not valid time. Neither timing nor a
process identifier alone proves parallel-feed ancestry.

Bind subset outputs to their actual request and export receipts. If they do
not identify an original monthly parent, report original-parent membership as
UNKNOWN; a subset export is not proof of a named monthly parent's contents.

## Transport and resource conditions

Use the existing authenticated GDEX boundary and bounded collector. The latest
closed parent is `cfs_source_decision_20261208_r01/static_metadata_r02`, with
107 lifetime attempts and 9,469,896 conservatively charged body bytes. Preserve
its journal, cumulative package usage, individual attempts and service closures.
The exhausted early full-metadata endpoint is not retried. The NCAR THREDDS
host remains closed after HTTP429. No alternate hostname is used to evade a
closure. Never place credentials in code, Git, reports or terminal output.

Freeze the actual transition manifest and its numerical resource envelope
before network execution. Use sequential submissions, no automatic POST retry,
at most two scheduled status observations per job, bounded native files and
an explicit terminal outcome. Pending jobs retain their identities for a later
status observation; they are never resubmitted merely because processing is
slow. Stop on authentication/service refusal, invalid outputs, body limits or
insufficient shared disk reserve.

Any NCEI follow-up must be a finite attempt to recover a named missing evidence
item, preserve existing host/request histories and use the original archive
route already identified. Generic product pages and numerical agreement alone
cannot close the edition/publication gate. No further provider email is
authorized by this execution; the approved request has already been sent.

The existing GEFS forecast controller continues independently under its original
ledger, one-worker policy, source/index/retention caps and 30 GiB free-space
reserve. Observe its current recovery status, not the preserved failed older
controller status. Do not reset or automatically restart it. Reserve space for
both campaigns before any new acquisition.

## Compatibility analysis and acceptance

Reuse the nine additional targets in the existing finite pilot:
2020-09-25, September 27–29; 2021-02-28, March 1, July 15, December 31; and
2022-01-01. Preserve the five already qualified rolling GEFS days separately.
September 25 remains a CFS pre-splice diagnostic, not a new production splice
date. Its d−2 issue is September 23, 2020, 00 UTC, before the first qualified
GEFS v12 00 UTC issue in the current contract. Do not assume the 31-member
contract applies to that earlier issue or call it qualified paired overlap.
Keep its GEFS version/member definition unresolved rather than silently
changing the date, issue or ensemble size.
Do not select dates, cells or corrections using hydrological assessment scores.

Reproduce retained native daily values with independent decoding and arithmetic.
Future target paths use one T−1 issue; rolling historical target d uses its own
d−2 issue and f54/f60/f66/f72 endpoints. These are not interchangeable. Require
both variables, complete declared members, disjoint precipitation intervals,
correct soil endpoints and retained source identities. Do not interpolate,
replace members or silently alter issues to complete a day.

Describe precipitation occurrence/amount, soil range and wetting/drying,
missingness, geographic support and source transitions. Match soil quantity
definitions before interpreting a difference as bias. Nine examples cannot
establish seasonal equivalence, estimate a defensible correction or demonstrate
forecast skill. Any empirical alignment requires a separate, broader eligible
sample and a specified estimation/evaluation design.

| Result | Disposition |
|---|---|
| Numerical extraction and time contracts pass | Qualify only those observed records and operators. |
| Eligible edition/release evidence covers a variable and period | Qualify that explicit coverage; retain other gaps. |
| Physical quantities or temporal operators conflict | Stop affected interpretation and investigate a documented alternative. |
| Evidence or actual native records are unavailable | Preserve UNKNOWN with the exact unresolved dependency. |
| All applicable source/physical/compatibility prerequisites pass | Prepare a separately costed complete-history acquisition proposal. |

The handoff records one shared historical series with origin-specific views,
not 51 copies. The candidate common history has 10,130 CFS daily targets and
821 rolling GEFS targets. Full rolling history is a separate collector and
budget; the 51 long forecast paths do not supply it. Antecedent lag carry-in
remains a later feature-design requirement.

## Reproducibility and completion

Runtime outputs belong under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_transition_20261208_r01`.
Preserve the baseline of user files, article authority, reference manifest,
prior readiness and source histories. Freeze executed scripts and manifests;
retain immutable receipts and exact byte/SHA-256 identities. Run targeted
offline tests before live requests, independently replay successful native
extracts, and cross-review the final conclusions against observed evidence.

Completion means that every authorized bounded action has an observed outcome
or an explicit unmet prerequisite, and that the next decision can be reviewed
without repeating the investigation. It does not mean declaring source
eligibility or full-history readiness when evidence remains missing.
