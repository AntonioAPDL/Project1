# Post-GEFS readiness: actual execution and handoff

December 13, 2026, Pacific. Baseline main
`5739295bd601293295697f8a35f8e908af36751b`.
Branch `prep/history-readiness-20261213` implements the
[refined plan](post_gefs_readiness_plan_20261213.md).

## Completed work

| Component | Actual outcome | Practical meaning |
|---|---|---|
| Source reconciliation | New compatible r03 diagnostic view, 821 GEFS history dates and all 51 forecast origins | Supersedes the stale five-day numerical label; no scientific source is adopted |
| Historical storage model | 1,769,897,984-byte conservative retained-category total within a 2 GiB prospective envelope | A home route fits the observed capacity without deleting or copying existing inputs |
| Dependency review | NLDAS collection uses its two profiles; gauge uses its own profile; complete bundles require 11 | Avoids waiting for unrelated river-source decisions before eligible prefix collection |
| Calibration review | Existing chronological roles and open owner choices recorded | No parameter, prior, fitting density or numerical method selected |
| Python checks | **32 passed in 6.97 seconds** | Actual retained inputs, source preservation, calendar/count errors, capacity floors/aliases, exclusive writes and refusal before I/O |
| Existing R consumer | **Nine synthetic-fixture mappings passed; 51 real-origin source-HOLD checks passed** | Revised metadata is compatible; held scientific origins cannot open physical assets or native selector metadata |
| Independent readback | **PASS; 25 bound files / 13,137,957 bytes** | New outputs, identities, source restrictions, storage arithmetic, test and consumer evidence independently checked |

No scientific archive request, private credential read, live contract, full-history
collection, calibration, reference replacement fit, article edit or provider
message occurred. There is no new background job from this stage.

## Findings and justified changes

The prior source view correctly preserved unresolved scientific claims, but its
GEFS preparation labels predated completed collection. The
[new offline command](../../scripts/prepare_post_gefs_readiness.py) now binds the
old view, final catalog, numerical completion, independent integration report,
exact remaining history schedule, primary-document notes and existing calibration
protocol. It updates only the four GEFS profiles' numerical preparation scopes
and their supporting evidence. The 22-group register, 102 hydrological
source-origin rows, 408 criterion instances, 51 roles, source recipes, unknown
edition/publication status, unproven individual-member participation and source
adoption decisions remain unchanged.

The new view retains `complete_consumed_support=false` for scientific source
acceptance. Its separate numerical scope records what was actually prepared.
Source quantity/geography, numerical edition and publication evidence are needed
before scientific collection, but complete consumed numerical support is checked
after collection. Requiring full final input acceptance before obtaining its
remaining numerical support would create a circular dependency. The existing
injected qualification callbacks can enforce the distinct collection stage;
this work does not turn a capacity projection into a positive callback.

The source review also records a narrowly positive primary-document result.
NASA states that the February 19–21, 2018 FORA precipitation correction was
available on June 14, 2018, with no contemporaneous land-model rerun. A correction
already available before January 2021 is compatible with the agreed cutoff
policy; differences from an initial 2018 release alone do not disqualify it.
The documentation does not establish the current entire FORA/Noah scientific
cohort or later revisions. NASA's 2016 precipitation-quality account is retained
as context without claiming that the study cell was affected or altering data.
See [the scoped primary notes](../../config/post_gefs_primary_review_20261213.json),
[NASA's FAQ](https://ldas.gsfc.nasa.gov/faq/all) and
[correction summary](https://ldas.gsfc.nasa.gov/sites/default/files/ldas/nldas/issues/NLDAS2_fixed-precip_Feb2018.pdf).
Browser response bodies and transfer bytes were not retained or measured.

## Storage, requests and actual limits

The observed data filesystem remains below the previous campaign's 70 GiB
reserve. The new proposal places future historical payloads on the distinct
home filesystem. It preserves a 30 GiB home floor, a **2 GiB retained envelope**,
**320 MiB scratch**, and the remainder of a **128 MiB checkout allowance**.
Small control records form a 32 MiB subcap inside the retained envelope.
Existing allocations are subtracted once. A same-device alias is priced with
the larger common floor rather than claiming independent capacity twice.

The category total includes native gzip expansion allowances, safe headers,
NLDAS intents/journals/month manifests, gauge ledgers, batch closeout, shared
derived tables, control and small-file/block allowance. Authentication material
is never retained. Inputs remain referenced; histories are not copied per origin
or model. At the final observation approximately **378.5 MiB** remained beyond
the proposed obligations. The capacities are not allocated or reserved against
concurrent filesystem users. Fresh free-space, inode/quota, retention and
peak-working-space admission must precede a live configuration and each batch.

The exact proposed residual is unchanged:

- NLDAS: **331 months, 993 request slots, 166 candidate batches**; four retained
  fields and their earlier seven attempts remain referenced.
- Gauge: **335 query windows / 10,188 dates, 168 candidate batches**; 27 retained
  objects and their earlier costs remain referenced.
- Total: **1,328 request slots / 334 candidate batches**, not model runs.

Unexpected pagination, failures, retries or expanded source work are outside
this no-retry projection. Their retained evidence and costs must precede any
new exact continuation. No old allowance, receipt, reservation or source decision
was rewritten.

## Verification, final artifacts and reproduction

Private home runtime root:
`/home/jaguir26/project1_ucsc_phd_history_readiness_20261213_r01/`.

Authoritative outputs are in its **final_r02/** subdirectory:

- `source_evidence_view.r03.json`: updated diagnostic view, consumed by the
  unchanged v2 R reader.
- `readiness.r01.json`: scope-specific dependencies and measured prospective
  home capacity.
- `protocol_review.r01.json`: 21 calibration, three separation, 23 assessment
  and four illustration origins; no settings selected.
- `publication.r01.json`: exact input/output and producer identities.
- `readiness.tests.xml`, `consumer_checks.r01.json` and
  `independent_readback.json`: final checks.

The outer-root first run is development evidence, not the authoritative
handoff. Its original producer text is retained as
`development_producer.r01.py`. Final review added explicit root-level
no-adoption checks, separated collection from final input acceptance, and made
the observed allocation credits explicit. The final 32-test run and R consumer
check use the final sources/view. Earlier evidence is retained rather than
silently replaced.

The [independent reader](post_gefs_readiness_20261213_reproduce.py) imports no
new producer, acquisition adapter or model code. It refuses network,
subprocesses, credentials and writes; limits address space to 512 MiB,
CPU to 60/90 seconds and total reads to 96 MiB. It verifies saved arithmetic
and source scopes, not historical free-space observations or a new live
admission. The producer is offline-only, uses 768 MiB, 120/150 CPU seconds,
bounded source reads and exclusive small outputs. The final R check uses the
existing synthetic fixture and a 180-second outer wall limit.

Run the focused Python suite from the repository:

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 \
python3 -B -m pytest tests/python/test_post_gefs_readiness.py -q -p no:cacheprovider
```

Replay the actual saved handoff read-only:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B \
  docs/model_audit/post_gefs_readiness_20261213_reproduce.py \
  --publication /home/jaguir26/project1_ucsc_phd_history_readiness_20261213_r01/final_r02/publication.r01.json \
  --consumer /home/jaguir26/project1_ucsc_phd_history_readiness_20261213_r01/final_r02/consumer_checks.r01.json \
  --tests /home/jaguir26/project1_ucsc_phd_history_readiness_20261213_r01/final_r02/readiness.tests.xml
```

The [compact recorded readback](post_gefs_readiness_20261213.json) retains the
final handoff identities and capacity snapshot. Reproduction needs the named
retained runtime inputs; a Git checkout alone does not bundle the archives.

## Remaining decisions and next eligible action

The default recipe still has **zero of 51 accepted complete scientific bundles**.
No new substantive scientific provider reply was found by the current
provider-domain mail search; it returned the already assessed NASA recovery
answer. Original-file recovery is answered, while the separate scientific
cohort question remains pending. NCAR CFS remains an alternative route, not
a requirement for an independently qualified NLDAS primary route.

NLDAS edition/publication, gauge training edition/quality, GEFS source evidence,
NWM historical reach/complete archived-series attribution and GloFAS actual
cohorts/publication remain separate claims. Exact historical checksums for
every hour and the precise v3.4 web-interface release hour are not additional
universal prerequisites.

The protocol review preserves the common 1993 start and actual issued inputs,
shared Gaussian/quantile histories, direct-plus-transfer extension and paired
assessment. The 15-day grid has 13-day overlaps between 28-day target windows.
Assessment density, features/lambda, discounts, route-specific priors, exAL
approximation adoption and the measured fitting budget remain owner choices.
The structured exAL method's present synthetic-only qualification is not a
production authorization.

The next executable scientific action is a small real historical pilot **after
its relevant source evidence, actual live configuration and fresh physical
admission pass**. Then measure service-specific throughput, finish history,
independently verify one real nine-model bundle, expand through version/season
boundaries and accept the 51 bundles. A calendar completion ETA cannot be
defended before these prerequisites and measurements. Full-data reference
replacement fits still need the owner's separate approval.

All six protected user files, the Corrected-3 article, existing model algorithms,
native data, reference fits and prior receipts are preserved. Integration uses
explicit staging, an ordinary branch push, expected-head PR merge and a
fast-forward of main.
