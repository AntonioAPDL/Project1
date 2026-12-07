# Common history start: 1 January 1993

The user selected **1993-01-01 as the common historical start for all Gaussian
and quantile models at all 28 cutoffs**. The planned calibration study and final
model comparisons use this rule. This resolves the earlier pre-1993 coverage
question by restricting every history to the same available period. No earlier
values are filled or invented.

The active rule is [origin_common_history_1993.json](../../config/origin_common_history_1993.json).
Its [release index](common_history_1993_release.json) pins the verified data views.
Other parameter, feature, validation and observation-release decisions remain
pending. This decision does not authorize fitting or replacement of results.

## Prepared data

All 28 views have exact daily coverage from 1993-01-01 through their respective
cutoffs: 10,250–10,951 rows per cutoff. Gauge, GloFAS, NWM, precipitation and
soil values are finite and physically bounded; source identifiers are retained.
The four previously approved historical exceptions retain their issue, cycle
and lead provenance. An independent read-only review confirmed the coverage.

The external catalogue is:
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/origin_input_bundles_common1993_20261206_r01/catalogue.json`.

For each origin, `history.csv` contains raw discharge, explicitly named log1p
storage columns, physical covariates and source lineage. Its `manifest.json`
references the unchanged, already verified forecast and verification files.
Future model preparation should resolve this catalogue through the active rule
instead of taking the historical matrices from the retained 2010 bundles.

Every saved history was read back and checked against its expected dates,
physical values and log1p definitions. Its overlapping 2010-to-cutoff discharge
and covariate values match the earlier verified bundle at tolerance `1e-12`.
All 140 forecast/verification file references retain their parent hashes.
The preparation script and configuration snapshot are retained with the views.

The original five reference bundles, existing fits, article, longer shared
source histories and previously published 2010 views remain unchanged. No
downloads or model fits were performed for this update.
