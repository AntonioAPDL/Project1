# GEFS completion and preparation of the remaining historical inputs

December 13, 2026, Pacific. This follows the
[reviewed health and completion plan](gefs_native_closeout_health_plan_20261213.md)
and its [actual replay](gefs_native_closeout_health_20261213.json).
It covers technical GEFS completion and preparation of the next acquisitions.
The article, model specifications and saved fits are preserved. Replacement
full-data fits still require the owner's later approval.

## Decisions and implementation order

1. Preserve the spent r03 campaign, all successful batches, the 119 valid fields
   in P076, and its one failed attempt. P077 issued no requests. Do not restart
   either old batch or invent successful requests for cached fields.
2. Use a separate, single-use 57-request continuation, with the previously failed
   field first. It comprises that field's second attempt and 56 first attempts.
   Its new body reservation is 5,254,194 bytes and its conservative header
   reservation is 15,175,680 bytes. One local worker is sufficient for this
   small remainder; the completed local/Hummingbird trials need no repetition.
3. Retain the existing complete-day batch validator and all 13 qualified source
   files unchanged. The new adapter validates the combined 176-field context
   offline, then acquires only the missing 57 fields. It checks transport and
   native values with the existing implementations. A serial journal records
   intent, outcome and publication separately, retaining costs on failure.
4. Test malformed assignments, transport failures, publication failures,
   expiration, resource refusal, altered journals/native content, sealed-tree
   changes and duplicate launch prevention. Before issuing any request, freeze
   the sources, rederive the exact old partition, replay every retained native
   field, and compare actual retained complete-day fixtures with the cached/new
   composition under a network/child-process refusal hook.
5. Check both filesystems and the joint historical scope before preparation,
   qualification, launch and each request. Preserve the existing 70 GiB data
   reserve, 30 GiB home reserve and 320 MiB scratch allowances. The new control
   and native namespaces each have a 16 MiB allocation ceiling. Reuse completed
   resource qualification rather than expand an allowance silently.
6. Launch an independently supervised worker. The authority expires after one
   hour; requests stop five minutes before expiry. A permanent claim prevents
   another continuation from spending the same residual again. The watcher
   records physical worker closure and any signals. On HOLD, retain all bytes,
   costs and journals; no automatic retry follows.
7. After acquisition, independently replay the old and new native messages;
   combine the 119 retained fields with the 57 new ones into 11 complete days.
   Verify the 651-day / 10,416-field new packet, exact manifest identity, unique
   fields, native bytes and physical/log(1+x) values. Preserve the older 24,768
   fields under their existing certificates and clearly identify the scope of
   fresh replay. Export one compact daily table with shared native references.
8. In parallel, finish a read-only NLDAS/gauge request preparation package using
   the existing retained-data validators. Do not repeat successful boundaries,
   infer historical publication from current downloads, read credentials, or
   start another full-history worker through this preparation interface.

## Historical packages prepared next

**NLDAS precipitation and soil.** Revalidate the four retained fields and their
seven spent requests. Bind the existing ordered 993-request residual for 331
months and 10,074 dates; preserve its authentication/science distinction and
48,807,936-byte body / 16,269,312-byte header ceilings. The old 999-request
all-new proposal is superseded for this scope, not increased. Keep numerical
edition and historical publication checks separate from the provider-supported
format-equivalence criterion. Construct selected month indices for the existing
owned worker, but do not release a live contract while scientific eligibility
is unresolved. Require native metadata, UTC endpoints, precipitation units and
0–10 cm soil-water interpretation, retained-boundary parity, seam checks,
lossless native storage and independent daily derivation before adoption.

**USGS gauge.** Derive the exact union from January 1, 1993 through January 22,
2023, then subtract the three diagnostic months and the 24 later verification
captures. Bind each original receipt, exact UTC query and compressed native
identity. Retained verification data may be a technical reuse candidate for
later training views only after a separate training policy is qualified.
Verification-only permission is not transferred. Preserve original qualifier
fields, approved/revised/estimated distinctions, missing values and the adopted
verification mask.

For each missing contiguous monthly segment, specify the existing instantaneous
series for gauge 11160500, its UTC beginning and closing midnight, a 10,000-point
page ceiling and the established bounded request body. An unexpected next page
or incomplete month causes HOLD; it is not an automatic additional request.
Before full acquisition, qualify pagination or use shorter bounded windows if
the actual cadence exceeds the month limit. Reuse the existing trapezoidal UTC
daily operator and maximum one-hour interval rule. No interpolation over missing
support or silent calendar/quality repair is allowed.

Store native compressed responses once, one shared physical/log(1+x) daily
history, and compact provenance, quality and availability masks. Each origin
and model references those objects. Fit outputs should contain only the agreed
predictive summaries, scores and small diagnostics. No per-model copy of the
historical native data is needed.

## Acceptance and subsequent work

Technical GEFS completion requires a successful new receipt, independent union
replay and physical watcher closure. It does not adopt the weather-history
recipe or certify all 51 model input bundles. Historical source evidence,
training gauge eligibility, NWM reach/version correspondence, GloFAS matching,
complete first-origin physical mapping and boundary/season checks still apply.

The next acquisition plan must combine exact remaining requests, retained reuse,
prior spending, storage/scratch/inode reservations, source eligibility and
tested owned-worker controls. When eligible, prepare one complete first-origin
bundle; verify all nine model mappings without fitting, then expand through
version boundaries and seasons to all 51 origins. Calibration protocol and
owner-approved replacement fits follow those checks. Pending provider evidence
has no reliable completion ETA and must not be described as a running job.

The companion execution record will report actual results, deviations, runtime
references, commands, tests and integration rather than infer success from this
plan.

## Refinement following actual acquisition

The first continuation's original retry succeeded. It published 52 fields,
then stopped on a different field's first attempt after 53 total requests;
four fields were never requested. Its worker and watcher closed without
signals. That immutable HOLD preserves 4,885,710 body and 14,110,720 header
reserved/observed bytes, including 94,111 body and 266,240 header bytes of
uncertainty. Its recorded error class is ValueError; the actual HTTP status
and underlying cause were not captured and must not be inferred.

The final adapter therefore binds **both** spent predecessors, their frozen
sources, claims, receipts, journals and cache. A new five-request authority
contains one second attempt and four first attempts, **462,595 body bytes** and
**1,331,200 header bytes**. Its full 176-field context consists of **171 cached
fields plus five new fields**. It does not relaunch the 57-request authority or
repeat the first successful retry. The new entry records only enumerated
transport reasons, retaining arbitrary exception messages privately.

Before this second launch, repeat the source-bound offline composition and
physical/resource checks against the expanded cache. A further HOLD would
remain closed and require a new diagnosis; this is not an automatic retry loop.
Successful completion would total **10,418 native attempts / 980,361,562 body
bytes / 2,773,688,320 header bytes** across r03 and these two continuations.
The two failed attempts' **190,243 body / 532,480 header bytes** of uncertainty
remain charged. Successful unique native content remains **980,171,319 bytes**.
