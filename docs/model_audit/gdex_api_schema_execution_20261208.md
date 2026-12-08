# GDEX metadata access and current response format

Date: 8 December 2026, America/Los_Angeles.

This continues the [bounded preparation execution](precalibration_execution_20261208.md).
It changes the metadata reader and its offline continuation checks, not a
statistical model, source-adoption decision or article result.

## Actual observation and diagnosis

The owner configured a replacement token through the private terminal helper.
Its file has private permissions outside Git. The bounded private continuation
then sent one GET to `https://gdex.ucar.edu/api/summary/d093001/`.
The server returned HTTP 200 and 183 bytes of credential-checked JSON:

```json
{"status":"ok","http_response":200,"error_messages":[],"data":{"subsetting_available":true,"data":[{"request_type":"T","group_index":0}]},"contact":"datahelp@ucar.edu"}
```

The reader had required the `https_response` field shown in the retained API
README. The provider's actual response instead uses `http_response`, with an
explicit `status` and `error_messages`. The reader correctly withheld an
application-success claim under its old schema and stopped before another GET.
Its earlier evidence-retention correction preserved the complete safe body, so
the discrepancy can be resolved without repeating the exhausted summary request.

This is a response-format incompatibility, not evidence of an invalid token.
Conversely, a successful global metadata GET does not by itself prove token
validity or authorization for later user-specific subset operations. The record
establishes the returned dataset capability only.

The actual receipt is at
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gdex_authenticated_continuation_20261208_r01/metadata_receipt.json`.
It records one new request, 183 observed/charged bytes, and a closed capture with
33 cumulative attempts, 4,287,477 charged bytes and the same 40 registered
package-A keys. The first summary has used its two lifetime attempts. The
remaining three canonical endpoints have not been requested. The original
anonymous 183-byte episode and its conservative reservation charge remain
unchanged; its missing body has not been reconstructed.

## Corrected qualification and finite continuation

Accept the observed current envelope only when `status="ok"`,
`http_response=200`, `error_messages=[]` and one recognized `data` object agree.
Preserve the documented legacy envelope as a separate recognized schema.
Reject contradictory or mixed success declarations, nonempty errors,
unrecognized schemas and invalid dataset/operation payloads. Current-format
application 401/403/429 responses retain their stop behavior, including the
rate-limit host closure. Safe transport evidence remains separate from
application qualification; credential-bearing or invalid JSON is not exposed.

The prospective schema-4 continuation binds the actual private receipt,
closed state/journal, retained prefix body identities and one fixed output
directory. Every cached prefix response must qualify **offline before a token
is read or another request is made**. The first summary is reused, never given a
third request. Other cached endpoints, if any, have one lifetime attempt;
remaining endpoints must be unattempted. Only the remaining suffix of the same
four canonical URLs can be requested. No new transport keys, source-body
allowance, THREDDS recovery, subset submission or native download is introduced.

The bound plan is
`gdex_access_20261208_r01/current_schema_continuation_plan.json` under the external
runtime root. Its first prefix contains the single retained summary, leaving
at most three new requests. Source snapshots and tests must pass before live
continuation; resulting receipts distinguish cache reuse from actual GETs.

### Collection identifiers in returned templates

After the current-envelope correction passed 130 offline tests, the first
summary qualified from cache without another GET. The next GET returned a
372-byte successful template whose active dataset identifier was `ds093.1`.
The route had been registered as `d093001`, so the original exact string check
stopped on `control_template_dataset_mismatch`. This body was also retained.

The compatibility map now contains only the two selected-series pairs:

| Canonical API route | Legacy template identifier | Actual evidence |
|---|---|---|
| `d093001` | `ds093.1` | Directly returned by its registered template endpoint |
| `d094001` | `ds094.1` | Initially a compatibility candidate; confirmed by its own returned template in the final continuation |

This map does not normalize arbitrary strings, case, punctuation or neighboring
collections such as `ds093.0`. Payload identifiers and template identifiers must
belong to the requested collection's fixed pair. The actual returned template
text remains unchanged. Native subset drafts must retain the provider's actual
identifier rather than silently rewriting its submitted value.

The second bound continuation is
`gdex_access_20261208_r01/dataset_id_continuation_plan.json`. It binds the closed
34-attempt, 40-key parent and both exact cached bodies, permits the observed
template-identifier refusal only on registered template endpoints, and requires
both responses to qualify offline before any credential read. Only the final
two untouched endpoints remain eligible for a GET. There is no new summary
attempt, new transport key or added source-body allowance.

The returned template is a structural example. Its default dates, pressure
levels, parameters and 2.5-degree grid are not the selected precipitation/soil
recipe. Their presence does not establish availability or physical suitability
of the required native fields. Those selectors and grids require actual source
metadata and numerical qualification before any adoption.

## Completed bounded execution

The final correction passed **143 offline tests**, with zero failures, errors or
skips. Its frozen source identities were checked before live execution, and an
independent read-only review found no remaining material issue. Qualification
is recorded at
`gdex_current_api_qualification_20261208_r01/qualification_dataset_alias_r01.json`
under the external runtime root. The earlier 130-case checkpoint and both live
schema refusals remain preserved as their actual historical records.

All four metadata responses now qualify:

| Dataset | Operation | Body bytes | Final continuation |
|---|---|---:|---|
| `d093001` | Summary | 183 | Reused from the sealed cache |
| `d093001` | Control template | 372 | Reused from the sealed cache; `ds093.1` confirmed |
| `d094001` | Summary | 183 | One new GET |
| `d094001` | Control template | 383 | One new GET; `ds094.1` confirmed |

Both summaries report subsetting available with request type `T`, group 0.
Both templates pass structural validation. The final continuation made exactly
two new GETs and charged 566 bytes, with no stop. Across token-configured
execution and the two compatibility continuations, four new GETs charged
1,121 bytes; cache reuse added no source requests. Cumulative inherited
accounting ends at **36 attempts, 40 package-A keys, 4,288,415 charged bytes and
4,026,271 observed bytes**, with no active or reserved request. The original
conservative charge and the THREDDS closure remain intact.

The completed receipt is
`gdex_dataset_id_continuation_20261208_r01/metadata_receipt.json`. Its
`all_metadata_complete` and `both_datasets_report_usable_subset_metadata` flags
are true. Its `authenticated_request_sent` flag is true, while
`authenticated_access_established` remains false: these global metadata GETs
do not independently prove authorization for a user-specific subset job.

No subset was submitted and no native CFS field, full history, statistical fit
or replacement input release was produced. The next stage remains the explicit
native selector and edition qualification below. Token setup is complete and
requires no further action from the owner at this stage.

## Subsequent source qualification

Returned summary/template metadata can support a bounded native-probe draft.
It does not establish historical numerical editions, publication availability,
physical comparability or complete daily data. The next candidate draft is
precipitation and total 0–0.1 m soil moisture from each CFS stream, initially one
native field per variable, before costing two complete days. Exact parameter,
level, product, time and subset selectors must come from actual metadata.
An unresolved selector is not replaced by a guess. Original NLDAS recovery and
the historical edition requirements remain separate.

The GEFS campaign remains in its existing supervised namespace. This work
does not modify its frozen sources, budgets, process or reference inputs.
