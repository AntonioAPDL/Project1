# NLDAS public native capture and monthly derivation

December 11, 2026, Pacific. The [capture helper](../../scripts/nldas_monthly_native.py)
extends the independently qualified [single-attempt core](nldas_coalesced_attempt_20261211.md)
without editing that executed source, its private HTTP transport or their module
globals. It is a fixture-driven component, with no default live connection,
credential retrieval, source-adoption decision or fitting permission.

## Representation and failure evidence

A private wire-reader proxy observes bytes after a successful underlying read
and **before** the original reader's accounting callback. Observing only
`HTTPResponse.read()` would lose bytes when that callback raises before the read
returns. The original framing parser, wire counters and core cleanup remain in
use through isolated function globals.

A complete response retains one lossless gzip of its decoded HTTP entity. The
buffered wire representation is not written as a duplicate archive. If an
operation fails after public body bytes were observed, a supported unframed
prefix is retained as `http_body_wire_prefix`, with `complete=false`. This is
diagnostic HTTP evidence; it is not parsed as a complete CSV or credited as a
successful field. Full and prefix objects record raw byte counts/hashes and the
stored gzip identity. A framed HTTP 500 can be a complete retained entity while
remaining a failed scientific request.
Likewise, an available decoded entity with independently clean settlement stays
complete when only subsequent outer cleanup fails; the operation remains HOLD.

**Partial chunked bodies are withheld in this stage.** A known secret can be
split by chunk framing, so a raw substring check would not qualify its privacy.
The helper adds no second framing parser to infer safety. It returns
`PARTIAL_CHUNKED_NATIVE_WITHHELD` and
`partial_native_withheld_reason=PARTIAL_CHUNKED_PRIVACY_SCREENING_UNQUALIFIED`.
No native body or daily derivation is published; a safe header subset may be
retained after its separate privacy check. Wire charges and conservative
reserved exposure remain unchanged. This limitation prevents claiming complete
failure-response retention or production readiness.

## Privacy, publication and measured retention

Authentication bodies and headers bypass native capture altogether. A successful
authentication disposition additionally requires the unchanged token parser to
validate the memory-only response. Neither the token nor response payload enters
the serializable report.

Callers supply a nonempty bounded tuple of known secret strings. The body and
selected public header values are checked against those strings and the supplied
authorization. This is exact known-material screening, not universal secret
detection. A body reflection prevents native publication. A header reflection
leaves the safe body retained but prevents header publication and keeps HOLD.
The inherited `[redacted]` marker is also rejected: altered metadata cannot be
presented as an original ETag or another source header.

Only explicitly allowed public header fields are retained. Cookies, challenges,
redirect destinations and other headers are omitted; the file does not claim
to contain all raw HTTP headers. Complete wire-header costs remain in the
independent accounting. Arbitrary provider exception text is never reported.

Native gzip and safe-header JSON have separate explicit ceilings, narrowed to
at most 64 KiB and 16 KiB respectively. Compression happens in memory before a
fresh bounded file publication. Gzip can expand incompressible data: an archive
that does not fit is held for prospective repricing, without a raw fallback or
truncated-gzip claim. This known limitation must be addressed before a collector
can guarantee retention for every response within the wire ceiling.

Files use exclusive creation, no symlink following, mode 600, file synchronization
and parent-directory synchronization. Existing native evidence prevents another
request. A failed write/synchronization produces no successful descriptor;
actual partial file bytes still contribute to retention. The journal read is
bounded by its 8 KiB ceiling, checks the inode/size/timestamps and produces its
identity from the same checked bytes. There is no unbounded reread for hashing.

The safe report counts the journal as `metadata_bytes`, native and header file
bytes separately, and `derived_bytes=0`. It creates no receipt or daily file.
The caller owns publication of the monthly manifest and its daily derivations;
those costs must be charged once in the campaign, alongside attempt intents.
Logical content counts do not replace allocated-disk, scratch or free-space
admission.

## Strict monthly derivation

Every nonblank CSV row must have exactly two fields under strict CSV parsing,
including rows after the first observation. This closes a concrete permissive
case in the unchanged legacy parser, which could skip a later one-column row.
Blank separator lines remain accepted for parsing; retained native bytes are
never rewritten.

After this precheck, the helper reuses the existing boundary derivation with the
exact monthly support from the validated request. It checks the fixed product,
DOI, quantity, point, units, depth, timestamps and finite physical values, then
derives the existing UTC precipitation sums and four-endpoint soil-water means.
Leap months and September 1–25, 2020 retain their exact support. Numerical parity
and historical scientific edition/publication remain separate unqualified claims.

## Interfaces and verification

`run_capture()` requires the existing journal, explicit memory-only authorization,
injected fixture connection factory, known secrets, and a canonical existing
output directory. Its returned `CaptureResult.report()` is the serializable
form. `outcome` and `journal_raw` are deliberately memory-only fields for the
caller and independent replay. Public success additionally requires clean
HTTP 200 accounting, complete native evidence, safe headers and valid monthly
derivation. A failed or withheld artifact never becomes source acceptance.

The [focused tests](../../tests/python/test_nldas_monthly_native.py) use fictional
monthly CSV/HTTP bytes, forbid sockets and credentials, and exercise both fields,
leap/final-prefix support, complete chunking, callback failures before return,
truncation, partial chunk privacy, authentication, secret/header reflections,
strict malformed CSV refusal, compression expansion, existing evidence and
failed artifact publication. They verify exact lossless bytes, logical charges
and unchanged core/transport globals. The [campaign execution record](nldas_monthly_campaign_execution_20261211.md) supplies
actual final suite counts and source identities.

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -B -m pytest -q -p no:cacheprovider \
  tests/python/test_nldas_monthly_native.py
```

No scientific data request, original archive scan or model fit is required for
these checks. A provider-supported historical cohort, complete acquisition
specification, independent native replay and fresh joint resource admission
remain prerequisites to real prefix preparation.
