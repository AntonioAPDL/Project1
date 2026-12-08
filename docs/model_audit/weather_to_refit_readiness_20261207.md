# Weather-to-refit decision and stage checks

Date: 7 December 2026, America/Los_Angeles.

The [stage register](../../config/weather_to_refit_stage_contract_20261207.json)
and [read-only checker](../../scripts/check_weather_to_refit_readiness.py)
separate prerequisites, completed work, scientific decisions and named fitting
approval. The checker makes no source requests, opens no credentials, launches
no model and changes no files. It does not select numerical defaults.

## Current result

Two stages are complete within their stated scopes:

| Record | Verified scope | Consequence |
|---|---|---|
| Reference preservation | Six protected user files, the existing catalogue and all 51 origin-manifest identities rehashed; article HEAD matches `3ca87006fd8b31b4f98fa03fbd5794e46537c99d` and working tree is clean | A point-in-time identity check; no fit binary arrays were scanned and no background protection is claimed |
| Bounded daily comparison | 112 NLDAS native records; 496 GEFS selected-field records for two January days; two October cache cases explicitly provisional | Physical source checks only; neither historical editions nor source adoption are qualified |

The owner's **“Require recovered original editions”** decision is recorded as
`recovered_original_editions_only` for older NLDAS. Current NetCDF comparisons
cannot substitute for those originals. The weather recipe, historical lead
rule, gauge quality/availability treatment, weather conditioning, statistical
settings, final production qualification and fitting approvals remain pending.
Input-policy discussion is now eligible; its decisions are incomplete.
Production and full-history fitting remain blocked.

The partial-stage receipts are retained under:

`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/daily_weather_readiness_20261207_r01/`

`binding_receipt.json` links the bound contract and current report.
`preservation_snapshot.json` lists the checked references and states the limits
of the preservation check. Separate immutable files record the bounded request
plan, the user instruction authorizing that plan, the original-edition decision
and the completed bounded qualifications. These contain no private mail,
account, authorization-header or cookie identifiers.

## Readiness versus completion

Each stage reports `prerequisites_met`, `completed`, blockers and missing
completion records. For example, agreeing an input policy can have its
prerequisites met while the actual scientific choices remain unresolved.
An approved pilot can be eligible without having been executed. A returned
readiness result is never a launch instruction.

The fixed dependency graph permits versioned input preparation and bounded
algorithm preparation to proceed separately after input-policy agreement.
Statistical agreement does not require all 51 inputs to be built first.
Final production-method qualification follows the explicit numerical and
statistical decisions and the selected qualified input release. Full-history
pilots additionally require their exact approved named run plan.

All nine routes are registered: N/AL/exAL crossed with U-T1, M-T0 and M-T1.
The checker fixes the agreed 1993 calendar start, T 23:59 UTC information
deadline, T+1 through T+28 targets, previous-day 00 UTC GEFS cycle, all 31
members, f720 endpoint, direct-plus-transfer specification and accepted transfer
boundaries. It does not reinterpret fixture evidence as production evidence.

## Commands

After integration into the main repository, the normal check is:

```sh
python3 -B scripts/check_weather_to_refit_readiness.py --runtime-root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime
```

It defaults to the full-history pilot gate. **Exit 2 is the expected current
blocked result**, with a normal JSON readiness report. Exit 0 means the
requested stage's prerequisites are met; `target_stage_completed` must be
examined separately. Malformed or mismatched records also return exit 2, with
a distinct error report and no record contents printed.

To inspect the next discussion gate:

```sh
python3 -B scripts/check_weather_to_refit_readiness.py --runtime-root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime --stage input_policy_agreement
```

Before merge, run the worktree script with
`--repository-root /data/muscat_data/jaguir26/project1_ucsc_phd` because the
protected user files belong to that main working copy. The contract is still
read from the script's worktree unless `--contract` is supplied explicitly.

The [synthetic tests](../../tests/python/test_weather_to_refit_readiness.py)
use temporary metadata and explicit synthetic approval text, without requests,
credentials or fitting:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest -q -p no:cacheprovider tests/python/test_weather_to_refit_readiness.py
```

## Receipt rules for subsequent stages

- Identity objects contain `root`, relative `path`, `bytes` and `sha256`.
  Roots are supplied by the caller as `repository` or `runtime`; absolute paths,
  traversal, symlink escapes, duplicate JSON keys and nonfinite JSON numbers
  are refused. Metadata documents have a 4 MiB limit.
- User decision receipts bind the contract, settled-invariant digest, policy
  identifier, offset-aware recording time, explicit choice and the user's
  quoted instruction/reference. A scientific choice of `false` can be approved;
  execution approval separately requires `authorized: true`. Numeric resource
  limits belong to the named plan rather than being attributed to a user quote.
- Qualification receipts bind their exact scope, reviewed evidence, policy
  receipt hashes, applicable prerequisite qualification hashes and current
  code identities. Production method maps must match the selected all-nine
  method map; production qualification cannot predate the scientific decisions.
- Source-edition coverage is assessed on an explicit finite `release_scope`,
  which may initially contain one registered pilot origin. Every selected
  source/origin needs its publication evidence; older NLDAS needs recovered
  originals. Unused origins and optional illustrations are not prerequisites.
- A versioned release names the exact manifest identity for each qualified
  origin. Final production qualification names the model-specification identity
  for each variant. Named runs must match both, the approved origin role,
  prerequisite identities and explicit positive resource limits. A different
  input bundle cannot pass merely because it has the same origin label.
- A full-history check uses `--candidate-plan-identity IDENTITY_JSON` and must
  match the plan in its explicit user approval. Missing or different plans
  remain blocked. The checker never runs an approved plan.

Hashes identify reviewed artifacts; they do not independently prove scientific
correctness or authenticate the person who wrote a decision receipt. A human
must curate the actual user instruction and review qualification evidence.
Changed scopes or inputs need an explicit reviewed receipt update; the checker
does not silently extend an approval, select a replacement source, launch a
retry or require an automatic refit.
