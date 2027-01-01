# Agent instructions for NixMcRetro/GeoCities

These instructions apply to all contributors and coding agents. Start with
`docs/CURRENT-STATUS.md` for current acceptance evidence and operational gates. Consult
`docs/ARCHITECTURE.md`, `docs/ROADMAP.md` and the historical
`docs/HANDOVER-2026-11-23.md` before proposing changes.

## Long-term objective and development test bed

- The **ultimate objective** is a historically faithful, practically browsable, private GeoCities reconstruction, potentially incorporating the full Archive Team collection and complementary sources. The current bounded 18 GB source collection is primarily a **research, development and validation test bed** for that eventual archive; successful browsing of the current collection is an interim milestone, not completion of the project.
- Treat the current test bed as the place to investigate and build reliable, auditable, reversible solutions for historical complexities including case-sensitive/insensitive URLs and filesystems, filename collisions, directory and URL encoding, redirects, overlapping/complementary/conflicting archives, merge and conflict policy, distinct historical versions versus duplicate captures, temporal reconstruction and dependency changes, incomplete captures and responsible cross-source recovery, neighbourhood/username aliases and site migrations, provenance/capture dates/original paths, and distinguishing authentic historical content from archive-generated modifications, error pages and placeholders. Do not indiscriminately flatten historical versions into one representation.
- The planned eventual storage is a dedicated **1 TB source/archive drive** and **2 TB working/processing drive**; the current N100 filesystem is a development platform, not the permanent capacity limit. The future drives are not installed; do not initiate substantial downloads or assume availability. Evaluate current versus future feasibility separately.
- Investigate existing upstream projects, established archival methodologies and prior research before bespoke implementation; reuse proven approaches where appropriate. Use the current collection to develop representative regression fixtures and validate methodology on bounded subsets before large-scale processing.

## Scope and environment

- Sole target: **Ubuntu Server 26.04.1 LTS** (x86-64), with Ubuntu 26.04 container CI. No Ubuntu 24.04 compatibility requirement.
- Project phase: **alpha, preservation-first reconstruction**. A bounded operator-approved real TAR pilot has succeeded and the current 18 GB collection functions as a development/validation test bed; CI and research remain synthetic-only. No unrestricted real-data processing or production deployment.
- The intended N100 has served a bounded private pilot and is a development platform. Confirm current host allocation, OS, capacity and availability before further work. Do not access or modify it without approval.
- Treat all external/archive disks as protected; never assume free capacity or backup availability.
- Deployment is private/local-only; Apache preferred. Storage backend and resolver design remain benchmark-dependent.
- Prefer working in this repo and GitHub Actions on disposable fixtures; optionally use a Mac-local checkout.

## Hard safety requirements

1. **Never** format, repartition, reboot, upgrade, install an OS on, change services on, or change networking of the N100 without a specific, prior approval. Preserve any NIX AI Auto and other existing services.
2. Never mount or write to the external SSD, remove historical archive data, or perform an irreversible migration without prior approval and a backup/recovery plan. Do not declare the intended N100 disposable or erase/reinstall it until the preservation checklist, private off-device package copy and unresolved artifacts in `docs/PRESERVATION-AUDIT.md` are explicitly resolved.
3. Treat originals as immutable. Do not execute preserved GeoCities website code or unreviewed legacy scripts. Several archived scripts use recursive deletion and mutating filename/merge commands.
4. From 14th December 2026, the owner authorises ordinary direct development commits to `main`, which is the active branch. Use small, reviewable commits and check CI after changes. Keep `2022-archived`, `WIP-Ubuntu-22.04`, and all other historical and recovery branches intact. Use only the NixMcRetro account; verify Nix McRetro human author and committer attribution before advancing a ref, and disclose any platform-generated committer attribution. Use a separate branch or PR for high-risk or disruptive changes. No force-pushes, history rewrites, or destructive changes without separate approval. This standing authorisation applies to repository development only, not deployment or other operational gates.
5. Do not download source collections or large datasets as a convenience. Request approval for all original archive downloads and downloads **over 100 MB**. Explain expected bandwidth/disk impact before installing packages or starting a substantial operation.
6. Before privileged commands, deletions, system changes or writing outside the working tree, explain the specific commands, effects, risks and rollback, and ask permission.
7. Never commit secrets, API keys, personal credentials, actual archive dumps, databases, private evidence or real archive inventories/manifests. GitHub is the primary public technical record; private evidence stays separate.
8. Never report a test or deployment as complete without actual results.

## Engineering expectations

- Python 3.12+ standard library is sufficient for the current pilot.
- Keep the synthetic fixture small, deterministic and independent of original collections.
- Test historical filename bytes, mixed encodings, whitespace/newlines, case conflicts, timestamp preservation, symlink loops, path traversal, special files and error handling.
- Make processing resumable and provenance-preserving; explicit checksums, immutable source manifests, dry-run plans and conflict quarantine precede any mutation.
- No automatic deduplication that discards conflicting file variants.
- Prefer safe, isolated static presentation of historic sites over exposing the old Python 2/Twisted proxy.
- Run relevant tests before committing where practical and verify applicable Ubuntu 26.04 CI after code pushes to `main`. Markdown-only changes skip CI. Exact allowlisted TAR pilot or catalogue changes run their targeted workflows (pilot resolver changes also trigger catalogue parity). All other code, test, config or workflow changes run the full suite. The broad compatibility workflow partitions full discovery into non-scale tests and five parallel scale shards through the reusable catalogue scale workflow; the latter also runs on manual dispatch, not separately on the same push/PR. Scale-fixture and workflow changes still trigger broad compatibility. Unknown or new paths default to full CI; new scale methods default to the other shard. Local full unittest discovery is unchanged. Run full compatibility manually before major milestones; it also runs weekly. Check every shard and the discovered test identity partition, not just an individual job. Investigate failures promptly; do not treat a failed or pending run as passing. Reconcile the actual logs and exact checkout. Avoid same-ref pushes that cancel active full CI; prepare detached candidates while validation runs.
- Document changes, limitations, verified test results, storage requirements and proposed next actions in GitHub.

## When starting a session

Read `docs/HANDOVER.md`, `docs/CURRENT-STATUS.md`, `docs/PRESERVATION-AUDIT.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, this file, the README and the historical November handover.
Inspect the current `main` head, CI, and any relevant pull request state. The former `develop-ubuntu-2604` branch is fully merged; preserve it and other historical/recovery refs unless separately authorised. Use `main` for ordinary development. Verify the intended N100 and obtain approval before machine-level work. Until then stay within GitHub and synthetic CI fixtures. Do not assume a fresh Ubuntu installation is needed.
