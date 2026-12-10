# Common-input qualification: implementation and evidence

Implemented from baseline `f9bf12d24bc199715509be78b11b48243437f551` in
`audit/common-input-qualification-20261209`, following the
[approved staged plan](common_input_qualification_next_plan_20261209.md).
Runtime evidence is under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01/qualification_implementation_r01/`.
This package prepares inputs. It does not change the article, fit models, adopt
an unresolved historical source, select statistical settings or replace results.

## Completed offline work

| Component | Implemented result | Remaining scientific requirement |
|---|---|---|
| Preservation | Explicit streamed profile for the exact 50 originals / 394,047,041 bytes; unchanged legacy evaluator | Generate the actual proof against deployed main, then qualify only this slot |
| NWM first origin | Corrected UTC/source-discharge path has 8 days × 7 members, 56 complete member-days | Independent reach correspondence, historical numerical editions and publication evidence |
| GloFAS first origin | 28 days × 51 members, 1,428 complete member-days | Native edition/history release evidence and spatial correspondence |
| Gauge | Reproduced all nine retained UTC quadrature probes | Full 1993-based UTC history, quality-policy decision and publication evidence |
| Existing historical arrays | 10,250 numerical rows per gauge/product through 23 January 2021 | Numerical coverage does not establish UTC/as-of eligibility |
| Weather features | All current recipes/transformations/scaling remain available; exact precipitation carry-in specified | Qualify the extra 4–31 December 1992 precipitation coverage |
| Historical CFS | Finite evidence-closing packet reuses completed transition observations | Actual cohort/parent membership, numerical editions, soil meaning and release bounds |
| Rolling historical GEFS | Fixed metadata inventory and separate finite cumulative budget | Execute after the existing collector and terminal audit settle; metadata does not qualify past publication |

The native-support audit is reproducible with
`scripts/audit_first_origin_native_support.py audit` and explicit repository,
runtime and fresh output directory arguments; see its
[guide](first_origin_native_support_guide_20261209.md). Actual report
`first_origin_native_support.r02/audit.json` is 104,481 bytes, SHA-256
`b8c25409ef9852729bc87b7517ac7d8ea1e7f76ec8d230a785b768ef685148ea`.
Its 38 evidence identities include the retained native records and qualified
parsers. All nine source rows remain held. The first invocation stopped before
writing output because the gauge parser needed an ISO date rather than the
retained midnight timestamp; the date adapter was corrected and a real USGS
payload regression case added before the successful r02 invocation.

The earlier apparent NWM day-eight problem applies to six members under the
**legacy date-only** convention. It does not apply to the corrected UTC path.
For GloFAS, interval-start labels mean the requested T+1,…,T+28 days use
end leads 48,…,696 hours; the first 24-hour lead represents the preceding day.
Neither result changes the preserved article's preprocessing or forecasts.
Version labels 2.0 and 2.2 are read from the existing manifest and remain declared
chronology, not proof of an original numerical edition. Gauge quadrature succeeds
on nine probes, while three early `[91]` days would be excluded under the
unadopted approved-only candidate policy. Its eligible as-of endpoint is unknown.
The four approved NWM earlier-issued historical fills are retained explicitly.

See the [streamed-preservation guide](streamed_preservation_qualification_20261209.md)
and [feature-dependency decision](weather_feature_dependency_envelope_20261209.md).
The [CFS closing status](cfs_evidence_closing_status_20261209.md) binds the six
unresolved cells and four already observed transition pairs. The
[metadata inventory guide](rolling_gefs_metadata_inventory_20261209.md)
defines the deferred pilot, exact request scope, finite budget and monitoring.
The mean-release assessor's source closure now includes the new preservation
helper, so a new assessment cannot silently execute an unbound dependency.
The legacy checker and legacy contract are unchanged.

## Final sequence and justified refinements

1. Keep the existing future collector and frozen terminal auditor unchanged.
   Their original deadline, attempt ancestry and storage guards remain binding.
2. Merge reviewed code first; execute the real large-object preservation proof
   against main's actual originals; then merge the narrow preservation receipt
   and contract-slot update. This avoids treating a different worktree's files
   or undeployed code as the protected main workspace.
3. Run the separate historical-GEFS metadata inventory only after final terminal
   PASS and the collector's stop. Use a tiny real-interface pilot before the
   remaining inventory. Hold the existing family and worker locks throughout
   each HTTP wave. No native scientific fields are requested by this inventory.
4. Close only genuinely new CFS/provider evidence. A bounded mail review returned
   the same two retained acknowledgements; no technical reply or new outgoing
   message exists in this package. Completed transition probes are reused.
5. Prepare a historical-native pilot and then first-origin history only when
   applicable physical/source qualifications and its separate finite native
   budget are available. Until then these dependent stages remain HOLD.
6. Accept a shared physical release and run nine real no-fit mappings only after
   its full support, source masks, identities and historical availability pass.
   Extend histories to additional origins after first-origin acceptance. Named
   approval for full-data fits remains a later requirement.

The deferred metadata start is necessary because the live frozen collector
cannot reserve a new concurrent campaign. This changes scheduling, not its
budget or scientific scope. The metadata controller gets a distinct maximum
of 1,896 one-pass requests, 128 MiB source-response exposure, 32 MiB captured
header exposure and 24 MiB incremental retention. Pilot and full wave share
those totals and one finite execution deadline. Existing family-wide retention,
ancillary and free-space constraints include both preparation roots. An HTTP
service hold or incomplete pilot produces a recorded HOLD and no automatic retry.

## Verification and handoff

**245 Python tests pass**: 194 connected preservation/native/readiness/assessment
tests and 51 metadata-controller/watcher tests. Connected tests cover the preservation profile, unchanged legacy/mean
contracts, actual native-parser interfaces and mean-release assessment. New
metadata tests exercise methods/ranges, ancestry, finite accounting, header/body
limits, real-interface parsing, shared locks, settled-boundary refusal and the
deferred pilot/full sequence. JUnit receipts are
`connected_offline_tests.r02.xml` and `rolling_metadata_tests.r06.xml`.
The initial connected-test command named two nonexistent test files and collected
no cases; the corrected command produced the 194-case passing receipt.
Exact immutable execution identities are retained in runtime receipts.
The R feature checks have 585 passing expectations across four test blocks.

The three current endpoints are distinct: completed future numerical candidates,
source-qualified history, and an accepted common release. Completion of the first
does not imply either of the other two. No false source acceptance or dummy
all-nine release is created to make the register appear complete.
