# Final pre-calibration qualification plan

Scope: implement the remaining preparation work, stopping before agreement on
the calibration protocol. The article, reference fits, real-data source policy,
candidate grids and production-method restrictions remain unchanged.

## Audit and justified revisions to the preceding recommendation

The December 15 numerical release completes collection for 51 origins and
checks 918 model-input mappings. Its accepted-source loader still refuses the
unaccepted source profiles. No collection or model job remains to finish.

The December 8 consumer execution already includes all nine actual models,
42 quantile constituents, source-specific missing observations, complete-input
parity controls and exact compact prediction/score readback. Those stages must
not be described as unimplemented or repeated indiscriminately. The older
closeout checker now refuses current-code equivalence because three shared
input modules acquired subsequent changes; its frozen historical evidence
remains intact. Review these differences and requalify the changed boundary.

The remaining practical gap is a reusable, resumable, bounded worker procedure
that executes a fit, forecasts without sampling historical latent paths, saves
only forecast-focused results, and assembles all seven quantiles automatically.
The existing compact format/finalizers and mathematical kernels are reused.

An additional audit found that the existing compact scorer requires a finite
observation for every target, whereas the prepared verification calendar has
explicit exclusions. Add a separate, immutable masked-verification sidecar;
preserve the forecast format and every lead, score only declared eligible
cases, and record the exact case set and denominator. This repairs a consumer
boundary without selecting a scoring objective or changing the gauge policy.

## Stages and acceptance criteria

1. **Preserve and reconcile evidence.** Record the baseline, article revision,
   current input-release identities, protected files and exact earlier source
   differences. Verify the previous evidence against its retained source
   snapshots. Report historical and current qualification separately.
2. **Close the documentary investigation at its actual boundary.** Check for
   new provider replies, record the remaining claim for each source, and bind
   the current source view. Do not invent publication bounds, repeat completed
   downloads, contact providers again, or replace the historical-availability
   policy. Unresolved scientific claims remain explicit holds.
3. **Implement bounded fit-to-compact workers.** Use one immutable synthetic
   input recipe, direct and transfer terms, explicit numerical fixture settings,
   and actual existing solvers. Preserve their state/latent/factor/objective
   arithmetic. Stop the quantile worker before historical-path sampling. The
   unchanged Gaussian fitter may construct its bounded historical state draws
   in memory; this stage avoids persisting them and makes no claim to remove
   all Gaussian fitting-memory costs. Capture the required small
   fitting scope in memory; retain forecasts, endpoint parameter summaries,
   actual controls, factor diagnostics, source/input identities and seeds.
   Do not advertise exact restart, arbitrary resynthesis, posterior accuracy or
   support for real-data structured-factor fitting.
4. **Qualify the changed procedure.** Compare the new in-memory capture with
   the established disk-capture route using identical synthetic inputs and RNG
   settings. Run three Gaussian and 42 quantile masked constituent cases,
   including both tails and the NWM day-eight/day-nine transition. Reuse earlier
   independent state/objective/parity tests and rerun the focused boundary tests.
   Integration failures or four-sweep caps cannot be promoted to convergence.
5. **Automate assembly, independent replay and recovery.** Require all seven
   distinct probabilities, common model/input identities and explicit status
   propagation. Export nine immutable compact records, independently recompute
   CRPS/WIS and quantiles, and produce log(1+x) predictive inspection figures.
   Resume only hash-verified successful jobs; never overwrite a failed attempt
   or rerun a completed solver silently. Test interruption, changed inputs,
   missing constituents, corruption, resources and duplicate-controller refusal.
   Qualify the masked-verification sidecar at both eight- and 28-day horizons,
   including no eligible targets, malformed masks and changed observations.
6. **Publish the pre-calibration handoff and stop.** Record measured fixture
   time/RAM/disk costs and precisely distinguish retained forecasts, scratch
   and fitting memory. Provide a source-by-source decision table, capability
   matrix and an empty owner-decision register. Real-data diagnostic pilots
   starting in 2010 remain conditional on source acceptance or a separately
   stated diagnostic assumption. Do not agree calibration grids, rank candidate
   models, inspect assessment outcomes for selection, launch a full-data pilot,
   or replace reference results.

## Execution limits

The qualification uses deterministic synthetic inputs only: 48 historical
states, 28 future days, 51 GloFAS members, seven NWM members through day eight,
64 predictive draws, four quantile sweeps and at most three Gaussian sweeps.
These are software fixtures, not proposed calibration settings. Keep one
solver worker, one BLAS/OpenMP thread, a 30 GiB free-space reserve, a 2 GiB
retained qualification limit, a 2 GiB per-process address-space limit and a
finite 30-minute per-job timeout. Compilation caches are shared within this
qualification, not copied per model. Stop and diagnose errors; retries require
an explicit new attempt directory and retain the failed attempt.

All numerical input assets and historical evidence are referenced in place.
No existing outputs are deleted. New captures that are never written to disk
need no cleanup. The final report must say which tasks actually passed and
which source/method/real-data requirements remain unqualified.
