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
| External evidence | GEO55 offline Arquivo.pt pilot complete: 39 of 200 sample targets have at least one index candidate. Candidates only; payload retrieval handled separately by GEO56.1. |
| Payload recovery | GEO56.1 complete: **28 of 28** exact records across 23 targets verified as raw original payloads; all matched archive Base32 SHA-1, expected Content-Type and magic; **464,688 bytes** received and stored privately; 5 byte-identical two-record targets; 0 redirects or errors. |
| Storage migration | Migration to the dedicated encrypted research workspace accepted under GEO51 Gate 1; Gate 2 cleanup complete and owner-accepted on 2nd January 2027 |
| Recovery study | R10/R3 Phase 0 sampling and Phase 2 target-truth preparation complete and privately frozen; Stage A and real M0 to M4 execution remain on **HOLD** |
| Synthetic validation | Latest recorded cumulative baseline (15th December 2026): 410 test identities, 408 passed, 2 documented capability skips. Later hardening added targeted synthetic tests and CI runs. |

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

1. **Close preservation gaps.** Obtain independent off-device copies for the
   four restricted supplement archives and finish owner read-only diagnostics
   before treating any host as disposable. The original machine is not yet
   declared safe to erase.
2. **Build on the completed GEO56.1 batch.** The 23-target non-conflict batch is
   recovered and verified privately. No further external retrieval is approved.
   Any proposal for the 14 digest-conflict targets, variant-only targets or wider
   searches needs separate scoping and approval, with all conflict versions
   preserved and no automatic winner.
3. **Confirm the recovery study.** Complete owner and human confirmation of the
   frozen R10/R3 truth labels, then consider explicit Stage A approval. No real
   candidate generation or scoring runs before that approval.
4. **Research the hard historical problems.** Improve URL and identity evidence,
   temporal coherence, shared-resource recovery, archive handling and regression
   fixtures drawn from real quirks.
5. **Plan for scale, not now.** The planned dedicated 1 TB source and 2 TB
   working drives are not installed. Large-collection architecture and any
   substantial download remain future, separately approved work.

See the [roadmap](docs/ROADMAP.md) and [research register](docs/RESEARCH-REGISTER.md).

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
