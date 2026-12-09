# Mean and control campaign preparation, 9 December 2026

This offline preparation keeps the future forecast experiment and rolling historical covariates separate. It does not adopt the candidate predictor representation, authorize requests, alter the original collector, or fit models. The executable is `scripts/prepare_weather_mean_campaign.py`; its 16 focused tests passed in `preflight/tests.r01.xml`.

## Frozen request calendar

Each parent supplies the exact surface precipitation and 0–0.1 m soil-water fields. Provider mean and control are separate source paths. A task is identified by its full public source key, issue cycle and lead; scientific consumers are recorded separately. A historical target does not acquire a fictitious study origin from a cache directory name.

| Scope | Source rule | Parent/index tasks | Native fields |
|---|---|---:|---:|
| 51 future origins | Previous-day 00 UTC, f054 through f720 every six hours | 11,424 | 22,848 |
| 821 historical days, 26 September 2020–25 December 2022 | Target minus two days, 00 UTC, f054/060/066/072 | 6,568 | 13,136 |
| Shared exact source keys | 50 future issues also serve a historical target | −400 | −800 |
| Deduplicated union | Exact source key, retaining both consumer references | **17,592** | **35,184** |

Before cache reuse, this is 52,776 first-pass index and field GETs, or 105,552 attempts at the existing maximum of two per exact request. These are finite request counts, not measured body costs. They exclude metadata listings for the 771 rolling-only issues. A separate, exact metadata request manifest is required before those requests. The 10,130-day earlier CFS prefix is outside this GEFS request manifest and resource proposal.

The proposed order is a complete January reference, complete October 2021 and December 2022 structural origins, the remaining 48 future origins in six chronological waves of eight, and only then historical targets in 28 monthly waves. Each wave must finish index qualification and exact selected-range costing before any native launch. Historical source, soil-definition, publication and predictor-representation decisions remain separate requirements.

## Dated measurement and evidence

The exclusive, mode-444 snapshot is:

`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/weather_inputs_completion_20261209_r01/preflight/preparation.r01.json`

It is 18,277,365 bytes, SHA-256 `39d88d195034d11bcc0139b7eb378e967f759c02bacf961afeb1be9583d17e26`, and covers 21:37:56–21:38:04 UTC (13:37:56–13:38:04 Pacific). It binds the retained 51-origin catalogue, all inventory and raw XML identities, exact source tasks, verified cache evidence and closed accounting receipts. Continuing controller and directory scans are dated observations, not immutable descriptions of later progress.

| Observation at snapshot | Result |
|---|---:|
| Future parents with retained parent and index metadata | 11,424 |
| Rolling-only parents without retained metadata | 6,168 |
| Cached indexes verified against metadata, headers, payload hashes and exact ranges | 2,469 |
| Selected native bytes known for those indexes only | 479,451,895 B |
| Cached native fields verified as retained HTTP evidence | 284 |
| Corresponding native bytes | 27,021,136 B |
| Cache errors observed | 0 |
| Closed candidate attempts, counting copied ledger prefix once | 178 |
| Closed charged source body, including January's 88 index requests | 6,445,143 B |
| Uncertain charged body | 0 B |
| Old candidate plus January retained logical bytes | 14,459,723 B |
| Allocated inode bytes for those roots | 17,637,376 B |
| Minimum measured user-available filesystem space | 87,666,069,504 B |

The original candidate's 108,740-byte ledger is an exact prefix of January's ledger, even though the files have different paths. It contributes once. Closed descendant receipts are not blindly summed. This also handles multiple closed descendants by subtracting their identical closed prefixes; unclosed accounting cannot serve as a receipt. Cached HTTP evidence establishes retention and range identity, and does not replace typed native decoding or scientific qualification.

The ongoing original partial index controller was running with a fresh heartbeat, 67,072 visited tasks, 67,071 qualified tasks, one exact quarantine and 18 completed origins. Its reported 67,081 attempts and 360,483,541 charged bytes already include the five closed diagnostic attempts and 10,076,160 diagnostic bytes. They must not be added again. The candidate's closed spend is separate from the original running worker; no offset was injected into that worker. Its native and complete-release flags remain false.

## Conservative future resources

The existing `weather_input_release_handoff.joint_storage` worksheet retains the full original 40 GiB forecast allocation and 30 GiB free-space reserve. The original controller's diagnostic and partial-runtime bounds already sit inside its 40 GiB allocation. We do not subtract current allocation from that reserve or treat the original source-body budget as a retention budget.

The proposed cumulative candidate bounds are 8 GiB source body, 4 GiB aggregate retained candidate data including the existing candidate and January continuation, 256 MiB peak preparation scratch and 64 MiB shared tables/metadata. One worker and two attempts per exact request remain the policy. These are planning ceilings, not empirical cost estimates or automatic allowances. Their conservative total including the original allocation and free reserve is 79,792,439,296 bytes, leaving 7,873,630,208 bytes at this dated snapshot. The earlier 18.90–27.53 GB estimate concerned individual-member rolling GEFS requests; it does not estimate the new two-path representation or CFS history.

Index failures can charge the unchanged 128 KiB request bound even when a typical successful index is much smaller. Native failures charge the exact selected range bound. A native wave must therefore fit the cumulative body cap after closed prior spend plus twice its exact selected native bytes, as well as actual aggregate retention, bounded temporary files, scratch and the joint free-space requirement. No broad estimate from a few origins authorizes the remaining campaign.

January's separate finite continuation retains its reviewed cumulative 64 MiB source-body, 24 MiB index-body, 128 MiB old-plus-January retention and 618 lifetime attempts. It inherits the old 90 attempts and 5,978,908 bytes once; its 88 new index requests and 176 native fields have a maximum of 528 new attempts. Preparation does not widen those limits.

## Tests and remaining gates

The tests cover exact calendar deduplication, source issue timing, complete consumer coverage, copied and branching closed ledger ancestry, pending and uncertain charges, cache directory identity, absent metadata, modified requests/objects/headers/index issues, truncated parent bounds, corrupt native cache without duplicate index totals, and the one-byte joint-space boundary. Fake fixtures make no network requests. The unchanged existing Budget, Storage and transport remain the acquisition architecture.

All output readiness and authorization flags are false. Future execution needs a frozen finite manifest and root review. Native work additionally needs complete index costing, proof of the representation decision and feature checks, and explicit bound authorization. Rolling history needs its outstanding source and metadata qualifications; it does not inherit authority from a future-only launch. If actual costs or retained-space projections do not fit, stop the wave and propose an explicit revised scope or capacity decision. Do not delete old evidence or silently renew a budget.

## Future-only collector prepared for separate review

`scripts/collect_gefs_mean_future.py` implements only the 11,424 future parent tasks and 22,848 native fields. Its default command prints a plan and makes no network request. `prepare` requires a closed, complete January native ledger and strict conditional January analysis; it copies that ledger as the new lifetime prefix, freezes all executed local Python dependencies, and binds the catalogue and all source ancestry. The existing Budget, Storage, exact-task transport, typed decoder and aggregation functions remain the acquisition and numerical mechanisms.

The future collector has cumulative 8 GiB source-body and 2 GiB index-body caps. Its finite attempt ceiling is 68,634 (90 plus twice the 34,272 future index/field requests before cache reuse); inherited attempts remain in the ledger and each exact request still has its original maximum of two lifetime attempts. The complete inherited January requests belong to these same future source keys, so this ceiling is conservative rather than a fresh allowance. No historical request can enter its exact transport task list.

Future files have an incremental 4 GiB minus 192 MiB retained cap. The reserved 192 MiB covers the existing candidate plus January (128 MiB) and ancillary stage records (64 MiB); actual aggregate retention is checked at origin and wave boundaries. Request paths use the existing incremental Storage accounting and check actual free space without repeatedly scanning the growing cache. The joint check retains the full original 40 GiB allocation, 30 GiB reserve, 4 GiB candidate allocation, 256 MiB scratch and 64 MiB shared allowance. These conservative allocations are distinct from measured source-body costs.

Each future wave first checks the small retained index caches and reserves twice 128 KiB per actual missing index against both cumulative source-body and index-body caps. Cached indexes incur no new body reservation. It rechecks the exact cached evidence before reuse; missing or modified evidence stops instead of quietly becoming a newly downloaded request. This gate never inspects large native payloads. The collector then verifies all exact indexes, persists a closed index plan and its ledger identity, and rehashes/recomputes all selected ranges. Native work proceeds only when twice the exact selected native bytes fits the remaining cumulative source-body cap and retained-space guard. Existing caches are reused only after receipt, request, archive metadata, header, payload hash and exact-range verification. A copied small response receipt points to the preserved external payload; large bodies are not duplicated or external caches modified. Damaged evidence stops the collector instead of causing a network fallback.

Every native field is decoded with its explicit mean/control role, count 30, source, cell, layer, lead and interval requirements. The collector writes per-parent checks, full native provenance and 28 daily physical mean/control summaries per origin. Without individual-member reference fields, its discrepancy envelope is conditional: if `|M−A| ≤ E + alpha*A` under the frozen decoded-member, nonnegative, normal-range float32 and mean-quantization scenario, then `A ≤ (M+E)/(1−alpha)` and the shared-control discrepancy envelope is `30/31 * (E+alpha*M)/(1−alpha)`. Exact rational arithmetic and outward rounding propagate four endpoint envelopes through daily sums or averages. This is neither an observed parity test nor forecast uncertainty. Actual historical producer arithmetic and all-member participation remain unproven.

Execution requires root-bound representation and actual complete-feature proofs. The accepted scope must be future candidate preparation, with source adoption and fitting false; feature evidence must retain practical equivalence as undecided and source qualification false. A finite root authorization binds these proofs, the manifest, frozen executable, limits and prelaunch ledger. No worker or controller automatically restarts: exclusive start markers, process locks, immutable completion receipts, a 15-second supervisor heartbeat and fail-closed child termination make interruptions visible. Explicit recovery would require a reviewed continuation that preserves the same accounting lineage; the script has no automatic resume command.

Before any future launch, the combined preparation/collector tests passed **37 tests** (`preflight/future_and_preflight_tests.r03.xml`), including 21 collector-specific tests. The collector tests exercise fake 200/206 responses through the actual qualified transport and Budget, external cache linking without body copying, corrupt-cache refusal, replay refusal before HTTP, exact-range refusal, closed ancestor replay, two interrupted native attempts and durable uncertain charges, helper-chain source mutation, cumulative body and storage boundaries, exact feature/representation proof binding, conditional-bound algebra, complete daily aggregation, origin manifest/producer/provenance bindings and exclusive worker-start protection. Additional index-gate checks cover one-byte cumulative source/index boundaries, zero body charge for cached indexes, missing or changed evidence after the pre-wave snapshot, and refusal without inspecting native caches. No actual acquisition or model fit is performed by these tests. Root review and execution receipts must document any subsequent launch separately.

## Independent complete January review

After the full January analysis closed, a separate offline arithmetic and lineage review passed all 224 endpoint and 56 daily checks. The review independently constructs the rational float32 accumulation coefficient and native quantization allowance, recomputes the signed differences from the 6,944-row decoded-member reference export, verifies shared-control cancellation and tight outward rounding, checks the four-endpoint sum/mean and January 24–February 20 scope, and rehashes all 224 retained mean messages. It does not repeat the expensive native decoder for all reference messages; the upstream decoder replay remains a separate proof.

The immutable review receipt is `preflight/full_jan_independent_review.r01.json`, 1,032 bytes, SHA-256 `5c4aa2a84f9ec0666ee4e74b1870abe67c31e5e01552fbe72ed7056fd06d4070`. Its reproducible source is `preflight/review_full_jan.py`. The complete issue uses 643,799,383 original individual-member native bytes versus 42,410,414 mean-plus-control native bytes, a measured **93.41248%** reduction for this one issue and the native bodies alone. This does not estimate other issues, total retained overhead, or model-fitting speed. All 224 strict endpoint comparisons and 56 daily comparisons pass under the recorded conditional arithmetic assumptions; actual historical algorithm, all-member participation, all-origin native coverage and source adoption remain unproven.

## One-shot monitoring and offline conversion

The repository entry `scripts/monitor_gefs_mean_future.py` is mirrored exactly as the immutable runtime `future_launch_once.r02.py`, SHA-256 `25c72468482e2153b8cf22be0e2b88587c70fdc6f4398b93b1fa5c7c2b9e78d9`. The earlier runtime-only controller/replay wrapper remains preserved as `future_launch_once.py`; it is not replaced or launched by preparation. The new wrapper defaults to an offline plan. Root authorization separately binds its exact source, frozen collector, manifest, existing scientific authorization, interpreter, converter, R reader/dependencies, repository mirror and Rscript path.

The wrapper invokes the collector controller once. Only a successful closed 51-origin candidate receipt permits one complete offline replay, which must report 22,848 checked fields, zero requests/fits and an unchanged acquisition ledger. Only that success permits the 51 typed-weather conversions, each in a new `shared_mean_weather/future_summaries/origin=DATE` directory. The converter receipt must retain 28 daily rows, 448 native references, exact completion/manifest/daily/native/catalogue/source identities and all source, fitting and historical qualification flags as false. This prepares a typed deterministic predictor candidate; it does not establish practical or predictive equivalence or authorize source adoption.

The wrapper retains separate durable phase status, receipts and child logs. On an error or termination it stops the whole child process group; it never automatically restarts or resumes. Conversion stops at its first failure and preserves the already completed receipt identities. Converter logs are capped at 64 KiB each; controller/replay logs at 1 MiB each. Before conversion, it reserves 16 MiB of typed summaries plus 51 converter-log bounds and 1 MiB of ancillary receipts. It checks the 64 MiB ancillary allocation and conservative joint free-space requirement before and after each origin. These postprocessing bounds do not renew any source-body or request allowance.

Nine fake-child tests passed in `preflight/monitor_tests.r02.xml`. They cover success with exactly one controller/replay, failed-controller no-replay/no-restart behavior, source authorization mismatch, whole-process-group termination, conversion failure with preserved partial results, source-lineage and unqualified-flag requirements, all-51 conversion dispatch, first-error stopping and exact ancillary/free-space boundaries. No real child collector, converter, HTTP request or fit is executed by these tests. The actual R converter has its separate qualification proof; launch and final completion are recorded by root authorization and runtime receipts.

## Authorized launch and initial live verification

Root launched the future-only bounded candidate campaign at **22:08:58 UTC (14:08:58 Pacific)** on December 9. `future_launch_receipt.r01.json` binds the interpreter, wrapper, root authorization and PID 904903. The source manifest is `future_mean/manifest.json`, 3,936,813 bytes, SHA-256 `bfdda347afd4c995fd2127135a038dc2ed957cd003c444abd3e7cd571c1a5208`; the frozen collector remains SHA-256 `9eda43d326566e76d0ea071e87025fc576f44b9d3e2966a935d57b0a6dd26f54`. No scientific collector or monitor source changed after preparation.

Independent live verification at 22:09:38 UTC found fresh outer/controller heartbeats, live supervisor and worker, zero errors and no restarts. The first January wave completed all 224 parent checks, 448 typed native fields and 28 daily means entirely from preserved caches. Its cumulative ledger remained at the inherited **354 attempts and 23,033,053 bytes**, confirming zero new January requests and no renewed allowance. The next October/December structural wave had completed 15 fresh index requests, with 369 cumulative attempts, 23,111,802 charged bytes and zero uncertain bytes. These are initial observations, not a claim that the remaining 50 origins or the final offline replay/conversions have completed.

User-available space was 87,576,907,776 bytes against the conservative 79,792,439,296-byte joint requirement. The original partial index controller independently remained running with 18 completed origins, 68,992 visited tasks and one exact quarantine; its reported charges already include its original diagnostic offsets. This launch authorizes future deterministic predictor preparation only. Historical source qualification, practical or predictive equivalence, source adoption, fitting and the broader calibration launch remain separate gates.
