# NLDAS provider response: assessment and integration

Date: 2026-12-10. Scope: private provider reply supplied by the owner, existing
qualification evidence and public NASA documentation. The initial assessment
did not adopt a source, change the original-edition requirement, download
scientific data or authorize fitting. The subsequent owner amendment is recorded
separately below.

The original assessment below records the requirement in force when the reply
was first assessed. The later explicit owner decision is documented in the
[policy update](#policy-update-following-the-explicit-owner-answer) at the end;
the original machine-readable assessment and contract remain unchanged.

## What the response resolves

The reply is relevant to the older weather history, even though CFS qualification
has proceeded in parallel. GES DISC reports that the requested original GRIB
files are unavailable through its recovery route. It identifies NetCDF Version
2.0 as a replacement with the same science-variable values as the corresponding
GRIB Version 002 data. It cannot provide the requested original provenance,
reprocessing history or checksums. This is a substantive answer, rather than an
unanswered recovery request. Existing previously retained native samples
remain valid evidence for their own limited scope.

The private attachment is not copied into Git. Its reviewed content is bound by
SHA-256 `212fa25e7d9155a0be3dadd63c74a5104389b8daeb290869cdde427e15296f92`
(6,805 bytes). Headers, personal addresses, signatures and the quoted email
thread are excluded from this assessment. The digest verifies which supplied
reply was assessed; it is not an independent authentication of the sender.

| Question | Assessment after this reply |
|---|---|
| Does a documented format-conversion route exist? | Yes, for the corresponding GRIB numerical edition; supported by the provider and public documentation |
| Have the original requested files been recovered? | No; NASA reports them unavailable through this route |
| Does format conversion establish the numerical edition available in 2021–2022? | No; historical numerical identity remains unqualified |
| Does the reply establish publication by each information deadline? | No; it supplies no date-specific release evidence |
| Does it authorize replacing CFS or changing the spatial definition? | No |
| Did the reply itself satisfy the recovered-original requirement then in force? | No; that requirement was amended only by the later explicit owner decision |

## Public documentation and exact scope

NASA describes conversion without changing the corresponding data, apart from
specified Mosaic flux conventions; our targets are FORA and NOAH. The relevant
hourly fields are FORA `Rainf` (total precipitation, an accumulated amount) and
NOAH `SoilM_0_10cm` (instantaneous layer water). NOAH rainfall and liquid-only soil
water are different quantities. Hourly precipitation refers to the preceding
hour. The three search results for each family include hourly, monthly and
climatological collections; they are not interchangeable. The README describes
roughly four-day latency, not a guaranteed historical release bound.
([NASA NLDAS README](https://hydro1.gesdisc.eosdis.nasa.gov/data/NLDAS/NLDAS2_README.pdf),
sections 1.3, 1.4.2, 3.1.1, 3.2.2 and Table 8.)

NASA separately documents reprocessing for **2022-08-01 through 2024-03-01**,
released **2024-06-07**, affecting both GRIB and NetCDF collections. This is not a
2020 reprocessing period. The notice does not establish that every variable or
every location changed, nor specify the last revised hour or release-day cycle.
([NASA reprocessing notice](https://ldas.gsfc.nasa.gov/nldas/news/nldas-2-data-re-processed-2022-08-01-2024-03-01).)

The accompanying explanation attributes the rerun to snow-depth inputs that
affected atmospheric forcing and subsequent land states. It describes persistence
of soil-state effects after the initial forcing correction.
([NASA rerun explanation](https://ldas.gsfc.nasa.gov/sites/default/files/ldas/nldas/issues/NLDAS-2_rerun_Aug2022-Mar2024_summary.pdf).)

These pages were inspected through primary-document browsing on 2026-12-10;
this stage did not retain additional HTTP response bodies or acquire data files.

## Initial consequences for the proposed older prefix

The candidate fixed older history, 1993-01-01 through 2020-09-25, lies outside
that documented rerun. This improves the case for evaluating a converted-prefix
alternative if the owner later changes the originals-only policy. It does not
prove the absence of other revisions, establish an earlier publication date, or
recover the historical numerical edition. Nor does it make the current
2022-08 onward archive a substitute for the edition available during 2022.

The distinction is between two independent claims: a lossless representation of
a given edition, and identification of the edition that existed by a particular
deadline. The response substantially supports the former and explicitly lacks
the requested records for the latter. A checksum taken now can freeze current
retrievals; it cannot retrospectively establish their earlier contents.

Before the subsequent owner answer, the fixed-prefix decision was **HOLD under
the recovered-original policy then in force**.
No generic metadata label, present-day access date or isolated matched sample
can promote the entire 1993–2020 history. Conversely, the absence of a historic
checksum for every hour need not be imposed as a new requirement: a sufficiently
specific, auditable cohort-level edition and release record could qualify its
stated dates and variables.

## Work identified at the initial assessment

The source investigations in items 1–4 still apply. The policy decision required
in item 5 has since been supplied and implemented through the versioned view
described below.

1. Mark the NASA recovery route as answered and unavailable, retaining the
   original request and all prior evidence. Do not keep waiting for that same
   recovery answer or repeat its downloads.
2. Continue the already authorized CFS edition, publication and physical-variable
   checks, plus independent gauge, hydrological-product and GEFS preparation.
   The NASA response neither resolves nor invalidates those investigations.
3. Retain the existing NLDAS extraction, unit and UTC-aggregation qualification
   as technical evidence. If the owner permits an equivalent-prefix alternative,
   reuse those readers and original samples for a bounded comparison; qualify
   the chosen fixed spatial support before any larger extraction.
4. Keep a source comparison at the level of eligibility and physical meaning.
   Do not select NLDAS versus CFS using assessment-origin model performance, or
   silently combine their soil definitions and spatial footprints.
5. At this stage, a converted-prefix investigation required an explicit policy
   decision on the recovered-original prerequisite. The owner later supplied
   that decision; its exact scope and remaining scientific gates are recorded
   below. Source adoption, download allocation and full-data replacement fitting
   remain separate decisions.

## Implemented checks and reproducibility

The offline [assessment script](../../scripts/audit_nldas_provider_evidence.py)
binds this one reviewed reply by digest and emits a compact scientific summary.
It records format equivalence, original recovery, historical numerical identity,
publication and the fixed owner policy separately. Unknown release hours remain
unknown; the last rerun calendar day is conservatively included without asserting
a particular revised hour. The script refuses unreviewed product/field pairs and
silent policy changes. It never adopts inputs or contacts a provider.

The targeted [tests](../../tests/python/test_audit_nldas_provider_evidence.py)
exercise both rerun boundaries, UTC release-day interpretation, wrong physical
quantities, monthly/climatological substitution, changing private evidence,
output limits and exclusive report creation. **24 tests passed**. A direct
offline execution against the supplied attachment produced the expected HOLD
for both older-prefix variables, with zero network requests and no runtime
report written by this subtask. The coordinator may retain the compact result
within its admitted shared budget.

```sh
python3 -m pytest -q tests/python/test_audit_nldas_provider_evidence.py
python3 scripts/audit_nldas_provider_evidence.py \
  --provider-response /absolute/private/path/to/the/reviewed/attachment.txt
```

Use `--output /an/admitted/new/result.json` only after the shared resource check.
The writer refuses to overwrite an existing report and caps output at 16 KiB.
The private source must remain outside Git. No new provider message is needed
to incorporate this response.

Existing technical evidence:
[authenticated NLDAS qualification](nldas_authenticated_access_execution_20261207.md),
[physical comparison requirements](nldas_gefs_point_comparison_requirements_20261207.md),
[shared input preparation](shared_input_preparation_20261208.md), and
[the integrated readiness plan](physical_correspondence_and_input_readiness_plan_20261210.md).

## Policy update following the explicit owner answer

The owner subsequently selected **“Use provider-supported equivalence criterion
(Recommended)”** in response to the specific question about replacing the
recovered-original-file requirement for **1993-01-01 through 2020-09-25**. This is
an explicit amendment, rather than an inferred consequence of the NASA reply.
Its conversation reference is
`send_user_message_question_reply/request_user_input_async/call_9fdd0709681a4972926898a642ae0dcb/question0`.

The amendment replaces only the file-recovery criterion within that fixed
prefix, for hourly FORA total precipitation and hourly NOAH total soil water in
the 0–10 cm layer. It permits considering the documented NetCDF representation
of the corresponding GRIB edition. It does not declare the source adopted,
establish historical numerical identity or publication, alter the fixed spatial
support, authorize full-history retrieval or permit model fitting. The original
file-recovery rule remains applicable outside the amendment's scope, including
any separately proposed pre-1993 feature carry-in. Monthly collections,
climatologies, liquid-only soil water and other variables are not included.

The new [policy adapter](../../scripts/nldas_provider_equivalence_policy.py)
computes a scoped effective-policy view from the unchanged contract, its
unchanged prior owner decision, the bound NASA assessment and the new explicit
owner-decision receipt. It checks the exact question and answer, finite scope,
lineage identities and remaining requirements. It does not replace or modify the
legacy readiness checker or claim that it has recomputed readiness under the
amended criterion.

The coordinator records this receipt at
`physical_input_readiness_20261210_r01/provider/equivalence.owner_decision.json`
and the effective view at `provider/effective_policy_view.json`, within the
admitted provider allocation. `decision_recorded_at_utc` denotes the time of
curation; the exact timestamp of the owner's message was not supplied and is not
invented. The original `provider/assessment.json` remains unchanged as the
earlier assessment. Its old HOLD for original recovery is historical context,
not the newly amended file-format criterion.

The reviewed records were saved without altering the original assessment:

| Record | Bytes | SHA-256 |
|---|---:|---|
| Explicit owner decision | 3,533 | `7624ca66d81fc2835b736dfb58ca33a53a8eea8097928e8db13c80f1329008e9` |
| Effective policy view | 3,129 | `f01a5db95261082c3535879bd7706cb7ef8ed5d1c83438581d8a4e2621f220d8` |

The effective scientific status is still **HOLD for separate qualification**:
physical quantity, spatial support and temporal interpretation; historical
numerical edition; and historical publication by the information deadline all
remain to be established. The amendment removes an unavailable-file prerequisite
and makes the converted-prefix investigation possible. It does not remove those
three scientific requirements or select NLDAS in preference to CFS.

**25 additional targeted tests passed**, covering changed provider evidence,
rewritten original contracts, silent date or field extensions, unsupported
qualification claims, waived publication/edition requirements, unauthorized
acquisition or fitting, and accidental mutation of the shared scope. No network
requests or fits were performed by this policy integration.

```sh
python3 -m pytest -q tests/python/test_nldas_provider_equivalence_policy.py
python3 scripts/nldas_provider_equivalence_policy.py propose-decision
python3 scripts/nldas_provider_equivalence_policy.py view \
  --decision /absolute/path/to/provider/equivalence.owner_decision.json
```

Both commands emit a proposed or computed record to standard output; the
coordinator reviews and saves it through the existing shared resource writer.
No protected original file is overwritten.

For readback after merging into another checkout, use the exact helper recorded
in `effective_policy_view.json` under `adapter_source`, after checking its size
and SHA-256. The input-handoff summary loads that recorded helper explicitly.
Its contract and prior-decision paths intentionally retain the original
worktree bindings; a new checkout must not substitute its own paths and rewrite
an already approved receipt. Preserve the referenced worktree while these
records are authoritative. A future relocation requires a separate, documented
binding update rather than altering the saved decision in place.
