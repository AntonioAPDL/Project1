# Input preparation for the 51-origin study

Date: 7 December 2026, America/Los_Angeles.

This is data preparation under the user's implementation instruction. Model
fitting, parameter selection, replacement of existing results and article
changes remain unauthorized by these input records. The existing 28-origin
release and its 1993 history views are immutable parents.

The [configuration](../../config/calibration_input_preparation_20261207.json)
declares 47 regular 15-day dates and four additional original cases: 21
calibration, three separation, 23 assessment and four illustrative origins.
Every model history starts on 1993-01-01. The extra 23 dates require new GEFS
inputs; their NWM scalar archive and GloFAS forecasts are already local.

## New release contract

The runtime root is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/calibration_preparation_20261207_r01/inputs`.
Its `catalogue.json` is published only after every origin qualifies. Before
that, `assembly_status.json` states the qualified count and explicit failures.
The final catalogue is read back in a private staging path before atomic
publication. Calendar roles are checked against the complete date-role map,
rather than aggregate counts alone.
No missing issued forecast for a study origin is repaired using another
origin or realized future observations. Existing histories and forecasts are
referenced by identity instead of copied into each candidate result.

`history_registration.json` adds the 51 origins to a fresh registration of
the unchanged, version-matched historical components. New origin histories
are materialized separately; the original 28 history files remain unchanged.
Each origin manifest retains the existing `common_1993_model_input_view`
schema, its role, history identity, forecast/verification identities and
qualification limits. The four approved historical exceptions retain their
source issue dates and recorded leads.

The qualified physical GEFS series are aggregated within each member first:
daily precipitation sums four disjoint six-hour accumulations, and soil is
the mean of four common six-hour samples. Arithmetic means across all 31
members provide the deterministic forecast paths. Full member series remain
available. Native lead 696 hours is needed to complete target day 28.

Native UTC target intervals and issue cycles remain explicit. Historical
observations retain their source daily dates. This registration does not
certify identical historical/forecast observation intervals, past publication
availability or numeric operational versions beyond the source evidence.
Those limits remain separate study decisions.

## Reproduction and fitting resolution

The [new builder](../../scripts/prepare_calibration_inputs.py) imports the
qualified immutable extraction and validation helpers. It does not repurpose
the old assembler's 28-origin/2010 assumptions.

```sh
python3 -B scripts/prepare_calibration_inputs.py register \
  --config config/calibration_input_preparation_20261207.json

python3 -B scripts/prepare_calibration_inputs.py assemble \
  --config config/calibration_input_preparation_20261207.json

python3 -B scripts/prepare_calibration_inputs.py verify \
  --catalogue /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/calibration_preparation_20261207_r01/inputs/catalogue.json
```

The resolver accepts an exact origin and optional required study role.
Without `--include-verification`, it neither reads nor requires the future
verification file and returns no verification reference. The Python APIs are
`resolve_calibration_origin` for checked identities and
`read_calibration_origin` for the corresponding data frames.

```sh
python3 -B scripts/prepare_calibration_inputs.py resolve \
  --catalogue /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/calibration_preparation_20261207_r01/inputs/catalogue.json \
  --origin 2021-02-07 --role calibration
```

## Extraction controls and evidence

GEFS runs use at most 16 network workers and one numerical-library thread.
The cumulative new metadata/retrieval payload allowance is 40 GB, with a
20 GiB free-space reserve. Only selected GRIB messages are decoded; global
GRIB archives are not retained. The SQLite task ledger retains successful
native extractions and transfer charges for a source-bound resume.

The command records and logs live under `plan/`, `logs/` and `control/`.
All six-hour archive objects and indexes are checked before retrieval.
Independent local NWM aggregation and GloFAS native-file checks reuse archived
validators in fresh evidence directories; their wiring changes and source
identities are recorded. GEFS daily means are checked independently against
the retained native values during assembly.

The focused [tests](../../tests/python/test_prepare_calibration_inputs.py)
cover dates and calendar roles, the 1993 start, source integrity, physical
values, all-member means, explicit forecast intervals and the separation of
fitting inputs from verification. These checks do not fit a model.

The [release receipt](calibration_input_preparation_release.json) records
the completed catalogue, source and helper identities, verification results,
actual transfer/storage costs and preservation evidence. An input release
is not authorization to start fits.

## Completed release

All 51 views passed saved-file verification and are published in the new
catalogue: 21 calibration, three separation, 23 assessment and four
illustrative origins. Every history begins on 1993-01-01. The final read-back
also checked the exact date-role assignments, all forecast members and
arithmetic weather means, and the separate verification records.

The 23 additional GEFS origins completed 83,421 native extraction tasks with
zero failed tasks in 50.8 minutes. Metadata checks and selected-message
retrieval together transferred 16,251,336,550 payload bytes, below the 40 GB
allowance. The new runtime area occupied approximately 608 MB, including
native point records and the resumable ledger; shared parent sources were
referenced rather than copied. Free space at receipt creation was 94.5 GB.

Independent discharge checks reproduced all 1,288 additional NWM
member-days and 32,844 cached GloFAS member-days from their retained native
sources, with maximum absolute differences of zero. The 21 focused Python
tests passed. Preservation checks verified all 28 parent manifests and 168
referenced historical, forecast and verification files against their
recorded identities.

The source-interval, historical-publication, operational-version and
decision-time qualifications above remain explicit. No model was fitted,
no reference result was replaced and no article file was changed during
this preparation.
