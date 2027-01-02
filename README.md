# 🌐 GeoCities Reconstruction

> Rebuilding a little corner of the old web, one preserved file at a time.

[![Status: Alpha](https://img.shields.io/badge/status-alpha-orange.svg)](docs/CURRENT-STATUS.md)
[![Licence: AGPL-3.0-or-later](https://img.shields.io/badge/licence-AGPL--3.0--or--later-blue.svg)](agpl3.txt)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-yellow.svg)](https://www.python.org/)
[![Target: Ubuntu 26.04](https://img.shields.io/badge/target-Ubuntu%2026.04-E95420.svg)](docs/ALPHA.md)
[![Ubuntu 26.04 compatibility](https://github.com/NixMcRetro/GeoCities/actions/workflows/compatibility.yml/badge.svg)](https://github.com/NixMcRetro/GeoCities/actions/workflows/compatibility.yml)

**A preservation-first reconstruction toolkit for the Archive Team GeoCities
collections, bringing the 2022 preservation work forward to current operating
systems.**

> 🏗️ Under construction since 2022. Unlike some 1990s homepages, this one comes
> with checksums.

## 🧭 Start Here and Reading Path

1. Read [Current Project Status](docs/CURRENT-STATUS.md) for the concise current state, active work packages and holds.
2. Read the [GEO60 strategic review](docs/GEO60-STRATEGIC-REVIEW.md) for the accepted Option C balanced incremental direction, W1-W5 sequence, long-term viability assessment and owner decisions.
3. Read [Architecture](docs/ARCHITECTURE.md) and [Glossary](docs/GLOSSARY.md) for how the platform is organised and the vocabulary used across documents.
4. Review [W2 reproducible test-bed demonstration](docs/W2-REPRODUCIBLE-TEST-BED-DEMONSTRATION.md), the [W3 evidence and uncertainty architecture proposal](docs/W3-EVIDENCE-AND-UNCERTAINTY-ARCHITECTURE-PROPOSAL.md), the [W3 evidence record specification](docs/W3-EVIDENCE-RECORD-SPEC.md), [W3 prototype results](docs/W3-RESEARCH-PROTOTYPE-RESULTS.md), [GEO60.3 review](docs/W3-INDEPENDENT-CONFORMANCE-REVIEW.md), [W4 selective adjudication research](docs/W4-SELECTIVE-ADJUDICATION-RESEARCH.md)/[proposal](docs/W4-SELECTIVE-ADJUDICATION-PROPOSAL.md), the [W4 synthetic demonstration protocol](docs/W4-SYNTHETIC-DEMONSTRATION-PROTOCOL.md)/[results](docs/W4-SYNTHETIC-DEMONSTRATION-RESULTS.md), and the [W5 partitioned-scale research](docs/W5-PARTITIONED-SCALE-RESEARCH.md)/[proposal](docs/W5-PARTITIONED-SCALE-PROPOSAL.md).
5. Check [Licensing and Attribution](docs/LICENSING-AND-ATTRIBUTION.md), [Negative Results and Rejected Approaches](docs/NEGATIVE-RESULTS-AND-REJECTED-APPROACHES.md), [Research Register](docs/RESEARCH-REGISTER.md) and [Roadmap](docs/ROADMAP.md).
6. Use the dated GEO55-GEO60 and specialist reports for evidence and history. Dated reports remain authoritative for their own results and limitations, but historical instructions inside them do not override current status or holds.

## 🌐 What Is This Project?

GeoCities was one of the early web's largest communities: a vast patchwork of
personal homepages, fan shrines, diaries, businesses and neighbourhoods, built
by people who were figuring out the web as they went. When the service closed
in 2009, Archive Team and volunteers raced to save as much of it as they could.

This project turns those preserved collections into a **historically faithful,
private, browsable reconstruction**. It is not just an unzipper or a static
mirror. Real GeoCities archives are messy: filenames collide, URLs disagree about
case, images hide on shared platform hosts, pages point to vanished neighbours,
and several archives overlap or disagree about the same file. Reconstruction
means understanding that history instead of flattening it.

The project is currently in **alpha**. The bounded source collection of about
18 GB is a **research, development and validation test bed** for a much larger
goal: a private reconstruction that can eventually incorporate the full Archive
Team collection and complementary sources. Successful browsing of the current
collection is an interim milestone, not the finish line.

Our longer-term ambition is a **credible reference implementation for
evidence-driven historical web reconstruction**: transparent provenance,
reproducible and independently verifiable results, non-destructive preservation
of conflicting versions, open documented formats and modular components that
can be reused by other historical web preservation initiatives where genuinely
useful. That ambition must be balanced against delivery: no abstraction without
a real preservation need, and no recovered page at the expense of historical
fidelity.

## 🏛️ Digital Archaeology

The early web was not just a prototype for today's internet. It was a place with
its own culture: hand-coded HTML, animated envelope GIFs, MIDI soundtracks,
guestbooks, webrings, blinking text and homepages devoted to very specific
interests. Those pages are primary sources for internet history, design history
and ordinary people's lives.

Traditional web archives preserve the raw material. This project works on the
next question: **can we make it usable again without pretending it was cleaner
or more consistent than it really was?** That means keeping the original bytes,
the original names, the uncertain edges and the evidence for every decision. It
also means accepting that some things are gone, and that a missing image is
better than confidently showing the wrong one.

## 💾 Preserving the Early Web

The source collections include the Archive Team GeoCities Snapshot, Chronomex,
JCN Grab, Latecomer and Santiago Grab. Each has its own history, completeness
and limitations, and published fixity still needs independent verification.

Our working rules are straightforward:

- **Originals are immutable.** Archived bytes, raw filename bytes, case,
  timestamps, duplicate occurrences and source provenance are retained.
- **Nothing is flattened silently.** Conflicting captures, versions and
  ambiguous aliases stay distinct unless there is evidence to relate them.
- **Archived pages are data, not code.** Preserved scripts are never executed,
  and there is no live-web fallback.
- **Private evidence stays private.** Archive contents, real inventories, target
  URLs and detailed evidence remain outside public Git. Only aggregate findings
  belong in the repository.

## 🔍 Recovering Lost Resources

Most reconstruction effort goes into the gaps: missing images, broken relative
links, shared GeoCities graphics, altered paths, case differences, redirects,
username and neighbourhood moves, and resources that changed over time.

Our approach is evidence-first:

1. Resolve the literal reference and preserve the original URL identity.
2. Look for exact, temporally appropriate matches first.
3. Record aliases, redirects and migrations only when archival evidence supports
   them, with time bounds and confidence.
4. Distinguish byte-identical content from merely similar content.
5. Keep ambiguity visible. Never auto-substitute a candidate or invent a
   cross-period combination.

**An index hit is a lead, not a recovery.** It becomes a recovered resource only
after the original payload is retrieved, checked and recorded with provenance.
That distinction is built into our reporting.

The GEO55 Arquivo.pt index pilot is a good example:

| What We Checked | Verified Result |
| --- | --- |
| Frozen 200-target sample | 8 strata and 6,127 provenance occurrences |
| Targets with at least one index candidate | **39 of 200** (37 exact-URL, 17 variant, 2 variant-only) |
| Targets with no hit in this index | **161 of 200** (unresolved, not proof of absence) |
| Digest-conflict groups | 23 groups affecting 14 targets; all candidates kept separate |
| GEO56.1 records recovered and verified | **28 of 28** exact records across 23 targets |

GEO56.1 received specific owner approval and completed the bounded first batch:
28 sequential HTTPS GET requests for 23 exact targets without digest conflicts
(28 records, 0 revisit records). All 28 raw response bodies matched the CDXJ
archive digest (Base32 SHA-1), expected Content-Type and payload magic; all
responses used identity content encoding, and independent SHA-256 was recorded.
A total of **464,688 bytes** was received and preserved privately in a separate
external-recovery evidence layer. Five targets had two byte-identical records;
every version was preserved separately. No payload was rendered or executed, and
no substitution occurred. The 14 digest-conflict targets, variant-only targets
and wider external searches remain outside the approval. See the
[GEO55 external evidence pilot](docs/GEO55-EXTERNAL-EVIDENCE-PILOT.md) and
[GEO56 payload recovery pilot](docs/GEO56-PAYLOAD-RECOVERY-PILOT.md).

## 🧩 How Reconstruction Works

The pipeline is designed to be resumable, auditable and reversible:

1. **Verify and inventory.** Read-only preflight checks source roots and builds a
   manifest with raw path bytes, sizes and SHA-256 hashes.
2. **Preserve every occurrence.** Sources, members, duplicate captures and
   conflicting representations remain identifiable.
3. **Reconstruct conservatively.** HTML, CSS and assets are rebuilt from
   verified original payloads without erasing conflicts or mixing incompatible
   dates.
4. **Audit historical references.** Reference, redirect and missing-resource
   audits turn real test-bed quirks into measurable research leads and synthetic
   regression fixtures.
5. **Evaluate before trusting.** Frozen inputs, private labels, negative controls
   and synthetic benchmarks measure false positives and temporal validity, not
   just the percentage of links that appear to resolve.
6. **Browse privately.** A bounded loopback preview demonstrates the result;
   public deployment and archived-code execution remain outside scope.

## 📊 Project Progress

| Area | Verified Status |
| --- | --- |
| Phase | **Alpha**, preservation-first and private by default |
| Bounded real pilot | A private HTTP pilot served archived HTML and assets, including international GeoCities hosts, on 14th December 2026. Operator-reported functional milestone; not complete restoration or production acceptance. |
| Test-bed baseline | 82,071 entries, 77,521 regular files, 70,310 distinct payloads, 30,959 HTML pages plus 60 CSS sources, 2,350 browser candidate site groups across 27 hosts |
| Reference research | 1,057,027 parsed reference occurrences; 604,346 missing references including 483 conflicts; 978 exact-URL conflict keys; 192 meta-refresh elements classified |
| External evidence | GEO55 offline Arquivo.pt index pilot complete: 39 of 200 sample targets have at least one index candidate. GEO56.1 and GEO58.1 recovered **60 approved record bodies representing 55 unique verified payloads** across **37/37 exact-hit sample targets**; all archive digests, expected Content-Type/magic and bounded request controls matched, with 5 duplicate records retained separately. GEO59 completed the offline whole-index census of the **6,261,558,739-byte** Arquivo.pt index (**18,338,146 records**), context-bound comparator hardening and validation pre-registration. **GEO59.1 retrieval remains unapproved and unexecuted.** |
| Conflict and safety research | GEO58.3 conflict closure: 14 conflict targets, 32 verified payloads, 24 pairs, 23 attributed-footer token-only near-duplicates and 1 meaningful difference, bounded to that sample. GEO59 comparator: 27/27 synthetic tests including legacy HTML context, complete rule identity and field predicates; research-only, not a production policy. |
| Storage migration | Migration to the dedicated encrypted research workspace accepted under GEO51 Gate 1; Gate 2 cleanup complete and owner-accepted on 2nd January 2027; reboot/crash recovery checks remain deferred maintenance |
| Recovery study | R10/R3 Phase 0 sampling, Phase 1 synthetic hardening and Phase 2 target-truth preparation complete and privately frozen; Stage A and real M0 to M4 execution remain on **HOLD**; owner has rejected bulk manual review of 200 labels |
| Current direction and work packages | **Option C balanced incremental delivery accepted** with the Long-Term Preservation and Open Development Mandate; W1-W5 accepted as the development sequence subject to documented boundaries. W1 planning consolidation and W2 reproducible demonstration are complete; W3 research-only prototype and GEO60.3 review corrections are published and conditionally accepted as a research-only baseline without activation; W4 selective adjudication research/proposal and the GEO61.1 dependency-free synthetic demonstration (`G0`/`G1`/`G3`) are complete on invented synthetic data only (`G2` HOLD, `G4` pending), with 103/108 useful coverage, 40 evaluation simulated touches, 0 incorrect automated acceptances, 0 network attempts and byte-identical deterministic roots across two pinned runs; GEO62 W5 partitioned-scale and local evidence supplement research/proposal are complete for independent review only, with no implementation, demonstration or real local metadata scan and W5.1 recommended as the next bounded gate subject to review and approval. See [GEO60 strategic review](docs/GEO60-STRATEGIC-REVIEW.md), [W3 prototype results](docs/W3-RESEARCH-PROTOTYPE-RESULTS.md), [W4 synthetic results](docs/W4-SYNTHETIC-DEMONSTRATION-RESULTS.md) and [W5 research](docs/W5-PARTITIONED-SCALE-RESEARCH.md). |
| Synthetic validation | Current hosted CI run [53298013815](https://github.com/NixMcRetro/GeoCities/actions/runs/53298013815): all six Ubuntu 26.04 compatibility jobs (non-scale plus near-ceiling, dense, expanded, larger and other scale shards) passed at code commit `1410272` (GEO61.1 W4 synthetic demonstration); follow-up run [53299077013](https://github.com/NixMcRetro/GeoCities/actions/runs/53299077013) at results commit `56995f6` also passed all six jobs. Repository discovery contains 85 test modules and 566 test methods. GEO62 W5 research/proposal are Markdown-only planning changes and do not alter the code/test baseline or trigger code CI; exact run logs and historical baselines remain in [Current Project Status](docs/CURRENT-STATUS.md). |

See [Current Project Status](docs/CURRENT-STATUS.md) for the full dated record,
CI references, limitations and approval gates.

## 🛠️ Technology and Architecture

- **Platform:** Ubuntu Server 26.04.1 LTS (x86-64), with Ubuntu 26.04 container
  CI. Python 3.12+ standard library covers the current pilot.
- **Storage research:** SQLite catalogues, content-addressed payload objects,
  explicit manifests and reproducible benchmarks. V1 remains the default
  catalogue layout; V2 and V3 are opt-in experimental formats with synthetic
  parity evidence.
- **Private presentation:** the alpha uses a temporary loopback HTTP server.
  Apache is the preferred future deployment target, but no public deployment or
  production backend is selected.
- **Verification:** deterministic synthetic fixtures, independent parser and
  resolver checks, archive pins, workspace verification and explicit receipts.
  No synthetic success is promoted to native-scale or production acceptance
  without separate evidence.

## 🗺️ Roadmap

**Option C balanced incremental delivery has been accepted as the strategic direction**, together with the Long-Term Preservation and Open Development Mandate and the W1-W5 development sequence, subject to each package's documented implementation and approval boundaries. The sequence is: **W1 planning consolidation (complete); W2 reproducible private test-bed demonstration (complete); W3 evidence/uncertainty prototype and GEO60.3 review (complete, conditionally accepted research-only baseline, not activated); W4 selective adjudication research/planning and GEO61.1 dependency-free synthetic demonstration (complete synthetic `G0`/`G1`/`G3`; `G2` HOLD; `G4` pending; no real R10/R3 evaluation); GEO62 W5 partitioned-scale and local evidence supplement research/proposal (complete for independent review only; no implementation, demonstration or real local metadata scan; W5.1 pending separate review and approval).** External retrieval and full-collection expansion remain separate gates, and all existing HOLD conditions remain in force.

1. **W1 planning consolidation** established the current reading path, glossary, licensing/attribution boundaries and negative-results index while preserving historical evidence and untracked drafts.
2. **W2 demonstration** provides verified public synthetic reproduction and read-only private test-bed verification.
3. **W3 research-only prototype and GEO60.3 review** completed standards research, specification 1.1, synthetic fixtures, producer/adapter/verifier, adversarial review and privacy threat model; W3 received conditional research-only acceptance with additional resource/correlation findings carried to W5. It remains **not activated** in production, browsing or selection policy.
4. **Keep R10/R3 frozen on HOLD** unless a separately pre-registered future methodology is authorised. W4 research, proposal and the GEO61.1 dependency-free synthetic demonstration exercise evidence-first selective adjudication mechanics on invented synthetic data only; no real adjudication, real evaluation or frozen-study change is authorised or executed, `G2` remains HOLD and `G4` independent review and owner decision remain pending.
5. **Plan for scale, open interfaces, backup and long-term stewardship separately.** GEO62 W5 research/proposal now proposes immutable canonical hash-bucket segments, rebuildable SQLite indexes, disk-backed global verification, append-only recovery/publication controls and a separate local candidate discovery architecture, with W5.1 synthetic implementation recommended only after review and approval. No W5 code exists yet; full-collection scalability remains unproven, the 1 TB source and 2 TB working drives are not installed, no substantial download or erasure decision is authorised, and GEO59.1 retrieval remains a separate unapproved gate.

See [W2 demonstration](docs/W2-REPRODUCIBLE-TEST-BED-DEMONSTRATION.md), [W3 proposal](docs/W3-EVIDENCE-AND-UNCERTAINTY-ARCHITECTURE-PROPOSAL.md), [W4 research](docs/W4-SELECTIVE-ADJUDICATION-RESEARCH.md), [W4 proposal](docs/W4-SELECTIVE-ADJUDICATION-PROPOSAL.md), [W4 synthetic protocol](docs/W4-SYNTHETIC-DEMONSTRATION-PROTOCOL.md), [W4 synthetic results](docs/W4-SYNTHETIC-DEMONSTRATION-RESULTS.md), [W5 research](docs/W5-PARTITIONED-SCALE-RESEARCH.md), [W5 proposal](docs/W5-PARTITIONED-SCALE-PROPOSAL.md), the [roadmap](docs/ROADMAP.md), [GEO60 strategic review](docs/GEO60-STRATEGIC-REVIEW.md) and [research register](docs/RESEARCH-REGISTER.md).

## 🚀 Try It

Generate a fictional synthetic demonstration and run the test suite from the
repository root:

```sh
python3 -m geocities_rebuild.demo /tmp/geocities-demo
python3 -m unittest discover -s tests -v
```

The demo refuses an existing output directory. The original read-only inventory
CLI is also available:

```sh
python3 scripts/create_fixture.py /tmp/geocities-fixture
python3 -m geocities_rebuild preflight --source /tmp/geocities-fixture
python3 -m geocities_rebuild scan --source /tmp/geocities-fixture --output /tmp/geocities-test.manifest.json
```

See the [alpha instructions](docs/ALPHA.md) for the bounded real-data pilot.
Keep source collections immutable, use a separate working directory on a
case-sensitive filesystem, verify available storage, and never expose the
preview publicly.

## 📚 Documentation

| Document | What It Covers |
| --- | --- |
| [Current Project Status](docs/CURRENT-STATUS.md) | Current snapshot, accepted milestones, active work, blockers and dated history |
| [Technical Handover](docs/HANDOVER.md) | Restart context, decisions and operational cautions |
| [Architecture](docs/ARCHITECTURE.md) | Design boundaries, storage research and planned publication model |
| [Roadmap](docs/ROADMAP.md) | Priorities, evidence-dependent work and long-term direction |
| [Research Register](docs/RESEARCH-REGISTER.md) | Sources, findings, unresolved questions and prioritised experiments |
| [Scope Assessment](docs/SCOPE-ASSESSMENT.md) | What the current test bed can do and what future expansion needs |
| [Preservation Audit](docs/PRESERVATION-AUDIT.md) | Source provenance, reproducibility, missing material and erasure gates |
| [Historical Addressing](docs/HISTORICAL-ADDRESSING-AND-RESOLUTION.md) | URL resolution, shared resources and identity research requirements |
| [Alpha Guide](docs/ALPHA.md) | Bounded pilot scope and how to run it |
| [Agent Instructions](AGENTS.md) | Contributor and safety contract for humans and coding agents |
| [Editorial Style](docs/EDITORIAL-STYLE.md) | Australian English, voice, typography, emoji and historical-accuracy standard for project prose |
| [GEO55 External Evidence Pilot](docs/GEO55-EXTERNAL-EVIDENCE-PILOT.md) | Privacy-safe aggregate results of the offline Arquivo.pt index lookup |
| [GEO56 Payload Recovery Pilot](docs/GEO56-PAYLOAD-RECOVERY-PILOT.md) | Approved bounded historical payload recovery and verified aggregate results |
| [GEO58.3 Research Closure](docs/GEO58.3-RESEARCH-CLOSURE.md) | Consolidated conflict recovery, comparison findings, corrected totals and interpretation limits |
| [GEO59 Offline Safety Census](docs/GEO59-OFFLINE-EVIDENCE-SAFETY-CENSUS.md) | Whole-index census, context-bound comparator, validation pre-registration and unapproved GEO59.1 gate |
| [GEO60 Strategic Review](docs/GEO60-STRATEGIC-REVIEW.md) | Accepted Option C direction, feature map audit, architecture review, long-term viability, source strategy and W1-W5 boundaries |
| [Glossary](docs/GLOSSARY.md) | Shared terminology for preservation, identity, evidence and work packages |
| [Licensing and Attribution](docs/LICENSING-AND-ATTRIBUTION.md) | AGPL software licence, archive-content boundaries, attribution and third-party policy |
| [Negative Results and Rejected Approaches](docs/NEGATIVE-RESULTS-AND-REJECTED-APPROACHES.md) | Explicit index of rejected approaches, corrected failures and unresolved matters |
| [W2 Reproducible Test-Bed Demonstration](docs/W2-REPRODUCIBLE-TEST-BED-DEMONSTRATION.md) | Public synthetic reproduction and private read-only verification baseline |
| [W3 Evidence and Uncertainty Architecture Proposal](docs/W3-EVIDENCE-AND-UNCERTAINTY-ARCHITECTURE-PROPOSAL.md) | Initial research-first proposal for versioned evidence records, interfaces, migration and verification |
| [W3 Evidence Record Specification 1.1](docs/W3-EVIDENCE-RECORD-SPEC.md) | Research-only minimal versioned record, canonicalisation, identity, public disclosure and migration specification |
| [W3 Standards Research](docs/W3-STANDARDS-RESEARCH.md) | Verified standards, version, licence, maintenance and implementation research for W3 |
| [W3 Research Prototype Results](docs/W3-RESEARCH-PROTOTYPE-RESULTS.md) | Synthetic goldens, adversarial tests, independent verification and bounded retained-baseline measurements; research-only |
| [GEO60.3 Independent Conformance Review](docs/W3-INDEPENDENT-CONFORMANCE-REVIEW.md) | W3 adversarial findings, privacy corrections, conditional acceptance record and additional findings |
| [W3 Privacy Threat Model](docs/W3-PRIVACY-THREAT-MODEL.md) | Correlation/leakage threat model, withdrawn projection risks and public disclosure safeguards |
| [W4 Selective Adjudication Research](docs/W4-SELECTIVE-ADJUDICATION-RESEARCH.md) | Comparative methods/software/local-model and hardware assessment for human-review bottleneck |
| [W4 Selective Adjudication Proposal](docs/W4-SELECTIVE-ADJUDICATION-PROPOSAL.md) | Proposed methodology, synthetic demonstration protocol, risk register, acceptance criteria and post-demonstration risk update |
| [W4 Synthetic Demonstration Protocol](docs/W4-SYNTHETIC-DEMONSTRATION-PROTOCOL.md) | Frozen G0 protocol, fixture identities, rules, simulated reviewer mechanics, controls and acceptance matrix |
| [W4 Synthetic Demonstration Results](docs/W4-SYNTHETIC-DEMONSTRATION-RESULTS.md) | Public-safe G1/G3 synthetic results, workload, controls, acceptance matrix and resource evidence |
| [W5 Partitioned-Scale Research](docs/W5-PARTITIONED-SCALE-RESEARCH.md) | W5 resource findings, comparative software/standards and storage assessment, and local evidence discovery architecture |
| [W5 Partitioned-Scale Proposal](docs/W5-PARTITIONED-SCALE-PROPOSAL.md) | Proposed partitioned architecture, risk/failure-mode register, synthetic demonstration protocol, acceptance criteria and staged recommendation |
| [Historical 2022 Implementation](https://github.com/NixMcRetro/GeoCities/tree/2022-archived) | Preserved original pipeline and history; do not execute unreviewed scripts |

## 🛡️ Preservation Principles

- **Preserve originals.** Never mutate archived data, discard conflicting
  variants or treat a derived reconstruction as the source.
- **Show the evidence.** Every inference keeps its original reference, reason,
  confidence and temporal context. Decisions must be reversible and auditable.
- **Prefer missing to misleading.** A visibly missing resource is better than a
  confident wrong substitution or an impossible composite page.
- **Keep the human scale.** GeoCities was made by people. Reconstruction should
  make their pages legible and explorable without erasing the odd corners.
- **Respect privacy and security.** No private archive inventories, real target
  lists, credentials or detailed evidence in public Git. Treat external archival
  content as untrusted data.
- **Ask before crossing boundaries.** No bulk downloads, original archive
  downloads, package or infrastructure changes, public deployment or
  destructive cleanup without specific approval.

## 🏛️ A Little History

This repository descends from [Dragan Espenschied's original work](https://github.com/despens/Geocities),
through `kyledrake/Geocities`, and the contributions to One Terabyte of Kilobyte
Age. Nix McRetro's 2022 reconstruction pipeline expanded that work across
multiple Archive Team collections. Historical scripts and their history remain
in the [2022-archived branch](https://github.com/NixMcRetro/GeoCities/tree/2022-archived).
Do not execute unreviewed legacy scripts against originals.

## 📜 Licence

The reconstruction software is licensed under
[AGPL-3.0-or-later](agpl3.txt). Preserve the [original copyright notice](LICENSE)
and contributor credits.

If you modify the software and people interact with your version over a
network, [section 13 of the AGPL](agpl3.txt#L540) requires you to prominently
offer those users the corresponding source for that version at no charge.

The archive collections are held separately. Each archived website retains its
own copyright and permissions.

**The old web deserves a second life. 💾**
