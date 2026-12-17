# GloFAS spatial decision and paired input preparation

December 17, 2026. This closes the bounded local geographic decision in the
[current plan](current_calibration_planning.md). The old cell and reported
article results remain preserved. Current preparation is the immutable base
release plus the explicit [GloFAS overlay](../../config/glofas_spatial_input_preparation.json).

## Decision and evidence

Select **37.05° N, 122.15° W** for paired input preparation as a geographically
selected **coarse basin proxy**, rather than retaining the nearest grid centre
at 37.05° N, 122.05° W. This selection uses static geography, not observations
of forecast performance. It is a change for the new study/refits, not a
reinterpretation of existing fitted forecasts.

| Static criterion | Previous cell | Selected western cell |
|---|---:|---:|
| Native upstream area | 98.720 km² | 295.902 km² |
| Gauge drainage-area context | 274.539 km² | 274.539 km² |
| Absolute relative drainage-area difference | 64.0% | 7.8% |
| Distance from gauge | 2.09 km | 6.93 km |
| Known contributing model cells | 1 | 3 |
| Basin context covered across three boundary variants | 17.76–17.85% | 64.98–65.06% |
| Intersection-over-union of known support and basin context | 0.150–0.151 | 0.4555–0.4559 |

The fixed immediate 3×3 neighborhood contains seven cells with both native
area and routing support. The western cell uniquely minimizes drainage-area
error **and** maximizes support intersection-over-union in each of the three
retained boundary contexts. No weighted combination or adjustable percentage
threshold is needed to make those criteria agree. Distance favors the old cell;
the selection prioritizes approximate upstream support over nearest-centre
distance. The chosen model outlet is a native routing pit (code 5), with known
contributors at (37.15, −122.15), (37.15, −122.05) and (37.05, −122.15).

The river overlay contains 251 locally queried features from the retained NWM
v3 geometry. It provides high-resolution geographic context without becoming
proof of historical GloFAS channel identity. No national geometry array was
loaded. The comparison PDF is bound by the
[execution index](glofas_spatial_decision_20261217.json), with its actual path
given there.

This follows the geographic comparison recommended in the
[CEMS mapping protocol](https://confluence.ecmwf.int/spaces/CEMS/pages/242067529/Mapping+locations+onto+CEMS-Flood+river+networks):
consider river geography and upstream support, and recognize difficulty at
small catchments. The specific pre-v4 map sections in the
[auxiliary documentation](https://confluence.ecmwf.int/spaces/CEMS/pages/242067380/Auxiliary+Data)
identify the 0.1° maps for versions 1.0–3.4. The broad introductory wording on
that current page is inconsistent about later versions; the explicit map
sections and retained native coordinates are the basis here.

**Scope of the conclusion:** the selected point is a better local coarse-grid
basin proxy under these static criteria. The approximate basin boundaries and
known model-cell footprints do not establish exact gauge-catchment equality.
The existing missing-neighbor routing flags remain recorded; this task does
not relabel an incomplete graph as closed. The approximately 6.9 km model-outlet
displacement is explicit. No stronger spatial certificate, historical publication
claim or forecast-skill gain is inferred. A broader regional search is not
required by this bounded selection.

## Implemented stages and verification

1. Reuse the retained 9×9 native area/LDD maps and three basin variants. Test
   only the new reverse-routing and agreement rule: four tests cover routing,
   cycles, conflicting area/support criteria and boundary disagreement.
2. Compare the seven immediate neighboring candidates and render the geographic
   evidence. The final PDF includes the full northern basin extent. This is the
   only reason the initial plot was regenerated; native acquisition and decoder
   qualification were not repeated.
3. Extract both old and selected points from existing local source files,
   preserving field, version, issue cycle, member and day operators. Two workers
   completed **21,321 historical values** across two version-specific components
   and **72,828 forecast member-days** across all 51 origins in **60.78 seconds**.
   Old-cell historical parity is exact; maximum forecast discrepancy is
   6.66×10⁻¹⁶ m³/s, below the fixed 10⁻¹⁰ parity tolerance.
4. Use the existing xarray/cfgrib extraction route for an independent indexing
   and time/member readback: first/last forecast origins plus January 1993 in
   each history family. All **2,918 selected-point values** match exactly. Both
   interfaces ultimately use ecCodes; full decoder independence is not claimed.
5. Apply the explicit read-only overlay to all **51 common origin views** from
   1993 and check all **nine model mappings** at the first origin. Four negative
   scope/provenance checks pass. First/last origin witnesses preserve all features,
   gauge/NWM values, observation masks and NWM forecast objects exactly. This
   took **43.20 seconds**, with approximately **220 MiB** peak RSS.

The spatial reader replaces both historical and forecast GloFAS arrays together,
retains log(1+x) discharge values and returns the effective source description
and cell-decision identities in the model binding. It grants no fitting or
scientific source approval. No other input variable or numerical solver changed.

Two early extraction attempts stopped before producing data: the first exposed
an incorrect zero-step assumption for the 1993 historical daily messages
(their actual interval is 0–24 hours), and the second an unavailable Python
accessor name. The final reader uses the verified interval and installed
`codes_get_elements` interface. Original files were never modified; successful
pairing and independent readback validate the corrected extraction.

The paired replacement arrays occupy approximately **8.1 MiB**; source GRIBs and
ZIPs were reused without copies or network requests. No Hummingbird setup was
needed for this minute-long local task. No job remains running.

## Current use and remaining work

The [current pointer](../../config/current_input_preparation.json) explicitly
distinguishes the old numerical release from the prepared GloFAS overlay. Its
older 51-page review PDF depicts the base release and is labelled accordingly.
Use `glofas_spatial_input_preparation()` for the new effective preparation;
the earlier read-only adapter still reproduces the unchanged base release.
No past manifest or source-acceptance flag was overwritten.

Do not reopen this cell-selection audit merely because a provider reply is
pending. Retained limitations accompany the chosen coarse-proxy interpretation.
The four later GloFAS forecast-archive generations still require their separate
evidence/exclusion disposition; this geographic decision cannot settle them.
NWM crosswalk version scope and the weather-source interpretation are likewise
unchanged. These are finite study-design dispositions, not missing downloads.

**Next numerical work:** the two targeted real-data diagnostics for the changed
conditional covariance calculation, after explicitly extending its currently
synthetic-only implementation scope. Existing real-data pilot passes use the
earlier covariance method. Do not conflate input mapping with algorithm
convergence or posterior accuracy. Calibration settings, main fitting approval
and article replacement remain subsequent decisions.

Reproduction commands and immutable input/output identities are recorded in the
[execution index](glofas_spatial_decision_20261217.json). All commands require
fresh output paths. Routine status uses `python3 -B scripts/check_current_input_preparation.py`;
it does not refit models or recollect inputs.
