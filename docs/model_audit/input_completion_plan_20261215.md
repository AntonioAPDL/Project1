# Completing the common input candidate

December 15, 2026, America/Los_Angeles. This is the execution plan for the
owner-authorized continuation of input preparation. It supersedes the running
status in the December 14 NWM handoff; it does not supersede its evidence.
No article revision, parameter selection, calibration, or replacement fit is
authorized by this preparation stage.

## Audit and scope

The original NWM campaign closed at 04:18 PST with 197,247 of 197,416 native
objects verified, 50 of 51 complete eight-day forecast matrices, and 1,454 of
1,455 complete historical fill days. Independent readback passed for the
partial candidate. All 213 batches are closed. The 169 exceptions consist of
one TLS timeout in the May 11, 2022 forecast and 168 native metadata mismatches
in the June 1 issues used for the June 2, 2022 historical fill. The original
controller and observer are finished; restarting the full campaign would
unnecessarily mix the old closeout with new work.

GEFS, NLDAS and gauge collection is complete. The existing common numerical
release, UTC observation policy, missing-value masks and 918 model-input maps
are retained. Source acceptance remains distinct from numerical completeness.
The user selected NWM reach 17682474; the published crosswalk's applicability
to earlier editions still needs source-specific evidence. Current article
inputs and results are preserved.

## Ordered work and acceptance criteria

1. **Diagnose the exceptions before changing their interpretation.** Retain
   the original closed checkpoint and errors. Inspect one generation-pinned
   June 1 native object with the existing strict decoder, retaining its raw
   metadata blocks even if it fails. Distinguish native model version from
   the public operational calendar; never relabel a native file to satisfy
   a date-based expectation. Confirm whether the discrepancy is an actual
   edition change, an attribute convention, or a selection error. Any supported
   exception must be narrowly keyed and retain the actual native attributes.
2. **Qualify the smallest correction.** Add tests for the observed exception,
   wrong issue/member/version/configuration, unchanged ordinary cohorts,
   immutable parent references, exact unresolved-key scope and source/fitting
   guard preservation. Independently decode real retained native controls.
   Keep old frozen sources and completed batch evidence unchanged.
3. **Recover only unresolved objects.** Use a new dated runtime and an explicit
   list of 169 keys. Reuse verified original points by reference, not by copying
   the approximately 3 GiB checkpoint or repeating successful downloads.
   Retain all new native controls. Bound preparation to four workers, 120 s
   per object, two additional attempts only for identified transient failures,
   at most 4 GiB body exposure and 1 GiB headers including diagnosis/retries,
   100,000 requests, 2 GiB retained output and a 20 GiB free-space reserve.
   Existing campaign costs remain visible and are not reset. Unknown execution
   ownership is held rather than automatically repeated.
4. **Rebuild and independently verify numerical products.** Require exactly
   197,416 complete keys, 2,856 forecast member-days, 51 complete forecast
   matrices and 1,455 historical fill days. Recompute arithmetic means on the
   physical scale before log(1+x). Retain the two reach-specific historical
   overlays and show that retrospective rows are unchanged. Independently
   replay original and new batches, all new controls, daily sums and matrices.
   A partial result remains explicitly partial; it is never promoted by count
   alone or filled with zero, a different member, or an unrecorded forecast.
5. **Produce a common successor input release.** Preserve the previous release,
   shared gauge/weather tables and verification masks. Replace only the NWM
   references with the independently verified gauge-matched candidate, binding
   its native proof and historical overlays. Keep 51 origin views, the January
   1993 source start, gauge endpoint T−1, full daily state calendar, actual
   issued covariate forecasts, declared UTC operators and eight-/28-day product
   horizons. Store shared tables once. Add a consumer check across all nine
   variants and supported feature recipes, targeting paths changed by NWM.
6. **Close the evidence review at its actual scope.** Check for new provider
   replies and public primary records. Record numerical, physical, native
   edition, geographic and historical publication conclusions separately for
   USGS, NLDAS, GEFS, NWM and GloFAS. Native generation timestamps are not proof
   of publication. Preserve the owner's requirement to reconstruct historical
   availability. Where evidence is insufficient, list the exact remaining
   decision; do not convert unknowns to accepted flags. Do not resend email.
7. **Prepare calibration without launching it.** Bind the successor release to
   the existing chronological origin roles, candidate/decision register,
   compact-output requirements and separate full-fit approval boundary.
   Record unresolved scientific and statistical choices, effective control
   checks, finite run accounting and proposed bounded production pilots.
   Do not choose hyperparameters from assessment outcomes or create an
   unapproved fitting queue. Qualification of inputs is not qualification of
   the proposed structured variational method for production.

## Monitoring, preservation and closeout

Use a finite, resumable targeted job with per-attempt journal, exclusive
ownership and atomic status files. Preserve old failed attempts and their
costs. A finished local job is preferable to a new multi-site campaign for
169 objects; Hummingbird is unnecessary unless measurements reveal a reason
to use it. Do not touch other jobs or old acquisition budgets.

Keep the original article, original releases, fits, independent fit backups,
user working changes and existing cleanup records unchanged. Place new data
on /data rather than expanding the nearly reserved /home filesystem. Record
producer/test identities, hashes, exact commands, elapsed time, retained
bytes, actual completion counts and limits of local native replay. Update
the execution handoff to the new result; preserve dated prior reports.

The final report must distinguish: numerical inputs completed, source claims
accepted or unresolved, changed model-input checks passed, calibration
decisions ready or pending, and fits launched (zero). No scientific acceptance
ETA can be inferred from download throughput or provider response times.
