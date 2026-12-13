# GEFS exact completion and historical preparation: execution

December 13, 2026, Pacific. Baseline main
`42af0f6d46c96dc0b6b22b75f455ae9e50fd75ed` (PR 80).
Branch `fix/gefs-exact-residual-20261213` implements the
[reviewed continuation and preparation plan](gefs_residual_and_history_preparation_20261213.md).

## Outcome and scope

The final five-field continuation passed at **15:33:56 PST**. Its independent
watcher confirmed physical worker closure at **15:33:57 PST**, without signals.
All missing fields in the reviewed GEFS manifest have now been collected.
The new packet contains **10,416 unique fields / 651 daily summaries**, combined
with **24,768 older inherited fields** for a **35,184-field required union**.
The older fields retain their prior certificates; this stage's fresh raw
decoding covers the 10,416-field new packet.

The 651-day table is a supplement to the retained forecast/history data, not
the entire shared weather history or an accepted model bundle. The original
scope certificate records 821 historical dates, 120 earlier complete history
days and 400 forecast/history-overlap parents. That overlap supplies 50 more
daily histories without new downloads: 120 + 50 + 651 = 821. Native fields
shared across roles are counted once.

| Work | Actual result | Remaining gate |
|---|---|---|
| GEFS residual native acquisition | Complete; zero missing requests | Scientific weather recipe, historical edition/publication and common-bundle acceptance |
| New numerical/daily union | 10,416 fields; 651 complete new days; physical and log(1+x) values | Combine with retained certificates in the shared history/forecast loader |
| NLDAS preparation | Four retained fields independently replayed; exact 993-request residual / 331 months / 10,074 dates | Historical numerical edition/publication; qualified live worker/reuse contract; fresh joint admission |
| Gauge preparation | 27 retained native objects; 791 queried dates; 335 new windows / 10,188 dates | Training edition/quality; cadence/pagination; qualified execution and joint admission |
| Scientific common input bundles | Zero newly accepted | First complete physical bundle, nine no-fit mappings, then version/season checks across all 51 origins |
| Article and full model fits | Preserved | Calibration protocol and later explicit approval for replacement full-data fits |

## Actual recovery and accounting

The [new adapter](../../scripts/run_gefs_exact_residual.py) uses the existing
transport, field decoder and UTC daily operators unchanged. All 13 inherited
source files retain their qualified byte identities. It adds a separate finite
cache/new-field adapter, source-bound offline qualification, exclusive claim,
per-request filesystem admission and independent process supervision.

The first new authority attempted the original failed field first; that retry
succeeded. It published 52 fields before a different field's first attempt
failed, after 53 requests. The last four fields were never issued. Its immutable
HOLD and both process closures remain intact. The failed transport recorded
ValueError, zero observed body/header bytes, and full uncertain reservations.
Its actual HTTP status and underlying cause were not recorded.

The final adapter binds that partial continuation as well as the original r03
campaign. It reuses 171 partial fields and makes five requests: one second
attempt and four first attempts. All five passed. Each field has at most two
attempts in these scopes. The original successful retry was not repeated.
There is no automatic retry loop and no old allowance was reset.

| Native scope | Attempts | Body reserved/observed bytes | Header reserved/observed bytes |
|---|---:|---:|---:|
| Original r03, including its failed attempt | 10,360 | 975,013,257 | 2,758,246,400 |
| First partial continuation | 53 | 4,885,710 | 14,110,720 |
| Final continuation | 5 | 462,595 | 1,331,200 |
| **This native chain** | **10,418** | **980,361,562** | **2,773,688,320** |

The two failures retain **190,243 body / 532,480 header bytes of uncertainty**.
Those amounts remain included in the totals. Successful unique native content
is **980,171,319 bytes**. This is the r03/continuation native scope, not the
project's lifetime metadata or older-native expenditure. Header charges use
full parser reservations rather than claim actual transmitted header volume.

The final continuation took **145.441 seconds**, including replay of the spent
predecessors and final aggregation. Collection itself is finished; no runtime
ETA or overnight collector remains for this packet.

## Verification

The final focused suite passed **59 tests in 1.35 seconds**: 37 recovery cases
and 22 historical-preparation cases. It covers finite assignment, first-retry
ordering, guard/expiry before intent, failures without later requests, uncertain
charges, publication failure after successful transport, native/journal
tampering, unsafe trees, missing proof, duplicate claims, UTC/leap-day calendar
partition, retained-source identity and preservation of training restrictions.
Both the original 57-field and final five-field transport compositions are
tested. Unchanged model code and numerical algorithms were not retested as if
they were new changes.

The actual first offline qualification redecoded **10,359 retained fields** and
tested a real 119-cached/57-acquired fixture over 11 complete days. The final
qualification redecoded **10,411 retained fields** and tested a real
171-cached/five-acquired fixture over those days. Both ran the frozen source
entry under network/child-process refusal, finite memory/CPU/file limits and
actual resource admission, with **zero HTTP**. Worker final replay reproduced
all saved field records, exact manifest coverage, UTC daily means/sums and
physical/log(1+x) transformations.

The [independent acceptance reader](gefs_exact_completion_20261213_reproduce.py)
imports no residual adapter. It uses the earlier independently reviewed r03
reader and unchanged numerical decoder, then separately reconciles the two new
journals, all costs, first/second-attempt history, native hashes, physical
closures and complete daily union. Its companion machine report records the
actual result and fresh-decode scope.

The [actual independent report](gefs_exact_completion_20261213.json) passed at
**15:35:56 PST**, in **95.409 seconds**, with zero HTTP and zero file writes.
It is 4,210 bytes, SHA-256
`f145798837fff66f88e924e0846d623386056f56b5f0aaff6a6963dd4eb4d87d`.
All 10,416 fields were freshly decoded. The 651 daily rows contain no nonfinite
or negative values; precipitation ranges from 0 to 60.5290 mm (503 zero days),
and soil water ranges from 0.09575 to 0.331887 m³/m³. Every log(1+x) value agrees
with its physical value within 1e-14. These are technical support checks, not
weather skill estimates or proof of historical availability.

The tests exposed an empty-journal zero-cost accounting case and a fixture
whose changed ETag equalled the original ETag; both were corrected before the
first launch. A metadata-seal fixture was also made deterministic on a
filesystem that can coalesce immediate timestamp updates. Metadata seals are
not described as byte hashes: independent native/journal replay checks bytes.
The historical reader preserves the old January 1993/2010 task names and
2/8 MiB ceilings, validates their exact scientific queries, and uses the
already qualified January 2010 reconciliation for its diagnostic summary.
It does not rewrite those receipts into the newer 4 MiB request dialect.

## Historical preparation result

The [read-only producer](../../scripts/prepare_remaining_history.py) ran with
512 MiB address space, 120 CPU seconds, a 180-second outer wall limit, 1 MiB
file bound and 128 descriptors. Its hook refuses network, children, credentials
and file writes. The coordinator captured its stdout outside that process.
The [202,706-byte report](remaining_history_preparation_20261213.json) has
SHA-256 `8e0c4e25361cdab13328a88f9d007ec713d0d3318fd9c7302f5f2d4700a3cbcf`.

NLDAS reuses the [actual boundary proof](nldas_retained_reuse_20261212.json).
It recomputes its four native/daily identities and seven spent requests, then
binds the exact ordered residual request digest
`bb9c014a91584e18e639722eba2f90cfbec18ee6cb67bcaffb432eddd08e03ad`.
The residual retains 331 authentication and 662 science requests, with
**48,807,936 body / 16,269,312 header bytes** reserved. No successful boundary
is proposed again, and no credentials are read.

The gauge calendar contains **10,979 dates** from January 1, 1993 through
January 22, 2023. Three diagnostic months plus 24 verification captures supply
27 unique compressed native objects and **791 queried dates**. Their 27 selected
capture requests spent **37,563,147 body / 29,295 header bytes**, with no
uncertainty; this excludes unrelated older gauge investigations. Exact
subtraction leaves **335 windows / 10,188 dates**. January 2021 needs only
January 1–23, because January 24 onward is already retained. The first origin's
training view still ends January 22, not the issue day.

The query coverage counts include dates that may fail numerical or quality
qualification. The existing verification mask retains **719/729 dates and
1,410/1,428 pairs**; it is unchanged and remains verification-only. Native gzip
identities were rehashed here; gauge contents were not newly decompressed or
declared historically available for training.

Every proposed gauge window specifies the existing instantaneous series,
exact UTC endpoints, closing midnight, 10,000-point limit and 4 MiB body cap.
The 335-request no-retry wire ceilings are prospective, not authorization or a
claim that dense months fit one page. Unexpected pagination/incompleteness
causes HOLD. Qualify shorter windows or bounded paging if the actual cadence
requires it. Full-history retention/peak-space ceilings remain explicitly null
until the live package is qualified and jointly admitted.

Store native objects once, plus one shared physical/log(1+x) daily table and
source/availability/quality masks. Origin/model specifications reference that
history. There is no new per-model native-data copy.

## Runtime evidence and reproduction

All roots below are under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/`:

- `gefs_exact_residual_20261213_r01/`: frozen first continuation, qualification,
  spent authority, HOLD, journal binding and watcher closure.
- `gefs_exact_residual_20261213_r02/`: frozen final continuation, qualification,
  spent authority, PASS, daily JSON/CSV and watcher closure.
- `gefs_exact_residual_checks_20261213_r01/`: exact test XML, bounded historical
  producer stdout and independent acceptance stdout.

Native additions are retained in the corresponding
`/home/jaguir26/project1_ucsc_phd_gefs_exact_residual_20261213_r01/` and `r02/`
directories. These namespaces and single-use claims must not be resumed.

Final receipt SHA-256:
`00f06b7d6b38966e49c8a1778462932a8eb7cbde3d5eb170604397c63c3fc6be`.
Watcher receipt:
`299dba6c479cc57de140162b3e89919083b7a15953250b426933881484e1d5cd`.
Daily JSON: 2,578,114 bytes,
`a284696b5b0fd3012a4da3b6ca73b85ffe7f08e4c2d4262eac1fca2f91473b2c`.
Daily CSV: 49,916 bytes,
`7590e4ced3933371a281b6c6f91f50625d45987ec1458c8d3e30bed1fa26516f`.

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 \
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
python3 -B -m pytest tests/python/test_run_gefs_exact_residual.py \
  tests/python/test_prepare_remaining_history.py -q -p no:cacheprovider
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 -B \
  docs/model_audit/gefs_exact_completion_20261213_reproduce.py
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/prepare_remaining_history.py
```

Historical reproduction binds the current checkout's source paths, so its
report byte hash may differ while exact queries, counts, data and cost digests
remain equal. Final-replay timestamps likewise change. Reproduction reads the
named retained data; it starts no acquisition or fit.

## Next work and preservation

At final admission, `/data` had 75,667,554,304 bytes free against a
75,510,722,560-byte requirement; `/home` had 35,242,975,232 against
32,564,035,584. The prospective joint logical scope was 4,322,123,936 bytes
under its 6 GiB ceiling. These are dated observations, not reserved capacity
for the next acquisition; measure again and include existing obligations.

The targeted provider-email search found only the already recorded December 10
NASA original-file response. No new matching scientific reply was found, and
no email was sent. Numerical edition/publication, gauge training quality/edition,
NWM reach/version correspondence and GloFAS matching remain explicit source
gates. Preparation reports do not confer source adoption or fitting authority.

Next, resolve those scientific evidence items, qualify the NLDAS retained-reuse
live adapter and gauge acquisition controls, and admit one bounded first-origin
physical package. Independently derive common UTC inputs and run the nine
no-fit model mappings; only then expand through source boundaries and seasons
to all 51 origins. Freeze the calibration protocol before owner-approved
replacement fitting. Provider response time has no defensible ETA.

All six pre-existing user files remain byte-identical. Corrected-3 is clean at
`b4a0b1f073dfb8658160ca4d98b8d29644b5c701`; no manuscript, saved fit, model source,
old receipt, authority, ledger or native object was changed. Integration uses an
isolated branch, explicit staging, ordinary push, expected-head PR merge and
fast-forward of local main, preserving the user's `.gitignore` edit and
untracked rejection-audit directory.
