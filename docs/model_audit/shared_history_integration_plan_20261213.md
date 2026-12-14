# Shared weather and historical acquisition integration

December 13, 2026. Baseline main `c5f85fbe3c7da37c78eece165470424791351292`.
Scope: the three preparation steps following GEFS collection. No calibration,
full-history replacement fit, manuscript change or new provider message.

## Audit and decisions

GEFS collection and independent numerical acceptance are finished. Repeating
global raw decoding or downloading more fields would add no needed input.
However, the 120-day packet, 651-day supplement and 51 forecast-origin products
are still separate. The exact certificate already identifies 50 overlapping
forecast/history days. Construct one shared catalog, retaining that overlap
once and preserving the original source references and scientific HOLDs.

The NLDAS Session, Campaign, native derivation, private transport and owned
offline worker are implemented and tested. The owned-worker bootstrap explicitly
forbids real sockets: its successful fictional execution is not a live historical
download qualification. Preserve that contract. Add a preparation adapter that
selects only the remaining months, attaches the retained-boundary proof and
enforces the smaller residual grant around the existing Session. Test it using
actual Session code and fictional transport. Do not issue a live authority or
rename an offline supervisor as a production downloader while source eligibility
is unresolved.

Gauge monthly transport, original-qualifier preservation, UTC daily derivation
and verification masks already exist. Add exact-request selection and a
caller-owned batch adapter around those routines. Preserve the 27 captures,
partial January 2021 reuse, uncertainty on failed requests, and no automatic
retry or pagination. Source eligibility must precede credential access,
publication, worker launch or scientific requests. Resource and process custody
remain explicit caller requirements, never implied by a preparation manifest.

The nine model adapters already map shared typed inputs. Extend qualification
to actual GEFS weather values across all origins using clearly labelled mixed
fixtures: synthetic hydrological observations/products with real weather. These
are software checks, not 51 accepted scientific bundles or forecasting results.
Keep the existing v2 source-aware real-origin loader and its HOLD behavior.

## Implementation and acceptance

1. Preserve user changes, completed runtime receipts and the article. Work in an
   isolated checkout. Bind new sources and explicit input receipts; use bounded
   reads and small exclusive output files. Current GEFS workers remain closed.
2. Build and test a source-referenced catalog from the accepted old history,
   current supplement and 51 forecast products. Verify 821 consecutive recent
   history dates, 28 forecast days per origin, 50 exact daily overlaps and 2,199
   unique issue/target summaries. Check UTC issue/target/lead relationships,
   physical units/ranges, 30:1 mean/control definition, log(1+x), bounds and
   equality of overlapping native field identities. No averaging across issues.
3. Provide a read-only origin view with complete history through T and forecasts
   T+1 through T+28, using explicit integer row references. The gauge training
   calendar separately ends T-1. Preserve data in physical units and log(1+x),
   scientific eligibility flags, immutable provenance and no-fit status. Test
   missing/duplicate/shifted days, altered references, wrong issue, changed
   values, invalid bounds and post-cutoff history requests.
4. Wire the exact NLDAS 331-month residual and the gauge 335-window residual to
   their existing execution routines. Before constructing a Session or issuing
   an intent, require explicit source and resource admission and caller-owned
   execution. Bound each batch, preserve prior costs and one-use state, retain
   successful captures, and return HOLD without automatic retries on failure.
   Do not create clocks that will expire while waiting for source evidence.
5. Run focused tests against the new integration, then actual bounded offline
   qualification with fictional authentication and HTTP. Check selected requests,
   retained reuse, accounting, expiration, loss of admission, publication failure,
   uncertainty and second-call refusal. Reuse independent native/ledger readers.
   A real held-source canary must make zero credential, network or publication
   calls. No broad repetition of unchanged model-fitting tests.
6. Exercise the common weather view and nine existing model routes across all
   51 origins without likelihood, VB iteration or random draws. Use 48-state
   synthetic hydrological fixtures, real historical/future GEFS weather, and
   explicit fixture-only direct/prior settings. Check finite ordered features,
   observation masks, NWM eight-day support, GloFAS 28-day support, direct states
   retained in every route and forecast-transfer semantics in M-T0/M-T1.
   If some actual weather is constant, do not invent noise to make a test pass.
7. Independently read back catalog identities, calendar partitions and execution
   reports. Record actual test counts, elapsed time, bounds, deviations and
   preserved files. Commit/push, expected-head PR merge and fast-forward main.

## Remaining scientific work

This stage should leave the exact software/data handoffs ready, not claim that
unknown historical science has become qualified. Numerical edition/publication,
gauge training quality/edition, NWM correspondence and GloFAS matching remain
source questions. Once adequate evidence exists, qualify the live owned-child
configuration, jointly admit historical native/derived/scratch storage, acquire
the missing history, independently derive a first complete physical bundle and
use the existing real-origin nine-model loader. Expand through version/season
boundaries before accepting all 51 bundles. Freeze calibration and obtain the
required approval before replacement full-data fits.
