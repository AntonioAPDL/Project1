# Storage and retention during bounded model qualification

The current work separates fitting memory, temporary files, retained model
diagnostics, compact scientific outputs and original weather responses. A small
forecast file does not imply that fitting uses little RAM. A source-response
estimate does not specify the storage retained after preparation.

The final Gaussian baseline/parity package contains six actual small fits and
retains 3,821,412 bytes. It took 25.66 seconds with peak resident memory
162,236 KiB. Three separate masked checks retain 1,119,190 bytes, took 10.15
seconds and peaked at 136,712 KiB. These measurements concern 48/16-state
synthetic histories and cannot be extrapolated as full-history costs.

The final 42-constituent quantile campaign took 13m34.23s and peaked at
776,000 KiB resident memory. Its combined predictive/location constituent
package is 1,107,476 bytes. Final actual all-nine compact production took
24.47s and peaked at 462,688 KiB. The nine compact directories total
877,160 bytes, including actual control/prior summaries; they preserve exact
forecast and score readback. This is not a compression ratio for full model
checkpoints, because their contents and restart capabilities differ.

The complete stage retained about 0.638 GiB at closeout, including failed and
superseded attempts, small fit captures, native compilation caches and source
evidence. The runtime filesystem then had about 82.347 GiB free. The immutable
closeout snapshot records the exact bytes and concurrent GEFS progress. No
full-history acquisition or production cost is inferred from these figures.

The qualification keeps its complete small diagnostic captures so that state,
latent, parameter-factor and objective comparisons remain independently
inspectable. These are bounded audit evidence, not a prescription to retain
full historical arrays for every later calibration run. Routine compact
records retain actual predictive marginals, final quantiles, scores, effective
configuration, source/input identities, seeds, constituent identities and
numerical status. Exact restart and arbitrary resynthesis remain unsupported
unless separately demonstrated with a larger required state collection.

## Joint acquisition boundary

The existing GEFS controller keeps its 40 GiB retained-volume ceiling and
30 GiB free-space reserve. The distinct source-response budget is 40 billion
bytes. Neither this stage nor a small synthetic fit changes those ceilings.
At a dated measurement during this stage, the runtime filesystem had about
82.69 GiB free; the machine closeout records the later measurement as a snapshot.

The conservative full forecast-retention plus reserve allocation is 70 GiB.
That leaves approximately 12.69 GiB before additional historical source
retention, scratch and shared input assets. The older rolling-history estimate
is 18,902,183,040–27,530,345,088 response-body bytes. It excludes several kinds
of overhead and is not an authorized acquisition or retention cap. It cannot
be substituted for measured retained-volume, metadata and scratch requirements.
Retaining that entire estimated body volume concurrently does not fit the
conservative residual even at its low end.

Serial scheduling alone cannot reduce the final sum of permanently retained
assets. It helps only when measured temporary staging is later retired, actual
completed retention is below its reserved ceiling, or another storage policy
changes the peak. It is therefore not a standalone resolution of this capacity
gap. No existing native evidence or reference fit is removed in this stage.

The home filesystem is a different device with only about 34.57 GiB free at the
measurement; it is not adopted as a historical-data archive. `/tmp` is another
device with more free space but is temporary storage, not a durable scientific
repository. The older backup path mentioned in earlier work is not mounted in
this environment. No inaccessible or temporary path is counted as an approved
durable allocation.

Before full acquisition, declare and measure three independent caps: retained
historical native/evidence data, peak temporary preparation files, and final
shared tables/metadata. Include retries, interrupted work, provenance and
concurrent forecast obligations, then enforce the reserve on each actual
filesystem. If the total does not fit, select additional durable storage or
review a concrete retention representation and its independent-replay limits.
Do not discard raw evidence merely because extracted daily tables are small.

## Reusable organization

Store each accepted source/version segment once. Keep small origin-specific
views referencing that physical asset, rather than duplicating the complete
history for 51 origins or nine model variants. Keep features identified by their
physical view and numerical recipe; keep model controls and statistical roles
separate. Distinct numerical editions remain distinct assets. This organization
reduces duplication while preserving the model-version matching, approved NWM
exceptions and exact UTC/availability interpretation.

The next full-history allocation remains HOLD until those measurements and
source-eligibility conditions pass. Completing compact synthetic exports does
not qualify full-history storage, source availability or forecast performance.
