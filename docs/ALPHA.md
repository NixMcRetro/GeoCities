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

## Deferred Work

Improve URL resolution and host/site navigation; distinguish archive-injected
references from recoverable resources; validate international rendering;
integrate additional archive copies and then compare practical private Apache
serving options. The existing Phase 5E experimental tools and safeguards are
retained as historical research, not enabled by this release. No Stage D,
Phase 5F, public deployment, system changes, or unrestricted extraction is
authorised. Keep the historical branches intact.
