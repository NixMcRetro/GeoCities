# SQLite catalogue prototype

**GEO60 note (2nd January 2027; direction accepted, no backend change):** this is an append-only historical engineering log of catalogue, query and storage experiments. The owner accepted the [GEO60 strategic review](GEO60-STRATEGIC-REVIEW.md) direction to freeze further synthetic storage/capacity profiling, retain V1 as the reference layout and treat V2/V3, dependency layouts and collection prototypes as research evidence unless a concrete requirement arises. No backend, default or threshold change is activated.

**Historical checkpoint (15th December 2026 AEDT):** see [Current Project Status](CURRENT-STATUS.md) for the concise acceptance state and active CI. This document remains the detailed append-only engineering log; older measurements and proposed actions are dated. The existing physical storage format is v1; the detached v2 source interning experiment is not activated.

This is a separate, disposable metadata experiment. It does not replace
the JSON manifest, resolver, object store, or running preview. No payloads
are opened. Python standard library only.

Run on a completed pilot reconstruction and a **new** scratch directory
outside it, on the approved internal working disk:

    python3 -m geocities_rebuild.catalogue /path/to/reconstruction /path/to/new-catalogue

The importer streams the top-level manifest arrays, bounds each JSON value
and section, retains complete canonical JSON rows alongside indexed fields,
preserves raw historical paths as BLOBs and occurrence IDs, excludes query
paths from ASCII case folding, and leaves capture/HTTP dates NULL. It checks
summary counts, foreign keys, source identities, row roundtrip digests,
SQLite integrity, and source manifest fixity. The database is made read-only
on success; incomplete scratch directories are not valid catalogues.
No automatic historical candidate selection is introduced.

Prototype limits: 2 GiB manifest, 8 MiB per JSON value, 500,000 records,
3 million each missing/affine rows, 1,000 archives, 4 GiB database at default
page size. Requires free scratch space of at least 3x manifest size + 512 MiB
as a conservative preflight (not a hard total disk bound). Existing pilot
bounds remain unchanged. Index creation and verification can use SQLite
temporary space and cache. Import is one-shot, not resumable; a failed
directory is retained for inspection. A production catalogue will need
separate resumable transactions, schema/version migration, query parity,
and selective reference invalidation. The present manifest includes missing
and source-affine links, not every resolved reference, so full selective
invalidation cannot be implemented from it alone.

Benchmark reports local indexed lookup timings, row counts and query-plan
index use without publishing historical keys. It does not benchmark a new
HTTP replay backend. Synthetic fixtures are independent of originals.

## Hosted synthetic results (14th December 2026)

[Ubuntu 26.04 run 49266580997](https://github.com/NixMcRetro/GeoCities/actions/runs/49266580997)
passed all four catalogue tests, including the 120,000-record,
800,000-missing-reference streaming fixture:

- JSON input: 215,962,550 bytes; SQLite with indexes: 519,180,288 bytes.
- Import/index: 16.7271 s; total verification: 20.9837 s.
- Whole-process peak RSS at the test's measurement: 47,476 KiB.
- Exact, case, reason, role and archive sample queries used indexes and
  took 30, 31, 49, 45 and 49 microseconds respectively.
- Canonical row roundtrip and SQLite integrity verified; SQLite 3.46.1.

These are single hosted observations, not N100 measurements. The full run
failed with 34 errors in existing decoder and dependent test families.
The repeated resource validator failure follows the memory-heavy synthetic
replay fixture; Linux child peak RSS can inherit the parent's memory
footprint. Commit [772c9ac](https://github.com/NixMcRetro/GeoCities/commit/772c9ac0473dc6326df8d0d2dc30d1f9c25869fe)
isolates that fixture in a fresh interpreter without removing assertions or
relaxing decoder resource limits. The [replacement full CI](https://github.com/NixMcRetro/GeoCities/actions/runs/49268334395)
was queued when recorded. Do not claim that the correction passed until
actual CI results are checked.

Before a real benchmark, verify available disk space, RAM, filesystem and
inode capacity on the approved internal scratch volume. The prototype
preflight is not a hard bound on SQLite journals and temporary index
construction. Do not create a catalogue until CI and the operational
capacity gate are satisfied; do not replace the manifest or existing
preview. Compare aggregate metadata fidelity and resource measurements,
not private URL or payload data.

## Full-suite recovery (14th December 2026)

[Replacement CI 49268334395](https://github.com/NixMcRetro/GeoCities/actions/runs/49268334395)
completed successfully on commit 772c9ac0473dc6326df8d0d2dc30d1f9c25869fe.
356 tests in 149.303 s: 354 passed, two skipped, zero failures or errors.
One unclosed SQLite connection ResourceWarning was logged; investigate in a
subsequent test-hygiene change. The decoder limits and fixture assertions
remain unchanged. The result supports the isolation correction.

Repeat synthetic catalogue: identical input SHA-256 and row counts,
519,180,288 database bytes, import/index 11.1393 s, total 13.746 s,
47,320 KiB peak process RSS, exact/case/reason/role/archive indexed sample
lookups 14/15/24/23/30 microseconds. Row roundtrip and integrity passed.
Variation between hosted runs is not a controlled performance comparison.

Next gate: read-only native capacity diagnostic of the approved internal
scratch filesystem, manifest and summary sizes, RAM, inode headroom and
listener state. Require separate approval before writing the new scratch
catalogue. Keep current JSON reconstruction and preview untouched. A real
benchmark is not yet performed.

## Native three-archive metadata benchmark (14th December 2026)

Operator-reported Ubuntu N100 result using the pinned v1 catalogue:
3 archives, 82,071 occurrences, 604,346 missing references and 9,362
source-affine references, all matching the accepted baseline. Original JSON
259,799,730 bytes; database 535,449,600 bytes (~2.06x); total scratch
allocation 535,482,368 bytes. Import/index 18.8081 s, total 22.4133 s,
import process peak RSS 30,800 KiB. Separate lookup-only process 25,072
KiB peak RSS, exact/case/reason/role/archive 41/31/44/43/43 microseconds.
All five sample query plans used indexes. Canonical row roundtrip, source
manifest fixity and SQLite integrity passed. Single native measurement,
not HTTP replay parity or a controlled comparison with the JSON validator.

A separate read-only query adapter now reuses the existing candidate-tier
function with SQLite-backed exact/folded lookups, preserving path-group
order and query exclusion, and provides bounded keyset pages for missing
references and member years plus case counts. Candidate sets over 10,000
raise an explicit error instead of selecting or pretending no match.
Synthetic parity tests cover interleaved case variants, directory indexes,
queries, encoding, unsupported/malformed URLs, missing pages and limits.
Completion-marker checks are not full reopening fixity verification.
No HTTP adapter, real parity validation, resumable import or complete
resolved-reference graph yet. Do not replace the existing preview.

## Query parity and CI routing (14th December 2026)

[Full compatibility run 49270484998](https://github.com/NixMcRetro/GeoCities/actions/runs/49270484998)
passed 355 tests, with two skipped and no failures (357 run in 147.658 s).
The new query parity test passed. Native parity remains unverified.

Routine exact-allowlisted catalogue changes now trigger a minimal Ubuntu
26.04 workflow for importer and query tests. Changes to the pilot resolver
also trigger catalogue parity. The existing TAR pilot workflow is retained.
The expensive 120,000/800,000 synthetic fixture moves unchanged into
test_catalogue_scale.py, still discovered by the full suite; a dedicated
scale workflow can be dispatched separately and runs on its own changes.
Shared/unknown paths and workflow changes still trigger full compatibility;
weekly schedule and manual milestone runs remain intact. No test assertions
or decoder limits removed. Close the test's read-only SQLite connection
explicitly to address the observed resource warning.

New workflows must be validated in CI; no speedup is claimed until measured.

### Selective CI validation

All four workflows passed on 6a30c1e11de49b94b120c9d1b63d0b8a2543cd30:

- Catalogue fast [49272076230](https://github.com/NixMcRetro/GeoCities/actions/runs/49272076230): 30 s elapsed, four tests in 0.031 s.
- Reconstruction fast [49272076170](https://github.com/NixMcRetro/GeoCities/actions/runs/49272076170): 40 s elapsed, 12 tests in 13.216 s.
- Catalogue scale [49272076361](https://github.com/NixMcRetro/GeoCities/actions/runs/49272076361): 50 s elapsed; identical synthetic manifest and database size; total catalogue verification 18.4331 s.
- Full compatibility [49272076332](https://github.com/NixMcRetro/GeoCities/actions/runs/49272076332): 280 s elapsed; 357 tests in 248.398 s, 355 passed, two skipped. No ResourceWarning observed in retrieved logs.

The targeted workflow elapsed time was 83.6% lower than the preceding
183-second full run. These are different hosted runs, not controlled
hardware timings. Initial simultaneous validation of all four workflows
was intentional; routine allowlisted changes have narrower path triggers.
No full coverage removed. Native query parity remains the next gate.

## Native query parity (14th December 2026)

Operator-reported N100 diagnostic completed PASS using the three verified
Git blobs at 6a30c1e11de49b94b120c9d1b63d0b8a2543cd30, streamed into a
single read-only Python process without SCP or a new remote scratch
allocation. The previous incomplete transfer was not treated as success.
The existing v1 catalogue was reopened, not reimported. Source manifest
SHA-256 matched before and after; no payloads were read.

- 77,519 indexed occurrences, 73,954 exact keys, 604,346 missing references.
- All 54 case groups (39 equivalent, 15 conflicting; 120 occurrences).
- 1,014 sampled exact keys, occurrence lookups and candidate-tier comparisons each.
- All 483 recorded conflicts reproduced; no conflicting payload selected.
- 17 first and 17 last missing-reference keyset pages; member-year totals
  and 17 first year pages matched the streamed manifest reference.
- 3,632 recorded check-counter increments; 14.349 s total; 358,584 KiB peak
  RSS including the independent in-memory reference, not SQLite-only memory.

This is bounded native metadata query parity, not exhaustive exact-key or
HTTP replay parity. Stronger catalogue reopening fixity, scoped query and
version pagination, replay integration, resumable ingestion and selective
reference invalidation remain outstanding. Existing preview unchanged.
 
## Bounded v1 query expansion (14th December 2026)

The read-only adapter adds exact archive/host filtering and raw directory
prefix occurrence pages, without case folding or inferred ownership. A
directory prefix must begin and end with a slash and requires an exact
host. Exact versions paginate in (archive digest, member ordinal) order;
the continuation occurrence ID must belong to the same exact URL key.
This is source order, not capture chronology.

Canonical replay identity is resolved through the existing unique
(archive, ordinal) index and verified against the manifest-derived replay
path. No arbitrary path translation, payload access or serving occurs.

Target scope is classified like the existing browser. The v1 schema
does not index it: each call scans at most 1,000 missing rows, returns at
most 100 matches, and exposes a scanned-ID continuation even when no
rows match. A final empty page may be needed at an exact boundary. Sparse
scopes may require repeated bounded calls; a future schema should
materialise and index the classification. No schema change or reimport.

The initial targeted catalogue CI
[49276837243](https://github.com/NixMcRetro/GeoCities/actions/runs/49276837243)
completed successfully (25 s elapsed) at fbcfa463a5446846a5e76d4aecb7e56178fede36.
The follow-up covers non-ASCII and surrogate hostnames without passing
them to SQLite as text parameters; its CI must be verified separately.
No native or HTTP replay parity claimed for these additions.

Follow-up [catalogue fast CI 49277048588](https://github.com/NixMcRetro/GeoCities/actions/runs/49277048588)
completed successfully at ef9e73e5ef6efdbb9b7c9970079b75dec0ea0f01:
25 s workflow elapsed, five tests passed in 0.093 s, including both
query parity and scope/version/replay identity tests. No ResourceWarning
in retrieved test logs. No full-suite or native rerun for this change.

## Derived presentation rewrite adapter (14th December 2026)

The v1 catalogue can rewrite caller-provided derived HTML/CSS using the
existing ArchiveDirectory rewriter and a request-local SQLite occurrence
lookup facade. Canonical presentation names are checked against the raw
historical key, kind, source digest and member ordinal. Previously chosen
versions, local fragments and missing-reference links are preserved;
external references handled by the existing rewriter remain blocked.
No original content is read, no filesystem path is translated, and no
HTTP server is introduced. Input is capped at 32 MiB UTF-8 and distinct
presentation lookups at 10,000; this is not a hard memory/output bound or
an independent sanitizer/security review.

[Catalogue fast CI 49277486540](https://github.com/NixMcRetro/GeoCities/actions/runs/49277486540)
passed at 56b02b61675b2abdaa39d0af44a197c199d46399: 27 s workflow elapsed,
six tests in 0.122 s, including HTML/CSS rewrite parity, source-specific
conflicting occurrences, malformed identifiers, raw query/non-UTF8 keys,
missing links, input and lookup limits. No ResourceWarning observed in
retrieved test logs. No full-suite rerun or native HTTP parity claimed.
Next strengthen reopening fixity and extend replay integration before any
preview replacement.

## Catalogue reopening fixity (14th December 2026)

New imports retain the v1 table layout but record application ID GCL1,
user version 1 and a completion-marker database SHA-256. The adapter
checks bounded marker structure, file size, trusted schema, header
identity, absence of journal/WAL/SHM sidecars, and whole-file fixity before
returning a read-only transaction. Optional independent source-manifest
and database pins strengthen binding to the intended reconstruction.
Hashes detect corruption relative to a trusted marker/pin, not malicious
replacement of both. Trusted quiescent local files are assumed; no
hostile concurrent filesystem protection or power-loss durability claim.

Old unsealed catalogues can be reopened without reimport or marker
modification, but require the original manifest and its independent
SHA-256. For example (local operator supplies the actual trusted pin):

    with CatalogueQueries(catalogue, legacy_manifest=manifest,
                          expected_manifest_sha256=trusted_pin) as q:
        rows = q.occurrence_page(limit=50)

Legacy verification compares every canonical row and typed indexed
projection, metadata and counts against the streamed pinned manifest,
checks SQLite integrity and foreign keys, and rechecks manifest fixity.
It is deliberately more expensive than a sealed reopen. Unsealed
catalogues without the source and pin are rejected. Benchmark accepts
the same verification keywords. No real database migration performed.

[Catalogue fast CI 49278051629](https://github.com/NixMcRetro/GeoCities/actions/runs/49278051629)
passed at f062b4d5fb3e40867e7c38ae60df5c2168e26770: 32 s workflow elapsed,
nine tests in 0.094 s. Same-size mutations, legacy indexed-field and
metadata corruption, schema mismatch, sidecars, wrong pins, duplicate
marker keys and marker downgrade were rejected. No ResourceWarning in
retrieved test logs. A follow-up extends the existing large synthetic
fixture with sealed reopen and legacy verification timings; full and
scale CI results must be checked separately. No native measurement yet.

Scale [CI 49278276607](https://github.com/NixMcRetro/GeoCities/actions/runs/49278276607)
and full [CI 49278276511](https://github.com/NixMcRetro/GeoCities/actions/runs/49278276511)
passed at d9ca883c06787d13d7461840564563e23cc96350. The dedicated scale
run took 64 s; full workflow 265 s, 362 tests in 238.972 s (360 passed,
2 skipped). Both generated identical 519,180,288-byte sealed databases
with SHA-256 5aa51ebf87c846059dea0d0825b57b810a05b778efffa042c3881732721f96db.
Dedicated scale measurements: 120,000 occurrences, 800,000 missing,
11.4245 s import/index, 14.3506 s complete import, 0.3414 s sealed
reopen/lookup, 9.0547 s legacy verification, 40,996 KiB peak RSS; all
five query plans indexed. Full-run equivalents 14.0459, 16.9381,
0.3434, 9.0564 s and 47,644 KiB (process peak, not isolated reopen RAM).
Hosted synthetic results, not native hardware estimates.

## Stable source-member identity (14th December 2026)

Canonical token is the exact lowercase archive SHA-256, colon, and
canonical decimal member ordinal (0 through signed SQLite 64-bit max).
It uses the existing unique (archive, ordinal) key, not payload digest,
URL, presentation name, or manifest-local integer ID. The established
source member numbering convention must remain fixed. Non-indexed
members retain identities too. Replay paths preserve the same source
identity, and stable exact-version cursors validate the source member
against the same exact host/raw key. Reorder/append may change local IDs;
identities remain stable. Cursors do not guarantee an unchanged snapshot:
new versions sorting before an old cursor require a fresh scan. No schema
migration, ingestion checkpoint, production append or archive access yet.
Synthetic rebuild/reorder/append fixture verifies stable tokens and replay
paths, remapped local IDs, equal-payload duplicates and malformed cursors.
CI for this addition is pending at authoring.

[Catalogue fast CI 49279304944](https://github.com/NixMcRetro/GeoCities/actions/runs/49279304944) passed at 29fadb4ad6f51e92f9d595e5289e8be387485a7c:
27 s workflow, ten tests in 0.125 s, including stable source-member
identity across reorder and append. No ResourceWarning observed in
retrieved logs. Synthetic identity acceptance only; transaction restart,
production archive append and native replay parity remain open.

## Resumable metadata staging prototype (14th December 2026)

The separate stage.sqlite3 namespace uses GCS1/protocol 1, the existing
v1 metadata tables, and a singleton transaction checkpoint binding the
independent manifest and summary SHA-256, manifest size and expected
counts. Exclusive creation and explicit resume are distinct operations.
Each transaction commits rows with its processed-entry checkpoint;
DELETE rollback journal and FULL synchronous mode are used. Batches
are limited to 1,000 rows and 16 MiB canonical raw row data, not physical
journal allocation or process memory. Restart streams from the start,
compares every committed typed projection and verifies prefix counts
before inserting new rows. No unverified byte-offset seek or reinsertion.
At EOF the stage checks counts, layout, source/reference invariants,
SQLite integrity, foreign keys and both input hashes. Completed stages
can be reverified. A stage is never a published catalogue: no complete.json
or catalogue.sqlite3 is created. Final independent readback, publication,
physical quota and archive integration remain separate milestones.

The synthetic test exits the worker before and after its second batch
commit, resumes and compares all catalogue tables with a clean stage;
it also exercises explicit resume, tampered prefix rejection, wrong pins,
repeat completion and unchanged inputs. This tests process interruption,
not physical power loss or hostile/multi-writer filesystem operation.
Single trusted quiescent operator only. No N100 or real archive changes.
Implementation 98c74ae891a4025f0b13e2f04d67623222ddff4d; targeted
[CI 49280606876](https://github.com/NixMcRetro/GeoCities/actions/runs/49280606876)
was in progress at documentation authoring; acceptance requires logs.

CI result: 49280606876 completed successfully, job 151622130654, at
98c74ae891a4025f0b13e2f04d67623222ddff4d. Workflow elapsed 60 s;
11 tests passed in 0.269 s, including process-exit/prefix recovery.
No observed ResourceWarning in retrieved test logs. Synthetic prototype
accepted; native, independent final readback and publication remain open.

## Independent stage verification and publication (14th December 2026)

The separate read-only verifier requires a clean, complete GCS1 stage,
matching protocol, independently supplied manifest/summary pins and
expected counts. It checks all canonical rows, typed projections and
metadata against source, checkpoint count, schema, header, source/reference
invariants, integrity and foreign keys. Pending journals require explicit
stage recovery before verification. It returns a stage SHA-256.

Publication holds the verified read transaction, allocates a new exclusive
output directory, copies and hashes the stage, then removes the checkpoint
table and sets the GCL1 header on the copy only. The closed copy is reopened
read-only and independently compared with the source again. The catalogue
is sealed and synced, a full prepared marker is synced, and a same-directory
exclusive hard link exposes complete.json last. The prepared marker is
retained. Existing destinations are refused; partial outputs are retained
without automatic cleanup, replacement or repair. Budget precheck is
2*stage bytes + 512 MiB free, not a physical scratch quota. Trusted
quiescent local filesystem only; not hostile-mutation or power-loss proof.
A failure after marker linkage may leave a visible valid publication even
if the caller receives an error; inspect and verify rather than retrying
into the same directory. No production deployment or real data touched.

Implementation 8eadba7820a8d2ab8550b21c2f9db2933e475076; synthetic fixture
covers success and sealed reopen, unchanged source and stage, same-size
row tamper, incomplete/incorrect checkpoint, extra metadata, existing
output refusal and injected pre-link failure. Targeted CI
[49282163175](https://github.com/NixMcRetro/GeoCities/actions/runs/49282163175)
in progress at authoring; result must be independently checked.

CI result: 49282163175, job 151627508068, passed at
8eadba7820a8d2ab8550b21c2f9db2933e475076: 29 s workflow elapsed,
12 tests passed in 0.435 s, including independent stage verification and
publication. No ResourceWarning observed in retrieved test logs.
Synthetic publication acceptance only. Process-exit publication matrix,
large-scale staging/publication measurements and native gates remain open.

## Publication process-exit matrix and resumable scale (14th December 2026)

Test-only implementation 07cd9679ff3277c3045f155f6981b518cc889b78.
Five subprocess exits cover partial copy, complete copy before conversion,
prepared marker before linkage, linked marker before final directory sync,
and final sync. Pre-link outputs must remain unaccepted; linked outputs
must pass sealed reopening. All retain the original stage and refuse
reuse of the output directory; fresh publication must succeed. Process
exit is not physical power-loss testing.

The existing 120,000-occurrence, 800,000-missing-reference fixture is
reused to exercise an exception immediately after a committed midpoint
of 460,000 manifest entries, then resume, independent verification,
publication and sealed lookup. Reports include interrupted/resumed
elapsed time, independent verification, publication, reopen, midpoint
and final database bytes, unique-inode retained logical and allocated
file bytes (not transient peak allocation or directory bytes), and
process RSS. This scale interruption is a controlled exception, not a
subprocess exit. Baseline and publication both verify the same pinned
manifest; no original archive or native machine access.

CI at authoring: [fast 49283336407](https://github.com/NixMcRetro/GeoCities/actions/runs/49283336407),
[scale 49283336252](https://github.com/NixMcRetro/GeoCities/actions/runs/49283336252),
[full compatibility 49283336120](https://github.com/NixMcRetro/GeoCities/actions/runs/49283336120).
All pending/in progress at observation; verify logs before acceptance.

Scale CI 49283336252, job 151631512875, passed at
07cd9679ff3277c3045f155f6981b518cc889b78 (157 s workflow).
Fast CI 49283336407 passed (36 s, 13 tests in 1.538 s).
Dedicated scale: 460,000 committed midpoint entries, 287,272,960 B
midpoint DB; initial 11.0268 s, resume 21.0206 s, independent verification
14.6714 s, publication 31.6232 s, sealed reopen/lookup 0.4157 s.
Stage and published DB each 538,927,104 B; retained unique file bytes
1,077,854,877, allocated bytes 1,077,866,496. Process peak RSS 41,824 KiB
(entire benchmark, not isolated staging memory). Five query plans indexed.
Baseline DB 519,180,288 B; published DB 3.8% larger. Synthetic hosted
measurements only; excludes transient peak, directory and original corpus
allocation. Full compatibility 49283336120 remained in progress at this
observation; verify its result before the next implementation milestone.

## Selective reference impact design (Geo28 / Geo27F)

The present v1 catalogue records missing references and source-affine
exceptions, not a complete dependency graph. Missing-only reconsideration
cannot establish global incremental parity: newly added versions can
change an existing successful resolution or introduce a conflict. Do not
silently treat absent dependencies as unaffected.

First synthetic implementation should expose a conservative candidate-key
probe recorder using the existing reference_candidates function with
empty recording exact/folded lookup facades. This enumerates all eligible
probe keys, including exact path/query, charset alternate, exact directory
index and case-folded fallback, without selecting a payload or duplicating
resolver rules. Compare added archive exact/folded keys to these probes;
use recorded source charset and stable source-member identity, reject
unknown charset or unsupported input as explicitly unclassified rather
than assuming no impact. Use bounded pages/cursors and test against full
old/new candidate-tier and source-affinity comparisons, including an
addition that makes a previously successful reference ambiguous, equal
payload duplicates, encoded raw paths, query-bearing names, directory
index and folded variants. A conservative superset is acceptable; a
false negative is not. Distinguish potential impact from changed actual
resolution. Full reference coverage must later be captured while parsing
safe derived references or original text as data under explicit approval;
no archived code execution. Persist versioned dependency records and
index them by probe key in a future isolated schema; no live migration.

Next after full CI: implement and validate bounded missing-reference
impact planning first, then extend to all reference outcomes and validate
incremental results against a clean reconstruction before real archive
integration. No production resolver changes or archive writes in this
handover. Native expanded query/legacy reopen and HTTP replay parity are
separate gates, as are scratch capacity and private Apache approval.

## Geo28A - Full compatibility verification and impact-planner pilot (14th December 2026)

[Full compatibility 49283336120](https://github.com/NixMcRetro/GeoCities/actions/runs/49283336120)
completed successfully (job 151631512763). Actual logs: 366 tests in
359.485 s, 364 passed, two skipped, zero failures/errors. Geo27E3 full
compatibility accepted.

The first read-only impact planner records every eligible exact/folded
lookup by running the existing resolver against empty recording facades.
It classifies caller-supplied addition keys against one page of existing
missing references using recorded source charset and stable source-member
identity. Unknown charset and unsupported/malformed URLs are unclassified.
Returns every scanned row, including no-probe-match, with a missing-only
coverage flag. Limits: 100 rows/page, 10,000 input keys, 16 MiB aggregate
key bytes, 64 KiB UTF-8 reference, 128-character encoding name. These
are input budgets, not hard process-memory or scratch quotas. Caller must
keep the same snapshot and added-key set across pages; supplied additions
are not independently verified or proven exhaustive. No live migration,
payload access, actual selection or complete dependency graph. Synthetic
tests compare old/new candidate tiers and cover duplicate payloads,
raw encoding, query exclusions, directory indexes, folded variants,
unclassified rows and stable-source pagination. Targeted CI passed (see below).
Full dependency capture, actual source-affinity parity, independently
verified addition keys and clean-build comparison remain separate gates.

[Catalogue fast CI 49285097791](https://github.com/NixMcRetro/GeoCities/actions/runs/49285097791)
at 59b8a62997ba1c6feaa06cc73d87e5539a42aafe completed successfully,
job 151637585044, 27 s workflow, 15 tests in 0.834 s, including both
new impact tests. No ResourceWarning observed. Full Geo27 compatibility
skips were the unavailable C compiler/liblzma header fixture and
fs-verity fixture unavailable or not permitted. No full-suite rerun for
this exact-allowlisted Geo28A change. Next capture all reference outcomes
in a separate synthetic dependency model, including source-affine
selection parity; prove coverage before any real archive integration.

## Geo28B - Optional reference observation (14th December 2026)

The existing bounded pilot build now accepts an optional Python callback
(no CLI, sidecar database or native migration). Protocol 1 emits source
start/end events for every indexed HTML/CSS presentation, including
zero-reference pages and explicitly skipped oversized text, individual
reference events in parser order with stable source member and per-source
ordinal, original stripped reference, absolute target, role, actual charset,
candidate tier, selected stable identity/digest or no selection, method and
cross-archive-only flag, and a final build-end event. Local fragments
are recorded separately, not counted as resolver attempts. The existing
source-affinity selection is factored into a shared helper, with no policy
change. No default output or manifest format changes. Callback mode
uses the existing reference count budget for all observed references;
callback storage, bytes, and durability are not bounded by this interface.
A failed or incomplete stream is not a complete graph. Coverage is the
current presentation parser's recognised reference callbacks only, not
all links in archived HTML, scripts, dropped attributes, or skipped text.
No archived code execution or live fallback.

Synthetic old/new builds compare stable reference identities, source
affinity, changed exact/case candidates, recovered missing targets,
local fragments, unsupported/malformed URLs, CSS, zero-reference and
skipped pages, counters, and byte-identical observed/unobserved output.
Sink failure must propagate and cannot emit build-end. CI passed (below).
Next: independent versioned dependency store, bounded indexed probe
queries, verified additions and selective-vs-full reconstruction parity.

Both targeted workflows verified at f058f31287827e9673928509feff504633981e1a:
[Catalogue fast 49286854568](https://github.com/NixMcRetro/GeoCities/actions/runs/49286854568),
job 151643694820, 29 s workflow, 15 tests in 0.844 s;
[Reconstruction fast 49286854442](https://github.com/NixMcRetro/GeoCities/actions/runs/49286854442),
job 151643694453, 41 s workflow, 13 tests in 11.473 s.
All passed, no observed ResourceWarning; the observation test passed.
No full-suite rerun, native capture, or proof of global incremental parity.

## Geo28C1 - Isolated indexed dependency-store prototype (14th December 2026)

A separate GCD1/protocol 1 SQLite database consumes Geo28B observation
events against an independently pinned sealed catalogue and source
manifest. It validates source membership/kind/digest, selected member
identity/digest, source and reference sequencing, completion totals and
resolver outcome counts. Every observed reference has a stable source
and per-source ordinal. Exact and folded probes use the Geo28A recorder
and an indexed (mode,host,raw path,reference ID) posting list. Query or
literal question-mark names are never folded. Local fragments are
separate; unclassified references and skipped text sources are explicitly
pageable. Completeness remains limited to trusted parser observations:
aggregate counts and membership cannot authenticate each event or prove
all references were captured. No independent resolver selection validation
or verified added archive inventory yet.

Limits: 10,000 sources, 100,000 observed references, 256 KiB per canonical
event, 128 MiB total event bytes, 256 MiB database page budget, and 100
rows per query. These are pilot limits, not physical journal/temporary
allocation, memory, or filesystem quotas. Input stream may be incomplete;
publication is exclusive, after integrity/foreign-key checks and closed
database SHA-256. Reopening requires independent manifest/database pins,
schema/header and fixity checks, rejects sidecars, uses a read-only
transaction. Trusted quiescent files only, no crash-resumable ingestion,
power-loss guarantee or malicious producer protection. Query one probe
posting list at a time and union/deduplicate by local reference ID within
the same sealed snapshot; unclassified and skipped pages require review.
No existing catalogue schema change, archive reads or replay deployment.

Synthetic test uses a real small fixture build and observation stream,
checks exact/case/query/missing/success posting lists, unknown and skipped
rows, indexed query plan, bad completion/selection/pins, exclusive
publication and same-size tamper rejection. Targeted CI passed (below).

[Catalogue fast 49287888388](https://github.com/NixMcRetro/GeoCities/actions/runs/49287888388),
job 151647309351, at 54885b745dd2e0b75e7e03e578493fa0509fc2c0:
30 s workflow, 16 tests in 0.987 s, all passed, including the indexed
dependency-store/sealing test. No observed ResourceWarning. No full-suite
rerun for exact-allowlisted paths. Next Geo28C2: validate added source
identities and raw URL keys against pinned catalogue snapshots, bounded
multi-key impact plans, independently recompute resolution and affinity
for affected references. Scale and clean-build parity remain outstanding.

## Geo28C2 - Verified append snapshot and selective outcome comparison (14th December 2026)

The synthetic plan independently opens pinned old and expanded sealed
catalogues and the old dependency store bound to its catalogue receipt.
Archive list and complete retained canonical occurrence rows must be
an exact prefix in manifest order; additions must belong to new archive
pins. This deliberately rejects reorder, deletion or any retained row
change. New raw URL keys are derived from the expanded metadata, not
caller guesses. This is verified metadata comparison, not independent
archive-byte ingestion or proof that new source inventories are complete.

Bounded prototype: 100,000 compared members, 128 MiB canonical raw row
bytes, existing 10,000 added-key/16 MiB key limits, 256 distinct exact
and folded plan probes. Larger plans fail explicitly rather than truncate.
Each impact page merges the first limit+1 posting IDs from each probe,
deduplicates and orders them, then independently recomputes canonical
candidate tier, source-affinity method, selected stable identity/digest
and cross-archive flag in both snapshots. Stored old outcome mismatch
rejects the page. Potential matches may have unchanged outcomes.
Unclassified references, skipped sources, new documents and global
presentation/report renumbering remain separate work; no claim of
complete dependency coverage or incremental output parity. No writes
to either catalogue, no archive or payload reads by the planner.

Synthetic clean old/expanded builds compare selective outcome changes
against the complete parser observation for all retained references,
including a previously successful case-fallback becoming ambiguous,
same-source conflict, duplicate equal payload, recovered missing,
directory tier and query exclusions. Checks stable prefix rejection,
deduplication, keyset continuation and bounds. Targeted CI passed (below).

[Catalogue fast 49291928758](https://github.com/NixMcRetro/GeoCities/actions/runs/49291928758),
job 151661346486, at 66b7efb0f996b05fb99eb4f44fed1c9b1bb54df8: 63 s workflow,
17 tests in 1.062 s, all passed, no observed ResourceWarning.
The synthetic comparison identified all five changed retained-reference
outcomes; unchanged candidates and query exclusion also passed.
No full-suite rerun. Next: selective rendering and report numbering
parity, including unaffected pages that reference renumbered missing IDs.

## Geo28D1 - Retained missing-link numbering projection (14th December 2026)

The append-only planner now streams retained observations in manifest
parser order, merges selective outcome pages, reconciles old missing
records exactly, and recalculates the retained prefix of the global
missing-ID sequence. It flags href numbering shifts even when the
reference's resolution is unchanged; non-href missing references use
the constant unavailable-resource path and are not dirty solely because
their report IDs changed. Changed outcomes and unclassified references
are conservatively marked for rendering/review. Unclassified outcomes
are provisional, skipped sources require separate handling, new source
parsing and physical rendering/publication are not implemented here.
The iterator must be exhausted before accepting its projection; it
uses the existing dependency/plan budgets and reads metadata only.
Synthetic test compares projected retained missing rows with a full
clean expanded build and compares the predicted dirty retained pages
with actual changed presentation bytes. Targeted CI passed (below).

[Catalogue fast 49294193469](https://github.com/NixMcRetro/GeoCities/actions/runs/49294193469),
job 151669133498, at 203d26b55ec50ed646bbc541b7c1df0e398458b6: 34 s workflow,
18 tests in 0.783 s, all passed, no observed ResourceWarning. The fixture
correctly flagged two dirty retained pages, including an otherwise
unaffected href whose missing ID shifted, and matched all retained
missing rows against the clean expanded reconstruction. No full-suite
rerun. Next Geo28D2: regenerate selected presentations and compare
complete output/report bytes, including appended documents.

## Geo28D2 - Synthetic selective presentation regeneration (14th December 2026)

Callback-based isolated renderer takes the append-only plan, verified
payload bytes for dirty/new members, trusted retained presentation bytes,
and a caller output sink. No native filesystem publication or archive
ingestion. It copies unaffected retained text and assets, parses dirty
retained text with exact projected reference comparison, parses appended
text against the expanded candidate index, verifies raw payload digests,
and regenerates directory and missing report plus missing/affinity/outcome
audit data. It never reads the expanded catalogue's missing/affine tables
or clean derived presentation bytes. The expanded catalogue itself is
still produced by the clean build fixture, not incremental extraction.
Unclassified retained references, skipped retained/appended documents and
unsupported new reference probes require review (reject rather than
publish); malformed URL join errors are handled as in the pilot.
Retained derived text is trusted, not independently sealed. Output is
not atomic and callers must discard partial output after failure.
Existing plan limits apply, plus 16 MiB individual input/output,
128 MiB aggregate input and output each, and 100,000 audited references.
These are logical bounds, not hard process memory limits.

Synthetic fixture compares every generated site file and audit field
against a clean expanded reconstruction; verifies payload reads only for
dirty and new text, rejects incorrect payload bytes and tiny byte budget.
Targeted CI passed (below). No native use until full integration and independent
fixity, larger-scale and interruption verification.

[Catalogue fast 49295768206](https://github.com/NixMcRetro/GeoCities/actions/runs/49295768206),
job 151674633195, at e0c71563137482aa7d0a9c8aa24710220e20e5e1: 32 s workflow,
18 tests in 0.798 s, all passed, no observed ResourceWarning. The extended
fixture matched all seven site files byte-for-byte and all three audit
fields; two retained text pages regenerated, two copied and one appended
page generated; only three payload reads. Bad payload and aggregate budget
rejection passed. No full-suite rerun. Next expand fixture coverage for
CSS/assets/affinity/conflicts, unsupported and skipped sources, independent
retained presentation fixity and metadata extraction before integration.

## Geo28D3a - Required retained presentation pins (15th December 2026 AEDT)

Selective regeneration now requires a caller-supplied retained text SHA-256
inventory keyed by stable source member identity. Inventory membership must
match the old dependency sources exactly, with valid digests and bounded
source count. Reused text is verified before emitting; static asset fixity
and dirty/new payload validation remain unchanged. A supplied pin inventory
must itself come from a trusted, independently verified source; this change
does not yet create or seal that inventory. Fixture pins are computed from
the original synthetic reconstruction before reuse. The fixture rejects
modified retained text and an incomplete inventory. Output still requires
an atomic publication stage. Targeted CI passed (below). Expanded CSS/assets and
conflict parity, unclassified/skipped handling, independent extraction and
scale remain Geo29 priorities.

[Catalogue fast 49296783966](https://github.com/NixMcRetro/GeoCities/actions/runs/49296783966),
job 151678177001, at a450563f21f87c2b03ea0901c2acf3b753624095: 28 s workflow,
18 tests in 1.436 s, all passed, no observed ResourceWarning. Retained
text tamper and incomplete pin inventory rejection passed, as did
existing seven-file site parity. No full-suite rerun. Geo29 resumes
with extended CSS/assets/conflict fixtures and independent pin sealing,
then independent appended metadata extraction and interruption-safe
publication, scale validation and gated archive integration.


## Geo28D3b - Extended synthetic reconstruction parity (15th December 2026)

Expanded synthetic coverage without production changes. The positive
two-archive fixture compares all 18 site files byte-for-byte, plus missing,
source_affine and resolution_counts, against a clean expanded reconstruction.
Covers external CSS, @import, inline CSS, static asset bytes, directory
indexes, exact query case, conflicting candidates, same-source affinity,
and cross-archive-only resolution. Two retained text documents regenerated,
three copied, three retained assets copied, three new text documents and
five new assets generated. Ten unique payload reads and six retained
presentation reads; tampered retained asset rejected; catalogue digests
unchanged. Separate cases verify retained and appended unclassified and
oversized/skipped document rejection; retained failures emit nothing,
appended failures do not emit the global reports and any partial sink
must be discarded. This is rejection coverage, not supported integration
of those documents.

[Catalogue fast 49297638172](https://github.com/NixMcRetro/GeoCities/actions/runs/49297638172),
job 151681187208, at 029b58dbf4322f05f18c62336cb80964562cf39f: completed
success, 20 tests in 1.365 s, both new tests passed in actual logs, no
observed ResourceWarning. No full-suite rerun; only exact-allowlisted test
file changed. Expanded catalogue/payloads still derive from the clean
fixture; no independent incremental archive extraction, sealed retained
presentation inventory, atomic publication, native ingestion or scale
acceptance. Next: independently generate and seal retained presentation
fixity bound to pinned reconstruction, then verify source/observation
coverage and selected resolution. Preserve fail-closed handling pending
explicit policy and parity for unsupported/skipped documents.


## Geo29A - Independently sealed retained presentation inventory (15th December 2026)

Synthetic-only seal_presentation_inventory and verify_presentation_inventory
read the actual retained site independently of renderer callbacks and
dependency events. Require externally supplied original manifest and sealed
catalogue SHA-256; verify actual manifest before/after capture, and derive
canonical occurrence paths and stable identities from the pinned catalogue.
Include every occurrence presentation plus index.html and missing.html;
reject missing, extra, unexpected topology and symlink entries. Check static
asset size/digest against original payload metadata without reading payload
objects. Deterministic canonical JSON inventory binds manifest, catalogue,
per-file path/identity/size/digest and total bytes. Write only to a new
separate output directory, with read-only file and returned independent
inventory SHA-256. Reopen with all three pins, rescan the site and compare
exact canonical inventory bytes, return text pins for selective regeneration.

Limits: 10,002 files, 10,000 text sources, 16 MiB/file, 128 MiB aggregate
presentation bytes, 128 MiB manifest and 4 MiB inventory. Bounded synthetic
prototype only; the retained native manifest already exceeds the manifest
cap. Trusted quiescent initial presentation is required; inventory fixity
does not establish original rendering correctness, parser completeness,
or protection from concurrent hostile mutation. Not crash-durable
publication, no native capture or deployment.

[Catalogue fast 49298368450](https://github.com/NixMcRetro/GeoCities/actions/runs/49298368450),
job 151683752312, at 5e4e7ddd65623b09a1fcc45b1a17b924bbb66675:
completed success, 21 tests in 1.012 s, actual logs inspected, no observed
ResourceWarning. New synthetic test verifies six-file retained inventory
(three text, one asset, two global reports), deterministic capture,
reopening, seven-file expanded regeneration parity using verified pins,
wrong pins, modified HTML/CSS/assets/reports, missing files, symlinks,
extra directories, altered seal and repinned incomplete inventory,
exclusive/separate output, four byte/count limit cases, unchanged
manifest and catalogue hashes. No full-suite rerun. Next independently
reparse retained source payloads and verify complete dependency
observations, selected outcomes and derived presentation bytes; retain
fail-closed handling of unsupported/skipped sources pending policy.


## Geo29B - Independent retained dependency reparse (15th December 2026)

verify_retained_reparse independently reopens the pinned reconstruction,
catalogue, dependency database and sealed presentation inventory. Reparse
all retained HTML/CSS from canonical content-addressed payload paths,
verifying payload size and SHA-256, decoding metadata, source membership
and coverage, exact reference order and raw observations, selected identity
and digest, source affinity and outcome counts. Recompute exact/folded probe
membership by indexed primary-key checks plus global count equality.
Compare missing and affinity records in manifest order, regenerated text
against sealed presentation hashes, and regenerated global reports against
verified retained bytes. No selective dirty-page decisions or stored
outcomes used as rendering inputs. Static presentation assets are checked
by the inventory, not a full audit of every original payload object.
Reject unclassified/skipped sources rather than silently accept them.

[Catalogue fast 49300099664](https://github.com/NixMcRetro/GeoCities/actions/runs/49300099664),
job 151689836986, at b8d3014c58ba0d3409f02ef9d8a83b4283d7287d:
completed success, 22 tests in 1.109 s, actual logs inspected, no observed
ResourceWarning. New fixture verifies four text sources and seven references;
rejects independently repinned false selection, omitted local fragment,
missing/extra probes, incorrect source counts, HTML/CSS/global reports
tampered before inventory sealing, and modified source payload. Restored
fixture passes again; catalogue and dependency database hashes unchanged.
No full-suite rerun.

Verification is independent of the observation producer, not a second
parser implementation or proof of arbitrary browser behaviour. Existing
synthetic inventory, source, reference and byte limits apply; report and
parser intermediate allocation are not hard memory bounds. Trusted
quiescent filesystem only. No native execution, publication, or archive
ingestion. Next: independent appended archive metadata and payload
extraction, append-only identity validation, clean reconstruction parity,
staged publication and recovery, realistic capacity validation. Unsupported
or skipped documents remain fail-closed pending policy and parity.


## Geo28E1 - Independent appended TAR batch extraction (15th December 2026)

Synthetic-only extract_appended_tar_batch reads independently pinned
GZIP, BZIP2 and XZ TAR sources into a new isolated append packet bound
to the retained manifest and catalogue digests. Determine appended
IDs from retained catalogue count; reject retained or duplicate archive
pins. Preserve source-member ordinals, raw names, TAR metadata, unindexed
regular payloads, nonregular metadata and distinct occurrences. Never
materialise member names or symlinks as filesystem paths. Store payloads
under canonical SHA-256 paths; compare duplicate bytes and verify each
stored object from disk. Recheck source fixity after extraction. Derive
historical URL keys and text decoding metadata independently, with skipped
text markers where applicable. Emit canonical append.json last and return
its independent digest. No retained object copying, archive mutation,
expanded catalogue construction, presentation rendering or publication.

Synthetic limits: eight archives, 128 MiB compressed bytes, 128 MiB
regular payload bytes, 256 MiB decompressed stream, 16 MiB metadata
packet, and 100000 total retained plus appended members. Scratch capacity
check precedes output. Logical limits, not hard decompressor or parser
memory bounds; trusted quiescent scratch only. Failed partial output must
be discarded; no crash durability or independent packet reopening yet.

[Catalogue fast 49300819000](https://github.com/NixMcRetro/GeoCities/actions/runs/49300819000),
job 151692323686, implementation d17741488524599cbb118361b89f8ab7d3eee46d:
completed success, 23 tests in 1.166 s, actual logs inspected, no observed
ResourceWarning. GZIP fixture compares five appended rows and four unique
payloads exactly with clean reconstruction, deleting the clean expanded
directory before extraction. Three-archive GZIP/BZIP2/XZ fixture preserves
13 member occurrences, archive boundaries, nonregular and unsafe/unindexed
metadata without link materialisation. Rejection of empty batch, wrong
pin, repeated/retained archive, existing output and six capacity limits
passed. Retained catalogue and source hashes unchanged. No full-suite
rerun. Next: independently reopen and validate packet membership, payloads,
metadata and binding; construct a separate candidate catalogue from
retained rows plus verified append packet without a clean expanded build;
selectively regenerate and verify full clean parity. ZIP/7z integration,
unsupported/skipped policy, interruption-safe publication, scale and
native integration remain gated.


## Geo28E2 - Verified append packet and provisional candidate catalogue (15th December 2026)

verify_append_packet independently reopens a canonical append packet with
externally pinned retained manifest, catalogue and packet SHA-256. Check
archive boundaries, unique new archive identities, consecutive occurrence
and member ordinals, raw names/types, regular/nonregular metadata shape,
payload paths, size/hash, deduplicated totals, historical URL projection,
decoded charset metadata and exact directory membership. Reject extra
entries and symlinks. Original TAR header evidence still depends on the
pinned extraction; no independent second archive extraction is claimed.

build_append_candidate creates a separate, bounded SQLite candidate from
the verified packet and sealed retained catalogue, preserving typed and
raw retained and appended rows. Verify row roundtrip, schema, integrity
and foreign keys. Distinct GCA1 application ID, candidate.sqlite3 and
candidate.json marker, database SHA-256, and binding stored in metadata.
AppendCandidateQueries requires explicit independent pins for retained
manifest/catalogue, packet and candidate DB. No completed catalogue
marker, fabricated audit data or ordinary replay interface; empty audit
tables are not evidence of zero missing resources. Candidate resolver
supports canonical queries and stable source membership. Candidate DB
limit 256 MiB plus existing append packet/member/metadata budgets.
Trusted quiescent scratch only; not crash-durable or native acceptance.

[Catalogue fast 49302418738](https://github.com/NixMcRetro/GeoCities/actions/runs/49302418738),
job 151697914541, implementation 3ccef16db2f74388fb352704ff65a0ebfc1ea099:
completed success, 24 tests in 2.761 s, actual logs inspected, no observed
ResourceWarning. Seven complete typed occurrence rows and two archive rows
match clean catalogue; seven resolver queries match including conflict,
folded case, exact query, directory and missing. Clean expanded reconstruction
and its catalogue deleted before independent extraction and candidate build.
Append-prefix validation, incorrect independent pins, resealed incorrect
identity/projection/totals/binding/path, altered payload/database, unexpected
entries, symlink and existing output rejection passed. Ordinary completed
catalogue reader rejects candidate; retained catalogue and packet digests
unchanged. No full-suite rerun. Next Geo28E3 explicitly connect the pinned
candidate to selective planning/regeneration and verify complete clean
presentation/audit parity and payload preservation; final catalogue and
staged publication remain separate gates. ZIP/7z, unsupported/skipped
policy, scale and native integration remain pending.


## Geo28E3 - Independent end-to-end incremental reconstruction (15th December 2026)

CandidateSelectivePlan explicitly adapts the separately sealed GCA1
candidate to existing selective planning. reconstruct_append_candidate
reopens the independently pinned packet, verifies retained reparse and
presentation inventory, checks the candidate's appended typed rows
against the packet and verifies the retained prefix. Copy original payloads
into a separate scratch tree, validate size/hash, compare duplicate bytes
across archives, preserve canonical object paths and occurrence records.
No hardlinks. Selectively regenerate affected text, copy verified retained
presentations, generate missing/affinity/counter audits and both reports.
Write manifest in importer-compatible archive/occurrence/audit section
order, with a minimal importer summary last. This is isolated synthetic
output, not an interruption-safe native publication or full operational
summary. Existing importer can construct a final independent catalogue.

[Initial catalogue fast 49303060306](https://github.com/NixMcRetro/GeoCities/actions/runs/49303060306)
at b3be335188527170ed44068b14b9a1693d9fedbf reached final import after
site/payload/manifest parity but failed with immediate foreign-key checks
because globally sorted JSON put audit rows before referenced records.
Fixed manifest serialization order at 41d0ceaee6f10e449e9ad19aabf5ca254effbe12.

[Catalogue fast 49303237328](https://github.com/NixMcRetro/GeoCities/actions/runs/49303237328),
job 151700829384, corrected commit: completed success, 25 tests in 1.309 s;
actual logs inspected, no observed ResourceWarning. Clean expanded tree
and catalogue removed before extraction; independently produced 19 site
files and 16 distinct original payloads match byte-for-byte, complete
manifest content and 17 occurrence records match, and final typed
archive/occurrence/missing/affinity rows match. Two retained texts
regenerated, three copied, three retained assets copied, six new assets
and three new texts; both global reports regenerated. Cross-archive
duplicate payload preserved once without collapsing occurrences. Retained
tree and retained/candidate/dependency/packet digests unchanged; wrong
candidate pin, existing/nested output, and tampered original static
payload with unchanged presentation rejected. Failed output has no
summary. Logical integration payload cap 128 MiB plus previous synthetic
limits; scratch preflight, no hard memory guarantee. Retained verification
reparses all text and copies all original objects, so no native speedup
claim. No full-suite rerun or native use. Next Geo29C staged publication,
recovery and fault injection, full operational summary and dependency
renewal; unsupported/skipped policy, ZIP/7z, scale and native integration
remain gated.


## Geo29C1-C2 - Synthetic staged publication and receipt recovery (15th December 2026)

seal_publication_stage verifies independent manifest, summary, catalogue
and presentation inventory pins, original payload fixity and object
membership, and seals a deterministic full tree inventory. Flush regular
files and directories, write and flush an exclusive incoming receipt,
rename receipt and synchronise directories. publish_sealed_stage verifies
the independent publication pin and all components, then renames a
verified stage to a separate sibling destination and flushes the parent.
No overwrite or live pointer change. Recovery retries from a sealed stage
before rename or independently verifies the destination after rename.
Ambiguous/absent states fail closed.

recover_publication_seal explicitly handles partial receipt writes and
interrupted receipt rename/synchronisation. Recompute receipt from
independently pinned completed components; if previous receipt pin is
available it must match. Without it, this is fresh trusted capture, not
authentication of an unknown earlier snapshot. Reject inconsistent
completed receipts without overwrite. Remove only the reserved incoming
file after verification. Require exact reconstruction/catalogue/inventory
component membership, reject symlinks, hardlinks and special files.

[Geo29C1 catalogue fast 49304480067](https://github.com/NixMcRetro/GeoCities/actions/runs/49304480067)
job 151705158387, commit 766bd86eebd59a6ee6f04215fd42a0283e23fca0:
completed success, 26 tests in 1.338 s. Unsealed/tampered stages and existing
destination rejected; injected failures before and after directory rename,
repeated recovery and original reconstruction preservation passed.

[Geo29C2 catalogue fast 49305359123](https://github.com/NixMcRetro/GeoCities/actions/runs/49305359123)
job 151708236780, commit 2df54830126e629ef80ef9b10d10def31ceedf0d:
completed success, 27 tests in 2.413 s. Actual logs inspected for both
runs; no observed ResourceWarning. Receipt rename failure, partial
incoming receipt, wrong pin, changed summary, extra component file,
inconsistent completed receipt, both receipt states present, receipt
symlink/hardlink, and failure after receipt rename before directory
synchronisation tested; recovery and verified publication passed.

Single trusted writer, quiescent local filesystem and sibling paths;
no concurrent-writer guarantee or actual power-loss testing. Fault
injection is exception-based, not process termination. No partial build
resume. Synthetic publication caps 22000 entries, 1 GiB file bytes,
8 MiB seal plus earlier component caps. No dependency renewal or live
publication yet. No full-suite rerun or native acceptance. Next Geo29C3:
full operational summary and renewed independently verifiable dependency
inventory, then extend publication binding for renewed dependencies and
test a second incremental generation. Native capacity, unsupported/skipped
policy, ZIP/7z and remaining archive integration remain gated.


## Geo30 activation - CI runtime maintenance and next generation (15th December 2026)

All four active workflows now use actions/checkout@v7 (upstream node24),
replacing v4 after the Node.js 20 warning on Geo29C2. No test coverage,
runtime packages or triggers changed. Maintenance commit
9331ae031703056a9af91a4d50948faf4bb4aa3d. Actual checkout v7 logs verified:
[catalogue fast 49306241168](https://github.com/NixMcRetro/GeoCities/actions/runs/49306241168)
passed 27 tests in 2.410 s; [reconstruction fast 49306241133](https://github.com/NixMcRetro/GeoCities/actions/runs/49306241133)
passed 13 tests in 17.005 s. No Node.js 20 warning or ResourceWarning
observed in either inspected log. [Scale 49306241259](https://github.com/NixMcRetro/GeoCities/actions/runs/49306241259)
and [compatibility 49306241089](https://github.com/NixMcRetro/GeoCities/actions/runs/49306241089)
were still in progress at the recorded check; verify their actual results
and warnings before accepting the maintenance gate.

Resume with Geo29C3 operational summary and independent dependency
renewal, then bind renewed dependencies to publication and verify
second-generation incremental integration (Geo29C4). Preserve prior
accepted synthetic parity and recovery results. Address skipped and
unclassified inputs with explicit safe policy, ZIP/7z append support,
full regression and realistic capacity before native integration. No
native reconstruction or historical branch changes.


## Geo30 - Checkout migration verified (15th December 2026)

[Full compatibility 49306241089](https://github.com/NixMcRetro/GeoCities/actions/runs/49306241089), job 151711345143, completed success at exact checkout upgrade commit 9331ae031703056a9af91a4d50948faf4bb4aa3d. Actual log: 381 tests in 215.528 s, 379 passed, two unchanged capability skips (C compiler/liblzma headers and fs-verity), no failures. Workflow elapsed 245 s. [Scale 49306241259](https://github.com/NixMcRetro/GeoCities/actions/runs/49306241259), job 151711345575, also completed success; actual log OK. Both logs confirm checkout v7 and the exact upgrade commit, with no observed Node.js 20 or ResourceWarning messages. Separate annotation endpoint is not exposed by the connector; the warning assessment is limited to actual logs. All four upgraded workflows passed; no coverage or routing changes. Geo29C3 remains the next implementation milestone. No native acceptance or host changes.


## Geo29C3 - Full corpus summary and renewable dependencies (15th December 2026)

Incremental reconstruction now emits the same corpus-level operational summary fields as the clean pilot. Incremental operation counters remain separate. `renew_dependency_store` independently parses expanded original HTML/CSS payloads using the final sealed catalogue and a separately pinned presentation inventory. It checks original text fixity, charset metadata, classified probes, and selected outcomes, bounds source/reference/event/payload budgets, and builds a fresh dependency store in isolated scratch. The existing independent semantic reparse then checks source/reference/probe membership, missing/affinity/count audits and all derived text/report bytes before the store is exposed at the requested new path. No retained dependency input or clean expanded build is consumed. The parser is shared with the canonical pilot, not a second independent browser implementation. Fail closed on skipped/unclassified inputs. One trusted writer and quiescent filesystem; no physical memory, process-kill or power-loss guarantee. Existing synthetic budgets unchanged. Renewal directory rename is not yet bound to a staged publication receipt.

[Catalogue fast 49307824452](https://github.com/NixMcRetro/GeoCities/actions/runs/49307824452), job 151716952235, completed success at e99e69f716ed3786dec2e803e5529ebdc7588fea; actual logs show 27 tests in 2.538 s, no observed Node.js 20 or ResourceWarning. Extended end-to-end fixture compares full clean summary and every expanded reference event, reopens renewed store and independently verifies it; wrong inventory pin, overlapping/existing output and resealed false derived page rejected with no accepted renewal output. Retained and expanded reconstruction and catalogue bytes preserved. Next bind renewed dependencies to publication, then second-generation parity. No full-suite rerun or native acceptance.


## Geo29C4 - Renewable dependency-bound publication and two-generation parity (15th December 2026)

Publication protocol 2 binds the independently pinned renewed dependency database to the reconstruction, catalogue, summary and presentation inventory. Exact component membership, whole-tree fixity, original payload checks and independent semantic reparse are required at sealing, verification and receipt recovery. Protocol 1 remains compatible for legacy dependency-free stages; dependency-bearing stages cannot be accepted with an omitted or wrong dependency pin. Existing single-writer and quiescent filesystem restrictions, fsync protocol and synthetic budgets still apply.

[Catalogue fast 49308484817](https://github.com/NixMcRetro/GeoCities/actions/runs/49308484817), job 151719321062, completed success at 26f4973ce19e7ea8f95f6256cb729ff3f2c861cc; actual logs show 28 tests in 1.808 s, including `test_two_generation_dependency_bound_publication`, no observed Node.js 20 or ResourceWarning. A four-occurrence initial reconstruction receives a GZIP append (seven occurrences) and then a BZIP2 append (11 occurrences) using only the first published bundle and renewed dependencies. Both clean comparison reconstructions and catalogues are removed before incremental integration. Final original payloads, presentation files, manifest, corpus summary and typed SQLite archive/occurrence/missing/affinity rows match the independent existing full-render extension baseline. Stable prefix identities and unchanged earlier generations verified. The reference baseline uses the clean two-source pilot and legacy BZIP2 full-render extension; its five base-reuse-specific metrics are excluded from corpus summary comparison. It is not an independent three-source from-scratch parser. Both publication generations reject absent/wrong dependency pins and modified dependency bytes, recover from injected receipt rename exceptions and verify idempotent publication. No actual process termination, concurrent-writer or power-loss claim, full-suite rerun or native acceptance. Next test actual interrupted processes, explicit skipped/unclassified handling, ZIP/7z independent append support and realistic capacity.


## Geo29C5 - Actual process termination at publication boundaries (15th December 2026)

[Catalogue fast 49309082305](https://github.com/NixMcRetro/GeoCities/actions/runs/49309082305), job 151721432956, completed success at a0e28522c579b6f92b9c63c0c5ebf9196139545f. Actual logs confirm exact checkout, 29 tests in 4.719 s, total workflow 30 s, no observed Node.js 20 or ResourceWarning. New dependency-bound protocol 2 regression launches disposable subprocesses and confirms actual SIGKILL exit status and exact boundary marker before/after receipt rename and before/after stage-directory rename. After-rename trials execute the real rename. Recovery, publication, independent verification and repeated publication run in fresh interpreters without interception and must match the independently sealed uninterrupted reference, including all file digests. Before-receipt-rename state is rejected as incomplete. Original template, reference, source reconstruction and catalogue remain unchanged. Existing exception-injection tests retained; only the test file changed, preserving targeted CI routing. This is real process death at four deterministic intercepted boundaries, not arbitrary-time kill coverage, host reboot, storage power-loss durability, partial build recovery or concurrent-writer safety. No native reconstruction or service changes. Next explicit safe handling of unclassified references and skipped documents, independent ZIP/7z append support, realistic capacity and fresh full regression before native acceptance.


## Geo30 - Safe incomplete coverage and independent ZIP32 append (15th December 2026)

Safe coverage implementation c2159ca3bf404de2ae1cc273fea925e3bea0474b. Canonical unsupported URLs are independently checked as terminal unavailable outcomes invariant under archive addition; retain existing unclassified status and exact missing audit, do not imply indexed coverage or live fallback. Malformed or otherwise unproved inputs still require review. Retained/appended oversized text uses the canonical preserved-not-rendered placeholder; check source size and skipped metadata, original digest, placeholder bytes, explicit skipped coverage and zero observed references, not zero actual references. Exclude skipped HTML from directory site counts. Renewal and independent semantic verification accept these explicitly limited cases. [Catalogue fast 49310095588](https://github.com/NixMcRetro/GeoCities/actions/runs/49310095588), job 151725001497: 29 tests in 3.040 s, actual logs confirm exact checkout and PASS. Replaced rejection-only coverage with retained/appended terminal and skipped presentation/audit parity, renewed store verification, and malformed-reference rejection. No native acceptance.

ZIP implementation 58171d9bfe163d2ed9ec570e95484a1ac6819a07. `extract_appended_archive_batch` accepts bounded strict ZIP32 alongside existing compressed TAR formats; original TAR entry point remains compatible. Existing strict ZIP byte reader independently validates full source pin, CRC, local/central directory agreement and DEFLATE boundaries. A second standard-library ZIP pass extracts by physical header offset, checks occurrence metadata and payload digest against the first pass, never materialises member names as paths. Preserve raw ZIP local/central/end headers, DOS timestamps, comments, attributes, raw names and duplicate occurrences. Common type projection is not a TAR-header claim; Unix mtime remains unknown. Packet reopening checks header projections, physical extents, central order, end record, original payload SHA-256 and CRC; it does not independently reread compressed source bytes. Strict ZIP caps 64 MiB stream and per-archive logical payload, 10,000 members, 8 MiB ZIP metadata, existing batch caps additionally apply. Stored/DEFLATE only; no ZIP64, encryption, descriptors, extra fields, split disks, unsafe paths, special members or unsupported creator hosts. Native Santiago support requires actual feature and capacity checks, not inferred from synthetic success.

[Catalogue fast 49310590670](https://github.com/NixMcRetro/GeoCities/actions/runs/49310590670), job 151726769253: PASS 30 tests in 5.167 s, workflow 29 s; exact checkout and new test verified in actual logs. ZIP fixture six appended rows/four distinct payloads, duplicate non-UTF-8 names, directory, unindexed file, clean TAR presentation subset parity, seven-occurrence final reconstruction, final catalogue and renewed dependencies; repinned false CRC metadata, traversal and corrupt payload rejected. Original source and retained catalogue unchanged. No observed Node.js 20 or ResourceWarning in either inspected log. Existing TAR and process-death regressions retained; no full-suite rerun, native ingestion, concurrent writer or power-loss guarantee. Next independent bounded 7z append integration, broaden mixed-format and negative regression coverage, realistic capacity and full regression before native integration.


## Geo30 - Synthetic 7z and mixed-format append (15th December 2026)

Implementation 70b98d5e3f8de31e6a242ee599ee0ef13950f4c5. `extract_appended_archive_batch` now has an explicit `allow_synthetic_7z=True` option; default rejects 7z. This is only for trusted synthetic fixtures: existing 7z preflight requires synthetic evidence, not a real-archive authorisation. Bounded immutable single-volume v0.4 plain header, Copy or LZMA2, exact packed extent/EOS and unpack sizes, mandatory stream CRCs and optional packed/folder CRCs, raw UTF-16 names and FILETIME/attributes retained. Common occurrence name is strict UTF-8 projection; Unix mtime remains unknown. Reject unsafe/invalid names, special attributes and encoded headers. No arbitrary real-data decoding, independent second decompressor, process containment or native acceptance. Existing 64 MiB stream/payload, 8 MiB dictionary, 4 MiB header, 10,000 member and batch caps apply; intermediate memory is not a hard process bound. Reopen validates retained signature and plain-header CRC/extent, reparses metadata using canonical header reader, checks each payload hash/CRC and folder totals/CRC where present. Does not reread original compressed bytes.

[Catalogue fast 49311488594](https://github.com/NixMcRetro/GeoCities/actions/runs/49311488594), job 151729945283: completed success, 31 tests in 3.154 s; actual logs verify exact checkout and `test_synthetic_7z_mixed_append_and_renewal` passed, no observed Node.js 20 or ResourceWarning. Fixture exercises solid and non-solid LZMA2 and Copy, mixed GZIP TAR/ZIP/7z packet, four appended occurrences/three unique payloads, raw UTF-16 name, duplicate bytes across formats, wrong metadata and bad CRC rejection, default 7z refusal. Final five-occurrence mixed-format reconstruction resolves all three previously missing assets, builds final catalogue, renews dependencies and publishes protocol 2 bundle. Prior TAR/ZIP and recovery regressions retained. Real 7z features, independent decoding/containment, native capacity and Santiago ZIP compatibility remain gated. No N100, archive or historical branch changes.


## Geo29D1 - Larger end-to-end synthetic comparison submitted (15th December 2026)

Benchmark fixture commit 6bb57144b2f34579fde47e00b5c1943e8eecb507 adds 513 retained + 24 appended occurrences, 1,696 expected observed references, and both clean and incremental complete publication paths, including final catalogue, independently renewed dependencies, inventory, sealing and publishing. Compares original payload and presentation digests, manifest/summary, typed SQLite audit rows, exact copied/regenerated counts and retained input preservation. Tests insufficient scratch and probe-budget rejection. Records per-stage wall time and retained preparation separately, final file/allocated footprints, packet/candidate footprints, and process-lifetime peak RSS (not isolated phase or hard resource limit). One warm-host observation cannot establish speedup. This scale is still far below native. Existing native retained manifest exceeds the 128 MiB presentation-manifest limit; native missing references alone exceed the 100,000 observation limit. The 10,002 presentation and 22,000 publication-entry caps and 256-probe limit also need bounded redesign or realistic evidence before ingestion. Do not just increase caps. Dedicated scale run [49312115728](https://github.com/NixMcRetro/GeoCities/actions/runs/49312115728), job 151732171855, and full compatibility run [49312115655](https://github.com/NixMcRetro/GeoCities/actions/runs/49312115655), job 151732170762, were both in progress at this checkpoint. No result or benchmark acceptance yet. Reconcile actual job logs before advancing native gates. No host or original-archive changes.


## Geo29D1/D2 - Benchmark acceptance and same-operation verification reuse (15th December 2026)

D1 benchmark 6bb57144b2f34579fde47e00b5c1943e8eecb507: dedicated scale [49312115728](https://github.com/NixMcRetro/GeoCities/actions/runs/49312115728), job 151732171855, PASS 2 tests in 121.274 s; full compatibility [49312115655](https://github.com/NixMcRetro/GeoCities/actions/runs/49312115655), job 151732170762, PASS 384/386 in 392.729 s, two capability skips (existing C compiler/liblzma development headers and fs-verity unavailable), zero failures. Actual logs verify exact checkout and both benchmark results. 537 occurrences, 1696 observations, 512 missing, 128 regenerated and 384 reused retained text pages, clean payload/presentation/manifest/summary/audit parity. Dedicated scale clean 2.571305 s versus incremental 3.242269 s (+26.1%); compatibility clean 3.380836 s versus incremental 4.717248 s (+39.5%). Retained preparation excluded from incremental totals; separately 0.404294/0.486405 s. Published footprint 1084 files, clean 3956564 logical B/8265728 allocated B; incremental 3921278 logical B/8228864 allocated B. Packet 19491 logical B, candidate 778712 logical B; process-lifetime peak RSS 49344/58276 KiB, not isolated stage peak or hard cap. Correctness acceptance only, no speed improvement or native-scale acceptance. Native limits still block integration.

D2 implementation f3995af9d68e79f6fa7a40e199b0caf33afaad05: private semantic verifier returns report and freshly verified text pins, reused only within one trusted quiescent integration operation. Public report API unchanged. Dependency-bound publication performs the complete inventory scan inside its independent semantic reparse, instead of a separate duplicate scan; legacy protocol 1 still checks inventory separately. No cross-operation cache or caller-supplied bypass; each publication/seal/recovery operation independently verifies. [Catalogue fast 49398180281](https://github.com/NixMcRetro/GeoCities/actions/runs/49398180281), job 152040385713, PASS 32 tests in 3.280 s; exact checkout/new test and no observed Node.js20/ResourceWarning in logs. Regression asserts one scan per operation, rejects tampering before integration/after sealing, verifies fresh retry. D2 renewal follow-up 50883cbeb81a043089203277b06b9fbf344ed8fe replaces initial full scan with pinned inventory byte check; full fresh inventory and semantic reparse remain mandatory before temporary candidate becomes accepted output. Bad current presentation may consume scratch work but cannot be accepted. Adds scan counts to larger benchmark, asserts single scan in each relevant phase and checks temporary renewal cleanup on rejection. CI submitted: fast 49398400881 job 152041167337, scale 49398400761 job 152041166779, full compatibility 49398400848. Pending acceptance, inspect all actual logs and compare measured timing with D1; structural scan reduction is not a proven end-to-end speedup. No changes to workflows, native data or services.


## Geo29D3/D4 - Instrumented benchmark and bounded posting union (15th December 2026)

D3 50883cbeb81a043089203277b06b9fbf344ed8fe: actual log [fast 49398400881](https://github.com/NixMcRetro/GeoCities/actions/runs/49398400881) job 152041167337 PASS 32 tests in 4.677 s; [scale 49398400761](https://github.com/NixMcRetro/GeoCities/actions/runs/49398400761) job 152041166779 PASS 2 tests in 91.336 s. Exact checkout, full parity, one inventory scan per relevant phase. 537 occurrences, 1696 references, 512 missing, 128 regenerated/384 copied text pages, unchanged footprints. Clean 1.845421 s, incremental 2.286000 s (+23.9%), retained preparation 0.280499 s, peak process RSS 49476 KiB. D1 scale 2.571305/3.242269 s (+26.1%); measured incremental reduction 29.5%, but both paths faster and runner variability prevents attributing full time reduction to code. Full compatibility 49398400848 job 152041167403 still in progress at checkpoint. Correctness and scan-count reduction accepted; native capacity not accepted.

D4 afe5eb5d9473eb087ed14fe1d2e0c003beef8e30 replaces per-page per-probe posting prefixes with one plan-local bounded bitmap union and compact sorted unsigned integer ID array. Both adapters retain 10000 input keys/16 MiB key-byte cap, new total probe cap 20000 (two per key), 2 million visited posting cap, 100000 dependency reference IDs; no partial union exposed on failure, no disk writes or cross-operation cache. Each posting scanned once per pinned plan, subsequent pages binary seek the ID array and recompute requested outcomes. Tradeoff: first page now pays for complete bounded union; not a native-scale or end-to-end speedup claim. [Fast 49399170575](https://github.com/NixMcRetro/GeoCities/actions/runs/49399170575) job 152043915674 PASS 33 tests in 4.838 s; actual log exact checkout and new 320-probe regression pass, no observed Node.js20/ResourceWarning. 160 added keys, 320 impacted references, 46 pages of 7 or fewer, exactly 320 posting queries even after a full retained projection, overlapping matches deduplicated, candidate adapter parity, explicit work-budget refusal and pinned inputs unchanged. Prior caps for manifest, dependency events/DB, publication and total payload remain; no native ingestion, real 7z acceptance or N100/8770 changes. Next reconcile pending full compatibility, then streamed dependency/manifest/report storage redesign and realistic capacity benchmarks.


## Geo29D5 - Streamed integration manifest (15th December 2026)

D3 full compatibility 49398400848 job 152041167403 completed successfully: 387 tests in 377.965 s, 385 passes and two existing capability skips (C compiler/liblzma development headers; fs-verity); exact checkout 50883cbeb81a043089203277b06b9fbf344ed8fe verified in actual logs. Instrumented full benchmark clean 3.434654 s versus incremental 4.201718 s (+22.3%), compared with previous 3.380836/4.717248 s (+39.5%). Retained preparation 0.584056 s; process-lifetime RSS 58732 KiB. Correctness and scan counts passed. Runner variability and small fixture preclude native timing claims.

D5 e31bb20423b21f0042491b6429039ebb7738ada8 removes the complete Python occurrence list and whole encoded manifest buffer from integration. Pinned SQLite occurrence rows are iterated for copying and streaming JSON; SHA-256 computed incrementally, per-value importer bound and existing 128 MiB total cap charged before writes. Existing JSON field order/encoding retained, temporary .manifest.incoming removed on failure; no overwrite under trusted single-writer assumptions. Summary counters gathered during copying, conflicting keys aggregated in SQLite. Audit rows, site grouping, payload identity map and other structures still consume bounded memory; no claim of fully streamed reconstruction or raised native limits. Fast 49400201454 job 152047629509 PASS 34 tests in 6.184 s, exact checkout and new byte-equivalence/budget-cleanup test verified in logs, no observed Node.js20/ResourceWarning. No full scale rerun on D5 yet. Next stream missing/affinity audit storage and global report generation, then realistic capacity evidence before changing caps. No native data, service, archive or historical branch changes.


## Geo29D6 - Disk-backed audit spools and streamed missing report (15th December 2026)

08c4c52c55b0bbe6b00dd4ea6415c36e1a385125 replaces integration missing/affinity lists during reconstruction with private temporary-file JSONL spools, shared byte budget charged before writing, per-value limit, ordered rewindable iterators, automatic close on success/failure. Scratch preflight includes additional audit budget. Existing default list-returning integration API remains compatible (materialises audit lists on return); new return_audit_rows=False returns missing_count/source_affine_count without materialisation. Both emit identical manifest/report bytes. Missing-resources report generated in chunks and semantic verifier independently hashes expected report incrementally, matching actual length/digest. Existing per-document and aggregate bounds retained. Larger scale benchmark now uses count-only mode. Fast 49401868412 job 152053582506 PASS 35 tests in 3.632 s, exact checkout and new disk audit/count-only parity test verified from logs, no observed Node.js20/ResourceWarning. New test covers repeat iteration, budget rejection, exact escaped HTML, legacy/count-only tree equality, clean manifest/site parity and renewal. Scale 49401868480 job 152053581771 and full compatibility 49401868414 job 152053581839 pending at checkpoint; reconcile actual logs before acceptance of wider scale. Remaining global directory grouping/report, per-source projections, inventory/publication metadata and native-scale bounds still require work. No native limits raised, native data/services/archives/branches untouched.


## Geo29D7 - Streamed directory report (15th December 2026)

D6 wider acceptance: scale 49401868480 job 152053581771 PASS 2 tests in 93.594 s; full compatibility 49401868414 job 152053581839 PASS 388 of 390 tests in 254.516 s, two existing capability skips (C compiler/liblzma development headers and fs-verity). Actual logs verify checkout 08c4c52c55b0bbe6b00dd4ea6415c36e1a385125. Count-only integration benchmark preserves complete parity, 537 occurrences, 1696 observations, 512 missing, 128 regenerated/384 reused text, 1084 files and one inventory scan per relevant operation. Dedicated clean 1.870707 s, incremental 2.374461 s, peak process RSS 47784 KiB; full clean 1.931681 s, incremental 2.406030 s, peak process RSS 59312 KiB. Dedicated prior RSS 49476 KiB, incremental 2.286 s; cross-run variability and process lifetime measurement preclude causal or native-scale claims.

D7 ce9fb8236cb2b526ea0f9d8f377ab283fb131704 removes Python grouping of full occurrence records for directory report generation and verification. SQLite orders compact projected host, raw site key, legacy index priority, UTF-8 URL and occurrence ID; exact existing output order and encoding, skipped pages excluded. Independently checked page count and canonical presentation membership. Stream output and independently hash expected directory after payload/coverage verification, using shared report formatter. SQLite internal sorting scratch is not a hard memory bound. Existing per-document and aggregate byte caps retained, no cap increase. Fast 49402725897 job 152056629279 PASS 36 tests in 7.309 s; actual logs verify checkout and new report ordering/membership test, no observed Node.js20/ResourceWarning. Regression includes duplicate URLs, raw non-UTF8 site key, Unicode/escaping, index preference, skipped/CSS exclusion, empty directory, wrong counts. No scale rerun on D7 yet. Next bounded per-source projections, inventory and publication metadata, realistic capacity validation. No native changes or ingestion permission.


## Geo29D8 - Bounded per-source scratch (15th December 2026)

Implementation e5748a0823d1ae5a65d929c9033e1ed06577bff6 replaces per-source retained projection and renewal observation lists with reusable private TemporaryFile JSONL spools. MAX_SOURCE_SPOOL_BYTES 128 MiB, existing per-value/event/count/aggregate budgets retained; reset/truncate between sources, ordered iteration for copied or regenerated pages, parser callbacks consume projection in order and renewal events replay into dependency builder. Integration scratch preflight reserves additional spool capacity; renewal temporary scratch closes on failure and before candidate acceptance. This is a bound on encoded spool bytes, not whole-process RSS or total disk quota. Fast 49403653368 job 152059938987 PASS 37 tests in 3.645 s; actual logs verify exact checkout and new reset/budget-refusal regression, no observed Node.js20/ResourceWarning. Test validates reset, rejected append without extra row, count-only clean manifest parity, copied/regenerated text counts, renewal refusal and successful 41-reference renewal. Scale 49403653351 job 152059920889 and full Ubuntu compatibility 49403653364 job 152059921725 submitted in parallel for cumulative D7/D8 regression; pending final logs. Next scalable inventory/publication metadata, larger synthetic resource tests, then review capacity limits independently. No native gates opened, no original archives, N100 services, or historical branches modified.


## Geo29D9 - Streamed canonical presentation inventory (15th December 2026)

D8 cumulative scale 49403653351 job 152059920889 PASS 2 tests in 144.325 s, exact checkout e5748a0823d1ae5a65d929c9033e1ed06577bff6 and actual benchmark log: complete clean parity, 537 occurrences, 1696 references, 512 missing, 128 regenerated/384 reused text, 1084 published files, one inventory scan per relevant phase. Clean 3.559810 s, incremental 4.437003 s, retained preparation 0.599327 s, process-lifetime RSS 48240 KiB. Both paths slower than previous runner; no causal timing or native capacity claim. Full compatibility 49403653364 job 152059921725 still in progress at checkpoint.

D9 e7a96914444dc14bb433695ef2735b80b92cbbef streams canonical protocol-1 inventory JSON and SHA-256, preserving exact bytes and existing independent pins. Ordered typed/raw SQLite occurrence checks, per-file SHA-256 in at most 1 MiB chunks with existing per-file and aggregate byte bounds; expected canonical paths checked individually, fixed-depth actual topology counted with early refusal of extras, no whole inventory row list or complete topology sets. Renderer text pins still held in bounded dictionary; SQLite internal sort memory/scratch not independently bounded. Seal uses private temporary directory, publishes inventory only after successful verification and budget checks, existing trusted quiescent single-writer assumption. Verification hashes existing inventory and independently recomputed canonical bytes, compares pin and length. Existing inventory/manifest/file-count/source/payload caps unchanged. Fast 49404338183 job 152062349217 PASS 38 tests in 3.649 s, exact checkout/new test verified in actual logs, no observed Node.js20/ResourceWarning. Regression verifies exact legacy byte output, multi-chunk asset hash and boundary, extra groups/files refusal and temporary cleanup under inventory budget exhaustion. Existing false inventory repin and symlink/missing-path tests passed. No D9 scale rerun yet. Next streamed publication receipt metadata and capacity benchmarks; native gates remain closed. No original archive, native service, historical branch, or CI routing changes.


## Geo29D10 - Streamed publication receipt and recovery (15th December 2026)

D8 full compatibility 49403653364 job 152059921725 completed successfully: 390 of 392 tests passed in 340.306 s, two existing capability skips (C compiler/liblzma development headers and fs-verity), zero failures, exact checkout e5748a0823d1ae5a65d929c9033e1ed06577bff6 verified from actual logs. Full benchmark clean 3.069075 s, incremental 3.856308 s, retained prep 0.495086 s, process-lifetime RSS 59072 KiB; complete parity and scan-count checks. No native or causal timing claim.

D10 813f0097c81f373bf1ccec78c9c51132d620d4d4 streams canonical protocol 1/2 receipt metadata with incremental SHA-256. Iterative ordered traversal retains bounded pending path tasks instead of complete receipt rows/directory lists; distinct descent keys preserve exact lexical order (including punctuation siblings). Existing count/byte caps checked during traversal and receipt generation; physical snapshot checks precede semantic binding acceptance. File fsync and bottom-up directory fsync precede receipt exposure. Sealing and recovery privately spool receipt bytes to TemporaryFile in stage parent, then bounded copy and size/digest check to .publication.incoming, fsync, atomic rename, directory fsync as before. Verification is read-only and hashes both pinned existing and independently recomputed canonical receipt without full encoded buffers. Recovery validates before removing reserved incoming receipt and retains completed inconsistent receipts; existing SIGKILL/exception boundary tests pass. Trusted single writer/quiescent filesystem only; no concurrent mutation, power-loss or native durability claim. Fast 49404951918 job 152064515180 PASS 39 tests in 3.838 s, exact checkout and new streamed receipt regression verified in actual logs, no observed Node.js20/ResourceWarning. Test independently constructs old canonical bytes for both protocols, exact digest/size and cap boundaries, lexicographic punctuation, hardlink/symlink refusals and successful recovery. Scale 49404950001 job 152064502573 and full compatibility 49404949818 job 152064502152 pending; benchmark now records receipt size. Existing caps unchanged; bounded pending paths, text pin dictionary, payload maps, parser output and SQLite sorting still consume memory, so not whole-process hard bound. Next reconcile cumulative logs and create substantially larger synthetic capacity fixtures, then independently assess native caps and space. No native service/data/archive/branch changes, no native ingestion approval.


## Geo29E1 - Expanded synthetic capacity validation (15th December 2026)

D10 scale 49404950001 job 152064502573 PASS 2 tests in 147.892 s, actual log exact checkout 813f0097c81f373bf1ccec78c9c51132d620d4d4, complete clean parity, 537 occurrences/1696 observations/512 missing, 1084 published files, receipt 240337 bytes, clean 3.761710 s/incremental 4.695568 s, process-lifetime RSS 46684 KiB. Full compatibility 49404949818 job 152064502152 cancelled on superseding push; partial benchmark log not full acceptance. E1 benchmark-only commit 5b81a9fb1c08ec31069816f71a2963c1391d2613 adds larger profile with 4096 retained HTML pages and one asset, 64 appended HTML pages and eight assets, expected 4169 occurrences, 29824 references, 12288 missing, 1024 regenerated and 3072 reused text pages. Moderate 537-member/1696-reference profile retained. Retained dependency preparation uses renewal rather than in-memory event collection; streamed manifest row digests and typed audit row digests, length-delimited canonical serialisation, file-tree digest comparison retained. Measures phase timing, inventory scan counts, manifest/inventory/catalogue/dependency/receipt sizes, packet/candidate and published footprints, process-lifetime peak RSS (not isolated per-profile peak). No implementation caps changed. Scale 49405468087 job 152066337968 and full compatibility 49405467906 job 152066376842 running; expected fixture counts not yet accepted results. Avoid superseding full run before reconciliation where feasible. No native archive, service or historical branch changes, no native ingestion approval.


## Geo29E1/E3/E4 - Expanded capacity and independent budgets (15th December 2026)

E1 full compatibility 49405467906 job 152066376842 PASS 395 tests in 922.395 s (393 passed, two existing capability skips), exact checkout 5b81a9fb1c08ec31069816f71a2963c1391d2613. Standalone scale 49405468087 cancelled after moderate profile; no larger result claimed from that run. Full suite larger profile verified clean parity: 4169 occurrences, 29824 references, 12288 missing, 8348 published files, 3072 copied/1024 regenerated text pages. Manifest 6470131 B, catalogue 13692928 B, dependency DB 30019584 B, inventory 827655 B, receipt 1762996 B, candidate 6517210 logical B, incremental bundle 56093726 logical/88518656 allocated B. Moderate clean 1.936563 s/incremental 2.473990 s/RSS 59544 KiB; larger clean 216.149055 s/incremental 300.874601 s/retained prep 117.597168 s/RSS 67584 KiB. RSS is process-lifetime, not isolated profile peaks. Larger renewal and semantic reparse dominate wall time. No causal memory or native capacity claim.

E3 0cf4f826227e1d95afa1caf9c38e202bea9b1298 separates MAX_GLOBAL_REPORT_BYTES from MAX_REGEN_DOCUMENT, both default 16 MiB, with aggregate ceiling unchanged. Render, inventory, semantic reparse enforce separate report allowance and exact legacy bytes. Fast 49419557638 job 152116065016 PASS 40 tests in 3.819 s. E4 b5030bfd378f01528a1bd1578ecb464d92f40f87 separates MAX_CANDIDATE_RAW_BYTES, MAX_INTEGRATION_MANIFEST_BYTES, MAX_INTEGRATION_AUDIT_BYTES from MAX_APPEND_RAW_BYTES (comparison), all default 128 MiB. integration_scratch_bytes sums payload, regenerated output, manifest, audit and per-source spool allowances (default 640 MiB); not a hard disk quota or combined pipeline budget. Fast 49419777720 job 152116838388 PASS 41 tests in 6.661 s; exact checkout and independent budget/refusal regression verified in actual logs. Existing defaults unchanged. No full regression of E3/E4 yet.

Performance investigation: independent local synthetic SQLite 3.46.1 reproduction (4096 same-host occurrences, current partial exact/folded indexes and production-equivalent SQL) shows folded candidate window-order query can select exact_url(host=?) instead of folded_url(host=?,folded=?), scanning host rows. 2000 absent-key folded lookups ~0.893 s versus exact ~0.0039 s on local fixture; not measured on Ubuntu CI or proof of all observed delay. Next constrain folded lookup to correct existing index, retain exact path-group/ID ordering and full semantic verification, test query plans and bounded candidate semantics, then rerun moderate/larger benchmark. Align dependency SQLite page limits with explicit resource profiles and separate storage budgets; no native limit changes, native ingestion or service changes authorised by this work.


## Geo29E5 - Indexed folded candidate resolution (15th December 2026)

Implementation f736127f80443eaa46397d985ac3fedd51d8af61: CandidateIndex now explicitly selects the existing partial folded_url index for folded lookups in both catalogue and append candidate. Exact lookup SQL, MIN(id) OVER (PARTITION BY path), occurrence ID ordering, raw bytes, candidate limit and independent verification are unchanged; no schema migration or verification cache. Independent local synthetic SQLite 3.46.1 query reproduction with 4096 same-host rows and 2000 absent folded lookups: default plan exact_url(host=?) 1.093446 s; constrained folded_url(host=?,folded=?) 0.012410 s (88.1x single microbenchmark observation, not Ubuntu or end-to-end speedup). Added regression traces actual folded SQL and requires both equality constraints in EXPLAIN QUERY PLAN, covers duplicate group order, host isolation, raw byte keys, absent and query-bearing paths, exact lookup parity and candidate cap boundary. Existing moderate and larger scale tests unchanged except logging SQLite version for comparison. Ubuntu fast [49421609955](https://github.com/NixMcRetro/GeoCities/actions/runs/49421609955), scale [49421610060](https://github.com/NixMcRetro/GeoCities/actions/runs/49421610060) and full [49421609934](https://github.com/NixMcRetro/GeoCities/actions/runs/49421609934) started at this implementation head. Fast job 152123207702 PASS 42/42 tests in 6.005 s, actual log exact checkout and new regression verified, no observed Node.js 20/ResourceWarning. Scale job 152123208206 and full job 152123208031 still running at checkpoint, no pass claimed. Preserve these runs and verify actual logs before cumulative acceptance. Existing synthetic defaults, native gates and CI routing unchanged.


### Geo31 - E5 scale acceptance and page-budget preparation

15th December 2026 AEDT. Actual dedicated Ubuntu scale run 49421610060 job 152123208206 PASS 3 tests in 254.056 s at exact checkout f736127f80443eaa46397d985ac3fedd51d8af61, SQLite 3.46.1. Moderate: 537 occurrences/1696 references/512 missing/1084 files, clean 3.072494 s/incremental 3.786613 s/retained prep 1.318788 s, process-lifetime peak RSS 43800 KiB. Larger: 4169 occurrences/29824 references/12288 missing/8348 files, copied 3072/regenerated 1024 pages, clean 35.506535 s/incremental 43.678624 s/retained prep 17.040217 s, process-lifetime RSS 59932 KiB. Renewal clean 12.893165 s/incremental 12.818307 s. Complete parity and per-phase inventory scan counts verified. Relative to E1 full-suite larger observation, incremental time 85.5% lower (6.9x); clean 83.6% lower; runner variability, not controlled causal or native measurement. Moderate slower than E1 full-suite observation. Local repeat microbenchmark three runs each, 4096 same-host rows/2000 absent lookups: unhinted median 1.060368 s, folded index median 0.012588 s (84.2x), same selective query plans. Full 49421609934 job 152123208031 pending at checkpoint; do not supersede.

Independent page-budget candidate prepared in detached commit 032c12ab96d2f36f96deb999c7400618e41b0d7f, not accepted or on main. Shared 4096-byte page budget configuration for candidate and dependency databases, floor nonaligned ceilings, require accepted max_page_count, verify reopened page geometry and candidate final byte size. Local SQLite 3.46.1 three-page limit test refused 65536-byte insert with SQLITE_FULL, rollback left zero rows and 8192-byte file. Added synthetic geometry and exact-boundary integration regressions; repository tests pending. Existing defaults unchanged; not a journal/sort/scratch quota. Rebase detached work onto current docs head when full CI finishes. No native access, ingest or capacity approval.


### Geo31 - E5 full compatibility acceptance and page-budget implementation

15th December 2026 AEDT. Actual full Ubuntu compatibility run 49421609934 job 152123208031 PASS 398 tests in 305.381 s (396 passed, two existing capability skips: compiler/liblzma headers and fs-verity); exact checkout f736127f80443eaa46397d985ac3fedd51d8af61. Both benchmark profiles and complete parity passed. Moderate clean 1.710525 s, incremental 2.106708 s, retained prep 0.657488 s, RSS 60044 KiB. Larger clean 19.416599 s, incremental 23.548576 s, retained prep 8.369786 s, process-lifetime RSS 67996 KiB. Larger renewal clean 6.173730 s/incremental 6.455792 s; clean seal/publish 6.713395/3.771720 s; incremental build/seal/publish 6.091207/6.289838/3.891853 s. Compared with E1 full-suite observations, 12.8x faster larger incremental and 11.1x faster clean, not controlled identical-runner results. E3/E4/E5 cumulative accepted. After this run completed, advanced rebased page-budget implementation b223ea91a94273bcdb243d0934e2b085b02d3c4b onto main via expected-ref non-force update. Fast run 49422591392 queued; repository tests for this new change pending, no acceptance claimed. Existing defaults and independent verification unchanged. Next check actual fast logs and continue explicit resource profiles, combined scratch-space budget and remaining measured performance gaps. Native gates remain closed.


Page-budget targeted acceptance: actual fast 49422591392 job 152126585990 PASS 43/43 in 4.210 s, exact checkout b223ea91a94273bcdb243d0934e2b085b02d3c4b, new page geometry and existing dependency/metadata tests with added exact-boundary and refusal assertions verified in logs; no observed Node.js20/ResourceWarning. Cumulative full compatibility after this change remains pending. No capacity defaults or native gates changed.


## Geo31 - Explicit synthetic capacity profile (15th December 2026)

Implementation 2873bf5e8006bb950da76df17970362c66d93241 adds immutable named synthetic-default and synthetic-expanded count profiles, explicitly scoped via ContextVar with reset on normal/exceptional exit; no arbitrary profile, environment override or global mutation. Expanded limits 12000 text sources, 150000 reference observations, 12002 presentation files and 40000 publication entries (files AND directories); ordinary limits remain 10000/100000/10002/22000. All byte, format, candidate and verification limits unchanged. Dependency reader verifies actual SQLite source/ref counts against independently pinned DB, receipt counts and selected capacity ceilings. Expanded workflow requires consistent explicit scope; this API is not a native-data authorisation or whole-process quota. No new native profile.

New full-parity fixture 8192 retained pages and 2048 added pages, six repeats: targets 10249 occurrences, 112640 observations, 49152 missing, 6144 copied/2048 regenerated retained pages, exceeds all four ordinary count caps. Tests reopen expanded dependency DB under default with correct pins and require refusal. Fixture targets not accepted results yet. Prior moderate and larger fixtures unchanged except logging effective profile. Fast 49424139980 job 152131946441 initially failed 1/44: new early count check rejected missing-fragment tamper before the older expected independent reparse message; actual source/ref count scope test passed. Test-only correction 32d06e12007f579a5fcf61bae1c68ca731b12a8e tests BOTH stale count refusal and count-consistent repinned deletion reaching independent semantic rejection; no verifier weakened. New fast 49424324934 queued. Scale 49424139969 job 152131945677 and full 49424140106 job 152131946400 at implementation head still running; retain useful benchmark logs, full acceptance requires rerun after test correction. No CI routing changes.

Capacity planning distinction: publication entry cap counts directories; page ceilings bound only SQLite main files, not rollback journals or temporary sorting. Existing integration 640 MiB preflight covers payload, regeneration, manifest, audit and per-source spool only. Append packet allowance 144 MiB and candidate main DB 256 MiB can coexist with retained data and integration stage; their combined named allowances alone total 1040 MiB (not a whole-pipeline or physical allocation limit). Further phases add catalogue DB, inventory, dependencies and publication receipt scratch; catalogue build preflight is 3*actual manifest bytes+512 MiB, not a measured maximum. Need phase-wise coexisting allocated file/dir bytes, free blocks/inodes and separately measured or reserved journal/temp space and margin; account for existing retained data without counting it twice against free space. Native gates remain closed.


Corrected targeted verification: fast 49424324934 job 152132591096 PASS 44/44 in 3.985 s, exact checkout 32d06e12007f579a5fcf61bae1c68ca731b12a8e and named profile/independent reparse tests verified in actual logs. No observed ResourceWarning. Original expanded scale and full compatibility jobs remain running; preserve actual benchmark evidence, do not accept the full suite at the initial failing test revision. Next run corrected cumulative suite.

Scratch evidence preparation: detached commit 94ba71fa3bb5c1524f11757782216541bdafd6bd adds benchmark-only filesystem available block/inode sampling every 0.1 s during each phase, baseline-relative sampled consumption, coexisting named footprint at retained-ready/clean-published/packet+candidate/integrated-stage/incremental-published checkpoints, file and directory allocation, explicit known integration allowances and deterministic accounting tests. Filesystem-wide sampled delta includes same-device transient/unlinked scratch if observed; it is not an isolated measurement, hard peak, quota or native requirement. Other writers, different temp devices and short spikes remain caveats. Detached, no tests run, no change to main until existing scale/full logs reconciled; rebase onto then-current docs head. No native approval or resource changes.


### Geo31 - Phase-wise scratch allowance model (15th December 2026)

While expanded scale 49424139969 job 152131945677 and original full 49424140106 job 152131946400 remain active, benchmark-only detached revision 6118aab6d956dc8fbb4478e4be401f8c6be66be7 supersedes scratch draft f2ed08c5ebe4f7c86fe8e35bb6fc8734476cde8e. Adds tracked logical component ceilings per incremental phase, per-phase start/minimum free space and incremental baseline immediately after clean fixture removal (retained inputs already present). Accounting tests require independent component changes to propagate to relevant phases. No execution or acceptance yet. With unchanged defaults, tracked allowances (MiB) are append 144, candidate 400, integration 1048 (includes summary allowance), catalogue 4888.0625, inventory 4892.0625, renewal 5276.125, seal 5164.125. Includes packet/candidate coexistence, reconstruction payload/render/manifest/summary, catalogue and dependency main files and receipt allowances, inventory, phase-specific spool and two publication receipt copies. Excludes retained inputs, journal/sort scratch, physical allocation/metadata and margin; not a sufficient free-space requirement or hard quota. Main catalogue builder permits 4 GiB before the 1 GiB publication validation; final cap cannot be used as a construction bound. Independent limits need not be jointly admissible. Existing catalogue preflights unchanged. Sampled consumption and actual named footprints must be measured before interpreting planning numbers. Active-job log downloads returned 404 BlobNotFound while jobs were in progress, no results inferred. Preserve jobs and reconcile actual logs before advancing revised scratch draft; corrected cumulative full rerun required. No changes to native gates or resource defaults.


### Geo31 - Expanded parity evidence and corrected scratch runs (15th December 2026)

Actual expanded fixture completed with all parity assertions in two independent runs at 2873bf5e8006bb950da76df17970362c66d93241: dedicated scale 49424139969 job 152131945677 and full compatibility 49424140106 job 152131946400, SQLite 3.46.1. Both 10249 occurrences/112640 observations/49152 missing/20508 published files, 6144 copied and 2048 regenerated text pages, complete clean manifest/site/payload/summary/typed audit parity, ordinary profile refusal and inventory scan assertions. Dedicated clean 109.374867 s/incremental 140.081610 s/retained prep 54.500277 s/RSS 111536 KiB; full clean 62.756777 s/incremental 79.378713 s/retained prep 30.989494 s/RSS 119064 KiB (process-lifetime peaks). Full expanded incremental build 21.269976 s, renewal 26.718045 s, seal 14.689807 s, publish 14.213597 s. Full manifest 20735786 B, catalogue 44953600 B, dependency DB 115412992 B, inventory 2034884 B, receipt 4307049 B, candidate 16101852 logical B, packet 1769180 logical B, incremental published 199461681 logical/277221376 allocated file B. Dedicated incremental published 199437105 logical/277196800 allocated file B. These are completed individual synthetic fixture results, not whole-suite acceptance or native capacity claims. Dedicated job cancelled during subsequent larger fixture near ten-minute deadline, not manually cancelled by assistant; moderate and expanded reports retained. Full completed 401 tests in 471.752 s (398 passed, 1 known test-expectation failure, 2 existing capability skips), all three benchmark profiles completed. Full larger clean 19.333738 s/incremental 24.259084 s; moderate clean 1.600045 s/incremental 1.984260 s. Corrected fast already 44/44 PASS at 32d06e1.

Advanced benchmark-only scratch instrumentation plus dedicated scale timeout 10 -> 20 minutes at 4d2dc456e58ade48b7a8aed90a4d44e7c8582695 after both previous jobs completed. Timeout adjustment based on observed cancellation, no CI path/routing/coverage change, no production/native budget change. Supersedes detached c8d1c32. Corrected cumulative full 49427002001 and dedicated scale 49427001965 queued at checkpoint, inspect exact checkout and actual logs; all-phase sampling and accounting not yet accepted. No N100 access needed or performed, no archive/production/historical changes.


### Geo31 - Independent reparse probe calculation (15th December 2026)

Corrected scratch scale 49427001965 job 152141871346 and full 49427002001 job 152141871731 still running at checkpoint. No new measured filesystem results yet. Prior expanded full benchmark showed incremental renewal 26.718045 s, integration 21.269976 s, seal 14.689807 s and publish 14.213597 s. Inspection identified duplicate reference_probes calculation inside independent reparse: the pass calculates conservative posting keys and observed_resolution recalculates classification. Local copied-function diagnostic, 104448 non-fragment URLs (49152 stable, 49152 missing, 6144 recovered), three repetitions each: double calculation 1.232216/1.246411/1.243597 s median 1.243597 s, single 0.634153/0.618656/0.614078 s median 0.618656 s, same 835584 posting keys counted. 50.3% less isolated probe calculation time, not an end-to-end or native speed claim. Detached 0fcd4ae6565c450063f32a9086ea029399ca386e (parent fc39e7e, tree c6fe5c4820c7c0d575b78813db2a4abd8db3e77b) prepares private same-pass helper to use freshly computed probes; no external classification, cross-pass cache, skipped candidate selection or posting checks. Existing tamper test gains assertion of exactly six conservative probe calculations for seven references including one local fragment; all semantic rejection tests remain. Repository tests not yet run. Preserve active runs; reconcile actual logs, then rebase/advance the detached change if appropriate. No changes to native gates, resource caps or archives.


### Geo31 - Next dense synthetic capacity milestone (15th December 2026)

Corrected instrumented scale 49427001965 job 152141871346 and full 49427002001 job 152141871731 remain active; no scratch results inferred. Prepared detached child 688df21e5614d6221680443bb70e684973e05019 (parent b452bfefe3d325ba14c390dc8c13c0532d061d23, tree db5e90eabb4142f41ad250e60ec222560c483ce2) for subsequent staged testing after probe optimisation. Adds synthetic-dense named scope with 14000 sources, 225000 refs, 14002 presentation files, 50000 publication entries. Existing ordinary and expanded limits and ALL byte ceilings unchanged. Fixture 9216 retained text pages, 4096 added text pages, ten repeats: 13321 occurrences, 13312 text sources, 204032 observations, 92160 missing, 6912 copied/2304 regenerated retained pages. Both source archives within existing 10000 member cap. Prior profile count refusal and publication entry crossing asserted, existing parity retained, exact missing/directory HTML report bytes added to telemetry. Linear planning estimates from previous expanded full fixture: dependency DB 199.37 MiB (256 cap), inventory 2.52 MiB (4), receipt 5.34 MiB (8), manifest 35.82 MiB (128); not measured, no claim of admission or native readiness. Runtime increase may need separate scheduling review before enabling all four fixture profiles; no routing changes in draft. Draft untested, not on main. Preserve existing CI; reconcile actual storage and regression results, then advance probe optimisation independently, followed by dense profile if warranted. No native access or cap changes.


### Geo31 - Instrumented scale acceptance (15th December 2026)

Actual dedicated scale 49427001965 job 152141871346 PASS 6/6 in 350.088 s, exact checkout 4d2dc456e58ade48b7a8aed90a4d44e7c8582695. All three profile parity tests and both accounting tests passed. Moderate clean/incremental 1.637331/2.069096 s, larger 19.680010/24.873233 s, expanded 62.829112/81.399617 s. Filesystem-wide sampled consumption (total/additional incremental bytes; total/additional inodes): moderate 23453696/12505088; 3701/1918; larger 222609408/117448704; 25490/12927; expanded 640114688/356421632; 58200/33345. Expanded named coexisting allocated bytes: retained-ready 283676672, packet+candidate 310910976, integrated stage 464658432, final incremental 631373824. Expanded final bundle alone 277196800 allocated regular-file B + 43270144 directory B = 320466944 B; 20508 files, 10514 directories incl root. Largest phase-local sampled incremental consumption was build 161296384 B, renewal 124112896 B; largest baseline-relative total was publication 640114688 B. Filesystem-wide samples may include unrelated writers and miss between-sample peaks, not a quota or native forecast. Expanded dependency main DB 115396608 B, process-lifetime peak RSS 111956 KiB. Corrected full 49427002001 job 152141871731 still active at checkpoint; do not claim cumulative acceptance or advance detached changes before actual full evidence. No native changes.


### Geo31 - Targeted independent reparse optimisation (15th December 2026)

Advanced probe-only implementation e21e4ed04d3baf141023f6d269dd1347d2fc187f after reviewing exact fast/full workflow path filters: the two changed paths are fast-allowlisted, full compatibility is not triggered or cancelled. This is an independent targeted trial while the corrected scratch full baseline 49427002001 job 152141871731 remains active, not cumulative acceptance. Targeted run 49428612598 job 152147529497 active at checkpoint. Same-pass probe reuse only; no semantic checks removed. Dense capacity draft rebased as detached bcfde685ab2e080b25317819e949e4954ca313ef (parent e21e4ed, tree 81396c9c382912bdd2bb9b435e7eb26a876ace9c), not advanced or tested. Require actual full baseline and targeted probe result before advancing dense trial. No CI configuration, resource limits, N100, native or archive changes in this step.

Targeted probe trial accepted: actual run 49428612598 job 152147529497 PASS 44/44 in 4.153 s, exact checkout e21e4ed04d3baf141023f6d269dd1347d2fc187f. Independent reparse tamper suite including single fresh probe calculation assertion passed. End-to-end benefit and cumulative acceptance remain unmeasured. Corrected instrumented full baseline 49427002001 job 152141871731 remains active at this observation; no cancellation. Dense draft remains detached bcfde685ab2e080b25317819e949e4954ca313ef; rebase after baseline evidence. No native changes.


### Geo31 - Corrected cumulative baseline accepted; dense trial activated (15th December 2026)

Actual full compatibility 49427002001 job 152141871731 PASS at exact checkout 4d2dc456e58ade48b7a8aed90a4d44e7c8582695: 403 tests in 699.828 s, 401 passed, 2 existing capability skips, zero failures; corrected independent-reparse tamper test, three profile parity fixtures and both accounting tests passed. Moderate clean/incremental 2.498404/3.089373 s, larger 29.226383/36.483115 s, expanded 92.597137/116.997210 s, retained preparation 46.625858 s for expanded. Expanded incremental build 31.967995 s, renewal 39.274884 s, seal 20.900139 s, publish 20.958073 s. Expanded sampled total 640032768 B/58200 inodes; additional incremental 356335616 B/33345 inodes; named retained-ready 283676672 B, packet+candidate 310919168 B, integrated stage 464658432 B, incremental published coexisting 631398400 B. Final bundle 320483328 allocated B incl directories, dependency DB 115412992 B, process-lifetime RSS 119232 KiB. Total sampled peak differs from dedicated scale by 81920 B (~0.013%), incremental inode delta identical. Reproducible for this fixture, not a native forecast or hard peak. Baseline cumulative gate accepted. Subsequent same-pass probe optimisation e21e4ed targeted 44/44 PASS already verified, cumulative benefit not yet measured.

Advanced dense profile at 01974c6ce9c261e85075517a7ba58a67ca943942 after both baseline and targeted gates, exact expected parent adf2277 and verified Nix McRetro author/committer; supersedes detached bcfde68. Three changed files: catalogue_queries.py, test_catalogue_queries.py, test_catalogue_scale.py. Explicit synthetic-dense scope 14000 sources/225000 refs/14002 presentation files/50000 publication entries; 13321 occurrences/13312 text sources/204032 refs/92160 missing target; all byte ceilings and CI configuration unchanged. New exact global report byte telemetry; previous-profile rejection and full parity retained. Fast 49429529124, scale 49429529122, full 49429529141 queued at same checkout. No result inferred. Preserve active runs; inspect actual logs and reconcile old expanded versus dense sizes and timings before further growth. No native access, archive transfers, native limit or publication changes.


### Geo31 - Main catalogue page budget alignment (15th December 2026)

Dense scale 49429529122 job 152150733528 and full 49429529141 job 152150734188 remain active. Dense configuration fast 49429529124 job 152150733759 PASS 44/44 in 4.102 s, actual checkout 01974c6. No measured dense resource result yet. Main catalogue and resumable-stage creation previously set fixed max_page_count=1048576, implicitly assuming 4096-byte pages and ignoring a changed MAX_DATABASE. Implementation 7f40a20e7c6b918588c11fdeaa9f7149aef6a0ad explicitly selects 4096 for new files, derives floor(MAX_DATABASE/actual page size), checks SQLite accepted cap, retains valid existing geometry, checks actual page count/file size before completion and during read-only reopen, stage resumption and copy publication. Oversized resumed files rejected before opening for writes. Default 4 GiB byte cap unchanged; main-file limit only, not journal/sort/whole scratch quota. New test exercises exact boundary, reduced cap with SQLITE_FULL/no completion marker, read rejection, oversized stage rejection without modification and valid existing 8192-byte stage resume/publication. Targeted fast 49430205796 job 152153050092 started independently on the two existing fast-allowlisted paths; does not cancel or reroute either dense job. Results pending. No native access, archive reads, service changes or increased limits. Preserve active jobs and reconcile actual logs before further growth.


### Geo31 - Main page-budget targeted acceptance and dependency storage telemetry (15th December 2026)

Actual fast run 49430205796 job 152153050092 PASS 45/45 in 4.078 s, exact checkout 7f40a20e7c6b918588c11fdeaa9f7149aef6a0ad. New main catalogue page budget and publication regression passed, including existing 8192-byte stage geometry. Cumulative acceptance remains pending since dense scale 49429529122 job 152150733528 and full 49429529141 job 152150734188 are still active at preceding checkout 01974c6. No cancellation or results inferred.

Prepared detached benchmark-only d17b6f18ca73f453ae107c1b9b27ed40cf727ccb (parent 9856573, tree e8716c59ca68ec595f9d7003a0953facfb84db8e), adds post-verification read-only telemetry outside timed phases. Measures stored canonical reference-event bytes, reconstructs canonical renewal source-start/end and build-end event lengths from sealed rows, sums total and maximum event bytes, counts probe postings and host/path bytes, records page size/count and freelist. Asserts source/ref counts, page/file geometry and current aggregate/per-event budgets; no new trust in receipts, no payload reread, no production code or cap changes. This is a reconstruction of canonical renewal event lengths for these generated fixtures, not a general measurement of arbitrary submitted events or SQLite overhead. Draft untested and not on main. After dense results, rebase/advance only as warranted for cumulative main-page-budget verification and next evidence-led capacity decision. Preserve active CI and native gates.

Dependency telemetry draft superseded by detached a671fedb445e16e4d52f7bfd05141ec0428b21b8 (parent 0191fc1, tree 27c4b064345ebe5bf8823422df83e35e32033ab7). Adds deterministic small SQLite fixture with known canonical events (including Unicode reference, skipped source and build-end), exact event total/max, posting count/key bytes, page geometry and read-only fixity assertions. Not executed or on main. Dense scale 49429529122 and full 49429529141 still active at last check; no further capacity changes pending measured results. Rebase this draft after current CI reconciliation. No production or native changes.


### Geo31 - Dense scale acceptance (15th December 2026)

Actual dedicated scale 49429529122 job 152150733528 PASS 7/7 in 663.446 s, exact checkout 01974c6ce9c261e85075517a7ba58a67ca943942. All four profiles, parity and accounting assertions passed. Dense 13321 occurrences/13312 text sources/204032 references/92160 missing/6912 copied/2304 regenerated retained pages; 26652 published files, 13586 directories including root. Clean 103.016450 s, incremental 132.183797 s, retained prep 52.377025 s. Incremental build 35.797347 s, renewal 46.199447 s, seal 23.208054 s, publish 22.880839 s. Total sampled peak 988712960 B/72533 inodes, incremental baseline delta 557948928 B/44606 inodes, published 349662815 logical B, 447889408 allocated file B + 56475648 directory B = 504365056 B. Dependency main DB 210464768 B (78.40% of 256 MiB), inventory 2647238 B (63.12% of 4 MiB), receipt 5596266 B (66.71% of 8 MiB), manifest 34135466 B (25.43% of 128 MiB), missing HTML 9378333 B (55.90% of 16 MiB), directory HTML 1034577 B (6.17% of 16 MiB). Process lifetime RSS 159508 KiB, not phase-isolated. All these ceilings unchanged. Within same suite expanded clean 62.464936 s/incremental 78.614531 s, total sampled peak 638038016 B, extra incremental 354344960 B, dependency 115396608 B, missing HTML 4995957 B. Dense reference count +81.14%, incremental time +68.14%; not causal or native forecast. Current closest measured byte cap is dependency main DB, with 55.285 MiB remaining. Aggregate dependency input and per-event/posting bytes not yet measured, so no claim of next admissible capacity. Full 49429529141 job 152150734188 active at last observation, no cumulative acceptance yet. Main page-budget change targeted 45/45 already verified but not covered by this checkout. Prepared dependency telemetry a671fed remains detached until full outcome, then rebase against current main and trigger cumulative validation. No cap increases or native changes.


### Geo32 - Dense cumulative acceptance and dependency telemetry trial (15th December 2026)

Actual full compatibility run 49429529141 job 152150734188 completed successfully at exact checkout 01974c6ce9c261e85075517a7ba58a67ca943942: 404 tests in 1000.311 s, 402 passed, 2 existing capability skips (compiler/liblzma development header unavailable and fs-verity unavailable or not permitted), zero failures. Dense clean/incremental/retained preparation 113.672429/146.369635/57.686794 s, incremental build 39.800944 s, renewal 50.221644 s, seal 25.257949 s, publish 25.026574 s. Dense parity fixture 13321 occurrences/204032 references/92160 missing, 6912 copied and 2304 regenerated retained text pages. Dependency main DB 210489344 B, sampled total peak 988708864 B/72533 inodes, extra incremental 557961216 B/44595 inodes, final allocated bundle 504406016 B, process-lifetime RSS 166588 KiB. Versus dedicated scale, dependency allocation differs by 24576 B, sampled total peak by 4096 B; not a hard scratch bound or native forecast. Main page-budget fix 7f40a20 targeted 45/45, not in that full checkout.

Rebase detached a671fedb445e16e4d52f7bfd05141ec0428b21b8 by retaining its exact test_catalogue_scale.py blob on the latest main; intervening changes are documentation only. Reviewed canonical event shapes, ASCII packed JSON, sealed schema and current workflow filters. Instrumentation is post-verification read-only, outside measured phases, including deterministic known-event fixture. The scale and full suites will run on the new test-file change; no CI configuration or ceilings changed. Prior dense runs completed and no active runs returned on the final status check. Do not claim telemetry or cumulative page-budget acceptance before actual logs. Investigate storage attribution, including per-table/index page use where supported and repeated key/identity representation, only after measurement; keep independent semantic verification, sealed schema/version, exact reconstruction parity and native gates intact.


### Geo32 - Isolated probe normalisation diagnostic (15th December 2026)

While scale 49432446503 job 152160756811 and full 49432446525 job 152160756898 are active at e7f7c70, conducted a separate disposable local SQLite 3.46.1 posting-only trial, not a repository regression or N100 measurement. 20,000 artificial reference IDs, eight exact/folded probes per simple ASCII path (five exact, three folded, matching pinned reference_candidates simple no-query path behaviour), 160,000 postings, 4096-byte pages, three repetitions per representation/profile. Compare v1 WITHOUT ROWID composite primary key (mode,host,path,ref_id) against integer key dictionary with UNIQUE(mode,host,path) and WITHOUT ROWID postings(key_id,ref_id); foreign-key checks and integrity checks pass. Repeated targets use stable/absent and eight recovery filenames; unique targets use a different filename for every ID. Repeated profile uses a small in-memory dictionary in the experimental insert path; unique uses database insert-or-ignore and lookup without a dictionary. Timing is illustrative and not a controlled cache comparison. No canonical reference JSON, source tables, sealed publication or full independent reparse included. Full ordered posting digests and 1000 cursor-page result digests identical for both representations in every repetition.

Repeated profile: legacy 8060928 B vs normalised 1622016 B (79.88% less), all repetitions exact same sizes. Build seconds legacy 0.2857/0.2795/0.2893 vs normalised 0.2757/0.2727/0.2886; 1000 page queries 0.0250/0.0259/0.0264 vs 0.0237/0.0256/0.0234 s. Unique: legacy 8888320 B vs normalised 19300352 B (117.14% more), all repetitions same sizes; build 0.3206/0.2852/0.2678 vs 0.9397/0.9207/0.8856 s; queries 0.0068/0.0061/0.0062 vs 0.0066/0.0069/0.0074 s. Repeated ordered posting SHA-256 fc224b0010b8170daba9efaf8dd00b7f774b10fe12cc6273477e41605df90cbf; unique 7596d965caeb0516283094ac690576a7de4376b534e6731cdc0e0e3f57916575. Unique key index alone occupies 9007104 B, demonstrating non-universal benefits. Do not extrapolate to total dependency DB or native corpus. Need actual distinct-key density and allocation before considering a versioned or adaptive representation. No schema changes or limits raised.

Prepared detached test-only extension 795c067abd210ad817b3d268f4709f1adba2e7a7 (parent e7f7c70, tree 4bdd0e4036b6e04aa62e424f28b08934d4a5c903): distinct mode/host/path cardinality and key bytes, repeated source identity column bytes, optional SQLite dbstat per-object pages/payload/unused bytes and unattributed page remainder. Duplicate-key and unchanged fixity checks. dbstat absence does not block baseline telemetry. Detached and untested; do not advance while active full/scale jobs run. Rebase only after actual current logs and determine whether further attribution is warranted. No production, native or N100 changes.


### Geo32 - Instrumented scale acceptance, selective posting representation and near-ceiling draft (15th December 2026)

Actual scale 49432446503 job 152160756811 PASS 8/8 in 614.770 s at exact checkout e7f7c7003f20b8db11d1e7fbda59d5ab6427ca9c. Deterministic storage accounting test passed; all four publication parity profiles passed. Canonical event B / reference event B / probe postings / probe host+path B / dependency main DB B: moderate 840306/637740/9472/333792/1732608; larger 13143547/11540193/205824/7204224/30019584; expanded 48280923/44324407/835584/29239296/115412992; dense 85900483/80757151/1558528/54507264/210489344. All page size 4096, freelist zero. Dense 13312 sources, 204032 refs, source events 5143262 B, build-end 70 B, max event 458 B, 51389 pages. Canonical input 64.00% of 128 MiB; DB 78.41% of 256 MiB; max event 0.175% of 256 KiB. Remaining 48317245 event B, 57946112 DB B. Dense clean/incremental 87.147168/112.748472 s, sampled total 988704768 B/72544 inodes. The raw JSON and probe-key byte totals are logical components, not disjoint SQLite page attribution. Dense fixture's ten distinct simple asset paths imply 80 mode/host/path keys and eight postings per non-fragment reference; distinct-key count still requires actual instrumentation. Not representative of native diversity. Full 49432446525 job 152160756898 still active at last check; cumulative page-budget acceptance pending.

Separate local SQLite 3.46.1 diagnostic, 20,000 refs/160,000 postings, 4096-byte pages, five interleaved repeated-reference fractions 0/25/50/75/100%, ten repeated targets, unique path otherwise. Compare direct composite WITHOUT ROWID, full integer dictionary, and hybrid (dictionary only for keys with >=4 postings, disjoint direct table otherwise). Allocated bytes direct/full/hybrid: 0% 9326592/19587072/9338880; 25% 9273344/14991360/7421952; 50% 8916992/10584064/5455872; 75% 8962048/6193152/3600384; 100% 8847360/1695744/1699840. Hybrid changes vs direct +0.13%/-19.96%/-38.81%/-59.83%/-80.79%. All 15 DBs passed integrity/FK, full ordered digest and 500 deterministic cursor queries per DB; hybrid partition disjoint. Single runs, in-memory counting and key cache are diagnostic only; final DB bytes exclude counting memory/temporary staging. Hybrid lookup 0.0048-0.0086 s/500 vs direct 0.0032-0.0069; no latency gain claimed. Frequency sweep 1/2/3/4/5/8/16/32 postings per key: full dictionary vs direct savings -114.62/-17.80/15.43/31.66/41.70/56.08/65.98/72.19%, full ordered digest parity and integrity/FK; sweep lookup samples do not target generated group keys, so no lookup parity claim for sweep. Four is a conservative experimental threshold for these key lengths, not an adopted production rule. Require bounded classification scratch, actual distribution, version compatibility and independently recomputed semantic parity before any schema change.

Prepared detached 06489536607faf5ef2271c2eafcb208da586bc4d (parent 8b2ed6b, tree d0b466ff086a17e3392c5942aba946e70c83d76d) combining prior detached attribution with an additional near-ceiling profile: 9216 retained text pages, 4608 new, 11 repeats, 13824 sources/223488 refs/101376 missing/1714176 expected postings, 80 expected distinct keys. Retains all four earlier fixtures and parity tests; adds exact posting and distinct-key assertions to existing generated profiles. Same synthetic-dense count limits (98.74% source, 99.33% ref); no raised byte or count limit. Linear planning estimates only: DB 219.88 MiB (36.12 MiB margin), events 89.73 MiB (38.27 MiB margin). Additional runtime must be measured within existing scale timeout; do not weaken validation or assume admission. Detached and untested; preserve current full run, rebase after actual cumulative evidence. No production schema, native, N100 or archive changes.


### Geo32 - Source identity interning diagnostic (15th December 2026)

Full 49432446525 job 152160756898 remains active at last check, so near-ceiling draft 06489536607faf5ef2271c2eafcb208da586bc4d remains detached. Reviewed its fixture arithmetic, current profile ceilings and scope of its exact 80-key/8-posting assertions: valid predictions for the ten simple ASCII asset targets in these generated fixtures, not general resolver invariants. No runtime/admission claim.

Independent disposable SQLite 3.46.1 experiment, 4096-byte pages, 40,000 artificial references in each of three profiles; same canonical ASCII JSON, source identity strings (64 hex chars plus ordinal), source metadata, ordering, status index, unique source/ordinal constraint and foreign keys. Compare existing sources/refs schema without probes against sources with integer primary key and unique original text identity, and refs using integer foreign key; joined projection reconstructs original source identity and all other fields. One run per profile. All six integrity/FK checks passed, ordered reference row digests identical per pair. For 40000 sources x1: text/integer 38764544/32690176 B (15.67% smaller), build 0.3288/0.2930 s. For 4000 x10: 28995584/23019520 B (20.61%), 0.1523/0.1150 s. For 1000 x40: 28110848/22212608 B (20.98%), 0.1397/0.1485 s. Reference table 23470080 to 20533248 B for all profiles; reference unique index 3661824/3592192/3514368 B to 524288/552960/552960 B respectively. Other named object allocations unchanged. Artificial identical repeated target/outcome; no probes or full reconstruction, no query latency or native storage estimate, no causal timing claim. Digests respectively 88cd44cab3ef4782df3f71114ba142a7e5bde03a9fc81394687a11fe2913f746, c7d96fda9ec26a89688fe23a2623aff1eac43bdd537df61057d9a913af581670, e0a9cde25eade153a5070e9a91b58f4ebb4e3724051f3f01e3112164b3f8318e.

Source interning is a promising candidate even for unique sources; do not assume the above percentages apply to the full DB. Current reader pins exact SQLite schema, application/user version, receipt protocol and file digest. Changing physical representation requires explicit versioned read/write contracts, unchanged canonical observation protocol or deliberate separate versioning, independent reparse joined projection that validates each actual identity/ordinal/status/raw event, strict source/FK checks, existing v1 sealed read compatibility and no in-place mutation. Existing tamper tests must remain effective against both representations; additional wrong source-ID mapping and orphan checks required. Probe schema unchanged for an isolated source interning trial. No production schema change, no raised limits, no native/N100 work.


### Geo32 - Cumulative acceptance and near-ceiling activation (15th December 2026)

Full 49432446525 job 152160756898 completed success at exact checkout e7f7c7003f20b8db11d1e7fbda59d5ab6427ca9c; actual logs Ran 406 tests in 1183.317 s, OK skipped=2 (404 pass, no failures). Both main database page-budget regression and exact page-budget geometry/boundary tests passed, as did deterministic dependency storage telemetry. Dense final canonical event bytes 85900483, reference event bytes 80757151, probe postings 1558528, host/path bytes 54507264, DB 210489344 B, 51389 pages x4096, zero freelist; identical to dedicated 49432446503. Dense clean/incremental 144.621196/184.699686 s vs dedicated 87.147168/112.748472 s; not a speed regression claim, differing run/host workloads. Full dense sampled total 988712960 B/72533 inodes, incremental extra 558006272 B/44606 inodes; sampled rather than hard peak. Larger/expanded canonical metrics and DB bytes also identical, moderate DB 1724416 B vs dedicated 1732608 B, same event/probe counts. Cumulative gate cleared.

Activate exact test blob a8b1af8ebfe706570fb5e934d4daa2b4f81c647c from detached 06489536607faf5ef2271c2eafcb208da586bc4d atop current docs-only main 1817588b410fdb3595c132cc9e866d3ae0773812; existing main test blob f6272e31d39cb1cfb1729024a66633bb744541a2 unchanged since accepted checkout. No active runs at preflight. Adds allocation attribution and fifth near-ceiling profile (13824 sources, 223488 references, 101376 missing, expected 1714176 postings/80 distinct keys). Prior four fixtures retained, same existing synthetic-dense limits, no native or production changes. Scale workflow 20-minute timeout unchanged, full workflow no explicit job timeout; additional runtime not yet measured. Do not treat estimates as successful admission. Reconcile exact checkout and actual logs of both new runs before further changes.


### Geo32 - Detached physical storage v2 source interning (15th December 2026)

Near-ceiling scale 49435788561 job 152172261488 and full 49435788417 job 152172261614 remain active at 48b685e. Preserve both; no change to main tests or runtime until actual results.

Detached draft 426b769a5084f0cd8081fab865d62bf7226465c5 (parent 48b685e444738cda42173793033ead79a9a198f3, tree feb816fb99d677369dc49f322ce87f298aa5227d; catalogue_queries.py blob 71684907ee3d564fb78329eb271141e0a152bc3d, test_catalogue_queries.py blob e55af8837889808ef3b1d51d86b46c118e56405e) introduces opt-in physical storage version 2 for new dependency builds/renewals. Event protocol stays 1; default writer stays v1, v1 receipt/schema remain unchanged; v2 receipt explicitly carries storage_version=2 and header user_version=2, trusted exact schema separately validated, unsupported/noncanonical versions rejected. V2 source identity remains unique original text, integer primary key allocated in observation order; refs uses numeric FK, canonical JSON and probe representation unchanged. Reader checks v2 FK integrity and exposes ordered logical reference projection; independent retained reparse compares joined actual source identity, ordinal/status/raw event and independently recomputed probe membership. No migration or mutation of existing seals. Current draft tests v1/v2 renewal and ordered canonical row/probe equality, query pages, independent reparse, independently repinned wrong source mapping/orphan/header rejection and retained file fixity. Review of changed files and Git author/committer completed, but code and tests not executed; detached only. Additional targeted validation needed: reject invalid storage version/receipt and schema mismatch, mixed-version publication/recovery and two-generation integration, exact complete v2 storage/runtime measurements including FK verification cost, and ensure compatibility of all downstream reader paths. No new production limit, default, CI route, native/N100/archive change.


### Geo32 - Detached mixed storage recovery and format rejection tests (15th December 2026)

Near-ceiling scale 49435788561 job 152172261488 and full 49435788417 job 152172261614 still active at 48b685e; do not cancel or advance experimental runtime on main. Extended detached source interning draft 426b769 with child fb15db661237187ef78c7e81659602f8f3cc0140 (tree 93c2944b2d8c7251658511fd3d2e48a7cdfc1b36, test_catalogue_queries.py blob 905d3a64c6b85af0b6ec35b4305efeb652f05016). Only tests changed in child. Preserves existing v1→v1→v1 two-generation fixture, adds v1→v2→v1 and v1→v2→v2 scenarios with clean three-archive parity, independent seals, interrupted receipt recovery, wrong pin and tampered database refusal, idempotent publication, retained fixity and reopened physical version checks. Adds repinned unexpected schema rejection, unsupported/noncanonical receipt version (including bool, float, string and null), missing v2 field/header mismatch, invalid explicit writer version refusal before destination creation. Draft remains detached and unexecuted; assertions are not results. Next review candidate against active run results and execute targeted CI before considering any default change. Still need v2 whole-store scale comparison and measured read/FK verification overhead; current near-ceiling v1 attribution may identify next bottleneck. No production schema/default/limits/workflow/native/N100/archive changes.


### Geo32 - Near-ceiling report refusal and measured page attribution (15th December 2026)

Actual scale 49435788561 job 152172261488 failed at exact checkout 48b685e444738cda42173793033ead79a9a198f3: 9 tests in 673.097 s, one error, remaining eight passed. Near-ceiling retained build refused with ValueError "Missing-reference report limit exceeded", international_pilot.py reference_limit=100000*len(sources) when not extending. Original retained missing count 101376+2304=103680; final count 101376 was not reached. Existing guard correct; no limit increase. Full 49435788417 job 152172261614 in_progress at check; preserve it. Actual dense profile passed: 204032 refs, 13312 sources, 1558528 postings, 80 distinct keys, 2982 B distinct host/path vs 54507264 B repeated; reference source identity column 14052511 B. DB 210464768 B (51383 pages, zero freelist/unattributed). dbstat allocation B: refs 105332736, probes 78778368, sqlite_autoindex_refs_1 18149376, reference_status 4673536, sources 2383872, sqlite_autoindex_sources_1 1142784, sqlite_schema 4096. All four existing profiles had 80 keys and full page attribution. Dense canonical bytes 85900483 unchanged, clean/incremental 103.023399/132.257762 s; sampled total 988708864 B/72533 inodes. Logical key duplication is fixture-specific, not native forecast.

Detached fixture-only correction 722b59eab5fb865ac6a379acb9a39ee4dcec38a3 (parent d36296e, tree 8ddf7b60781ca72c280c269c50da79cef06d754f, test blob 4e5ca531bbf689469290141b9cf3271241805c90): 10 missing pairs plus two stable references per retained page instead of 11 missing pairs; unchanged 223488 refs/13824 sources/1714176 expected postings/80 keys, retained missing 94464 and final 92160. Explicit retained count guard; all other fixtures unchanged. No caps changed. Detached untested.

Separate detached v2 child dc98b0b5d5ec6f052137a9cb642d02b265ab9d82 (parent fb15db6, tree f157b2e506710c9992caf1ce71b3a7868459c991, test scale blob 64d6efe585613646e46a539ae3eb50f5139a2bcb) includes corrected near-ceiling test and paired larger-profile (29824 refs) renewal from identical pinned published corpus, v1 then v2, separate sequential scratch stores, canonical ordered reference and probe digests, independent verification and retained fixity equality. Measures entire database bytes, renewal/open/reference traversal times, not isolated FK-only timing; cache/order effects uncontrolled. No execution yet. Prioritise fixture correction independently of v2 after current full reconciled. No default/schema activation, workflow/limit changes, native/N100/archive changes.


### Geo32 - Cumulative refusal reconciled; fixture-only correction activated (15th December 2026)

Actual full 49435788417 job 152172261614 completed at exact checkout 48b685e444738cda42173793033ead79a9a198f3, 407 tests in 1381.064 s, FAILED(errors=1, skipped=2), 404 pass. Sole error identical retained single-archive missing-report guard; existing skips C compiler/liblzma development header and fs-verity. Four prior scale profiles and storage attribution passed. Dense canonical event 85900483 B, 1558528 postings/80 keys, distinct host/path 2982 B, repeated host/path 54507264 B, repeated source column 14052511 B; refs allocation 105332736 B and probes 78778368 B exactly match dedicated scale. Full DB 210489344 B vs dedicated 210464768 B, both zero freelist/unattributed. Dense full clean/incremental 176.861583/224.419982 s, sampled total 988725248 B/72533 inodes; no causal timing or native claim. Failed near-ceiling never reached final dependency construction.

After both runs completed and active-run preflight zero, activate exact fixture-only correction test blob 4e5ca531bbf689469290141b9cf3271241805c90 from detached 722b59eab5fb865ac6a379acb9a39ee4dcec38a3. Current main test blob a8b1af8ebfe706570fb5e934d4daa2b4f81c647c unchanged. Static check: retained 214272 observations, 94464 missing incl recoverable (94.464% single-archive report limit), final 223488 refs/13824 sources/92160 missing, expected 1714176 postings, 80 keys. Original builder observation count cap is conditional on dependency_sink; fixture uses independent renewal, not sink. No count/byte caps raised. All earlier fixtures retained. No v2 code/benchmark activation: detached dc98b0b remains separate. Reconcile new scale/full actual logs before further runtime changes. No native/N100/archive/publication changes.


### Geo32 - Near-ceiling cumulative acceptance and opt-in storage v2 validation (15th December 2026 AEDT)

Actual corrected dedicated scale 49439402206 job 152184639735: 9/9 in 1009.097 s; cumulative 49439402198 job 152184639880: 407 tests in 1136.153 s, 405 passed, two unchanged capability skips, zero errors. Both exact checkout a33c1f8d9aad2aec388cc870e0458bcaa43f699a. Near-ceiling both: 13824 sources, 223488 refs, 92160 missing, 1714176 postings, 80 distinct keys, 94911005 canonical input B, max event 458 B, source identity column 15392761 B, repeated host/path 59947776 B vs distinct 2982 B. Identical DB 230633472 B (56307 x4096 pages, zero freelist/unattributed), refs 115392512 B, probes 86642688 B, unique refs index 19808256 B, status 5111808 B, sources 2473984 B, source index 1200128 B, schema 4096 B. Catalogue 76320768 B, manifest 34552957 B, inventory 2749126 B, receipt 5810794 B, missing report 9378333 B, directory report 1074513 B. Final incremental allocation 532668416 B, 27676 files/14098 directories incl root, 41774 entries; sampled total dedicated/full 1039708160/1037672448 B, 74581/74418 inodes, extra incremental 590045184/590053376 B, 46654 inodes, RSS 162504/169436 KiB. Dedicated/full clean 110.964769/111.048522 s, incremental 142.812108/143.208432 s, retained 56.211955/55.957001 s, incremental renewal 50.135531/50.314362 s. Sampled filesystem-wide delta not hard peak or quota, no native extrapolation. All preceding fixtures passed; existing ceilings unchanged.

Both runs completed and active-run preflight zero. Advance exact opt-in source interning implementation and tests from detached cf4b9bb40e7f595f64889591db139b0ad874e467: catalogue_queries.py 71684907ee3d564fb78329eb271141e0a152bc3d, test_catalogue_queries.py 905d3a64c6b85af0b6ec35b4305efeb652f05016, test_catalogue_scale.py 04f670cc0061d81c4071ccc8a9dc0fea5dc929a3. Existing v1 default and canonical event protocol 1 unchanged, explicit versioned schema, original identity join, independent reparse and exact probes, wrong mapping/orphan/schema/receipt rejection, mixed-version publication/recovery, paired larger-profile renewal with DB bytes/dbstat, FK scan, verified open and ordered reference digest timing. Five original scale profiles retained. Candidate validation pending, no default or native activation. Sequential v1 then v2 timings uncontrolled, post-renewal filesystem sample not a peak. No limits, workflow, N100, original archive or deployment changes.

### Geo32 - First paired physical storage comparison (15th December 2026 AEDT)

Exact checkout 50c929148de9fcb59305008ec75440a55af69e1a: fast 49444206884 job 152201010922 46/46 in 13.795 s; scale 49444205910 job 152201007620 9/9 in 941.762 s. Full 49444205825 job 152201007544 remains in progress. Paired larger profile 4160 text sources, 29824 refs, 205824 probes, 12288 missing: v1 30003200 B (7325 pages), v2 25161728 B (6143 pages), saving 4841472 B (16.14%). Reference table 15323136 -> 12681216 B, unique reference index 2605056 -> 405504 B, probes unchanged 10346496 B, other objects unchanged. Ordered reference SHA256 58d133ae487bac6427082f12283f5cbc8e5bdb314d2c83d0224558cc148aa159 and probe SHA256 a28ed13cd078e4a95c72ea1324f3ae2ce8f43542d6ed392b97383369721f5176 exactly match across versions, independent semantic verification and retained published fixity pass. Renewal v1/v2 6.046553332/6.172557829 s; verified open 0.018200113/0.111959967 s; ordered reference traversal 0.095474478/0.101001480 s; separate FK pass 0.101465678/0.080941039 s. Post-renewal sampled filesystem delta 30015488/25174016 B and three inodes each, not a peak/quota. Sequential v1 then v2, uncontrolled cache/host; v2 open includes additional FK verification, no causal latency claim. All five existing default-v1 scale profiles passed; near-ceiling still 230633472 B. No extrapolation to native or larger v2 profiles. Default v1 unchanged; full cumulative acceptance pending. Next compare dense/near-ceiling opt-in v2 with same pins after full CI finishes; assess FK overhead without weakening verification. No resource limit or native changes.

### Geo32 - Cumulative v2 acceptance and dense comparison activation (15th December 2026 AEDT)

Actual full 49444205825 job 152201007544, checkout 50c929148de9fcb59305008ec75440a55af69e1a, 408 tests in 1545.759 s, 406 passed, two existing capability skips, zero failures. All five default-v1 scale profiles passed. Paired larger profile reproduces exact 30003200/25161728 B, saving 4841472 B (16.14%), identical per-object allocation and geometry to dedicated run. Within this full pair reference digest c5128a6562ac3d2f2803d0ae012d0144db01b123f1c1e4ff8624b14c09ca8095 and probe digest a28ed13cd078e4a95c72ea1324f3ae2ce8f43542d6ed392b97383369721f5176 match v1/v2; reference digest differs from dedicated pair, so no cross-run reference-digest identity claim (independent corpus generation). Independent semantic results and retained fixity pass. v1/v2 renewal 8.691636872/8.645692906 s, open 0.021873399/0.143113514 s, traversal 0.124859333/0.125316766 s, separate FK 0.146036435/0.124879296 s. Sequential uncontrolled host/cache, extra v2 FK check retained. Near-ceiling v1 DB 230608896 B; no denser v2 result yet. Active-run preflight zero. Activate exact detached dense test blob 606ddd9c59ecf60029e8c3f1f5d73b544f469ee7 from fc195ce, one line enables same paired diagnostic for 204032 refs/13312 sources alongside larger; preserve all existing tests, caps, v1 default and canonical event protocol. Near-ceiling pair deferred for runtime budget, 20-minute scale timeout unchanged, completion unverified. Full permanent handover text review complete through inspected 836-paragraph revision, 632279 text characters; both comment endpoints zero threads/no next page. Earlier recorded historical claims not re-executed. No native readiness or deployment authority.

### Geo32 - Bounded-prefix hybrid probe storage diagnostic (15th December 2026 AEDT)

Isolated disposable local SQLite 3.46.1, 4096-byte pages, 64 MiB main-file page ceiling, 8000 distinct opaque raw BLOB path keys, 71000 postings, 17 synthetic hosts, two modes, equal key counts for frequencies 1/2/3/4/5/8/16/32. Direct baseline uses current composite WITHOUT ROWID probe key, hybrid uses direct rows for rare keys and exclusive integer dictionary plus WITHOUT ROWID postings for repeated keys. Minimal refs(id) table included in both; not full dependency DB. Stream ordered baseline rows with itertools.groupby, buffer at most threshold rows from each group, then stream remainder without global count dictionary; generated fixtures and sampled query expectations held in memory, not a whole-process bound. Scratch baseline plus target coexist; not a production build design, journal/quota measurement or timing comparison. Single build per combination.

| Path bytes | Direct B | Hybrid >=2 B | >=3 B | >=4 B | >=8 B |
|---:|---:|---:|---:|---:|---:|
| 12 | 3534848 | 1998848 | 1982464 | 1998848 | 2109440 |
| 48 | 6496256 | 2596864 | 2588672 | 2641920 | 2969600 |
| 160 | 15859712 | 4509696 | 4497408 | 4698112 | 5709824 |
| 512 | 42123264 | 10215424 | 10190848 | 10752000 | 13549568 |

Threshold three savings 43.92/60.15/71.64/75.81% for these particular distributions; four thresholds across four path lengths, all sixteen hybrid outputs match full ordered logical posting digest, integrity and foreign-key checks, exclusive direct/dictionary membership, 2660 exact keyset queries per output (42,560 comparisons total) with actual samples spanning each frequency, absent host, before/inside/after boundaries and page limits 1/7. Digests by path length: 61d6004d0da8d4afbd49c97739bd0fd490232b6ae9dbc062dd9c120f4448bd50; 94d6b1eadd23c9f7d1f07eb76c00344d0e6d110f4d93a0d8018294074fe1c522; a3be197d1dbb0e048f84e90ebfc3a8bc3275a174ddc46afab834074acc2e96cd; b6c635050ea6e5c5679fc43508b68e036faaecd8a06a3b26a92461ff2752db73. All scratch DBs removed. No native data or full schema, no timing gain, no universal threshold or v3 decision. Earlier frequency-only sweep lookup defect addressed by real group names in this diagnostic. Production candidate would require streaming bounded staging/coexistence preflight, explicit schema version and v1/v2 compatibility, canonical logical probes iterator, exact keyset/impact/independent reparse parity and tamper tests for orphan, duplicate partition and threshold membership. Do not simply copy the diagnostic or assume its savings apply to real archives. Dense paired scale 49448547597 and full 49448547652 active at last inspection; preserve. No default, caps, runtime, workflow or native change.

### Geo32 closure and Geo33 activation (15th December 2026 AEDT)

Full 49448547652 job 152215938944 exact checkout 2771667a5c2db8bb94415b2b2de1fb9cc284322b: 408 tests in 2206.164 s, 406 pass/2 capability skips, zero failures. All five baseline profiles and both pairs passed. Dense 13312 sources/204032 refs/1558528 postings/92160 missing: v1 210464768 B, v2 179326976 B, saved 31137792 B (14.7948%); 51383/43781 pages. refs 105332736 -> 89358336 B; unique refs index 18149376 -> 2985984 B; probes unchanged 78778368 B. Within-pair digests equal, independent semantic report and retained fixity pass. Full v1/v2 renewal 79.075329/79.939685 s, verified open .157464/1.128268 s, traversal 1.074342/1.097449 s, separate FK 1.140322/1.008227 s. Larger repeats 30003200/25161728 B. Full near-ceiling v1 230608896 B. Dedicated 49448547597 job 152215938271 cancelled during near-ceiling at approximately configured 20 min (context canceled in log); four baseline profiles and both paired diagnostics emitted, no whole-suite pass. Dense pair 210489344/179335168 B (14.8008%), renewal 50.106765/50.486000 s; larger same allocation as full. Exact within-run reference/probe digests and semantic parity, not cross-run corpus identity. No controlled causal latency or native extrapolation. No assistant cancellation. Next Geo33: address measured dedicated runtime with bounded workload separation or justified timeout, retain all baseline and paired tests cumulatively; evaluate near-ceiling v2 separately and adaptive probe storage candidate with explicit physical version and v1/v2 compatibility. Hybrid threshold experiment remains diagnostic, no v3 or default choice. Current v1 default, all caps and runtime unchanged. Historical handover text reviewed through 842 paragraphs, comments zero on both endpoints, attachment re-audit not performed. Native readiness remains gated.

## Geo33 - Dedicated scale budget and near-ceiling pair (15th December 2026 AEDT)

Actual dedicated run [49448547597](https://github.com/NixMcRetro/GeoCities/actions/runs/49448547597) checked out `2771667a5c2db8bb94415b2b2de1fb9cc284322b`, entered the near-ceiling fixture about 15.5 minutes after checkout and was cancelled at approximately 20 minutes. Actual full run [49448547652](https://github.com/NixMcRetro/GeoCities/actions/runs/49448547652), same checkout, completed the near-ceiling fixture in approximately 10 minutes and the entire 408-test suite in 2206.164 s (406 passed, two existing skips). These observations are not controlled host timings. Increase the dedicated job timeout to 45 minutes to accommodate the existing workload, the additional opt-in v1/v2 paired renewal at 223,488 references, and hosted variance; reassess against actual logs. Keep all nine dedicated tests, all five baseline profiles, earlier pairs, full cumulative discovery, weekly/manual coverage, and all logical and physical limits. The new pair uses the same pinned published corpus and existing ordered reference/probe digest, semantic verification, fixity, allocation and timing assertions. No runtime schema, default, archive or native change. New CI results pending; do not claim acceptance until actual checkout and logs are inspected.

## Geo33 - Parallel cumulative CI candidate - 15th December 2026 AEDT

User approved removing duplicate scale execution and parallelising independent fixtures. Prior dedicated run [49459939161](https://github.com/NixMcRetro/GeoCities/actions/runs/49459939161), exact checkout `9b4ea7a69a246bb441a7709e7e4afcfcd4ae0475`, nine tests passed in 1127.998 s; near-ceiling paired v1/v2 230,608,896/201,191,424 B (12.76% reduction), larger 30,019,584/25,169,920 B, dense 210,464,768/179,326,976 B. Full compatibility was still repeating near-ceiling in user-provided live output. Candidate keeps exact fast allowlists, pinned oracle and pinned runtime packages for non-scale, weekly/manual full coverage, and all scale tests. Broad compatibility now invokes a reusable scale matrix (near-ceiling, dense, expanded, larger, other) alongside non-scale discovery; standalone scale remains manual only, removing redundant push/PR execution. Disjoint identity partition, discovery-error and required-method guards, new scale methods default to other; per-job timing and selected IDs, fail-fast false for scale. Local full discovery unchanged. No test assertions, runtime code, resource limits or storage defaults changed. First cumulative sharded CI and elapsed/runtime comparison pending; no speedup or acceptance claim yet. More runner setup and concurrency may increase aggregate billed minutes; hosted queue/variance not controlled.

## Geo34 - Parallel cumulative CI acceptance - 15th December 2026 AEDT

Original [49459939234](https://github.com/NixMcRetro/GeoCities/actions/runs/49459939234) exact checkout `9b4ea7a69a246bb441a7709e7e4afcfcd4ae0475`: 408 tests in 2436.678 s, 406 passed, two existing capability skips, zero failures. Parallel [49463551759](https://github.com/NixMcRetro/GeoCities/actions/runs/49463551759) exact PR merge checkout `dc990f31f111c848b579ff859ce1aa5e8216eac0`, identical tree to `ea90270bf7fd2fb126fb0d0b3dd1421b8d1adc0d`: all six jobs passed, identical 408 distinct test IDs to original log, no duplicates or omissions, same two skips. Workflow elapsed 2464 to 794 s (67.78% lower, 3.10x); summed job elapsed 2461 to 2012 s (18.24% lower). Not controlled host timings or billed minutes. Main fast-forwarded nonforce to the human-attributed candidate after active workflows completed; [PR #2](https://github.com/NixMcRetro/GeoCities/pull/2) reported merged. Independent [main cumulative validation](https://github.com/NixMcRetro/GeoCities/actions/runs/49465686676) must reconcile before further advancement. Main fast catalogue 46/46 and reconstruction 13/13 verified at exact checkout; no default or budget changes.

Actual PR test durations (seconds): non-scale 128.506; larger 77.156; other 78.762; expanded 194.039; near-ceiling 627.803; dense 759.507. Paired v1/v2 allocations identical across original and sharded runs: larger 30,019,584/25,169,920 B; dense 210,464,768/179,326,976 B; near-ceiling 230,633,472/201,207,808 B. Within-pair semantic and ordered digest checks passed; no cross-run digest identity asserted. All scale and non-scale assertions retained.

CI structure review: four workflow definitions, five-shard reusable scale matrix, local unittest discovery unchanged, narrow fast routing and read-only workflow permissions. Remaining maintenance candidates: automatic cross-job identity reconciliation, explicit non-scale timeout supported by measurements, reviewed immutable action and image pins with renewal procedure, and monitoring exact fast allowlists as dependencies evolve. Existing fast runs overlap cumulative discovery on workflow changes intentionally for immediate feedback. Avoid architecture churn, blanket timeout reductions, or removal of capability checks. These are proposed follow-ups, not implemented changes.

## Geo35 - Adaptive storage first comparative evidence - 15th December 2026 AEDT

Independent Geo34 main [49465686676](https://github.com/NixMcRetro/GeoCities/actions/runs/49465686676), exact checkout `ea90270bf7fd2fb126fb0d0b3dd1421b8d1adc0d`: 408 distinct test identities, 406 passed, two established capability skips; all six jobs successful, 475 s workflow elapsed. Targeted adaptive [49466847700](https://github.com/NixMcRetro/GeoCities/actions/runs/49466847700), exact checkout `033c4cd0662e2254ad1f5d58cebd8ea36db17ee7`: 47/47 in 5.972 s, no skips or failures. Adaptive v3 remains opt-in; v1 default and canonical protocol 1 unchanged.

First three-layout [larger fixture](https://github.com/NixMcRetro/GeoCities/actions/runs/49467570561/job/152279641221), exact checkout `d75196dd9a49fb8c00390070412390df3ecbd735`, 1/1 in 155.901 s. Same pinned synthetic corpus, 4160 sources, 29824 references, 205824 probes and 12288 missing references. All versions passed independent semantic reparse, identical ordered reference/probe digests, foreign-key integrity and retained publication fixity.

| Metric | v1 | v2 | v3 |
| --- | ---: | ---: | ---: |
| SQLite bytes | 30,003,200 | 25,161,728 | 16,928,768 |
| Pages (4096 B) | 7,325 | 6,143 | 4,133 |
| Renewal (s) | 12.825773 | 12.821672 | 13.400449 |
| Verified open (s) | 0.023130 | 0.142897 | 0.133433 |
| Reference traversal (s) | 0.155475 | 0.156388 | 0.156197 |
| Probe traversal (s) | 0.732660 | 0.740300 | 0.757634 |
| Foreign-key check (s) | 0.148354 | 0.124016 | 0.121522 |
| Sampled renewal consumption (B) | 33,554,432 | 28,712,960 | 20,480,000 |
| Sampled inode consumption | 5 | 5 | 5 |

V3 reduced SQLite allocation by 43.58% versus v1 and 32.72% versus v2. V3 partition: zero direct postings, 80 dictionary keys, 205824 shared postings. Sequential ascending versions, uncontrolled host/cache effects; 250 ms filesystem-wide free-space samples plus start/end are not hard peaks or isolated quotas. SQLite page allocation is not separately measured physical filesystem allocation. No inference of representative native distribution, savings, or capacity from this repeated-target workload.

Cumulative [49467570561](https://github.com/NixMcRetro/GeoCities/actions/runs/49467570561) was still active at this evidence checkpoint. Completed non-scale 400 tests (398 passed, same two skips), other 5/5, larger 1/1, expanded 1/1 (194.993 s, 10240 sources, 112640 refs, 115396608 DB bytes, zero unattributed/freelist pages). Non-scale selected identities differ from Geo34 only by the added adaptive online partition test. Dense and near-ceiling reconciliation outstanding at this checkpoint; do not infer cumulative success.

Next test-only candidate `f9f8d20a4d3f9b9511061776956456b6be3519c7` adds matched 256-source/2048-reference sparse, mixed and dense missing-target profiles, fixed-width ASCII paths, expected 16384 postings per profile. Reuses three-layout renewal/verification, adds physical database block allocation and post-reopen fixity. Candidate not yet executed at this checkpoint. No new workflow, default, runtime implementation, canonical protocol or capacity changes. No native or deployment acceptance.

## Geo36 - Cumulative capacity acceptance - 15th December 2026 AEDT

[Geo35 cumulative run 49467570561](https://github.com/NixMcRetro/GeoCities/actions/runs/49467570561) completed successfully on exact checkout `d75196dd9a49fb8c00390070412390df3ecbd735`. All six actual checkout and partition logs reconciled against [Geo34 independent main](https://github.com/NixMcRetro/GeoCities/actions/runs/49465686676): 409 selected identities, 409 distinct, no omissions or overlaps, exactly one addition (`test_catalogue_queries.CatalogueQueriesTest.test_adaptive_probe_online_partition`), zero removals. 407 passed, two unchanged capability skips (C/liblzma development header availability and fs-verity), zero failures. Workflow elapsed 837 s; test durations: non-scale 131.530 s, other 147.510 s, larger 155.901 s, expanded 194.993 s, dense 438.074 s, near-ceiling 813.634 s. These results supersede the preceding in-progress checkpoint.

[Near-ceiling job](https://github.com/NixMcRetro/GeoCities/actions/runs/49467570561/job/152279641126): 13,824 sources, 223,488 references, 1,714,176 probes, 92,160 missing references; existing ceilings 14,000 sources and 225,000 references unchanged. V1 dependency SQLite allocation 230,633,472 B, v2 201,207,808 B; identical ordered reference/probe digests and independent semantic verification. Sampled whole-fixture consumption 1,039,671,296 B / 74,585 inodes (filesystem-wide, not hard peaks). Dense job also passed: 204,032 references, 1,558,528 probes, v1/v2 210,464,768/179,326,976 B. No near-ceiling v3 result asserted. Matched sparse/mixed/dense distribution candidate is staged for cumulative execution; 410 expected distinct identities, not yet accepted. V1 remains default, all caps and the four existing workflow definitions unchanged.

Near-ceiling paired renewal v1/v2: 87.634075/87.585798 s; verified open 0.172417/1.248301 s; reference traversal 1.160435/1.176101 s; probe traversal 6.120446/6.031520 s; foreign-key check 1.219762/1.093240 s; sampled renewal consumption 242,401,280/212,979,712 B, five inodes each. Zero freelist or unattributed page bytes in baseline v1. Sequential host/cache effects uncontrolled. These are synthetic measurements, not native capacity forecasts. Candidate adds measured physical database blocks and post-open fixity, without changing the default or third-posting promotion threshold.

## Geo36 - Corrected cumulative and native synthetic acceptance - 15th December 2026 AEDT

Initial distribution run [49476351175](https://github.com/NixMcRetro/GeoCities/actions/runs/49476351175) failed one new test (three subtests): source-directory protection correctly refused overlapping synthetic archive and reconstruction directories. All existing tests passed or retained their two capability skips. Fixture-only correction `746575d8b7fcfca26adb384cc02472356d6dcdd3` separated source directories without weakening protection. [Corrected cumulative run 49478881005](https://github.com/NixMcRetro/GeoCities/actions/runs/49478881005) passed all six partitions at that exact checkout: 410 distinct test identities, 408 passed, two existing capability skips, no failures, omissions or duplicates. Relative to the initial distribution run no identities changed. Non-scale 235.143 s, other 98.682 s, larger 88.221 s, expanded 194.383 s, dense 604.021 s, near-ceiling 472.414 s.

Operator-reported native synthetic runs on the same pinned source tree, Ubuntu 26.04.1 LTS x86-64, Python 3.14.4 and SQLite 3.46.1, passed four selected methods. All 16 paired measurements matched corrected hosted logical and physical database allocation, per-object allocated bytes and ordered probe digests. Within each run the reference digests matched across versions; independently generated archive identities differ between runs. Native evidence is operator-supplied; no independent remote log reopening. Not full native suite, original archive ingestion, representative native distribution, or production acceptance.

| Synthetic profile | Sources | References | Probes | V1 bytes | V2 bytes | V3 bytes | Native test seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sparse | 256 | 2048 | 16384 | 2211840 | 1974272 | 1986560 | 12.192 (all three distributions) |
| Mixed | 256 | 2048 | 16384 | 2199552 | 1961984 | 1609728 | included above |
| Dense distribution | 256 | 2048 | 16384 | 2236416 | 1998848 | 1196032 | included above |
| Larger | 4160 | 29824 | 205824 | 30003200 | 25161728 | 16928768 | 185.418 |
| Dense capacity | 13312 | 204032 | 1558528 | 210489344 | 179335168 | not tested | 808.983 |
| Near-ceiling | 13824 | 223488 | 1714176 | 230633472 | 201207808 | not tested | 863.743 |

Native near-ceiling V1/V2 renewal 93.633/94.032 s, verified open 0.137/0.901 s, ordered probe traversal 9.825/9.610 s. Process lifetime peak RSS 161432 KiB; whole-fixture sampled consumption 1039695872 B and 74581 inodes; sampled renewal consumption 242401280/212975616 B. V1 zero freelist/unattributed bytes. Sequential versions, uncontrolled host/cache effects and filesystem-wide sampled deltas, not hard resource bounds. V1 default, third-posting promotion threshold, canonical protocol 1, four workflows and existing caps unchanged. Next evaluate paired dbstat payload/unused/freelist attribution and V3 at existing dense/near-ceiling profiles, with no source-preservation or independent verification relaxation. No native archive ingestion or deployment authority.

## Geo36 - Higher-capacity adaptive storage acceptance - 15th December 2026 AEDT

[Cumulative run 49533613543](https://github.com/NixMcRetro/GeoCities/actions/runs/49533613543) passed all six partitions at exact checkout `ed9ea60e94165976607ad126cab8b8d17ed5d79f`: 410 distinct test identities, 408 passed, two established capability skips, zero failures, no omitted, added or duplicated partition identities against the prior accepted run. Non-scale 132.090 s, other 98.882 s, larger 88.047 s, expanded 177.372 s, dense 484.727 s, near-ceiling 537.224 s. All 18 paired storage measurements passed; no new production code, workflow, default, threshold, protocol or ceiling changes.

| Profile | References | V1 bytes | V2 bytes | V3 bytes | V3 saving vs V2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dense capacity | 204032 | 210489344 | 179335168 | 117448704 | 34.51% |
| Near-ceiling | 223488 | 230608896 | 201191424 | 133017600 | 33.89% |

[Dense job](https://github.com/NixMcRetro/GeoCities/actions/runs/49533613543/job/152504050846): 13312 sources, 1558528 probes. [Near-ceiling job](https://github.com/NixMcRetro/GeoCities/actions/runs/49533613543/job/152504050760): 13824 sources, 1714176 probes. Each V3 has 80 shared keys and zero direct postings. Ordered reference/probe parity, independent semantic verification, FK and retained tree fixity passed within each matched run. Near-ceiling V1/V2 allocations differ from preceding run by 24576/16384 B respectively, in index allocation; no cross-run reference identity or exact allocation equality claim. V3 reductions against contemporaneous V1 44.20%/42.32%. Dense V1/V2/V3 renewal seconds 46.482/46.769/49.856; near-ceiling 52.165/52.347/56.086. Dense sampled renewal consumption 221818880/190664704/128745472 B; near-ceiling 242376704/212959232/144785408 B, five inodes each. Sequential uncontrolled cache/host, not hard peaks.

Expanded page accounting: all 18 comparisons have zero freelist and residual other-page bytes. Dense payload bytes 187377671/159688608/103534051, unused bytes 14935240/11580535/6029369. Near-ceiling payload 206495733/176165082/114395421, unused 15140968/16155804/9950802. Larger payload 26500082/22462919/15048010, unused 2371829/1584564/790066. Sparse V3 12288 B penalty is three additional empty B-tree pages, not a reason to complicate the format. Savings primarily reflect encoded payload reduction. V3 remains opt-in; native higher-capacity V3 replay outstanding, no extrapolation to original archives, no increase in limits or default/threshold changes. Existing four workflows preserved.

## Geo36 - Native adaptive capacity acceptance - 15th December 2026 AEDT

Operator-supplied native logs for exact tested tree `157b88d38729f6a3064b9dfacb341a95417b30be` (commit `ed9ea60e94165976607ad126cab8b8d17ed5d79f`) report both dense and near-ceiling V1/V2/V3 comparisons passed in 913.278 and 996.680 s. Dense logical allocations 210489344/179335168/117448704 B exactly match hosted; near-ceiling 230633472/201207808/133033984 B differ from contemporaneous hosted by 24576/16384/16384 B respectively, consistent with index allocation variation. Physical allocations each logical size plus 4096 B. V3 saves 34.51%/33.88% versus matched native V2. All three versions preserve within-run reference and probe digests, independent semantic verification, FK checks and retained tree fixity; probe digests also match hosted. Each V3 has 80 dictionary keys, zero direct postings and 1558528/1714176 shared postings. All six paired results have zero freelist and residual other-page bytes. Native renewal seconds dense 86.581/86.612/96.498, near-ceiling 93.851/95.129/104.824. Sampled renewal bytes dense 221818880/190668800/128778240, near-ceiling 242401280/212975616/144801792, five inodes each. Baseline profile process lifetime peak RSS 158720/161452 KiB and sampled whole-fixture consumption 988782592/1039695872 B, 72533/74581 inodes; these baseline telemetry intervals precede the paired renewals, not a bound for the entire experiment. Sequential host/cache effects uncontrolled. Operator logs not independently reopened remotely.

Across native runs 22 successful layout measurements, covering all 18 profile/version combinations, including four repeated V1/V2 comparisons. Native selected methods only, not full native suite, representative archived distributions, original ingestion or production acceptance. All existing synthetic capacities qualified for opt-in V3; V1 default, third-posting threshold, canonical protocol, existing caps and four workflows unchanged. Next assess representative reference distributions under separate preservation safeguards and review actual limiting components before proposing any capacity increase or default change.

## Geo37 closure and Geo38 activation - 16th December 2026 AEDT

The operator-supplied, pin-verified historical metadata diagnostics classified 550757 not-captured reference occurrences into 3669327 conservative exact/folded postings and 1388668 distinct mode/host/path keys. Retained evidence fixity passed. Scope is missing-only metadata-derived observations using recorded source charset, not a complete independent dependency reparse. No historical target strings, paths, payloads or private database uploaded. Multiplicity groups 1/2/3+ comprise 994214/226984/167470 keys and 994214/453968/2221145 postings. The 3+ group represents 12.06% of distinct keys and 60.53% of postings. Gross repeated host/path bytes removed by sharing at 3+ total 104028066 of 182782853 weighted bytes (56.91%); sharing at 2+ could remove another 10583883 bytes but adds 226984 dictionary entries before SQLite overhead. These are logical key-byte estimates, not physical database savings. The private handover records the reported bounded synthetic threshold sensitivity experiment and its limitations; it has not been independently repeated at closure. Retain third-posting promotion, opt-in V3, V1 default, current schemas and all existing count/byte limits. Do not add a storage version or repeat benchmarks without a specific unresolved question.

Geo38 priority: design a bounded representative complete dependency reparse, initially read-only source review and a documented sampling/coverage and resource plan. Distinguish historical metadata from independent parser-complete coverage; preserve source-member identity, raw bytes, all occurrences, fixity and publication recovery. Existing full historical reconstruction exceeds the synthetic source/reference ceilings; do not raise caps or bypass safeguards to force it through. Use separately authorised native derived-payload access only after exact independent pins, approved scope, preflight, expected stop conditions, and output verification are established. No original archive re-extraction, downloads, live fallback, archived code execution, service/network/host changes or public deployment. Latest accepted cumulative runtime/test commit remains `ed9ea60e94165976607ad126cab8b8d17ed5d79f` ([run 49533613543](https://github.com/NixMcRetro/GeoCities/actions/runs/49533613543)); 410 distinct test identities, 408 passed and two established capability skips. All 18 synthetic profile/version combinations qualified in selected native runs. Four existing workflows retained. Documentation-only closure, no new runtime acceptance claim.

## Geo38 - Bounded representative dependency observation fixture - 16th December 2026 AEDT

Prepared a synthetic-only representative observation prototype under tests/representative_dependency_trial.py and its targeted regression. The diagnostic selects disjoint deterministic cohorts (up to 192 stratified and 64 challenge sources) from the full verified catalogue metadata, retaining full lookup context. Missing-reference density is a selection hint, not total reference density; this is not a probability sample or collection-wide coverage estimate. Only selected synthetic payloads are read, with identity, size, hash, charset, base URL, role, ordinal, canonical outcome and exact/folded probe membership checked or recorded. Limits: 256 selected sources, 100,000 metadata frame sources, 20,000 observed references, 32 MiB payload and observation bytes each, existing per-event/reference limits. The synthetic regression compares a subset with the original full-build observations, verifies cross-archive and source-affine resolution, conflicts, repeated references, unselected targets, and fresh-pass parity; exercises fixity, duplicate membership and budget refusal. Malformed or otherwise unclassified nonterminal observations stop acceptance rather than being silently treated as absent. Private stream only, no production dependency store, presentation publication, native path adapter or native authority. The test candidate is unexecuted at preparation; no new test pass or capacity measurement claimed. Existing full-suite workflow routing remains unchanged. V1 default, opt-in V3, third-posting threshold and all existing limits unchanged. Native derived-payload access still requires separately scoped preservation approval, independently retained input pins, a quiescent filesystem preflight, bounded private scratch, and a verified receipt. Physical V3 sizing remains unmeasured on historical data.

## Geo38 - Representative fixture acceptance and historical metadata selection gate - 16th December 2026 AEDT

Cumulative [run 49549958689](https://github.com/NixMcRetro/GeoCities/actions/runs/49549958689) completed successfully at exact commit `7e311fcc9c169fefcdd5138a9585fb2c3206f03a`. All six actual job logs inspected; 411 distinct selected test identities, 409 passed, two established capability skips, no failures, duplicates or omissions. Compared actual previous run 49533613543 partition identities: exactly one addition (test_full_lookup_context_and_fresh_reparse), no removals. Non-scale 401 tests in 163.548 s; other six in 136.272 s; larger 88.656 s, expanded 344.468 s, dense 489.674 s, near-ceiling 761.159 s. Separate toolchain check excluded from cumulative count. The synthetic subset and full-catalogue lookup regression is accepted, not historical payload or physical V3 storage acceptance.

Next gate: a separately scoped, operator-approved metadata-only selection and preflight, not a payload reparse. Independently verify the entire legacy catalogue projection against the previously retained manifest pin, check historical count anchors and pre/post fixity, and retain full lookup membership. Recompute the deterministic selection on a fresh verified metadata connection. Privately bind a canonical digest of the frame (stable occurrence identity, payload hash, source size/type, encoding, skip status, stratum and historical missing/conflict counts), ordered selected identities and cohort membership, count/byte budgets, and input pins. Report aggregate frame, selected and excluded counts, cohort-specific strata and missing/conflict/encoding/skip counts, selected total logical payload bytes (including repeated occurrences), largest selected payload, and budget fit. Do not disclose historical URLs or identities publicly. If the proposed 256-source selection exceeds 32 MiB of payload bytes or misses required coverage, stop and review a smaller deterministic selection before reading any payload; do not quietly drop cases or raise limits. Historical malformed references remain an explicit review risk. A separate derived-payload authorisation, canonical-path/fixity checks, fresh independent reparse, and private bounded output acceptance remain required. Existing synthetic prototype does not yet provide a native adapter or physical allocation forecast. No changes to production parser, storage, limits, promotion threshold, workflows, or publication safeguards.

## Geo38 - Native metadata selection accepted - 16th December 2026 AEDT

Operator-supplied Mac-to-N100 launcher output reports exact accepted repository tree and transferred code digest verification, GEO38_SELECTION_PASS in 34.091 s, fresh selection parity, retained metadata fixity and no required category coverage gaps. This is metadata-only acceptance; remote files were not independently reopened by ChatGPT. Frame 31,019 text sources (30,959 HTML, 60 CSS), three archives, 26 hosts, 18 recorded charsets, 197 strata, 360,939,040 logical payload bytes, 604,346 historical missing occurrences, 483 conflicts and 16 malformed occurrences. Selected 192 representative plus 64 challenge sources, 247 HTML and nine CSS, 30,763 excluded. Selected 10,066,868 logical bytes (9.60 MiB, 30.0% of 32 MiB cap), all archives/hosts/charsets, four confidence categories, three density and size bands, 192 of 197 strata, zero skipped sources. Not a probability sample or full collection coverage. Representative/challenge missing counts 7,348/34,090, combined 41,438; conflict counts 7/90, malformed 0/2. Challenge is deliberately concentrated in one archive/host and cp1252 heuristic HTML. Counts reconcile to retained frame. Historical missing occurrences alone exceed 20,000 observation limit for the combined selection and challenge cohort if historical parity holds; resolved and local-fragment observations add further work. Do not raise caps or silently truncate; preserve accepted selection and plan deterministic whole-source sub-batches with independent limits, review strict malformed refusal and unknown full observation counts before separately authorised payload access. No original archive, payload, or service access authorised; no physical V3 allocation or native reparse result. V1 default, V3 opt-in, threshold three and existing workflows/caps unchanged.

## Geo39A - Native metadata-only batch proposal accepted - 16th December 2026 AEDT

Operator-reported native launcher completed with matching fresh plans and two packet fixity checks. Fifteen deterministic whole-source batches reconcile all 256 selected sources, 41,438 historical missing occurrences, 97 conflicts, two malformed occurrences, and 10,066,868 logical payload bytes. Six representative batches (192 sources) and nine challenge batches (64 sources); 14 candidates, one isolated malformed-risk singleton (batch 14, 262 historical missing occurrences, one conflict, two malformed occurrences). Maximum candidate historical missing count 4,983; maximum candidate logical payload 1,242,401 B. Planning targets 5,000 historical missing occurrences, 32 sources and 4 MiB per candidate; existing hard 20,000 total references and 32 MiB payload/event limits unchanged. Missing-only headroom is not a guarantee of complete observation fit. No source omitted; no historical payload read or independent native reparse acceptance. Retain rejected streams as private evidence, subdivide only at whole-source boundaries under approved scope, and require review for a singleton exceeding hard limits or strict malformed refusal. A private reader prototype passed two fresh invented-fixture reads and 16 negative cases; native full-catalogue integration, packet/plan binding and two-pass canonical observation verification remain outstanding. Separate explicit preservation approval is required before historical derived-payload access. No physical historical V3 sizing claim, capacity/default/threshold change, or workflow change. V1 remains default, V3 opt-in, third-posting promotion retained.

## Geo39B - Native synthetic full-catalogue integration accepted - 16th December 2026 AEDT

Operator-reported N100 synthetic qualification completed successfully using exact accepted runtime/test tree efb791ac52328072b6286f9e30f7ada28bbb4880. Initial launcher stopped because its checksum-record parser incorrectly consumed the first line of build summary stdout; corrected resume verified retained code and fixture pins, reused the invented fixture without rebuilding or downloading again, and completed two fresh observation processes with exact stream, receipt and strict refusal parity. Nine synthetic batches, eight candidates covering 255 sources and one malformed-review source; 325 accepted observations, 1,064 probe postings, 341,296 event bytes and 12,808 logical payload bytes. Outcomes: 191 local fragments, 67 exact, 64 not-captured, one same-source exact, one conflict, one unsupported URL. Three capacity and three pin refusals plus one malformed refusal; standalone reader also passed 16 negative cases. No historical payloads accessed or actual historical batches processed. Operator output, not independently reopened remote evidence. This qualifies the bounded synthetic reader/packet/plan/parser integration, not historical parser completeness or physical V3 capacity. Next prepare historical batch 1 only (32 sources, 541,605 logical payload bytes, 704 historical missing occurrences) with independently pinned retained metadata, full catalogue context, fresh read/verification processes and explicit separate preservation approval before historical derived-payload access. No original archives, reimport, publication, service changes, capacity increases, default/threshold or workflow changes. V1 remains default, V3 opt-in, third-posting promotion retained.

## Geo39C - Historical batch 1 accepted - 16th December 2026 AEDT

Operator-reported N100 execution of explicitly approved read-only derived-payload batch 1 completed with exact fresh-process stream and receipt parity, metadata fixity, and per-source historical missing-audit parity. All 32 selected sources, 541,605 logical payload bytes, 1,182 complete references, 7,936 probe postings, and 1,211,756 canonical event bytes per pass. Outcomes: 368 exact, 22 local fragments, 627 not captured, seven same-source directory index, 79 same-source exact, one same-source unique case, one unique case, and 77 unsupported URLs. The 627 not-captured and 77 terminal unsupported references reconcile all 704 historical missing occurrences; no malformed or conflict outcome. Indexed 1,083, local fragment 22, terminal unsupported/unclassified 77. Reference, payload and event caps consumed 5.91%, 1.61% and 3.61% respectively; no capacity increase justified by this batch. Native operator evidence, not independently reopened remote evidence. Shared accepted parser/resolver parity is not independent browser completeness or proof of physical V3 storage capacity. Only batch 1 accepted; remaining 224 sources across 14 batches not yet reparsed or approved. Next propose representative batches 2-6 only under separately explicit preservation approval, preserving whole-source boundaries, independent metadata and stream verification, exact historical audit and current per-batch limits; no automatic progression to challenge batches or malformed review. Original archives, reimport, archived-code execution, live fallback, host/service changes, deployment, capacity, workflow, default and threshold changes remain excluded. V1 remains default, V3 opt-in, third-posting promotion retained.

## Geo39D - Representative historical cohort accepted - 16th December 2026 AEDT

Operator-reported N100 sequential execution completed batches 2-6 with two fresh processes per batch, exact stream and receipt parity, metadata fixity, and per-source historical missing-audit parity. Together with accepted batch 1, all 192 representative sources are accepted: 4,472,237 logical payload bytes, 9,383 complete observations, 65,044 probe postings and 10,113,799 canonical event bytes (one pass per batch). Indexed 9,007, local fragments 65, terminal unsupported URLs 311. Historical missing audit: 7,030 not captured, 311 unsupported URLs and seven conflicting candidates reconcile all 7,348 missing occurrences; no malformed outcomes. Batch 6 contains 4,720 observations and 5,037,218 event bytes, the maximum observed reference and event usage (23.6% and 15.0% of unchanged limits); maximum payload 1,242,401 bytes in batch 3 (3.7%). No capacity increase justified. Native operator evidence, not independently reopened remote evidence; shared parser/resolver parity does not prove independent browser completeness or physical V3 capacity. Representative cohort complete, 75% of selected sample accepted. Next propose separately approved challenge candidates 7-13 and 15 only (63 sources, 5,523,798 logical bytes, 33,828 historical missing occurrences, 89 conflicts), sequential whole-source batches, two fresh processes each, unchanged per-pass limits, stop on first failure. Malformed-review batch 14 remains separately gated, and no previous batch is to be repeated. No original archive reads, reimport, archived-code execution, live fallback, deployment, host/service, workflow, capacity/default/threshold changes. V1 remains default, V3 opt-in, third-posting promotion retained.

## Geo39E - Challenge candidates accepted and Geo40 handover - 16th December 2026 AEDT

Operator-reported sequential N100 execution completed challenge batches 7-13 and 15, two independent processes per batch, with exact stream and receipt parity, metadata fixity, and historical missing-audit parity. The 63 additional sources yielded 36,842 references, 238,307 probe postings, 37,707,218 canonical event bytes and 5,523,798 logical payload bytes per combined single pass. All 33,828 historical missing occurrences reconcile to 31,452 not captured, 2,287 unsupported URLs, and 89 conflicts. Combined accepted representative and challenge candidates: 255 of 256 sources (14 batches), 46,225 references, 303,351 postings, 47,821,017 event bytes, 9,996,035 logical payload bytes, and exact parity for 41,176 historical missing occurrences including 96 conflicts. No accepted malformed outcomes. Highest measured per-pass reference and event usage in batch 12: 5,364 references (26.82%) and 5,517,025 event bytes (16.44%); largest payload in batch 3: 1,242,401 bytes (3.70%). No capacity increase justified. Batch 14 remains an unaccessed, separately gated malformed-review singleton (70,833 logical bytes, 262 historical missing occurrences, one conflict and two recorded malformed occurrences). Geo40 begins with read-only review and a proposed separately approved, bounded adjudication of this singleton; a reproducible strict refusal is evidence, not successful complete reparse. Preserve partial evidence and do not weaken the resolver or silently discard the source. Plan physical V3 storage measurement only from qualified evidence, distinguishing logical stream volume from physical database size and retaining coverage limitations. No independent browser parser completeness claim; native operator evidence was not independently reopened in chat. No repetition of accepted batches, original archive access, reimport, archived-code execution, live fallback, deployment, host/service, capacity, workflow, default or threshold changes. V1 remains default, V3 opt-in, third-posting promotion retained.

## Geo40C - Malformed-source adjudication - 16th December 2026 AEDT

Operator-reported native diagnostic of the separately approved malformed-review singleton completed with two fresh processes and exact diagnostic parity, metadata fixity, historical prefix parity and first historical malformed match. Strict resolver unclassified-reference refusal at ordinal 120; 119 preceding references (90 indexed, 29 terminal unsupported), 720 postings, 126,789 partial canonical event bytes, 70,833 logical payload bytes. Prefix outcomes 15 exact, 74 not captured, 29 unsupported URLs and one conflict reconcile 104 historical missing occurrences. The second recorded malformed occurrence and remaining historical audit are not verified; no complete source reparse accepted. All 15 selected batches now have a disposition, but only 14 batches and 255 of 256 sources are complete accepted observations. Preserve partial evidence separately; do not add it to qualified complete streams or repeat the diagnostic. Native operator output, not independently reopened remote evidence. Next qualify a bounded adapter from retained accepted observation streams to matched disposable V1/V2/V3 storage measurements with separate approval before native historical evidence access; measure actual main-file and allocated bytes, per-object pages/indexes, probe multiplicity, journals/WAL/temp peak, RSS and semantic parity, separately by cohort and combined. No physical historical sizing or capacity increase established. V1 default, V3 opt-in, third-posting promotion, existing limits and four workflows unchanged.

## Geo40D-F - Physical capacity study and closeout - 16th December 2026 AEDT

Native synthetic qualification passed: nine diagnostic layouts and three full-coverage production-writer comparisons, exact semantic projections and matching main-file sizes, fixture fixity and 29 negative checks. The combined sparse invented fixture (eight text sources, 543 references, 4,248 postings) used 577,536/512,000/520,192 main-file bytes for V1/V2/V3; V3 was 1.60% larger than V2. This establishes the diagnostic method, not a universal V3 advantage.

Separately approved native historical measurement passed: all 14 accepted batches and both retained passes/receipts verified, metadata and evidence fixity preserved, batch 14 excluded, nine matched diagnostic layouts, 255 sources, 46,225 references, 303,351 postings. No historical payload reparse or production publication. Python 3.14.4, SQLite 3.46.1. Main-file bytes V1/V2/V3: representative 10,694,656/9,256,960/8,466,432; challenge 40,452,096/34,672,640/25,083,904; combined 51,113,984/44,064,768/33,120,256. V3 saves 20.83%, 37.99% and 35.20% against V1 respectively; combined V3 saves 24.84% against V2. Combined allocated bytes 51,118,080/44,068,864/33,124,352, sampled peak allocated bytes 51,150,848/44,101,632/33,169,408, elapsed seconds 3.170144/3.108099/5.177815, isolated fork-child peak RSS 382,444/382,280/381,848 KiB including inherited projection. Page size 4,096, freelist zero in all nine layouts. Combined 74,498 distinct keys: 43,740 singleton, 10,423 doubleton, 20,335 with at least three postings; 238,765 promoted postings (78.71%). V3 probe-related pages including key index total 9,773,056 bytes versus 20,717,568 V2 probe bytes, a 52.83% reduction. Sampled visible file peaks are lower bounds, not a total scratch quota; timings are single observations, not performance guarantees.

Decision: retain V1 default, V3 opt-in, third-posting promotion, existing 256 MiB main-file ceiling and 100,000 reference ceiling, existing per-batch bounds and four workflows. V3 is preferred for further separately authorised dependency-storage development, not yet a production default or capacity increase. Combined V3 uses 12.34% of the current database ceiling at 46.225% of the reference ceiling, but the selected cohorts are not a probability sample: 255 of 256 selected sources are accepted, 31,019 text sources in the frame, five unrepresented strata in the original selection, challenge density deliberately biased, one malformed-review source adjudicated by strict refusal only. Do not extrapolate to frame-wide capacity, relax classification, claim independent browser completeness or rerun accepted evidence. Native results are operator-reported, remote files not independently reopened in chat. Geo40 physical study complete; next engineering phase should address bounded dependency-store coverage and production integration design without reopening original archives or historical payloads, and require separate approval for any historical access, capacity/default change, host/service change or deployment. Preserve all private evidence and accepted runtime/test baseline.
