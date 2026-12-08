# Historical input qualification: current execution record

Date: 7 December 2026, America/Los_Angeles. Base revision: `af4361a`.

Follow-up: [authenticated NLDAS qualification](nldas_authenticated_access_execution_20261207.md)
records the owner's subsequent archive authorization and successful native
metadata/point probes. Its access status supersedes this stage's pending
private-login requirement; the preserved receipts below describe the earlier
qualification.

This record continues the [preceding preparation stage](calibration_next_stage_execution_20261207.md).
It separates evidence obtained from the source services from choices still
needed before a new input release. No hydrological fits, numerical setting
searches, article changes or replacement of reference results accompany this
stage. The 51 existing input bundles remain preserved. The
[evidence index](historical_input_qualification_20261207.json) binds the
receipts, source versions and checks used below.

## Agreed scope

The study uses a common start of 1993-01-01, an information deadline of
23:59 UTC on hydrological issue day T, and targets T+1 through T+28. Historical
publication availability must be reconstructed rather than inferred from a
current archive's target dates. The accepted forecast-weather candidate uses
the previous day's 00 UTC GEFS issue and arithmetic means of all 31 members.
Its earlier sparse qualification remains distinct from a complete new release.

The user has now approved **qualification of UTC-day gauge values from original
subdaily USGS records**, preserving the current results. They also confirmed an
authorized NASA Earthdata account. These decisions authorize source
qualification; they do not adopt a reconstructed gauge series, choose a weather
recipe or approve fitting. Direct regression remains additional to the
transfer function across all nine variants; its numerical settings are still
unselected.

## Current evidence and next requirement

| Component | Established in this stage | Still required |
|---|---|---|
| Discharge intervals | Retained native GloFAS headers corroborate UTC 24-hour means; NWM extraction uses UTC-day sample means; USGS reported daily values use local days | Use a declared common response interval and preserve each product's averaging definition |
| UTC gauge candidate | Five short windows retrieved; 12 of 15 days meet the strict quadrature rule; three lack exact midnight boundary samples | Interpret the unknown 1993 qualifier and choose a scientific boundary/gap policy before considering full-history retrieval |
| NWM v2.1 history | Dated October 19, 2021 public-access instructions precede the October origin; an actual 1993 streamflow object has a retained May 14, 2021 timestamp | Establish June public access and numerical-edition correspondence; an object timestamp alone is insufficient |
| NLDAS access | Exact FORA/NOAH granules and current OPeNDAP routes found; those metadata requests redirect to Earthdata login | Complete the account owner's private setup, then a bounded authenticated metadata and point-access check |
| Original NLDAS editions | NASA's old public GRIB-1 archive was removed; the advertised NOAA operational directory is absent, while its parent is accessible | Original editions remain unrecovered; decide whether a documented equivalent reconstruction can satisfy the study policy |
| Weather recipe | Older fixed NLDAS history followed by issued GEFS is the leading candidate for a physical comparison | Qualify units, soil support, daily intervals, revisions, historical lead rule and source discontinuity before adoption |
| Recent unavailable observations | The exact Gaussian multivariate sequence already has useful observation-row selection machinery; the shared strict loader and quantile paths require further work | Specify source availability masks and complete weather paths, then qualify inference throughout all nine variants |
| Fitting | None started by this stage | Fix inputs and statistical choices, qualify compact production, then approve named pilots and a budget |

The detailed [discharge clock audit](historical_discharge_clock_qualification_20261207.md),
[weather recommendation](historical_weather_recipe_recommendation_20261207.md),
and [recent-history model requirements](recent_history_bridge_requirements_20261207.md)
provide the source/code evidence and alternatives. They are preparation
documents, not changes to the article's scientific claims.

## Gauge qualification and interpretation

The bounded candidate uses site 11160500, discharge parameter 00060 and five
three-day UTC windows: 1993-01-01, 2010-01-01, 2021-01-20, 2021-06-04 and
2021-10-17. The method integrates piecewise-linear segments between actual
timestamped observations and divides by 86,400 seconds. It requires actual
samples at both UTC midnight boundaries; it neither extrapolates nor silently
bridges long gaps. The explicit one-hour maximum gap is a **qualification
fixture setting**, not a selected scientific quality policy.

The [probe script](../../scripts/qualify_usgs_utc_daily.py) retains raw native
responses, offsets, qualifiers, units and sample-level provenance outside git.
The initial host redirected to the official canonical USGS host; the first
receipt was preserved before a separate canonical-host run. Winter windows
returned complete native coverage. Two daylight-season requests returned
coverage one hour earlier than the requested UTC range; strict parsing rejected
them. A separately frozen, narrowly padded follow-up is used to investigate
coverage without moving timestamps. Both unsuccessful and successful receipts
belong to the evidence record.

The final bounded result is **12 of 15 days complete under this quadrature
rule**: 3/3 in each winter window, 1/3 in June and 2/3 in October. The three
remaining days lack exact boundary samples; they are not assigned a daily
mean. This is not a finding of three long gaps. Native observations have
15-minute spacing where present, and boundary interpolation has not been
selected. All 1993 samples include `A,[91]`; the source defines `A` as approved
but supplies no matching definition for `[91]`. Other sampled windows use `A`.
The [gauge probe report](usgs_utc_daily_qualification_20261207.md) binds the
individual dates, averaging results and unsuccessful retrievals. Total observed
USGS response bodies across the three attempts were **180,800 bytes**, below
the combined 5 MB allowance.

Successful quadrature of a short current-archive window establishes neither
gap-free 1993–2022 coverage nor the provisional numerical edition available at
an earlier origin. Current approved values can have later corrections. Unknown
qualifiers must remain visible until interpreted. Do not promote this candidate
to a historically qualified observation series on the strength of these probes.
The full UTC day T also ends at T+1 00 UTC, after the agreed deadline; a completed
day-T gauge value cannot simply be supplied to a fit made at T 23:59 UTC.

## Access and source decisions

The [private Earthdata setup instructions](earthdata_access_setup_20261207.md)
give the prepared runtime command. The isolated Python 3.11 client pins
`earthaccess==0.17.0`; preparation did not authenticate. The owner must perform
the interactive login and confirm completion. Credentials and authentication
responses must remain outside chat, git and retrieval logs.

After that confirmation, use the four nominated granules' small metadata
responses first. Read the actual time coordinates, units, layer definitions and
point-subsetting interface before requesting numerical values. Do not download
whole grids to establish a point series. A successful authenticated response
would establish present access, not historical publication or a model-input
approval.

The leading weather candidate is **fixed older NLDAS reference information plus
issued GEFS predictors after a fixed, qualified GEFSv12 boundary**. A possible
historical rule uses issue d−2 for historical target day d, matching the first
future target's 54–72-hour endpoints. The earliest possible boundary under that
mapping is September 26, 2020; actual coverage is not established. Neither this
lead choice nor the boundary is adopted. Long-horizon forecast errors still
differ from first-target errors.

NASA documents format conversion from GRIB into NetCDF, with named exceptions
outside the proposed FORA precipitation and NOAH soil variables. That supports
investigating equivalent numerical reconstruction; it does not certify every
present granule. The known late-2022 revision period and any older archive
stability assumption must be explicit. If originals cannot be recovered, the
user must decide whether that reconstruction, with its stated assumptions,
satisfies the accepted study definition. A source seam or a revised numerical
edition cannot be resolved by renaming dates or standardizing columns.

## Ordered work after the current qualification

1. **Complete access and small physical comparisons.** Resolve gauge quality
   flags and point access, compare eligible older-reference and issued-GEFS
   weather on a small overlap, and state what publication/edition evidence
   actually supports. Present the source recipe, historical lead rule and
   remaining assumptions for agreement.
2. **Version the input representation.** Preserve a daily state calendar
   through T, finite weather features, source-specific observation availability
   masks and actual source/issue/interval identities. Keep available later
   observations when another source is delayed. Historical rows derived from
   earlier NWM forecasts are issued predictions: assess their issue/publication
   availability, rather than imposing the gauge's measured-day completion rule.
3. **Qualify missing-observation inference.** An unavailable gauge value is
   omitted from its likelihood; it is not replaced by a predicted measurement.
   State evolution continues daily. For AL/exAL, qualify latent, scale,
   skewness, objective and count terms together with state updates. M-T0 retains
   historical transfer through T and removes it only from T+1; direct effects
   remain. These changes are requirements, not implemented capabilities here.
4. **Finish common production qualification.** Complete previous-day GEFS
   coverage/extraction for the intended release and the fit-to-compact producer.
   Agree lambda, features, discounts, priors and scale/skewness computation;
   retain the structured-factor production guard until separately qualified.
5. **Approve and measure named pilots.** Small pre-approved cases establish
   cost and numerical eligibility before a finite chronological calibration
   campaign. Freeze selection before assessment. All nine variants eventually
   require the agreed common inputs/specification; replacing current reference
   results requires explicit approval.

There is no defensible fitting ETA while access, source-policy choices,
production qualification and the pilot budget remain open. No background
process from this stage is permitted to proceed automatically from source
retrieval into fitting.

## Reproduction and preservation

Use new runtime directories for every retrieval. The versioned metadata
specifications under `config/historical_input_*_20261207.json` reproduce the
small public requests. Redirect locations are now retained by the metadata
capture script, with redirects still disabled; prior frozen captures are
unchanged. The temporary signed redirect for NASA's public PDF remains only
in its runtime receipt, not in committed specifications.

Run the focused offline checks from the repository root:

```sh
python3 -m pytest -q tests/python/test_historical_source_metadata_capture.py tests/python/test_usgs_utc_daily_qualification.py tests/python/test_setup_earthdata_access.py
```

The machine-readable index records actual counts, frozen sources, response
body accounting and remaining gates. Its claims apply to this bounded source
work. Earlier model checks are retained in their original execution records;
they are not repeated or promoted to full-data evidence here.

The final focused check passed **61 tests**: 16 metadata, 33 UTC-gauge and
12 credential-setup tests. Independent review found a future nested-receipt
budget defect; it was corrected and tested without repeating the network
probes. Their executed sources and receipts remain unchanged. Independent
review also confirmed the calendar, observation-mask and transfer-boundary
requirements. Known direct-HTTP source response bodies across this and the
preceding stage total **21,859,822 bytes**. This excludes browser/GitHub-tool
traffic, package installation and separately recorded FTP control/listing
traffic; it is not a total network-transfer measurement.
