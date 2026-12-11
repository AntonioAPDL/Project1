# Historical source evidence: reconciliation and finite decisions

December 10, 2026, Pacific. This implements Stages A–B of the
[source-evidence plan](source_evidence_resolution_plan_20261210.md). It adds new
evidence views and narrowly scoped interpretations, preserving all earlier
registers, authorities, failed attempts, article inputs and reference fits.
No scientific data were requested, no native numerical decoding was repeated,
and no model was fitted by this stage.

## What changed

The [offline producer](../../scripts/resolve_source_evidence.py) copies the
hash-bound PR44 source view into a new immutable revision. Its schema and
existing profile IDs remain unchanged: 15 named profiles, 11 required by the
default recipe, all 51 origin roles, 22 original groups, 102 hydrological rows
and 408 criterion instances. The previous source view is not overwritten.

The new view adds the completed January 1993/September 2020 NLDAS boundary
receipts and independent closeout. These support their actual calendars,
metadata and daily arithmetic. They do not establish a historical numerical
edition or publication. New-boundary native NetCDF parity remains explicitly
`NOT_ASSESSED_NO_BOUNDARY_NATIVE_REFERENCES`; the earlier January 2021 comparison
is not extrapolated. Optional pre-1993 carry-in remains outside that scope.

It also links the completed final-origin GEFS typed conversion and readback.
This preserves the already checked mean/control representation, native ancestry
and conditional numerical bounds. It neither invents individual member paths
nor proves participation of every member.

**Every profile's four existing scientific dispositions remain unchanged.**
Complete-consumed-support and source-acceptance flags remain false. The evidence
view does not convert partial physical support into an accepted input release.

## CFS transition: a limited physical question can now close

Eight transition messages in six retained native exports were already
structurally checked and independently decoded. Four are soil messages. The
later C1/C3 total-water claim did not include the C2 samples; this was a scope
limit of that claim, rather than absence of transition data.

The new review binds the unchanged C1/C3 claim, both original transition reports,
all six complete GRIB exports and their eight message hashes. It checks the
soil parameter tables, 0–0.1 m depth, proportion units and instantaneous +6 h
operator. The two C2 soil samples have initialization/valid pairs:

| Initialization UTC | Valid endpoint UTC | Reviewed physical scope |
|---|---|---|
| January 1, 2011, 00 | January 1, 2011, 06 | Declared SOILW total-water product interpretation |
| March 30, 2011, 06 | March 30, 2011, 12 | Same interpretation before the announced initialization handoff |

Their NCEP SOILW identifiers, the distinct SOILL identifiers and previously
accepted NOAA/Noah semantics support **total volumetric soil water, liquid plus
frozen, in the native layer** for these declared samples. This is an ordinary
product interpretation, not an empirical measurement of frozen-water content
or proof of an old deployed executable.

Exact parent/export conversion, parallel versus operational stream ancestry,
numerical editions and historical publication remain unknown. Neither the two
samples nor the broad process number qualifies the entire C2 cohort. The new
view records the limited positive claim while retaining the original broad
C2 qualification flag as false and explicitly distinguishing structural scope.
No transition source was downloaded or numerically decoded again.

## GloFAS: remove an unnecessary boundary requirement

The coordinator's separately reviewed
[minor-release claim](glofas_minor_release_scope_20261210.md) is bound by exact
identity. The official [v3.4 description](https://confluence.ecmwf.int/spaces/CEMS/pages/333795738/GloFAS%2Bv3.4)
states that this web-product upgrade does not affect modelling or data
production/availability. Therefore its exact December 14, 2022 user-interface
release cycle is not, by itself, a numerical-discontinuity requirement.

The unresolved UI timing is named explicitly in the new view. Actual file
edition and historical release evidence remain required; none of the four
scientific dispositions is promoted. A display/version label is not silently
substituted for numerical source identity.

The current [Model Output page](https://confluence.ecmwf.int/spaces/CEMS/pages/242067364/Model%2BOutput)
reports removal of forecast versions 2.1/3.1 from the present EWDS entry and
offers an ECMWF support ticket for FTP/ecBox delivery. This is an access and
preservation issue, not proof of global loss. Its notice is attached only to
the future-forecast profile; it is not extrapolated to historical products.
Existing retained sources remain essential. No legacy retrieval or support
ticket was attempted by this stage, and new contact requires explicit instruction.

Both the v3.4 materiality statement and the current forecast-access notice were
independently inspected in their primary pages during integration. Current
nominal update times are not promoted to historical per-origin release bounds.

## Finite research and the actionable remaining decision

The [public research observations](../../config/source_evidence_research_notes_20261210.json)
identify one distinct NLDAS route. NASA's
[contact page](https://ldas.gsfc.nasa.gov/contact-us) separates scientific
construction questions from GES DISC access/format support. A concise
[scientific-cohort inquiry](nldas_scientific_cohort_inquiry_20261210.md) is ready
for review. Preparing it sends nothing and grants no sending permission.

The question is narrowly whether current FORA/Noah science for the fixed
1993–September 25, 2020 prefix corresponds to data publicly available by the
first January 2021 deadline, including any known later corrections. This is
different from repeating the answered request for unrecoverable GRIB files.
The existing NCAR ticket remains a separate route for exact CFS parent/cohort,
revision and release evidence. Its acknowledgement alone establishes no pass.

A coherent authoritative cohort statement, release/custody record or preserved
distribution history can suffice. It must identify the fields/period, relevant
numerical processing and candidate ancestry, and an adequately early access
bound. Daily historic checksums, obsolete binaries and guarantees against every
hypothetical revision are not required. A later archive timestamp is not
automatically a later scientific edition; its meaning must be assessed.

No new positive complete historical edition/publication record was recovered
by this finite review. Current-value probes cannot create one. The decision
packet presents five concrete branches: qualify NLDAS; qualify CFS; identify a
compatible archive with recoverable provenance; explicitly change the
retrospective-edition assumption; or choose a scope that actually removes the
missing dependency. Merely dropping some origins does not remove a prefix
shared by all of them. ERA5/PRISM require their own physical and historical
review, and are not automatic solutions.

Source/cohort qualification, a priced acquisition admission and complete-input
acceptance remain distinct. No full-history allowance or fit permission follows
from a successful evidence view. The source decision remains explicit rather
than another open-ended search or silent stability assumption.

## Actual records, tests and readback

The materialization completed in the new runtime's `evidence/` directory:

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `cfs_C2_quantity_review.r01.json` | 8,708 | `bfd88d916fd19074c57602deeec37698dda1c22d6e4d8893137493a4f7a1f0cd` |
| `source_evidence_view.r02.json` | 50,956 | `1c0e12e963266b65a68c748823551e5deba6038ccd920d4f76c927de292fe594` |
| `finite_source_decision.r01.json` | 12,698 | `df04203f9249a592b16d9d1363e515c554f93b8f25e3330258eecd08df937422` |

These three records retain **72,362 bytes**, within the evidence allocation.
The coordinator's separately bound 1,774-byte GloFAS claim is additional.
The result is `SCIENTIFIC_SOURCE_DECISIONS_REMAIN_REQUIRED`, with zero scientific
requests, provider messages or fits by this producer.

**20 new focused tests passed**; combined new/prior evidence and physical-claim
suites passed **48 tests**. They exercise actual retained identities and counts,
liquid/depth/unit/operator substitutions, truncated GRIB framing, wrong message
ancestry, unsupported whole-cohort/native-parity/source-adoption claims, all
registered roles, scoped UI interpretation and unchanged scientific dispositions.

A separate direct readback matched the new view to its predecessor, checked
every referenced profile evidence identity, replayed complete GRIB framing and
all eight native-message hashes across 2,860 retained bytes, and checked the two
C2 header contracts and bound GloFAS claim. It returned PASS with zero disposition
changes, numerical decoder runs, source requests or fits. This direct readback
does not constitute a new independent numerical decode of the packed values.

```sh
python3 -m pytest -q tests/python/test_resolve_source_evidence.py \
  tests/python/test_build_scoped_source_evidence_view.py \
  tests/python/test_record_scoped_physical_claims.py
```

The actual materialization command was:

```sh
python3 -u scripts/resolve_source_evidence.py --write \
  --glofas-claim /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/source_evidence_resolution_20261210_r01/evidence/glofas_minor_release.scoped_claim.r01.json
```

Executed source/config/draft/test bytes and old artifacts remain frozen. The
command is recorded for provenance, not to overwrite the already occupied
outputs. The shared lock and resource helper protected exclusive creation;
reproduction should read the recorded identities or use a separately admitted,
versioned output. The article and all reference results remain unchanged.
