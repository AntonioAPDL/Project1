# NWM production-version and gauge correspondence from retained evidence

This offline stage follows the
[two consumed-record comparisons](nwm_consumed_native_comparison_20261210.md).
It reads the existing cached native headers and only the two already located
feature-coordinate entries in each parent. It does not scan the scalar archive,
request another object or read the national hydrofabric. The article, saved
forecasts, original recipes and source-acceptance decisions remain unchanged.

## Scientific questions and evidence scopes

Three questions must remain separate: which version generated a native forecast
object, which native feature generated a sampled archived scalar, and which
feature represents the study gauge in the applicable production network. A
version label in a preparation registry cannot replace the native version field.
An exact discharge match cannot establish the gauge association or publication
history of the complete archive.

The retained forecast parents expose `NWM_version_number`, `code_version`,
configuration, ensemble member and initialization/valid times. The observational
check must retain these literal attributes, including a native version that
differs from the earlier selector's nominal label. `code_version` identifies the
model code metadata; its beta suffix alone does not invalidate an operational
object or certify a numerical cohort.

The native `feature_id` arrays describe CONUS IDs as NHDPlusv2 COMIDs. That
comment supports interpreting the two native identifiers; it does not provide
the station crosswalk. Neither retained forecast object contains latitude,
longitude or gauge-coordinate datasets. Its WGS84 CRS definition cannot supply
the locations of individual reaches.

The existing [published crosswalk qualification](nwm_published_crosswalk_qualification_20261210.md)
associates 17682474 with study gauge 11160500 and 17684066 with gauge 11161000,
within the resource's declared v2.1.6 scope. Native CSV comments distinguish
v2.1 metadata, a historical alpha edit and the October 2021 extraction. These
statements do not themselves establish applicability to v2.0 or v2.2 production.
The two records' native `to` values and reach lengths are retained, but the
filtered gauge table does not establish the full connecting chain or upstream
drainage areas.

Four small retrospective extraction receipts identify 17682474 for v1.2, v2.0,
v2.1 and v3.0. The latter three report the same native longitude/latitude;
their array indices differ by release. The v1.2 receipt has no finite native
coordinates. Those receipts were generated in April 2026 for older target days.
Their extraction dates are not evidence of historical publication or of which
operational static-file edition applied at a forecast origin. Repeated native
indices or coordinates strengthen a consistency check without certifying that
the corresponding operational networks were unchanged.

The retained v3 geometry remains a separate spatial observation: the study gauge
lies near reach 17682474 and inside its local catchment, while 17684066 is about
5.9 km from the nominal gauge. No new geometry is decoded. This cannot establish
the historical v2.x routing network. The earlier small local endpoint path was
undirected; neither flow direction nor accumulated upstream area follows from
it.

## Bounded implementation and qualification

[`audit_nwm_cached_version_correspondence.py`](../../scripts/audit_nwm_cached_version_correspondence.py)
binds its source, the frozen independent cached-block reader and each small
evidence receipt. The reader verifies every retained range's body/header hash,
generation, ETag and exact framing before opening HDF5. Missing blocks raise an
error; no zero-filled sparse file, whole-file fallback or network path exists.
Only the fixed candidate indices from the independently replayed comparison
are reread and checked against their actual native IDs. No coordinate vector
is scanned.

| Resource | Maximum |
|---|---:|
| Native parents / candidate IDs per parent | 2 / 2 |
| Audit-pass numerical evidence and HDF5 callback reads | 16 MiB |
| Retained compact report | 64 KiB |
| Wall time / peak RSS | 180 seconds / 256 MiB |
| HTTP / remote Zarr / scalar-archive scans / national geometry reads | 0 |

The conservative read charge includes the frozen reader's separate hash and
content reads for every retained body/header, plus HDF5 callbacks from its
in-memory blocks. Small, separately size-bounded source, plan and authority
identity checks, Python/library loading, and inherited resource-admission reads
are outside this audit-pass counter; 16 MiB is not a claim about all process
I/O. Shared resource admission and its source checks retain their own inherited
obligations. This stage adds no allocation and cannot extend the
December 11, 12:00 Pacific expiry. Execution requires both the new reviewed
shared authority and a distinct source-bound, single-use offline authority.
An exclusive, fsynced control marker is written under the shared lock before
native inspection. A failed run retains that marker and cannot restart under
the same authority. A correction requires a separately reviewed continuation;
existing diagnostics and sources remain preserved. The executor reconstructs
the complete fixed source plan before execution rather than validating only
a subset of permission fields.

The focused fixtures exercise native versus nominal version disagreement,
header/member/time contradictions, actual ID/index mismatches, cache tampering,
missing-byte refusal, read and RSS caps, nonfinite older coordinates, station
crosswalk confusion and refusal to expand scientific/network permissions.
The final pre-execution suite contains **21 passing tests**, including failure
after the durable marker and refusal of an altered source plan.
Fixture versions and discharges are not empirical source evidence.

```sh
env PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 /home/jaguir26/python39/bin/python3 -B \
  -m pytest -q tests/python/test_audit_nwm_cached_version_correspondence.py \
  -p no:cacheprovider
```

The exclusive runtime output is
`source_evidence_resolution_20261210_r01/evidence/nwm_version_r01/cached_version_correspondence.r01.json`.

## Actual execution and independent readback

The root coordinator admitted and executed this offline packet once. The final
audit observation was recorded on **December 10, 2026 at 7:48:31 p.m. Pacific**.
The code and tests remain byte-identical to their reviewed, frozen versions.
The report closed with
`HOLD_NATIVE_VERSION_AND_GAUGE_CORRESPONDENCE_REQUIRE_QUALIFICATION`.

| Captured forecast parent | Literal native model version | Literal code version | Earlier selector label | Sampled scalar's native ID |
|---|---|---|---|---:|
| January 23, 2021, 12 UTC, member 1, f012 | `v2.0` | `v5.1.0-beta2` | `primary_v20` | 17684066 |
| December 25, 2022, 12 UTC, member 1, f012 | **`v2.2`** | `v5.2.0-beta2` | `primary_v21` | 17684066 |

The second parent's title independently states `OUTPUT FROM NWM v2.2`.
Its actual native model version therefore differs from the earlier v2.1
selector label. This observation corrects the evidence for this object; the
old selector and original recipes remain intact. It does not infer the version
of unsampled origins. Neither parent contains latitude, longitude or gauge
datasets, and no point coordinates were recovered from the CRS definition.

The auditor rechecked native IDs at positions 1,809,384 / 1,809,558 in the first
parent and 1,809,122 / 1,809,296 in the second, for 17682474 / 17684066 respectively.
It reused the previously established sampled attribution and did not repeat
the discharge-value decoding. The January position for 17682474 agrees with
the retained v2.0 retrospective receipt; the December position agrees with
the v2.1 retrospective receipt. Those index agreements do not establish
production-network or numerical-edition equivalence.

The audit-pass charge was **9,731,036 bytes**, peak RSS **144,699,392 bytes**,
and pre-save elapsed time **16.626 seconds**, within the declared limits.
These measures describe the admitted audit pass; the elapsed counter was
recorded before the final guarded save, and the read counter has the scope
defined above. There were zero HTTP requests, remote Zarr reads, scalar-archive
scans, national geometry reads or model fits.

The root authority, plan and start marker are retained under
`source_evidence_resolution_20261210_r01/control/nwm_version_preparation_r01/`:

| Record | Bytes | SHA-256 |
|---|---:|---|
| `cached_version.plan.r01.json` | 4,268 | `4ff31ed3d32babdc761f6cea4ead3237c10ac6a106d00760fddbcb67af943a61` |
| `cached_version.authority.r01.json` | 1,196 | `d63ddfc0e1f42fe1a90862fd471a35ecbed08a9086f97ef583374b6c4feeb46a` |
| Cached version report, under `evidence/nwm_version_r01/` | 20,085 | `b37ecad811f643e6208393a831671dfa839d2cd3843829502dd572c24ac9a7a7` |
| `cached_version.independent_readback.r01.json` | 6,199 | `37af28a1bf1bacaba6fda2d7c0c55400ddfd9784f04b4a7e4f9acb5b8904b013` |

A separate readback verified **16 distinct small-file identities**, the source
and authority closure, the start marker, both versions against the earlier
read-only header probe, all four retrospective receipt rows and the exact
published crosswalk scope. It compared the sampled IDs/indices with the prior
native-comparison receipt without rereading native discharge values or cached
HDF5 blocks. This is independent report/evidence reconciliation, not a second
native-value decode. It passed with every scientific-promotion flag false.

The remaining decision is to qualify actual production versions and
gauge/static applicability across origins, including the observed v2.2 parent.
An authoritative continuity statement can support a scoped correspondence
decision; repeated integer IDs or good forecast performance cannot replace
that evidence. Correct-reach acquisition, historical publication, complete
consumed support and release acceptance remain separate subsequent steps.
The article, reference fits and original inputs remain unchanged.
