# Bounded quantile restart candidate

This independent preparation accompanies the two frozen exAL cap extensions.
`R/calibration/quantile_restart.R` is a **synthetic qualification candidate**;
it is not enabled in the running real-data workers or approved for production
restarts. Their first extensions must cold-start because the old compact files
do not retain full historical variational state.

## State contract

The candidate derives a conservative may-write set from the actual adapted
next-sweep expression, including nested assignments, branches and guard counters.
It adds all `new.*` numerical bundles because helper functions can update those
indirectly. It retains some reproducible intermediate quantities rather than
guessing that a seemingly redundant field is unnecessary. This is a conservative
restart representation, not a claim of the mathematically smallest checkpoint.

The saved representation contains the historical and forecast Gaussian factors,
complete scale/skewness factors, latent moments and sampling parameters,
innovation covariances, guard/hold/freeze and numerical iteration counters,
stopping-monitor state, and R plus both explicit native RNG states. Full history
state moments are necessary for restarting these batch variational iterations;
saved forecast summaries alone cannot recover them. Historical posterior sample
paths, immutable input arrays, compiled functions and whole R environments are
excluded. Static numerical values are hashed and must be reconstructed unchanged.

A namespace function found in a legacy state bundle is retained as a small R
namespace reference, with package-version checks. This accommodates the legacy
univariate `vars` field without inventing a replacement numerical value or
serializing a full workspace. Its incidental presence is distinct from the
consumed numeric state mean/covariance. Rcpp external pointers stay with the
reconstructed native owner in RAM and are never written as restart state.

The numerical process environment is also part of the contract. The fixture
producer restores its caller's environment when it returns; evaluating a saved
sweep after that restoration can otherwise switch from the structured update to
legacy defaults. The candidate restores only the declared model, factor,
adapter and calibration configuration prefixes, plus the library-only switch.
It does not store unrelated process environment variables. This was a restart
harness dependency, not a change or newly discovered failure in the running
real-data fits.

## Storage and rejection behavior

One `latest_restart.rds` is retained per fixture, under an explicit **16 MiB**
compressed-file limit. The writer measures compressed and raw serialized sizes,
writes a private temporary file in the same directory, then atomically renames
it. A storage-cap failure leaves the preceding checkpoint unchanged. The payload
checksum is computed over the exact serialized raw bytes, avoiding assumptions
about R's internal object representation after deserialization. A pre-existing
incomplete temporary file is preserved for review.

The reader rejects incompatible schema, identities, checksum, R version or
platform. Restoration checks the static numerical values, actual next-sweep
expression, stopping policy and package versions. It reconstructs the monitor's
previous state from the restored complete factors and verifies its digest.
Neither a rejected checkpoint nor an iteration-cap result is promoted to a pass.

## Qualification and limits

The actual 48-row fixture test compares four saved sweeps plus two restored
sweeps with an uninterrupted six-sweep fit for U, M-T0 and M-T1, separately for AL
and exAL. It compares every persistent numeric/list binding, consumed state and
factor moments, guard counters, the complete stopping-monitor state, R/native RNG
states, and predictive draws/RNG. Its fourth-sweep forecast and endpoint must also
equal the pre-existing fixture output. Each test has a ten-minute timeout, one
BLAS thread and a 4 GiB address-space ceiling.

This establishes the tested saved/restored numerical continuation within a
reconstructed in-memory owner. Cross-process relocation, real-data checkpoint
sizes, interrupted native calls and a production loader require a separate
qualification before enabling production restart. The current storage bound is
for 48-row fixtures; it must not be extrapolated to full history without measuring.
The full set of real-data direct/transfer and scientific source decisions is
unchanged.

Earlier failed fixture attempts are retained, not overwritten or counted as
passed. They include a syntax failure before fitting, an overly restrictive
state-type whitelist, a test-local name that masked R's `identity` function, and
an omitted numerical-environment restoration. These explain the final contract.

## Reproduction

```sh
Rscript --vanilla -e 'testthat::test_file("tests/testthat/test_quantile_restart.R",stop_on_failure=TRUE)'
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  timeout 600 prlimit --as=4294967296 --core=0 \
  Rscript --vanilla scripts/check_quantile_restart_fixture.R "$PWD" \
  /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/precalibration_qualification_20261215_r01 \
  /tmp/NEW_restart_exAL_M_T1 exAL-M-T1 .05
```

Use a new output directory; repeat for `AL-U-T1`, `exAL-U-T1`, `AL-M-T0`,
`exAL-M-T0`, `AL-M-T1` and `exAL-M-T1`. The receipts record each checkpoint size,
mutable-field list, exact comparisons, input/code/configuration identities and
the explicit absence of production authorization. The launch/execution record
links the accepted receipts after reviewing all six tests.
