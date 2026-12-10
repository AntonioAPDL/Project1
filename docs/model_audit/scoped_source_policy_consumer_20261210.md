# Scoped NLDAS daily-support policy consumer

This is a preparation-only consumer of the explicit December 10 NLDAS
amendment. It fills a specific gap between the retained owner decision and a
future source-qualified daily input manifest. The legacy contract, evaluator,
provider assessment, frozen policy adapter and their original results remain
unchanged. It does not introduce a second readiness system.

The implementation is
[`consume_nldas_daily_support_policy.py`](../../scripts/consume_nldas_daily_support_policy.py).
It first replays the exact frozen adapter identified by the retained policy
view. This verifies the original contract, original owner decision, provider
response assessment and subsequent scoped decision with their original paths
and hashes. A checkout at a new path does not recreate historical receipts.

## Meaning of the daily boundary

The amendment applies to target days **January 1, 1993–September 25, 2020**.
The daily aggregation already specified in
[`qualify_nldas_daily_comparison.py`](../../scripts/qualify_nldas_daily_comparison.py)
requires closing native support on the next UTC date:

| Field | Native support for target day d | Daily physical operator |
|---|---|---|
| Hourly FORA `Rainf` | Endpoints d01…d23 and d+1 00 UTC | Sum 24 nonoverlapping hourly amounts; kg/m² equals mm |
| Hourly NOAH `SoilM_0_10cm` | d06, d12, d18 and d+1 00 UTC | Mean four total-water snapshots after dividing kg/m² by 100 |

Thus September 25 requires September 26 at 00 UTC. This is support for the
final permitted daily target, not an additional September 26 target. The
consumer records that interpretation explicitly. It does not claim that the
provider has certified the historical edition or publication of that record.
Missing the final endpoint, substituting a different hour, or treating the
24 precipitation records as rates is not an equivalent daily construction.

Pre-1993 targets, including the proposed December 4–31, 1992 precipitation
carry-in, are outside this amendment. They need separately qualified support
or a separately specified initialization decision. The consumer refuses them;
it does not select zero filling or shorten the antecedent window.

## Interface and retained limits

`consume(view, request)` validates one product and field over at most 31
consecutive target days. Requests contain exactly:

```json
{
  "kind": "nldas_daily_support_policy_request_v1",
  "schema_version": 1,
  "product": "NLDAS_NOAH0125_H",
  "field": "SoilM_0_10cm",
  "target_start": "2020-09-25",
  "target_end": "2020-09-25",
  "native_endpoints_utc": [
    "2020-09-25T06:00:00Z",
    "2020-09-25T12:00:00Z",
    "2020-09-25T18:00:00Z",
    "2020-09-26T00:00:00Z"
  ]
}
```

The command-line entry point reads the bound policy view, reads one bounded
request and prints a JSON report. The caller saves it under the new execution
package's resource guard. The consumer performs no network requests or writes.

```sh
python3 -B scripts/consume_nldas_daily_support_policy.py --request /absolute/path/request.json
```

Its positive result is
`SUPPORT_SELECTION_VALID_SOURCE_QUALIFICATION_HELD`: the request covers the
correct native times under the amended file-recovery criterion. The following
three requirements remain `UNKNOWN`, and source acceptance remains `HOLD`:

- Physical quantity, spatial support and native temporal metadata.
- The numerical historical edition actually consumed.
- Publication of that edition before each applicable information cutoff.

The consumer does not inspect native data or adopt the previously tested point
as the fixed regional support. It does not infer a full-history acquisition,
an accepted input release, model calibration or fitting authorization.

## Connection to the existing shared model inputs

A later accepted source manifest should reference this report as the scoped
file-recovery/support-selection evidence. It must separately bind the native
chunks, spatial rule, edition and publication evidence. Daily physical values
then enter the existing
[`shared_inputs_v2.R`](../../R/calibration/shared_inputs_v2.R) interface;
[`shared_model_inputs.R`](../../R/calibration/shared_model_inputs.R) maps the
same view into all nine model variants. Source acceptance must be established
before an actual-origin mapping is called source-qualified. Preparation flags
remain false for production fitting.

Current product readers require exactly eight complete NWM days with seven
members and 28 complete GloFAS days with 51 members. Native UTC qualification
must establish that support before using those interfaces. A partial eighth
NWM day must not be represented as a complete day to satisfy the array shape.
If the physically complete horizon differs, hold the affected mapping and
review a separately versioned horizon contract. A source-policy report cannot
change the reader's horizon or supply a missing value.

## Verification

[`test_consume_nldas_daily_support_policy.py`](../../tests/python/test_consume_nldas_daily_support_policy.py)
uses independently constructed calendars to cover final-day closure, leap
months, the two distinct temporal operators, wrong product/quantity/frequency,
missing and shifted support, duplicates, non-UTC timestamps, pre-1993 carry-in,
later targets, altered policy gates and changed bound evidence. It also checks
that output mutation cannot change the policy view and that an unreviewed
adapter cannot execute. The real retained owner-decision replay is a separate
execution check; fixture tests do not certify provider evidence.
