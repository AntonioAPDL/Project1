# Approved Gaussian persistence screen: execution and monitoring

**Completion — December 18, 2026.** All 17 approved additional fits finished, joining the original reused case for
**18/18 numerically qualified cases**. The controller exited normally at
02:30:31 EST (Boston). No fit remains active, queued, failed or held. The
[completed review](completed_gaussian_screen_20261218.md) records the subsequent
saved-output closeout, descriptive findings and finite next decisions. The
original execution plan below and frozen launch checkout remain preserved.

December 17, 2026, Boston date. The owner instructed implementation immediately
after the [exact 17-fit proposal](gaussian_screen_handoff_20261217.md) and its
approval boundary were presented. The [separate approval](../../config/gaussian_screen_approval_20261217.json)
records the instruction and its narrow interpretation. This authorizes those
17 additional Gaussian N-M-T1 fits, with one completed result reused. It does not
authorize scoring, AL/exAL fits, wider candidate grids, assessment or publication
replacement. The original non-executable proposal and first-job approval remain unchanged.

## Final audit and execution choices

| Area | Action and reason |
|---|---|
| Allocation | Six specified 2021 calibration origins × lambda .95/.97/.99. Reuse January 23 / .97 exactly; launch the other 17 once. |
| Scientific settings | Inherit the complete first-job template. Retain P0 precipitation/soil, 1993 history, direct regression and transfer, conditional residual IQR .5, near-static discounts, c=1, epsilon=365 and the same forecast convention. No unreported retuning. |
| Numerical settings | Retain minimum 50/maximum 500 and all native/extra-update checks. The minimum-20 option remains outside this batch, allowing exact first-case reuse. |
| Source bindings | Bind each origin's actual NWM history/forecast and selected GloFAS history/forecast, plus shared gauge/weather and release chain. Each origin has 15 direct references. Accepted source assumptions remain in force. |
| Information mask | Require gauge targets strictly before origin T; retain common quality masks. Do not assert every permitted gauge day is observed. |
| Reused code | Extract the existing execution body after its first-job approval check. Both entry points use the same native fitter, numerical checks, forecast generator and compact replay. No native statistical file changes. |
| Approval separation | A new batch validator checks the exact 17-case register, each complete inherited case, source/code references and fit claim. It does not fabricate single-job approvals or bypass the old controller. |
| Metadata | New records retain structured scientific settings separately from execution authorization. Qualified records use `converged` plus `diagnostics_qualified`; failures remain held. The original record uses its explicit numerical-review handoff. |
| Resources | Four local single-thread workers, each with 8 GiB address space, eight-hour wall ceiling and 64 MiB retention; 1,280 MiB aggregate retention and 20 GiB free-space reserve. Initial checks require four CPU affinity slots and 32 GiB available memory. |
| Failures | Stop dispatch after any numerical hold or case-controller failure; unaffected in-flight cases may finish. Disk/aggregate-retention failures terminate active work. No automatic retry or restart. |
| Persistence | Detached batch/case controllers continue after chat disconnection. A proposal-bound atomic batch claim and per-fit claims prevent duplicates. A failed controller cannot be reported as healthy running work. |
| Timing | At the first case's cost, about 10.2 serial hours or three hours in five four-worker waves. The initial 3–5-hour estimate is conditional; update it from actual throughput. Resource ceilings are not ETAs. |

The first-case native/model/consumer bytes remain identical to the inherited
template. The proposal's two producer references are in a preserved earlier
worktree. Execution permits relocating those producer paths only after checking
both original files and exact current byte/hash equality. It does not relax
scientific settings or source identity to accommodate a different path.

Each worker loads the origin once, constructs the actual state registry within
the fit, and performs exactly one native fit. Covariance checks, final state
refresh, warning checks and extra undamped-update residuals determine numerical
eligibility. Saved forecasts must reproduce exactly from the small replay.
No complete fitted workspace or historical draw cube is saved. Qualification
does not establish posterior approximation accuracy or predictive skill.

## Implementation and verification

`scripts/gaussian_screen.py` validates approval, binds case manifests, dispatches
at most four workers, supervises resources and writes live/final status. It has
no scoring or broader-grid path. `R/calibration/gaussian_screen_job.R` checks the
batch and exact case against the immutable proposal and calls the shared
execution body. `scripts/run_gaussian_screen_case.R` supplies the isolated worker
and error reporting. The shared extraction in `first_gaussian_job.R` retains its
original one-job approval guard and default output semantics.

**96 new R assertions, 13 existing first-job assertions, six new Python tests and
five existing first-job Python tests passed.** They cover all 17 scopes, all three
native lambda settings, actual Python-written manifests read by R, input hashes,
duplicate prevention, expanded-approval refusal, stale-controller reporting,
finite completion and stopping dispatch after a held case. Simulated dispatch
starts no model workers. Native statistical tests are reused because those files
are unchanged. Earlier selection and compact-forecast checks remain applicable.

## Live authority and reproducible commands

The [execution pointer](../../config/current_gaussian_screen_execution.json)
binds the exact approval, launch manifest and runtime. Read live counts and
case phases from that runtime; the pointer records the launch, not a permanently
current job count.

```sh
python3 -B scripts/gaussian_screen.py status --runtime /absolute/batch/runtime
python3 -B -m unittest discover -s tests/python -p test_gaussian_screen_execution.py -v
Rscript --vanilla -e 'testthat::test_file("tests/testthat/test_gaussian_screen_job.R",stop_on_failure=TRUE)'
```

Launch is one-time and consumes the approval-bound batch claim. Do not rerun
launch to query progress. Use the frozen executing checkout for status. Logs,
preflights, effective controls, numerical traces, endpoints, compact forecasts
and replay factors remain under each case directory. Only that case's disposable
compilation scratch is removed at termination.

## Stop after this screen

The [bounded closeout reader](gaussian_screen_closeout_20261217.md) implements
the register reconciliation and saved-output summary below. It waits separately
without modifying this frozen fitting execution or opening scores.

Reconcile the 18-case index including the original run ID and numerical review.
Report numerical holds explicitly rather than deleting difficult origins.
Settle scoring, common masks, gain/tie rules and family-specific priors before
ranking candidates. No automatic step enters quantile fitting, assessment or
article replacement.
