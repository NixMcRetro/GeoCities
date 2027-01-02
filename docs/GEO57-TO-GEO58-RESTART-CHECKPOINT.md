# 🔄 GEO57 to GEO58 Restart Checkpoint

_2nd January 2027. Privacy-safe public handover, supplementary to the [current handover](HANDOVER.md), [status](CURRENT-STATUS.md) and [editorial standard](EDITORIAL-STYLE.md)._

This is a restart map, not a new authorisation or a replacement for original acceptance records. The latest accepted work is GEO56.1 historical payload recovery and GEO57 editorial cleanup. **GEO58 is proposed only.** Private research records, target identifiers and archived bytes remain off GitHub.

## ✅ Accepted Checkpoints

| Milestone | Accepted Outcome | Public Evidence |
| --- | --- | --- |
| GEO49 Gate 1 and Gate 2 | Samsung storage migration and selective old-storage cleanup complete, owner-accepted | [Storage migration](GEO49.2-STORAGE-MIGRATION.md), [Gate 2](GEO49-GATE2-CLEANUP-PROPOSAL.md) |
| GEO51 | Existing persistent OpenCode supervisor operational; no duplicate service | [Persistent OpenCode](GEO51-PERSISTENT-OPENCODE-SERVICE.md) |
| R10/R3 Phase 0 | Frozen 200-target, eight-stratum study sample; independent recomputation accepted | [Phase 0 results](R10-R3-PHASE0-RESULTS.md), [verification](R10-R3-PHASE0-VERIFICATION.md) |
| GEO54 | Independent archival evidence and experimental safeguards prepared; real Stage A remains HOLD | [Phase 2 implementation](R10-R3-PHASE2-IMPLEMENTATION.md), [truth preparation](R10-R3-PHASE2-TRUTH-PREP.md) |
| GEO55 | Arquivo.pt CDXJ acquired and scanned offline, with NAS inventory comparison | [External evidence pilot](GEO55-EXTERNAL-EVIDENCE-PILOT.md) |
| GEO56.1 | **28/28 archived payload records for 23/23 non-conflict targets verified**, preserved privately | [Payload recovery pilot](GEO56-PAYLOAD-RECOVERY-PILOT.md), commit [b0aed6b](https://github.com/NixMcRetro/GeoCities/commit/b0aed6b119ba5bb2711037419b4434c8a6e6b7ae) |
| GEO57 | 22 living documents refreshed; permanent Australian English editorial policy established | [Editorial style](EDITORIAL-STYLE.md), commit [543aace](https://github.com/NixMcRetro/GeoCities/commit/543aace9a6e4cc373fbd0ec21d9efd8890cc8cf2) |

The existing ~18 GB bounded collection is a research and validation test bed. It is not the eventual complete GeoCities archive. Original preservation, provenance, URL and temporal distinctions remain authoritative.

## 🔍 Current Archival Evidence

The frozen study sample contains **200 targets** drawn from **264,729 unique missing exact target strings** (604,346 missing occurrences across the studied baseline). Eight strata contribute 6,127 occurrences; the largest sampled target contributes 4,925. This is a deliberate study sample, **not a random collection-wide recovery estimate**.

The public Arquivo.pt Geocities CDXJ index (6,261,558,739 bytes, SHA-256 `5e5f302cc5e873bbddc82b8a24c1ea379e766d3026f31ee9ee99b50554407dc2`) yielded **37 exact-URL targets**, **17 variant targets**, **two variant-only**, **39 with any hit**, and **161 without a hit in this index**. Fourteen exact targets contain 23 digest-conflict groups. Index hits are candidate evidence, not verified original payloads; no-hit here does not prove global historical absence.

GEO56.1 recovered the 23 exact targets **without** digest conflicts. The owner approved exactly 28 sequential HTTPS original-payload requests, and all returned HTTP 200, correct MIME and magic, archived Base32 SHA-1 matches, and independently verified SHA-256 checks. The 28 retained record bodies total **464,688 bytes**, representing **272,280 unique target-payload bytes**, including five byte-identical duplicate-record pairs. Content remained unrendered and unexecuted, and no recovery was applied to reconstructed sites or frozen research inputs. Archive digest agreement is not independent proof of authenticity against the original servers, and Arquivo.pt capture timestamps may be folder-derived.

## 🚧 Holds and Boundaries

- **GEO58:** Investigating the 14 exact targets with conflicting archive digests is the suggested next milestone, **not authorised retrieval**. All historical versions and their provenance must be preserved without automatically choosing a winner.
- **Stage A, Stage A2, Stage B, Stage C, M0-M4 real evaluation, scoring and holdout:** HOLD. The private human-review preflight currently requires a completed human-adjudicated truth freeze. No manual 200-item workload should be assumed as the owner's immediate task; any experimental redesign requires independent approval and protection of frozen evidence.
- **Other collections:** The two variant-only targets, 161 Arquivo.pt no-hit targets, wider Internet Archive/OoCities discovery, and full-scale 264,729-target offline matching remain separate proposals.
- **Privacy:** Public GitHub contains aggregates only. Private URLs, detailed provenance and preserved bytes remain in restricted Samsung evidence layers. The earlier GEO56.1 disclosure approval covered only its exact 23 URLs and 28 timestamped requests.
- **Operations:** No unapproved archive download, NAS mount, USB transfer, package installation, second OpenCode process, background service change, archived-code execution, public live-web substitution, destructive cleanup or Mainframe integration.

## 🛠️ Host and Recovery Context

The N100 is an Ubuntu 26.04.1 development host with a mounted encrypted Samsung ext4 filesystem at `/srv/geocities`. GEO49 migrations and cleanup are owner-accepted; GEO51's single `geocities-opencode.service` provides the existing loopback OpenCode listener. Original sources and preservation holdings are not to be mutated. The Mac-side NAS is not mounted on the N100, and its reported ~703.75 GiB inventory is not independent content-fixity proof. Research and recovery evidence is privately stored on the Samsung volume. Mainframe is a separate project and must not be disrupted.

DeepSeek carries out bounded GeoCities research and implementation in the existing OpenCode Desktop workflow. ChatGPT reviews the evidence, checks public repo state and maintains the private Google Drive handover. Avoid duplicative engineering or unnecessary owner terminal steps. Follow [AGENTS.md](../AGENTS.md) and [EDITORIAL-STYLE.md](EDITORIAL-STYLE.md): Australian English, Title Case headings, selective emojis, no em dashes, en dashes or middle dots in ordinary prose, and unchanged technical evidence.

## 🗺️ Proposed Next Gate: GEO58

Before any further private-target network request:

1. Review GEO55 and GEO56 evidence and researched Arquivo.pt access conditions without contacting private targets.
2. Enumerate the 14 conflict targets' distinct digest/version groupings and revisit relationships **privately**, including all dates and uncertainty; do not select a preferred version.
3. Estimate a bounded retrieval set and total requests, transfer and resource budgets, expected disclosures, safety controls and independent verification.
4. Present an explicit owner approval request for the exact new scope. **Stop before retrieval.**
5. Only after separate approval, preserve every retrieved version as a separate, read-only external-recovery artefact with hashes and provenance, retaining all contradictions and errors. Report aggregate results publicly.

GEO59 whole-index scaling and GEO60 safe reconstruction integration are potential future labels, not approved implementation gates.

## 📚 Resume Without Repeating Previous Work

Read the [README](../README.md), [AGENTS.md](../AGENTS.md), [editorial standard](EDITORIAL-STYLE.md), [current status](CURRENT-STATUS.md), [full handover](HANDOVER.md), [roadmap](ROADMAP.md), [GEO55](GEO55-EXTERNAL-EVIDENCE-PILOT.md) and [GEO56](GEO56-PAYLOAD-RECOVERY-PILOT.md). Then consult the latest **private, owner-only Google Drive GeoCities handover** for exact local evidence paths, prior approval gates, reported digests and investigation history. Do not publish its private contents.

On resumption, verify fresh `main` and applicable CI, preserve existing locks, and return a narrow GEO58 research and approval plan. No new host or external retrieval authorisation is implied by this checkpoint.
