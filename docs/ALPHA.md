# 🚧 Alpha Scope - 14th December 2026

**GEO60 note (2nd January 2027):** this alpha scope remains a historical 14th December 2026 pilot guide. Current status, aggregate evidence and proposed strategic direction are in [Current Project Status](CURRENT-STATUS.md) and the [GEO60 strategic review](GEO60-STRATEGIC-REVIEW.md). The operator procedures below remain conditional historical guidance and do not confer new approval.

**Historical alpha position (15th December 2026 AEDT):** see [Current Project Status](CURRENT-STATUS.md). Bounded synthetic cross-archive integration and recovery have passed earlier cumulative CI; native-scale integration, fidelity and deployment remain unapproved. The current checkpoint requires no N100 access or terminal intervention. The operator procedures below are historical/conditional and do not confer new approval.

The first bounded real TAR.GZ reconstruction was operated successfully on the
intended Ubuntu server. Actual HTML and image requests were served over a
private SSH-forwarded loopback connection. International host separation was
demonstrated. Visual fidelity, charset correctness, missing resources, and
multi-archive integration remain open. No production backend or deployment
has been selected.

## Operator-Approved Pilot

Use only an authorised local working copy of a gzip TAR archive, and a new
disposable directory outside the source archive directory. Do not run against
the full collection. The pilot limits entries to 10,000, payload to 512 MiB,
and the decompressed stream to 1 GiB; it requires at least 2 GiB of free space.

```sh
python3 -m geocities_rebuild.international_pilot build /path/to/copy.tar.gz /path/to/new-workspace --sha256 EXPECTED_TRANSFER_SHA256
python3 -m geocities_rebuild.international_pilot serve /path/to/new-workspace --port 8765
```

Substitute actual paths and verified transfer digest. If no independent digest
is available, omit the flag but do not claim source equivalence. Forward
localhost:8765 through SSH if administering remotely. Keep the server bound to
loopback, and use a separate browser profile for untrusted archived content.
Use SSH with a remote PTY (`ssh -t`) for interactive forwarding; stop the temporary server with Control-C and check the remote listener if needed.

The pilot stores original regular payload bytes by SHA-256, with a separate
occurrence manifest and checksums, and generates a derived presentation tree.
Non-regular members are recorded rather than materialised. Historical hostnames,
path case, query-bearing names and charset interpretations are retained in
metadata. Charset heuristics and common HTML/CSS rewrites are not a complete
historical replay engine. Active archived scripts are disabled; unresolved
resources have no live fallback. Do not expose the preview or commit source
archives, manifests, or private evidence.

## Two-Archive Integration

The `combine` command builds a fresh shared index and derived presentation
from exactly two authorised gzip TAR working copies. Each archive retains its
own SHA-256 and member ordinals; global occurrence IDs are presentation-local.
Conflicting payloads are never silently selected across sources. A unique
same-source payload within the resolver's existing candidate set is preferred
for source-specific replay; intra-source ambiguity remains unresolved. Identical payload occurrences
are retained separately. The existing per-archive limits apply independently;
at least 4 GiB of working space is required for two archives. The first pilot
workspace remains independent and unchanged.

```sh
python3 -m geocities_rebuild.international_pilot combine /path/to/first.tar.gz /path/to/second.tar.gz /path/to/new-workspace --sha256 FIRST_TRANSFER_SHA256 --additional-sha256 SECOND_TRANSFER_SHA256
```

Omit a digest flag only if no independent transfer digest is available; the
pilot still computes and rechecks each source hash, but this does not establish
transfer equivalence. The summary reports archive count, per-archive totals,
resolution methods, references recoverable only from another archive, and
conflicting keys. Exact matching precedes conservative unique ASCII case
fallback on query-free paths; query strings are not discarded, and regional
hostnames are not merged. Differing candidate payloads remain unresolved unless there is exactly one
same-source payload. Identical candidates prefer the requesting source so
subsequent navigation retains source affinity. The manifest records each
source-affine conflict resolution with source and target occurrence IDs,
URL, role and matching method; the summary reports source_affine_references.
This is a replay policy, not historical capture-time evidence.
A cross-archive link does not establish historical capture-time coherence.

Real combined runs, including source-affine recovery, have succeeded. Use the existing
private `serve` command to view the new output; do not expose it publicly.

## Content-Addressed Pilot Storage

New builds use `payloads/sha256/<first-two-hex>/<full-digest>`, recording
the root-relative object path in each regular occurrence's `payload` field.
The manifest identifies the layout as `sha256-v1`. Each distinct payload is
stored once; duplicates are compared byte-for-byte before discarding only the
temporary extraction copy. Different bytes with the same digest abort the
build. Unique objects are read-only and rehashed from disk before rendering.
The presentation remains a separate tree, with no hard links to raw objects.

Occurrence IDs, original member metadata, source hashes and URL conflict
handling remain unchanged. Existing ordinal-based workspaces are not migrated
or removed; scripts reading new raw payloads should follow the manifest field.
`payload_bytes` remains the logical sum across all regular occurrences;
`stored_payload_bytes` is the unique-object byte total, and
`deduplicated_payload_bytes` is their difference. These are not filesystem
allocated-space measurements and exclude presentation files and metadata.
The existing decompression, occurrence and free-space limits are unchanged.
A failed build has no completed summary and must not be served.

## Read-Only Historical Directory

Start the same preview server with `--browse` against an existing completed
workspace. No archive is read or extracted and no presentation file is changed.

```sh
python3 -m geocities_rebuild.international_pilot serve /path/to/completed-workspace --browse --port 8769
```

The home page lists original hostnames and inferred candidate site groups.
Host-level pages are separate; four-digit address directories in the first
or second directory level beneath a top-level name are grouped as candidate
neighbourhood addresses, with area/subarea headings. Other top-level
directories are account/directory candidates. These are path-shape heuristics,
not verified memberships or ownership. Every HTML URL key belongs to exactly
one candidate group per host; host boundaries and case are preserved.
Original top-level groups remain accessible for comparison.
The `/history/<host>/<path>` entry alias resolves exact member path bytes
(case-sensitive), including encoded query-bearing filenames. Exact directory
index candidates may also be offered. Multiple occurrences, even with identical
raw payloads, present an explicit source/member choice because their derived
links may differ. A unique occurrence redirects to a persistent source-specific replay URL;
variant choices use the same URL form:
`/replay/<full-source-sha256>/<member-ordinal>/<host>/<encoded-member-path>`.
The source digest and member ordinal distinguish occurrences independently of
the build-local ID. On request, the server translates already resolved
presentation references to replay URLs, including HTML, CSS, assets, and
fragments, without re-extracting archives or changing stored presentation.
Missing links retain the local report or unavailable route; no live fallback.
Numbered presentation URLs remain available as a compatibility baseline.
This is a bounded pilot; only canonical manifest-derived replay paths are
accepted, and replay is not evidence of capture-time coherence.
The original index and missing-resource report remain available. The service
continues to bind only to loopback and serve the derived site with its existing
restrictive headers.


## Paginated Missing-Reference Browser

In `--browse` mode, `/missing.html` shows at most 50 reference occurrences
per page, in ascending manifest reference ID order. First, previous, next,
and last links retain the selected filter. Reason, reference role, target
scope, and source archive filters are link-based (one at a time), so they
require neither scripts nor form submission. Counts describe the indexed
manifest, not the complete historical collection or distinct resources.
The in-memory browser indexes reference IDs and filter membership once at
startup; this adds memory and startup cost but avoids rebuilding aggregate
counts on each request. It is not a disk-backed full-corpus index.

The conflict report at `/missing/conflicts` uses the same pagination.
List entries show up to eight candidate occurrences; individual reference
pages at `/missing/<id>` retain source-specific navigation and expose up to
50 candidate occurrences per page, with further candidate pages as needed.
No candidate is selected automatically. Candidate count is not a count of
distinct payloads.

New dynamic replay links use `/missing/<id>#m<id>`. Older
`/missing.html#m<id>` fragment-only bookmarks cannot identify a report page
to the HTTP server; use the ID in the direct route instead. The legacy
numbered static presentation and its generated report are unchanged, and
large static-only reports remain a limitation. Use canonical replay URLs
and `--browse` on existing completed workspaces; no extraction or rewrite
of stored presentation is required. Existing restrictive CSP remains intact.

## CI and Development

Routine Markdown-only edits skip CI. Changes confined to
`geocities_rebuild/international_pilot.py` and its matching test module run
the fast Ubuntu 26.04 regression workflow, without the specialist decoder
dependencies or independent 7-Zip fixture generator. All other non-Markdown
changes trigger the full compatibility workflow; workflow changes also
exercise the fast path. Mixed changes cannot opt out of the full suite by
including pilot or Markdown changes. The full suite also runs weekly and
can be dispatched manually before major milestones.

Each workflow cancels superseded push/PR runs independently; a docs or
pilot-only commit cannot cancel an outstanding full-suite run. All existing
tests remain in the repository. These routing rules are specific to the
current self-contained pilot; reassess the allowlist if its dependencies grow.

## Deferred Work

Validate URL resolution and improve host/site navigation; distinguish archive-injected
references from recoverable resources; validate international rendering;
validate the historical directory and evolve readable internal replay paths, then compare practical private Apache
serving options. The existing Phase 5E experimental tools and safeguards are
retained as historical research, not enabled by this release. No Stage D,
Phase 5F, public deployment, system changes, or unrestricted extraction is
authorised. Keep the historical branches intact.

### Automated Report Acceptance

Run `python3 -m geocities_rebuild.international_pilot verify-browse /path/to/completed-workspace` to validate an existing manifest using a temporary loopback HTTP server with an operating-system-assigned port. The command does not replace any running preview, extract archives, or write to the reconstruction. It checks first, second, and last pages, reason filters, sampled archive/role/scope filters, individual IDs, invalid requests, response byte lengths, CSP, and cache policy. Output is aggregate JSON with manifest load/index times, per-request times and sizes, and Linux process peak RSS (includes validation overhead). The 8 MiB diagnostic response budget is not a production server limit. The regression suite uses a large fictional metadata fixture; real manifest results remain separate.

### Original Reference Evidence

The raw original payload always remains the authoritative byte evidence for every
reference, including exact case, query, fragment, whitespace, percent encoding and
meta-refresh tags. Current missing-reference and source-affine decision records
also retain the trimmed original reference string (`ref`); the missing detail page
displays it alongside the resolved target. Derived HTML/CSS rewriting does not
modify raw payloads and does not follow redirects or execute scripts. Historical
aliases, shared resources, username/neighbourhood mappings and redirects are
research topics with explicit provenance/confidence requirements; see
[Historical addressing and resolution](HISTORICAL-ADDRESSING-AND-RESOLUTION.md).
The pilot does not automatically collapse hosts, paths, protocols, cases or
versions.

### Aggregate Reference and Identity Census

Run `python3 -m geocities_rebuild.international_pilot reference-audit /path/to/completed-workspace` for a read-only aggregate census of reference syntax, base/CSS/script/frame/meta-refresh structure, missing-reference reasons/schemes/host categories, shared path prefixes, resolution leads, payload sharing across URLs/hosts/sites, page path shapes, conflict counts and meta-refresh evidence. It reads payloads within the pilot text limit and outputs only aggregate counts and no private URLs, hostnames or identities. Parser-dependent observations are not browser-equivalent parsing or historical identity proof. The retained Geo24-JCN workspace completed this census in 108.65 s at 926,508 KiB peak RSS; it counted 192 meta-refresh elements on 191 pages, of which 190 have extractable URL targets and 2 are delay-only/no-target.

### Meta-Refresh Redirect Evidence Observation

Run `python3 -m geocities_rebuild.international_pilot redirect-audit /path/to/completed-workspace` to observe authored HTML meta-refresh elements without following or applying them. It reports aggregate counts for pages, elements, delay-only/no-target elements, syntax (including explicitly preserved non-standard separators and leading-dot delays), target URL forms, resolution status (exact/directory-index/unique-case/conflicting/not-captured/unsupported/malformed/local-fragment), host relations, source/target path-shape transitions and identity-shape changes. Output is aggregate-only and contains no private URLs or hostnames. Add `--evidence /path/outside/workspace.jsonl` to write a bounded private JSONL observation file (exclusive creation, 0600, at most 100,000 records) outside the reconstruction workspace; it retains original content/targets, resolved targets, candidate/selected identities, archive mtime metadata (not capture time), `followed=false` and `decision-effect=observation-only`. HTTP status/Location headers are absent from raw TAR sources. The retained Geo24-JCN workspace completed this audit in 55.06 s at 926,008 KiB peak RSS: 192 elements, 190 targets, 37 resolving to captured resources, 153 not captured, 143 path-shape changes.

### Aggregate Missing-Reference Population Audit

Run `python3 -m geocities_rebuild.international_pilot missing-audit /path/to/completed-workspace` for a fast read-only manifest-only profile of unresolved references. It emits aggregate counts only (no URLs, hostnames, paths or identities): unique versus repeated exact-string targets, reference-count and distinct-source-site buckets, maximum source-site spread, uniqueness/repeat by reason and scheme, target host categories, shared path prefixes (`/pictures/`, `/clipart/`, `/images/`), target path shapes, and counts/references spanning multiple source archives, hosts or candidate source sites. Repeated targets and broad source-site spread are prioritised shared-resource/recovery research leads, not proof of resource identity, recoverability or authorial intent. The retained Geo24-JCN workspace completed this audit in 9.50 s at 1,104,764 KiB peak RSS: 264,729 unique target strings for 604,346 occurrences; 71,779 repeated targets account for 411,396 occurrences; 30,290 targets span multiple candidate source sites; 4,719 span multiple archives; 89 `/pictures/` targets account for 15,084 occurrences.

### Workspace Integrity Verification

Run `python3 -m geocities_rebuild.international_pilot verify-workspace /path/to/completed-workspace` before or after copying a completed current-layout reconstruction, or after a rebuild. This is a read-only check that does not extract archives, serve content, or write files. It verifies the manifest/summary aggregate relationship, archive identities and entry counts, unique source-member identities, each content-addressed payload object's size and SHA-256 digest, exact payload and presentation file membership (rejecting unexpected files and symlinks), and missing/source-affine reference identities. It reports aggregate counts plus manifest/summary digests, which can be recorded as transfer pins. It validates current `sha256-v1` workspaces only; historical single-archive manifests from early Geo22 experiments lack later fields and are not repaired or migrated. Integrity verification cannot establish historical authenticity, prove capture dates, or replace independent source-axis checks.

### Case Collisions and Index Evidence

The private `/cases` report separates identical-digest case groups from conflicting payloads, with bounded group and occurrence pages. Exact path lookup and existing build resolution stay unchanged. Group IDs are local to the current manifest, not persistent capture IDs. All source occurrences retain individual replay links, full digests, and member-time evidence. The audit and automated verifier include aggregate index conflict tiers, generic index filename combinations, path-shape classification, and distinct source/target pairs. These counts are not proof of historical index preference, and no candidate is selected by date or filename precedence.

### Historical Date Evidence and Exact URL Versions

`/dates` groups indexed occurrences by UTC TAR member modification year, including unknown values. `/versions/<occurrence-id>` lists all exact host/path/query variants in source/member order, not capture chronology. `/dates/<occurrence-id>` optionally inspects a read-only SHA-256 object up to 1 MiB when the manifest identity, canonical path, mode, size and digest verify. It recognises a narrow ISO-date subset of HTML meta claims and labelled text update claims; script/style/template content is excluded. These claims are not verified author dates, recorded HTTP headers, or capture dates. No dates select a replay version. The verifier reports aggregate post-2009 member-time inspection status and claim years for at most 32 indexed occurrences; original URLs and text snippets remain local. Missing or unsupported evidence is not proof of absence.
