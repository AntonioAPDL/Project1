# Prepared NCAR evidence questions — not sent

This is a finite recovery route for the unresolved gates in the
[historical source assessment](cfs_historical_edition_assessment_20261208.md).
It requests product/processing evidence, not an unsupported assertion that all
current files were always unchanged. Sending it requires a separate explicit
instruction; the present source investigation has made no provider contact.

## Draft

We are reconstructing historical information available by January 23, 2021
23:59 UTC for a retrospective river forecasting study. Our candidate historical
weather prefix is January 1993 through September 25, 2020, from selected-hourly
CFSR/CFSv2 collections d093001 and d094001. Can you help establish the following?

1. Which numerical/processing editions do the currently served PRATE and SOILM1
   parents represent? Do provider records identify when those editions became
   available, and any replacements, conversions or corrections since January
   2021? A dated statement covering an identified processing cohort would be
   useful; we do not require a separate historical checksum for every day.
2. Our sampled parents are `prate.gdas.199301.grb2`,
   `soilm1.gdas.199301.grb2`, `prate.cdas1.202009.grb2` and
   `soilm1.cdas1.202009.grb2`. Current catalogues report modification dates
   July 4, 2010 for the early files and October 2, 2020 for the modern files.
   Were those timestamps retained during later archive migrations or numerical
   reprocessing? What provider evidence binds these files to their released
   numerical editions?
3. Does SOILM1/SOILW in both collections denote total water, including frozen
   water, in the 0–0.1 m layer? Can the producer/export history establish that
   it is distinct from liquid-only SLC, including in the older GRIB2 products?
4. Is the selected-hourly CFSR PRATE cohort now served consistently corrected
   for the February 2010 distribution/interval-metadata issues? Were there
   later changes relevant to the candidate period?
5. Do the January–March 2011 continuation files use the documented parallel
   CDAS-T574 stream before the March 30, 2011 12 UTC operational handoff? Were
   their grids, field definitions or numerical processing subsequently revised?
6. Could you identify the exact subsetting selectors for one instantaneous
   surface LAND and surface HGT field in each full six-hourly collection
   d093000/d094000, on the corresponding high-resolution Gaussian grids?
   We need only a tiny regional extract at January 1, 1993 and September 30,
   2020, preserving native nodes; pressure-level HGT and regridding are not
   intended. The full d093000 metadata endpoint declared 2,992,217 bytes;
   our bounded retrieval did not yield a complete JSON response.

The sampled native messages and retained metadata can be supplied by hash,
parent name and exact valid time if useful. No claim of original-edition
availability is being made solely from collection publication dates or current
catalogue modification timestamps.

## Decision after a response

Bind the complete provider response, relevant source/cohort, valid period,
variables, numerical edition and release-time precision to the existing
offline evidence manifest. Evaluate the statement against the earliest study
deadline, then every applicable origin. A contradictory, partial or undated
answer must retain the appropriate UNKNOWN/FAIL outcome. Do not convert it
into a general archive-stability assumption or broaden the approved source
recipe without an explicit recorded decision.
