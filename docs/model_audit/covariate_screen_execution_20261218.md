# Approved covariate comparison: execution record

On December 18, 2026, the owner explicitly approved the bounded 54-fit comparison,
including the three December 1992 rainfall initialization days and saved-forecast
scoring. This supersedes the pending-approval status in the
[preparation record](covariate_screen_implementation_20261218.md). It does not
change any proposed numerical or scientific setting.

The [execution pointer](../../config/current_covariate_screen_execution.json)
binds the exact approval, proposal, source revision, batch manifest and runtime.
The controller started at approximately **11:40 a.m. Boston / 8:40 a.m. Pacific**.
Launch snapshot: 18 qualified P0 cases reused, four new workers active, 50 new
cases queued, zero new cases yet completed, zero holds. These are launch counts;
read the live status file for current counts.

The 54 Gaussian M-T1 cases cover PA (three-day antecedent precipitation), PI
(PPT×soil) and PAI (both), each at lambda {.95,.97,.99} on the same six 2021
calibration origins. Histories start January 1, 1993. The 18 P0 fits retain their
original run IDs and forecasts. Proper marginal priors, native updates, numerical
acceptance rules, weather paths, gauge masks and scoring conventions are inherited
exactly as stated in the approved proposal.

The committed execution checkout is preserved at revision
`198eb63ee66532a165901e5e0846198204df4286`. Do not modify its bound source files
while the batch runs. Documentation and execution pointers are maintained in a
separate checkout so repository updates cannot invalidate running workers.

The detached controller dispatches at most four single-thread local workers,
with eight hours, 8 GiB address space and 64 MiB retained per fit, a 4 GiB batch
retention ceiling and 20 GiB free-space reserve. Atomic claims prevent duplicate
fits. A numerical hold stops further dispatch; unaffected active jobs may finish.
There is no automatic retry or additional model/candidate queue.

After all 54 new cases qualify, the same controller performs saved-output readback
and the existing 72-case WIS comparison. A readback or scoring hold preserves all
fit outputs and records the comparison failure separately; it does not refit.
At most two provisional nominees may result. Final calibration selection,
AL/exAL fitting, assessment, article changes and reference replacement remain
outside this approval.

To inspect progress, run the following from the preserved execution checkout:

```sh
python3 -B scripts/covariate_screen.py status \
  --runtime /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/covariate_screen_execution_20261218_r01
```

Per-case `worker_status.json` and `native_progress.log` distinguish compilation,
fitting and forecast/export stages. `status.json` reports dispatch and numerical
qualification. `comparison_status.json` and `comparison_receipt.json` report the
subsequent readback/scoring stage. A living process alone is not evidence of a
qualified result; successful completion requires the recorded checks.

The earlier P0 cost gives a conditional baseline of about eight to nine hours for
fourteen dispatch waves before accounting for larger state dimensions. This is
not a measured ETA for the new candidates. Update the estimate from actual new
case completions; do not interpret the eight-hour per-fit limit as the batch ETA.
