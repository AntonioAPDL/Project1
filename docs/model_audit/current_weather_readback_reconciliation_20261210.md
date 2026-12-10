# Existing weather-summary readback reconciliation

## Observed failure and retained evidence

The original, source-bound current-reader diagnostic converted the January 23,
2021 pilot, wrote an RDS and its preparation receipt, and then stopped with
`Error: Producer ancestry changed completion`. Its original final receipt remains
HOLD. The original source, authority, log, preparation outputs and result are
preserved. No converter correction or repeat conversion is part of this step.

Both independent Python inspections found that all six current and retained
producer identity references are exactly equal as dictionaries: completion,
manifest, producer source, daily means, native provenance and catalogue. Their
saved JSON key order also agrees. The suspected difference is R's in-memory
numeric storage: `file.info(path)$size` supplies a double, while `jsonlite` can
read a small integral JSON byte count as an integer. `identical()` distinguishes
those storage types even when the path, byte count and SHA-256 agree. This is a
specific diagnosis to verify in the next readback, not evidence of a numerical
weather discrepancy. The original R execution passed its exact typed-object,
daily-column, provenance and fixed-point checks before reaching that ancestry
comparison.

## Narrow reconciliation

`scripts/reconcile_current_weather_readback.py` prepares and executes one new,
explicitly authorized offline readback of the **existing** RDS. It never calls
or sources the converter, decodes native GRIB, downloads, replaces the original
HOLD or grants a model-input release.

The new identity comparator accepts exactly three unique named fields: an
absolute path, a finite nonnegative integral byte count below 2^53, and a
lowercase SHA-256. Paths and hashes remain exact; byte counts must have exactly
the same numeric value. Only named-field order and R integer/double storage are
irrelevant to hash identity. Missing, duplicate, extra, malformed or changed
fields are refused. All weather data, typed R objects, daily columns,
provenance and physical fixed-point objects still require `identical()`.

The plan binds the original failed receipt and exact stderr, its original
plan/authority/frozen executor, all four generated files, the unchanged current
27-file code closure, the actual R binary and retained R/package environment.
All six ancestry references are independently checked in Python and R. The
single R child:

1. Checks every bound input before and after reading it.
2. Compares the existing current and retained RDS exactly, including the 28-by-17
   daily frame and 448 unique native field identities.
3. Revalidates that existing object through the unchanged current shared weather
   reader, without repeating preparation or native decoding.
4. Checks all 56 physical means and 56 conditional numerical bounds as part of
   the exact typed frame, confirms their finite/nonnegative values, and repeats
   fixed-point and ancestry checks.
5. Reports actual R numeric storage types and whether the reconstructed identity
   would pass strict list identity. The physical conditional bounds retain their
   numerical-error interpretation; they do not become forecast uncertainty.

## Authority, resources and closure

The new authority is separate from the original one-child diagnostic. It binds
the new source and plan, the accepted r02 bridge, the preserved zero-acquisition
supervisor retirement proof and exact terminal completion. The bridge and
current 27-file closure must still validate. Source editions, historical
publication availability, all-nine-model mapping, fitting and common-input
release acceptance remain false.

The new output is exclusive and single use: at most one R child, 180 seconds,
a 4 KiB combined child log and 256 KiB retained output including its used marker.
The unchanged original bounded subprocess launcher is reused in a private module
with this new, source-bound readback program; its source file is untouched. The
shared guard reserves incoming capacity before launch and closure, and the
inherited December 11, 2026 noon Pacific deadline is not extended. Expiry after
a slow guard prevents launch or changes the final result to HOLD. A failed
readback produces a separate HOLD and preserves both original failure and
existing conversion evidence.

Success is named `PASS_EXISTING_RDS_READBACK_ONLY`, rather than an overall source
or model qualification. The original converter diagnostic remains HOLD.

The repository diagnostic `qualify_current_weather_reader.py` also receives the
same narrowly scoped comparator correction, so a later approved invocation does
not repeat this false ancestry failure. Its frozen executed source with SHA-256
`49367c794c383e0d173cbc56caf9acbaf373f46675883534430e1f6896d659e9`,
original authority and actual HOLD remain unchanged. The current 27-file model
input code closure does not include this diagnostic executor and is unchanged.
An isolated R fixture proves integer/double reference equivalence and rejects
changed, malformed, duplicate, missing or extra reference fields; it reads no
weather data and executes no converter.

## Reproduction

```sh
python3 -B -m pytest -q tests/python/test_reconcile_current_weather_readback.py -p no:cacheprovider
python3 -B -m pytest -q tests/python/test_qualify_current_weather_reader.py -p no:cacheprovider
```

The fixture suite covers numeric-storage/order equivalence only for exact named
hash references; changed/malformed/missing/extra/duplicate references; changed
code or generated artifacts; actual bridge refusal; one-shot execution; expiry
before a child; failed readback; strict typed-result requirements; and preservation
of the original HOLD. It performs no R execution or network acquisition.

`make_plan(original_plan_path, output)` performs bounded, read-only preparation
against the actual failed diagnostic. `execute(plan_path, authorization_path,
guard)` requires root's separate reviewed authority. Only root launches the
single offline R readback after reviewing the frozen source and tests.

## Actual result

The existing-object readback passed on December 10 at **12:08:03 Pacific**.
Receipt SHA-256:
`a50918b04edb7f57875332438f1c71385662d1b88e53a4f8a82509f72239365d`.
Actual R diagnostics confirm a freshly calculated byte count has type `double`
and its identical saved JSON byte count has type `integer`. Named path/size/SHA
identities agree. All 28 dates, 17 daily columns, 56 physical means, 56 numerical
bounds and 448 native references pass typed identity and current-reader checks.
No conversion or native decoding was repeated. A second investigator verified
the closed evidence independently; the original diagnostic HOLD is preserved.
