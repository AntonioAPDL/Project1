# Feature dependencies before historical extraction

The [preparation envelope](../../config/weather_feature_dependency_envelope_20261209.json)
covers the three weather recipes already implemented by
`R/calibration/input_contract.R`, both precipitation transformations, and the
three existing scaling methods. It does not select a recipe or a model parameter.
The owner delegated this finite preparation decision on 9 December 2026.

For an antecedent window of length A, the existing builder averages the A
**preceding** precipitation days, excluding the current day, on the physical
scale and then applies the declared transformation. Therefore A = 28 requires
precipitation for **4–31 December 1992**, before the state calendar starts on
1 January 1993. The ordinary L + A − 1 dependency formula in the preceding plan
would apply to a window including its lagged endpoint; this builder has an
additional one-day offset. The exact implemented indexing determines support.
The current precipitation–soil interaction needs the two current-day physical
inputs, with the declared precipitation transformation applied first. None of
the current recipes needs pre-1993 soil values.

The 28-day maximum is a finite preparation bound chosen to accommodate windows
up to the forecast horizon. It is not an optimality claim or a final covariate
selection. All A = 1,…,28 remain available. Independent lagged columns or longer
windows require a revised dependency specification before extraction or fitting.
The historical weather source must separately qualify this extra December
precipitation coverage, its physical definition, numerical edition and publication
by the origin. No initial values are invented and no early windows are shortened.

`tests/R/test_feature_dependency_envelope.R` checks all supported recipes,
transformations and window lengths, the excluded current day, exact carry-in
support, the interaction order and historical-only scaling. The actual builder
has not changed. Four test blocks contain 585 passing expectations. Run:

```sh
Rscript -e 'testthat::test_file("tests/R/test_feature_dependency_envelope.R", stop_on_failure=TRUE)'
```

Runtime `qualification_implementation_r01/feature_dependency.r01/` contains a
hashed configuration/builder/test manifest and a 28-row **requirements** CSV;
the CSV contains no scientific values. Cache identities must bind the source,
origin information view, dates, eligibility/masks, training endpoint, complete
feature specification, carry-in and scaling period. Subsequent calibration
preflight must enforce this envelope or require its explicit revision; this
document does not replace source or run-plan validation.
