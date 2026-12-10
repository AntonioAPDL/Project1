# USGS zero-attempt import repair

The first reconciled USGS pilot child failed while importing its original
qualified module, before the pilot's `execute` function ran. Its new runner was
loaded from the new source folder using `importlib`; the old gauge module's
ordinary sibling import therefore could not locate
`qualify_usgs_modern_overlap`. The failed log, outcome and started record remain
unchanged. No gauge output directory, single-use acquisition marker or request
ledger was created.

[`resume_usgs_import_qualification.py`](../../scripts/resume_usgs_import_qualification.py)
permits one narrowly scoped repair after verifying that exact failure and the
absence of acquisition evidence. It does not retry an HTTP request or reset a
budget. The original one-GET January 1993 pilot remains limited to 2 MiB body,
16 KiB headers, 512 KiB retained output, 180 seconds internally and the unchanged
December 11, 20:00 UTC expiry. The original qualified pilot and all four helper
files remain byte-identical.

The root first freezes this helper, calls `make_child_authorization()` and saves
the returned derived gauge authority to a new filename. That authority differs
from the failed child authority only through explicit import-repair provenance.
Next, `make_authority(child_authorization_ref)` returns the source-bound repair
authority. Existing plans, failed receipts and original authorities are not
edited.

`run(authority_path)` uses the new preparation root's shared packet lock, the
frozen runner's original admission guard and the old bounded child supervisor.
It creates new `usgs_import_r02` marker, log and outcome files; these cannot be
reused. The child has its own persistent single-use marker and must bind the
parent launch. The child supervision limit remains 205 seconds, including
closing time around the original 180-second worker.

Before calling the unchanged runner's USGS child function, the repair:

1. Verifies all five original source identities and their common source folder.
2. Refuses any already-loaded helper that could shadow those sources.
3. Temporarily adds only that qualified folder to the import path, preloads the
   four helper modules and checks their actual file identities before execution.
4. Calls the unchanged child with a private task context differing only in the
   explicitly derived gauge-authority reference.
5. Checks source identities again and restores the import path and temporary
   helper-module entries on success or failure.

The original gauge worker still owns its normal marker, lock, request ledger,
lossless gzip archive, accounting and scientific checks. The original runner
still performs its archived-data readback. A second failure does not trigger an
automatic restart. Any previously observed gauge marker, native output or
receipt invalidates the zero-attempt repair route and requires separate scoped
accounting.

The new outcome binds the preserved failed evidence and the actual gauge
receipt. Source adoption, quality-policy adoption, historical publication,
full-history acquisition and model fitting remain outside this diagnostic.

The [14 offline fixtures](../../tests/python/test_resume_usgs_import_qualification.py)
check import isolation/restoration, shadow and changed-source refusal,
cleanup after failed imports, exact pre-execute failure evidence, refusal of
any acquired or used scope, unchanged private task context, finite expiry,
admission before execution and one-shot supervision. They make no HTTP request
and do not run the actual gauge acquisition. The server-specific final case
imports all five actual frozen source files in a fresh Python subprocess with
network connection creation refused. It verifies the exact qualified closure
and exits without invoking the gauge worker, catching the observed import-path
problem before acquisition is launched.
