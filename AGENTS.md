# Agent Instructions for NixMcRetro/GeoCities

These instructions apply to all contributors and coding agents. Start with
`docs/CURRENT-STATUS.md` for current acceptance evidence and operational gates. Consult
`docs/ARCHITECTURE.md`, `docs/ROADMAP.md` and the historical
`docs/HANDOVER-2026-11-23.md` before proposing changes.

## Editorial Standards

All new or substantially revised public prose must follow the [repository
editorial standard](docs/EDITORIAL-STYLE.md). Use Australian English, Title Case
headings, selective emojis and no em dashes, en dashes or middle dots in
ordinary prose. Preserve exact commands, hashes, identifiers, evidence and
historical quotations. Do not edit source code, tests, frozen research evidence,
licences or release packages for editorial reasons. Commit documentation-only
editorial changes separately from recovery or engineering work.

## Long-Term Objective and Development Test Bed

- The **ultimate objective** is a historically faithful, practically browsable, private GeoCities reconstruction, potentially incorporating the full Archive Team collection and complementary sources. The current bounded 18 GB source collection is primarily a **research, development and validation test bed** for that eventual archive; successful browsing of the current collection is an interim milestone, not completion of the project.
- Treat the current test bed as the place to investigate and build reliable, auditable, reversible solutions for historical complexities including case-sensitive/insensitive URLs and filesystems, filename collisions, directory and URL encoding, redirects, overlapping/complementary/conflicting archives, merge and conflict policy, distinct historical versions versus duplicate captures, temporal reconstruction and dependency changes, incomplete captures and responsible cross-source recovery, neighbourhood/username aliases and site migrations, provenance/capture dates/original paths, and distinguishing authentic historical content from archive-generated modifications, error pages and placeholders. Do not indiscriminately flatten historical versions into one representation.
- The planned eventual storage is a dedicated **1 TB source/archive drive** and **2 TB working/processing drive**; the current N100 filesystem is a development platform, not the permanent capacity limit. The future drives are not installed; do not initiate substantial downloads or assume availability. Evaluate current versus future feasibility separately.
- Investigate existing upstream projects, established archival methodologies and prior research before bespoke implementation; reuse proven approaches where appropriate. Use the current collection to develop representative regression fixtures and validate methodology on bounded subsets before large-scale processing.

## Historical URL, Shared-Resource and Identity Requirements

- Investigate and experimentally validate historical GeoCities resource identity, URL ambiguity, shared assets and incorrect/lost references: relative, absolute, root-relative and protocol-relative references; HTTP/HTTPS variants; bare vs `www` hosts; regional domains/subdomains; evidence-supported numbered hosts; dedicated image/shared-resource hosts; shared GeoCities platform graphics/backgrounds/navigation assets; incorrect/missing directory paths, case mismatches, filename encodings and authoring errors; HTML base, CSS resources, frames, scripts and redirects; archive-specific URL transformations; resources referenced by multiple unrelated sites; and resources whose content changed over time at the same URL. Investigate candidate equivalences (such as `/images/...`, `images/...` and bare filenames, or shared assets across hosts) rather than assuming either equivalence or independence.
- Always distinguish six layers: (1) original recorded URL identity, (2) standards-compliant URL resolution, (3) historically demonstrated aliases/redirects, (4) byte-identical content across different URLs, (5) probable intended resources inferred from contextual evidence, and (6) ambiguous/unresolved references. Never blindly collapse hostnames, paths, protocols, case variants or historical versions.
- Prefer exact, temporally appropriate matches. Any inferred substitution must preserve the original reference and retain provenance, confidence and reason for selection; the raw original payload remains immutable and reconstructed decisions must be reversible/auditable. Content-addressed storage, temporal indexes, shared-resource catalogues and evidence-based fallback resolution are candidate approaches, not mandatory architecture.
- Investigate historical relationships between usernames, neighbourhood-based homesteads, vanity URLs, redirects, migrations, multiple URLs for one site, username changes/reassignment/ownership changes, regional hostname variants, pre/post-redirect relative resolution, and mapping evidence from HTTP/HTML redirects, hyperlinks, directory listings and other archived evidence. Such mappings are potentially time-dependent: a mapping demonstrated in one year must not automatically be assumed valid in another. Do not merge websites solely because they share a username or similar content; preserve original URLs, redirect evidence, temporal context and mapping confidence.
- Maintain representative synthetic regression fixtures from actual observed test-collection quirks and validate resolution accuracy, false-positive avoidance, temporal consistency and eventual scalability. Do not commit real historical URLs, identities, manifests or archive content to Git; keep private evidence outside the public repository.

## Research-First Reconstruction Requirements

- Before substantial new functionality, review official specifications, upstream repositories/history/issues, academic web-archiving/temporal-coherence/fixity/ethics research, GeoCities preservation projects, existing project research and the owner's earlier McRetro reconstruction work. Distinguish demonstrated capabilities from claims/proposals; evaluate licence, maintenance, security, compatibility, resource consumption, scalability, operational complexity and fidelity; reuse/adapt proven solutions where appropriate and avoid repeating unsuccessful approaches without specific reason.
- Investigate case collisions and filesystem behaviour (neighbourhood/suburb/username/case, file-vs-directory conflicts, duplicate/conflicting paths across archives, Linux/macOS/Windows differences, Unicode normalisation, archive extraction transformations, Apache mod_spelling/mod_rewrite/symlink pitfalls); distinguish exact, uniquely supported case-insensitive and ambiguous matches; never globally lowercase or destructively merge; retain original path bytes and conflicts.
- Treat time as a core requirement: distinguish capture time, Last-Modified, TAR/archive member mtime, archive creation dates, author/page claims, inferred dates, observation periods, precision/timezone uncertainty and known timestamp anomalies (including the 1TB-reported ~50,000 shutdown-period anomalies). Do not equate mtime with capture time or rely only on nearest timestamp; avoid silently creating impossible composite websites. Study temporal-coherence policy and version selection before selecting defaults.
- Investigate overlapping archives and merging: distinguish byte-identical duplicates, repeated observations, complementary captures, revisions, conflicts, archive-generated modifications, corruption, saved error pages and missing resources; content-addressed deduplication must not discard URL/source/version/provenance; semantic equivalence (e.g. Yahoo tracking injection) must remain distinct from byte identity.
- Investigate authenticity/content classification (injected ads/tracking, archive banners/rewrites, shutdown notices, soft-404/saved HTTP errors, placeholders, redirect/parking pages, truncation/corruption, misleading extensions/media); preserve original content even when excluded from a derived view; do not misclassify unusual historical design or malformed HTML as corruption.
- Investigate complementary archival sources and hidden/nested material with independence verification, access/licence/privacy/coverage assessment and bounded safe methods; do not assume different hostnames imply independent captures, do not bulk-scrape/download or bypass access controls, and never treat nested archive contents automatically as web-accessible historical resources.
- Develop practical evaluation: exact resolution success, evidenced alias recovery, missing recovery, false-positive substitutions, ambiguity, temporal coherence, version preservation, provenance completeness, determinism, site completeness, browsing functionality, storage/throughput/memory/index performance; compare against baseline and do not optimise solely for successful-link percentage. A missing image is preferable to confidently displaying the wrong one.
- Design eventual private browsing for exploration (neighbourhood/username browsing, historical URL entry, linked navigation, date/version selection, alternative captures, search/random Jump, uncertainty visibility, historically appropriate assets and retro-browser compatibility) while keeping archived scripts/live network/unsafe behaviour disabled by default. The default environment remains private and preservation-safe.
- Maintain a durable research register of questions, sources, verified findings, unverified claims, reusable functionality, candidate approaches, experiments, decisions, unresolved questions and prioritised actions; update CURRENT-STATUS and ROADMAP with evidence-dependent priorities. Extend existing records rather than proliferating equivalent documents.

## Scope and Environment

- Sole target: **Ubuntu Server 26.04.1 LTS** (x86-64), with Ubuntu 26.04 container CI. No Ubuntu 24.04 compatibility requirement.
- Project phase: **alpha, preservation-first reconstruction**. A bounded operator-approved real TAR pilot has succeeded and the current 18 GB collection functions as a development/validation test bed; CI and research remain synthetic-only. No unrestricted real-data processing or production deployment.
- The intended N100 has served a bounded private pilot and is a development platform. Confirm current host allocation, OS, capacity and availability before further work. Do not access or modify it without approval.
- Treat all external/archive disks as protected; never assume free capacity or backup availability.
- Deployment is private/local-only; Apache preferred. Storage backend and resolver design remain benchmark-dependent.
- Prefer working in this repo and GitHub Actions on disposable fixtures; optionally use a Mac-local checkout.

## Hard Safety Requirements

1. **Never** format, repartition, reboot, upgrade, install an OS on, change services on, or change networking of the N100 without a specific, prior approval. Preserve any NIX AI Auto and other existing services.
2. Never mount or write to the external SSD, remove historical archive data, or perform an irreversible migration without prior approval and a backup/recovery plan. Do not declare the intended N100 disposable or erase/reinstall it until the preservation checklist, private off-device package copy and unresolved artefacts in `docs/PRESERVATION-AUDIT.md` are explicitly resolved.
3. Treat originals as immutable. Do not execute preserved GeoCities website code or unreviewed legacy scripts. Several archived scripts use recursive deletion and mutating filename/merge commands.
4. From 14th December 2026, the owner authorises ordinary direct development commits to `main`, which is the active branch. Use small, reviewable commits and check CI after changes. Keep `2022-archived`, `WIP-Ubuntu-22.04`, and all other historical and recovery branches intact. Use only the NixMcRetro account; verify Nix McRetro human author and committer attribution before advancing a ref, and disclose any platform-generated committer attribution. Use a separate branch or PR for high-risk or disruptive changes. No force-pushes, history rewrites, or destructive changes without separate approval. This standing authorisation applies to repository development only, not deployment or other operational gates.
5. Do not download source collections or large datasets as a convenience. Request approval for all original archive downloads and downloads **over 100 MB**. Explain expected bandwidth/disk impact before installing packages or starting a substantial operation.
6. Before privileged commands, deletions, system changes or writing outside the working tree, explain the specific commands, effects, risks and rollback, and ask permission.
7. Never commit secrets, API keys, personal credentials, actual archive dumps, databases, private evidence or real archive inventories/manifests. GitHub is the primary public technical record; private evidence stays separate.
8. Never report a test or deployment as complete without actual results.

## Engineering Expectations

- Python 3.12+ standard library is sufficient for the current pilot.
- Keep the synthetic fixture small, deterministic and independent of original collections.
- Test historical filename bytes, mixed encodings, whitespace/newlines, case conflicts, timestamp preservation, symlink loops, path traversal, special files and error handling.
- Make processing resumable and provenance-preserving; explicit checksums, immutable source manifests, dry-run plans and conflict quarantine precede any mutation.
- No automatic deduplication that discards conflicting file variants.
- Prefer safe, isolated static presentation of historic sites over exposing the old Python 2/Twisted proxy.
- Run relevant tests before committing where practical and verify applicable Ubuntu 26.04 CI after code pushes to `main`. Markdown-only changes skip CI. Exact allowlisted TAR pilot or catalogue changes run their targeted workflows (pilot resolver changes also trigger catalogue parity). All other code, test, config or workflow changes run the full suite. The broad compatibility workflow partitions full discovery into non-scale tests and five parallel scale shards through the reusable catalogue scale workflow; the latter also runs on manual dispatch, not separately on the same push/PR. Scale-fixture and workflow changes still trigger broad compatibility. Unknown or new paths default to full CI; new scale methods default to the other shard. Local full unittest discovery is unchanged. Run full compatibility manually before major milestones; it also runs weekly. Check every shard and the discovered test identity partition, not just an individual job. Investigate failures promptly; do not treat a failed or pending run as passing. Reconcile the actual logs and exact checkout. Avoid same-ref pushes that cancel active full CI; prepare detached candidates while validation runs.
- Document changes, limitations, verified test results, storage requirements and proposed next actions in GitHub.

## When Starting a Session

Read `docs/HANDOVER.md`, `docs/CURRENT-STATUS.md`, `docs/PRESERVATION-AUDIT.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, this file, the README and the historical November handover.
Inspect the current `main` head, CI, and any relevant pull request state. The former `develop-ubuntu-2604` branch is fully merged; preserve it and other historical/recovery refs unless separately authorised. Use `main` for ordinary development. Verify the intended N100 and obtain approval before machine-level work. Until then stay within GitHub and synthetic CI fixtures. Do not assume a fresh Ubuntu installation is needed.
