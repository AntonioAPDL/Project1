# GloFAS v3.4: release-label materiality and retained legacy data

The provider describes v3.4 as a change to map-viewer and related web products,
with no change to modelling or data production/availability. Its listed
production date is December 14, 2022. This supports a narrower interpretation
of that boundary: uncertainty about its exact web-release cycle does not,
by itself, imply a change in the discharge-generating model.
([Official v3.4 description](https://confluence.ecmwf.int/spaces/CEMS/pages/333795738/GloFAS%2Bv3.4).)

This is a documentary materiality conclusion. It does not identify the numerical
edition of every downloaded forecast, demonstrate byte equality across dates,
resolve all earlier minor releases, or establish publication of each consumed
file by its study deadline. Those requirements remain unresolved. The existing
date-only release record and frozen source register are preserved; the new
scoped observation explains its scientific meaning without inventing a UTC
release hour or a new hydrological model at the boundary.

The current Model Output page reports removal of forecast versions 2.1/3.1
from that entry since December 10, 2026. This is a provider access notice;
no new legacy retrieval was attempted, and global unavailability is not
established. Preserve existing native files and request manifests. Any missing
legacy component needs a distinct, verified archival route; do not substitute
new operational versions for an older numerical cohort.
([Model Output](https://confluence.ecmwf.int/spaces/CEMS/pages/242067364/Model%2BOutput).)

The current EWDS page gives a nominal daily update and expressly excludes
time-critical operational use. A current service schedule cannot certify
historical publication for all study origins.
([EWDS service description](https://confluence.ecmwf.int/spaces/CEMS/pages/242067419/EWDS).)

## Reproducibility and scope

The public [observation record](../../config/glofas_minor_release_observations_20261210.json)
records URLs, displayed revision dates, inspection date and the short decisive
provider statement. This is human-checked primary-document browsing, not a
retained raw HTTP archive or a scientific-data acquisition. Reopen the exact
pages and reassess their meaning if their contents change; never rewrite an
earlier executed claim or assume a page revision date is a data-publication date.

The new runtime `evidence/glofas_minor_release.scoped_claim.r01.json` binds this
record and the immutable earlier source view. Root review supports only the
v3.4 product-level materiality interpretation and the current-entry access
observation. Source acceptance, full-history support, historical numerical
edition and publication remain unchanged. No article, fit, input value, source
choice, geographic candidate or live collector was altered by this assessment.
