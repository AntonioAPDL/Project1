# GloFAS coordinate diagnosis and evidence-first recapture

The first LDD completion packet captured the exact HDF5 attachment successfully,
then stopped on its coordinate regularity check. Its receipt remains **HOLD**;
the transport did not fail. All six cumulative requests are settled, charging
27,099,395 body bytes and 5,270 header bytes without uncertainty. The LDD entity
has 5,451,169 bytes and SHA-256
`4a25b6c43e7e95708a80c13605585e7d5414c7c8773cd70e6be14a88e9a4725f`.
The actual receipt SHA-256 is
`78db6348a6c10c3a550e516700f684a70d0c4a3df875fc9f2a7bfdaaf1f2ed03`;
its immutable decoder source is `d2993defba8b39185b2ccd4a1088c8515be5c5976bc4b69d484621f84274594d`.
Only a 64-byte signature survived that coordinate error. Consequently its
receipt alone could not establish the coordinate dtype or numerical
construction. The separate evidence-first recapture below resolves the
numerical question while preserving that original HOLD.

## Actual result and independent offline replay

The new packet finished on **December 10, 2026, at 12:19:59 Pacific**
(20:19:59 UTC). It retrieved the exact same 5,451,169-byte entity and required
the same SHA-256. Its status is
`NOMINAL_GRID_AND_NATIVE_REGION_VERIFIED_PHYSICAL_CORRESPONDENCE_REQUIRES_REVIEW`.
The seven cumulative attempts charged **32,550,564 body bytes and 6,294 header
bytes**, with no unsettled requests or uncertainty. Observed worker peak RSS
was 191,614,976 bytes. The complete new output directory occupies 56,566 bytes,
including scientific evidence, ledger, marker and final receipt; no complete
native file was saved.

Both coordinate variables are float64. All 1,500 latitude and 3,600 longitude
values pass the explicit binary64 construction bound, anchored at their first
endpoint; no nominal value exceeds its derived tolerance. Maximum absolute
deviations are 8.526512829121202e-12 degrees in latitude and
2.0463630789890885e-11 degrees in longitude. At the frozen cell they are
3.0127011996228248e-12 and 3.282707439211663e-12 degrees, respectively. The
retained vectors exactly match reference float64 `arange` constructions. This
confirms compatibility with ordinary floating-point grid construction; it does
not establish which software the provider used to create the file. The
earlier storage-ULP-only contract was too restrictive for these coordinates.

The netCDF-C oracle and h5py agree on every coordinate and all 81 original
regional integers. The native field is an unsigned byte with units `-`,
declared fill code **0**, and no compression filters. The fixed LDD value is
**2**. Declared zeros are preserved in the original region and interpreted as
missing in the scientific region. The current local graph identifies only the
center among known contributing cells, with missing potential neighbors;
its result remains **INCOMPLETE_MISSING_OR_BOUNDARY**. It does not establish a
closed routed catchment.

The native upstream area, 98.720064 square kilometres, is also approximately
the footprint of one nominal 0.1-degree cell at this location. A separate WGS84
geodesic polygon calculation for longitudes [-122.1,-122.0] and latitudes
[37.0,37.1] gives **98.7191541269455 square kilometres**; their ratio is
1.0000092168. This is independent geometric context, not an assertion about
the provider's area algorithm. It reinforces the need to assess the one-cell
support relative to the approximately 274.539-square-kilometre gauge-area
context. Missing routing neighbors still prevent a full contributor count;
neither proximity nor the successful numerical extraction establishes gauge
catchment identity. **Physical correspondence is not accepted.** Historical
editions, publication availability and source eligibility remain unqualified.

An independent offline replay checked all referenced source and evidence
identities, reconstructed both complete coordinate assessments from their
retained binary vectors, reproduced missing-value masking and the regional
graph, and reconciled the request ledger exactly. The replay made no HTTP
requests and changed no producer source or runtime evidence.

- Actual receipt SHA-256:
  `9e679681bc0e34eda9c29532393e3deb0561838eda110ae0d97532e887588801`.
- Ledger SHA-256:
  `9ecc3b1b50692336ba08d856f927a0d2f5f96632cf25748df50dddeaaa3f2e98`.
- Numerical producer SHA-256:
  `44c35329eb3c569e08202bd42d3ce101ede5a05bde968686affad58bd11f3ca3`.

All original captures and HOLD receipts are preserved. No source was adopted,
no article changed, and no model fitting was started.

## Offline findings

The frozen decoder compares values against a declared 0.1-degree step using
their storage dtype's local ULP. It does not estimate the stride from the first
difference. Tests with complete synthetic netCDF4/HDF5 fields reproduce two
false-HOLD cases:

| Synthetic coordinate construction | Frozen result | Largest latitude error | Largest longitude error |
|---|---|---:|---:|
| Direct float64 nominal-grid expression | PASS | 0 | 0 |
| Float64 `arange(start, stop, step)` | HOLD | 8.53e-12 degrees | 2.05e-11 degrees |
| Independently float32-rounded grid, promoted to float64 | HOLD | 3.05e-6 degrees | 6.10e-6 degrees |
| Accumulated float32 stride, promoted to float64 | HOLD | 0.002292 degrees | 0.021970 degrees |

For the float64 `arange` construction, the frozen point differs from its nominal
coordinates by approximately 3e-12 degrees. This is a numerical construction
effect. NumPy's installed `arange` documentation explains that its effective
increment can differ from the requested step through dtype rounding. The
corresponding float32 accumulation has a different practical implication:
the fixed coordinates move approximately 0.000804 degrees in latitude and
0.003537 degrees in longitude. That accumulated drift remains HOLD. Simply
increasing all tolerances, or relabelling every float64 vector as float32,
would conflate these cases.

The reproducible fixtures construct each global 1,500-by-3,600 HDF5 field,
exercise the frozen source, then compare all coordinates with an a priori
integer-centidegree grid. No real data, forecast scores or neighboring-cell
selection determine these numerical rules.

## Explicit additional packet

Root authorized one separate scientific diagnostic recapture of the **same
known entity**. The prior six-request allowance stays exhausted and its receipt
is preserved. This new purpose has one new request, explicitly allowing a
previously captured URL because the prior diagnostic evidence was insufficient.
It is not an automatic retry or a reset of a transport failure.

- One complete GET of the already-qualified version-1 attachment URL. There is
  no metadata request, HEAD request, cache-busting URL, pagination or retry.
- Require the exact previous entity length and whole-body SHA-256 before using
  its scientific content. Changed content remains HOLD.
- Carry all old costs into a maximum of **seven cumulative requests**. The
  body total can reach 32,550,564 bytes, below the unchanged 32 MiB ceiling;
  the unchanged cumulative header ceiling is 80 KiB.
- One 300-second worker plus 15-second cleanup, 128 KiB new retained evidence,
  and a 256 MiB observed high-water RSS threshold. New output-local locking and
  root's outer serialization leave the old capture lock free for closure proof.
- Root must bind the new plan, sources, limits, output and aware expiry in an
  authorization of kind `glofas_coordinate_diagnostic_authorization_v1`.
  The producer does not authorize its own egress.

`diagnose_glofas_ldd_coordinates.py` imports the exact immutable earlier source
and reuses its qualified whole-response transport, framing, deadline checks,
memory view and bounded writes. Its new budget and independent ledger replay
are explicit about request seven. Open requests retain their full body/header
reservations. Only the exact fixed whole-object task can consume this allowance.

## Preserve evidence before interpreting it

The producer first checks only the bounds and storage properties needed for
safe local reading. It retains names, shapes and dtypes; both full decoded
coordinate vectors; a 64-byte original signature; and the original integer
values of the fixed logical 9-by-9 probe. At float64 precision the two complete
vectors occupy **40,800 bytes**. The raw region is explicitly labelled as
unqualified nominal logical indices: its capture does not assert geographical
correspondence or interpret missing values or routing codes.

Scientific attributes are normalized **after these values have been saved**.
Zero-dimensional arrays become scalars. Nonfinite values receive explicit
typed diagnostic representations with hexadecimal numeric encoding. Oversized
or unsupported attributes receive bounded, identified diagnostic records and
remain unacceptable where the scientific contract requires a valid value.
A NaN fill indicator on an entirely finite coordinate vector does not remove
any observed coordinate; a nonnumeric/NaN integer-LDD fill specification or an
invalid scale still fails the field contract.

An independent netCDF-C reader compares every coordinate and all 81 original
probe values with the h5py reading before nominal-grid checks. The oracle result
is retained even if those checks later HOLD. Coordinate validation errors,
malformed routing codes, unexpected units and attribute problems therefore
leave the actual vectors and selected integer values available for further
offline analysis. The receipt binds each existing evidence file on either
success or failure. The complete native object is never saved.

HDF5 values in these artifacts are **decoded variable values**, not alleged
byte offsets into a compressed file. Their dtypes, hashes, dimensions and the
whole captured entity hash identify what was read. The same strict bounds on
external/virtual storage, root links, dimensions and compression remain.

## Coordinate and physical-support contract

The nominal pre-v4 global grid is represented by exact integer centidegrees,
with 0.1-degree spacing, the documented latitude extent, both axis directions
and the two longitude conventions. Every value must be finite, differ from any
declared finite missing-value code, and the entire axis must be strictly
monotone. Malformed missing-value metadata remains HOLD. No empirical score
or nearby point enters selection.

Two explicitly distinguished encodings are supported:

1. **Exact nominal binary32 quantization.** Every coordinate equals the value
   obtained by independently rounding that predetermined nominal coordinate to
   float32, whether stored in float32 or subsequently promoted to float64.
   Mere binary32 representability is insufficient.
2. **Bounded binary64 construction.** At least one nominal endpoint must agree
   within native rounding. A per-index bound propagates the endpoint/first-step
   rounding uncertainty, endpoint distance and ordinary arithmetic ULPs.
   Either endpoint may have been the construction origin, allowing a reversed
   `arange` vector. Every value must remain inside its derived bound. Reports
   retain the chosen anchor, largest errors and bounds, fixed-point errors and
   any first failing indices. There is no freely tuned angular tolerance.

Whole-axis shifts, meaningful isolated errors, missing values, nonmonotonicity
and accumulated float32 drift remain HOLD. The fixed index and all nine
regional canonical coordinates are checked. Field dimensions, units, identity
packing, declared missing values and integer LDD codes remain strict, followed
by independent value checks and the existing cycle/contributor analysis.

The upstream-area/LDD comparison uses **the same canonical nominal regional
indices with separately verified numerical encoding bounds**. It does not
claim bitwise equality of the two stored coordinate vectors or compare them
using an inappropriate float64-ULP threshold. Actual values and their deviations
remain visible in the retained assessments.

The native upstream area remains 98.720064 square kilometres, versus rounded
gauge-area context of approximately 274.539 square kilometres. Qualifying a
coordinate encoding does not resolve this substantive support discrepancy.
Likewise a closed local routing graph does not establish full catchment identity;
missing neighbors or boundary contributors leave routing incomplete. Source
adoption, historical numerical editions and publication availability remain
unqualified. No article inputs, model fits or reference results are changed.

## Verification and invocation

```sh
python3 -B -m pytest -q tests/python/test_diagnose_glofas_ldd_coordinates.py
```

The isolated suite currently has 42 passing cases. It covers both dtype cases,
orientations and longitude conventions, full evidence readback, independent
decoders, failed scientific attributes/codes, NaN and zero-dimensional
attributes, oversized attributes, wrong-entity hashes, no repeated attempt,
expiry, unknown tasks, complete success/HOLD receipts and inherited accounting.
A first-import `RuntimeWarning` about NumPy ndarray size was observed from the
installed netCDF4 extension. It is retained in test/native logs; no coordinate
or selected-scalar discrepancy occurred in the independent comparisons.

A fresh process also loaded the actual frozen root resource guard (source
`5440d355daba33d4faf7d1f88601c5a4f3f8603be2048c882dbba4b1cfb727c7`),
ran its real deep resource admission without HTTP, and then captured and
verified a synthetic 5,448,074-byte global HDF5 field through this new producer.
Both nominal axes passed, all 81 field values were checked independently,
retained scientific evidence occupied 45,355 bytes, and peak RSS was
**167,284,736 bytes**, below the new 256 MiB threshold. This measurement includes
the actual guard context omitted by an isolated decoder benchmark.

The root calls `plan()` and then
`execute(plan_path, authorization_path, guard, transport=None)` in the prepared
new output directory. Authority fields are `root_review_approved`, `plan`,
`sources`, `limits`, `output` and `expires_utc` with the exact new kind above.
The guard receives `incoming=` equal to remaining own retained allowance;
root handles shared obligations and actual capacity before launch. A missing
receipt or nonzero worker exit is HOLD and requires durable-ledger accounting
before considering any further action.

The optional root-controlled command-line entry point requires explicit
`--execute --plan PATH --authorization PATH`. Its authority must also contain
the exact `guard_helper` source identity; that checked module supplies
`resource_guard`. The entry point prints only the final preparation status.
