# First-origin source evidence and dependency packet

The [offline preparer](../../scripts/prepare_first_origin_source_packet.py)
organizes the existing source questions around **January 23, 2021**, the first
registered calibration origin. It prepares evidence and exact dependencies;
it does not accept a source, authorize acquisition, select statistical settings,
release inputs or fit models. The article and current forecasts are preserved.

The registered 51 dates, their 21 calibration / three separation / 23 assessment /
four illustration roles, the 1993 state calendar and T 23:59 UTC information
deadline remain unchanged. Another origin cannot silently replace the first
candidate. A later source-eligible origin requires a separately stated scope.

## Read-only plan and exclusive preparation

The default action reads local retained evidence and prints a compact result:

```sh
python3 -B scripts/prepare_first_origin_source_packet.py plan \
  --repository-root /data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/common_input_release_20261209 \
  --runtime-root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime
```

An explicitly requested preparation writes only to a new direct child of the
named runtime stage. Existing outputs and symlinked stages are refused:

```sh
python3 -B scripts/prepare_first_origin_source_packet.py prepare \
  --repository-root /data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/common_input_release_20261209 \
  --runtime-root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime \
  --output-dir /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01/first_origin_source_packet.r01
```

This command is a proposed reproducible invocation, not a statement that it has
been executed. The root execution record binds actual commands and identities.
No network method, provider contact, controller phase or numerical fit is
available in this script. Input identities are checked again after inspection.

## Output and interpretation

| Asset | Meaning |
|---|---|
| `packet.json` | Bound evidence, candidate period, six CFS cells, physical/soil issues, consumer requirements and finite next questions |
| `source_register_draft.json` | `weather_source_origin_candidate_register`, explicitly distinct from the readiness evaluator's accepted register; all nine source-origin rows remain held |
| `rolling_dependencies.csv` | 960 exact parent/index pairs, with issue, role, lead, target and both required variables; planned URLs do not establish existence or publication |
| `CFS_calendar_dependencies.csv` | 10,130 consumed daily targets and each required next-midnight soil endpoint, without inventing monthly parent membership |
| `cache_inventory.json` | Exact local range/index/message identities and known reuse; immutable cache records are not historical source acceptance |
| `cost_scope.json` | Known range bytes, cached bytes and unresolved costs across the entire consumed historical-weather scope |

The candidate source register includes USGS, NWM, GloFAS, future GEFS precipitation
and soil, CFS historical precipitation and soil, and rolling GEFS precipitation
and soil. Its finite `release_scope` describes the **candidate** only; its kind,
held status, false availability claims and empty publication-evidence lists
prevent it from impersonating an accepted register. The existing source and
versioned-input qualification receipts remain the release mechanism.

The script verifies the retained CFS coverage report against its original
edition manifest and assessment, binds the exact soil-export review, and
reuses the dated source-status and model-consumer records. Every CFS accounting
cell remains scoped to its recorded evidence. The March 30, 2011, 12 UTC handoff
is an initialization boundary, not a universal valid-time split. Both early
and modern soil parent/export lineage require qualification. Existing regional
nodes remain fixed; missing static fields do not by themselves veto that
regional interpretation. The recovered-original-editions requirement for any
consumed older NLDAS remains binding; qualifying CFS would not recover NLDAS.

The candidate first-origin rolling history is **September 26, 2020–January 23,
2021: 120 distinct d−2 00 UTC issues, 960 mean/control parents and 1,920 native
variable fields**. The full registered tail through December 25, 2022 is 821
days / 6,568 parents / 13,136 fields. The first packet does not acquire that
larger scope. Later leads from one future issue cannot replace rolling issues.

Cache inspection reuses the existing GEFS source-key, index-range and cache
validators. It examines named retained catalogues and exact request paths,
rather than scanning the workspace. Previously qualified all-member days can
supply their identical **control** fields; individual perturbed members are
never relabelled as a provider mean. Source identities and native payloads are
deduplicated by exact object/variable and content. No old 31-member cost estimate
is reused as a mean/control budget. Current cache observations bind immutable
assets; a live controller's mutable status is not a scientific dependency.

## Costs and the remaining gates

The cost scope includes the **whole 10,130-day CFS prefix**, the 120-day rolling
segment and feature carry-in. Unknown CFS parent membership, missing indexes,
source/header metadata, native costs, retention and scratch remain `null` or
explicitly unresolved. They never become zero costs. The 2,880 one-pass index
and range GETs, or 5,760 two-attempt exposure before reuse, exclude unresolved
metadata/HEAD/listing work; an aggregate request cap remains unselected. The
future campaign's allowance is neither transferred nor renewed.

Feature recipe, lag and initial-feature policy are not chosen by this packet.
Without `--carry-in-days`, required pre-1993 dependencies remain unknown. A
declared count records dates before the state-calendar start, without inventing
values or claiming scientific qualification. Even a declared zero count needs
the actual recipe's justification. Full-history costing must include every
consumed carry-in asset and its source/publication evidence.

Before historical native acquisition, establish the selected source editions,
publication bounds, soil meaning and applicable splice qualification; complete
the exact object/range inventory and preserved service/attempt ancestry; approve
finite methods, byte/request/retention/scratch caps; and reconcile combined
reservations with the running future campaign. Before input release, separately
qualify gauge quality and UTC masks, NWM version/member/complete day-eight
support, GloFAS history latency and all nine actual consumer mappings. Native
completion, today's source approval or an old collection date cannot substitute
for these source-origin publication claims.

Targeted checks are offline:

```sh
python3 -B -m pytest -q tests/python/test_prepare_first_origin_source_packet.py
```

They cover the fixed calendar, rolling dependencies, carry-in boundaries,
duplicate and corrupted evidence, exact old-control reuse, unknown costs and
metadata exposure, conservative candidate claims, and exclusive output paths.
