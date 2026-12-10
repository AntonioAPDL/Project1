# Published NWM gauge crosswalk qualification

The completed small-file acquisition provides a concrete distinction between
the two candidate reaches. In the declared published v2.1.6 crosswalk:

| Native NWM feature | Associated gauge code | Native longitude, latitude |
|---|---|---|
| **17682474** | **11160500**, the study gauge | −122.07135, 37.046753 |
| **17684066** | **11161000**, a different gauge | −122.03396, 36.995613 |

This supports selecting **17682474 for a future gauge-specific input series
within the qualified crosswalk scope**. It does not establish the native
feature used for every value in the old scalar archive, certify all operational
patches or authorize changing the article's existing inputs or results.

## Native evidence and scope

The source is the published resource
[`d154f19f762c4ee9b74be55f504325d3`](https://doi.org/10.4211/hs.d154f19f762c4ee9b74be55f504325d3),
documented in the [targeted metadata review](nwm_targeted_metadata_options_20261210.md).
The exact `RouteLinks.tar.gz` object is **499,332 bytes** and its MD5 is
`3146ee792c649dca7586d40eeec985a4`, matching the retained nine-file inventory.
The complete object and HTTP ledger are retained under runtime
`source_shared_release_20261210_r01/nwm/cloud_r02/`.

The CONUS CSV contains **7,994 station rows**. Its native `nwm_feature_id`
column contains the model reach ID; the separate `feature_id` column is an
extracted row index. In the two rows above, these row indices are respectively
2598078 and 2600860. Confusing those columns would select unrelated IDs.

Gauge codes are preserved as literal strings. The CSV has **6,731 codes
starting with zero** and **347 nondecimal alphanumeric codes**, including
Canadian station identifiers despite the column name `usgs_site_code`.
Neither numeric conversion nor blanket rejection of nondecimal codes is
appropriate. Both target gauge associations are unique in the full table.

The declared resource is v2.1.6, while the native CSV comments state
`version: NWM v2.1`, retain a historical `NWM v2.1 alpha` metadata-edit entry,
and record extraction on October 14, 2021. Preserve those distinct statements:
the native comments do not independently certify every v2.1 production patch
or the earlier v2.0 network. The small crosswalk is a filtered station table,
not the full routing network. The four connector IDs 17682484, 17682690,
17682692 and 17682556 are absent from this table; their absence does not
establish absence from the underlying network.

## Bounded acquisition and accounting

Six separately accounted GETs comprise the inventory, the initial file URL,
its canonical trailing-slash URL, the server delivery route, the cloud object
under the 90-second profile and one separately approved 240-second profile.
Redirects were retained and followed only through distinct reviewed requests;
the transport followed none automatically. Signed delivery queries remain
outside Git in private runtime evidence.

The first cloud attempt stopped at its finite bound. Its **614,400-byte body
charge, including 222,880 bytes of uncertainty, remains spent**. The final
attempt captured all 499,332 bytes with zero uncertainty. Across all six GETs,
the body charge is **1,116,404 bytes**, including the retained uncertainty.
Complete request and header costs are recorded in the qualification report.

The frozen 90-second source, original authorities and failed native capture
remain unchanged. A small versioned profile reuses the frozen executors for
the 240-second attempt and verifies sufficient signed-URL lifetime locally.
No extra forecast source or model fit was launched.

## Reproduction and checks

[`qualify_published_nwm_crosswalk.py`](../../scripts/qualify_published_nwm_crosswalk.py)
independently replays the retained HTTP accounting with the existing capture
auditor, verifies inventory size/MD5 and SHA-256 identities, bounds full tar
decompression at **16 MiB**, and permits only the three expected regular CSV
members and their plain directory. It reads members in memory and writes no
archive extraction. It checks the exact columns, all station rows, unique
native IDs and row indices, target associations, literal gauge codes and
connector presence separately.

Run it from the preserved execution checkout to create the new, exclusive
compact report under the resource guard and shared lock:

```sh
python3 -B scripts/qualify_published_nwm_crosswalk.py
```

The output is
`source_shared_release_20261210_r01/control/nwm_crosswalk.qualification.r01.json`.
The [offline tests](../../tests/python/test_qualify_published_nwm_crosswalk.py)
cover column/index confusion, wrong or duplicate associations, leading zeros,
alphanumeric identifiers, incomplete tables, native metadata, connector
interpretation, unsafe tar members, checksums and decompression limits.

The [scalar-archive provenance investigation](nwm_scalar_archive_provenance_20261210.md)
remains a separate requirement. Resolve native forecast attribution and actual
historical patch applicability before promoting a full model-input release.
The current article and reference results remain unchanged.
