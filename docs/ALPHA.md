# Alpha Scope - 14th December 2026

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
Stop the temporary server with Control-C.

The pilot retains original regular payloads separately by ordinal, with an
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

A real combined run has succeeded; source-affine replay validation is pending. Use the existing
private `serve` command to view the new output; do not expose it publicly.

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
verify the first two-archive run, then compare practical private Apache
serving options. The existing Phase 5E experimental tools and safeguards are
retained as historical research, not enabled by this release. No Stage D,
Phase 5F, public deployment, system changes, or unrestricted extraction is
authorised. Keep the historical branches intact.
