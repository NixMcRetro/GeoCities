# 🔄 GEO62.1 To GEO63 — GeoCities Dev Assistant #10→#11 Restart Checkpoint

_Last reconciled: 3 January 2027 AEDT. This is a point-in-time public-safe checkpoint, not a W5.1 completion certificate._

## Current Truth And Authority

**Observed GitHub `main` at handover creation:** `21e97835e11b732376f05e0e9d2cb5fe7618ad24` (commit: `fix: stream W5.1 input and receipt hashing in orchestrator`). This follows `b2ea1d96d9addfd22a0b36bb254c6189e3f39c2d`. **Recheck live `main` before acting**, because DeepSeek may publish the W5.1 results while this handover is being read.

The owner's last W5.1 report says **official v1.2 Run A completed, Run B was executing in the background**, and DeepSeek concurrently prepared results and updated project documentation with placeholders. Run B comparison, the results commit and its hosted CI, and the independent review ZIP were **not yet supplied or independently reviewed**. No W5.1 W5-AC1 to W5-AC12 final acceptance is recorded here. Do not start or duplicate DeepSeek's existing evaluation.

**Read order:** this restart note; `AGENTS.md`; `docs/CURRENT-STATUS.md`; `docs/HANDOVER.md`; `docs/ROADMAP.md`; `docs/ARCHITECTURE.md`; `docs/W5-PARTITIONED-SCALE-RESEARCH.md`; `docs/W5-PARTITIONED-SCALE-PROPOSAL.md`; `fixtures/w5/protocol.json`; W5 history and results after publication; earlier W3 and W4 reviews and `docs/GEO59-OFFLINE-EVIDENCE-SAFETY-CENSUS.md`; the **private controlling Google Drive document** (not mirrored to GitHub): https://docs.google.com/document/d/1qyWTJ6EqoWMEp6ux9fiW-vKyPXG1oWQMV34PMQL-X3o/edit.

## Completed And Accepted Foundations

- **GEO60 Option C** is owner-selected: balanced incremental delivery under the Long-Term Preservation and Open Development Mandate. Historical fidelity, original immutable evidence, uncertainty and conflicting versions, reproducibility, public-safe open methods, portable formats, research-first adoption, licensing, privacy, accessible-hardware operation and recovery take priority over rapid reconstruction.
- **W1 and W2:** documentation consolidation, synthetic routing pilot and bounded three-archive development test bed complete. Historical full-collection processing is not authorised.
- **W3 (GEO60.2 and 60.3):** evidence/provenance research prototype and schema 1.1 conformance/privacy corrections conditionally accepted **research-only**, not activated. Independent W3 ZIP verification and 21 tests are recorded in the prior private checkpoint. W3 global graph RAM, whole-bundle disclosure and graph-correlation concerns motivated W5.
- **W4 (GEO61 and GEO61.1):** selective evidence-first tiers and invented synthetic demonstration conditionally accepted research-only. 168 invented packets, 103/108 useful outcomes, zero incorrect automated acceptances within fixtures, simulated review touches only, preservation of disagreements, independent verification and two CI runs are documented in W4 results. **G2 model work stays HOLD**, and no W4 demonstration proves real historical identity.

## GEO62 W5 Research And W5.1 Execution In Flight

**GEO62 W5 research/planning** completed in public commit `7f35814dc2082db6b482b2657dea51d235b5911d`. The 28-entry planning ZIP (reported SHA-256 `7195b1040c5d3045a5b60eb0009c7ccc6a1d966e616504295c123725604e0cff`) was supplied and independently reviewed for package integrity; architecture was conditionally supported with targeted refinements. That was a planning gate only.

**W5.1** is a separate synthetic-only implementation: immutable canonical JSONL segments in deterministic hash buckets, separate logical/edge/layout roots, rebuildable SQLite indexes, disk-backed global integrity verification, append-only generations, deterministic streaming disclosure, independent verifier, recovery/fault controls and N100 memory/disk/thermal limits. Read current `fixtures/w5/protocol.json`: protocol **v1.2**, preregistered synthetic scenarios S1–S10 including 30k/120k records and incremental S10, twelve acceptance criteria W5-AC1..W5-AC12. The protocol explicitly distinguishes synthetic application-fault testing from physical power-loss guarantees and states that privacy correlation risk remains.

**Commit and failure history, preserve exactly:**
- Initial implementation `d85069053c4d5fd5eaf759bba3d17b6e73c0289c`.
- Synthetic generator corrections `0e4fa58b98d66eb6c5850b0d20f4f8867b9e16d8` (v1.1) and `9d38c9217f40d9c0a190d9ba1f6b91d244976141` (v1.2). Historical failures are not quietly erased.
- Harness workspace accounting rejected intentional symlink adversarial controls after scenarios/controls passed. Retained `fixtures/w5/history/v1.2-failed-harness-run-a.json`; correction `9db329c473ac252d103cf0337e4bb0f77c36c2c5` excludes symlinks only in `controls/`; DeepSeek reported 12/12 tests.
- A later official attempt failed **W5-AC2**, despite other scenarios/controls, because the orchestrator used whole-file reads for deterministic manifest hashing and inflated parent/inherited-child RSS. Retained `fixtures/w5/history/v1.2-memory-measurement-failed-run-a.json`, whose stored result explicitly records AC2 false. Streaming 1 MiB hashing correction `b2ea1d96d9addfd22a0b36bb254c6189e3f39c2d`; DeepSeek reported 13/13 tests.
- Additional commit `21e97835e11b732376f05e0e9d2cb5fe7618ad24` streams W5.1 **input and receipt hashing** in the orchestrator; it is newer than the most recent owner's pasted status. Hosted push CI run **53323166446** at this commit was independently checked: all six jobs **success**. This is code CI, **not** an official two-run W5.1 acceptance receipt.

**Owner's latest reported position:** Run B underway, Run A reported completed, old failed attempts retained; results prose and changes to README/Current Status/Handover/Roadmap/Architecture/Glossary/Research Register/Negative Results drafted locally with placeholders, not yet verified as a final results commit. Do not modify those active DeepSeek target documents concurrently. As of this checkpoint, published `docs/CURRENT-STATUS.md` and `docs/HANDOVER.md` remain older GEO62 planning text: they are historical and are not a reliable indicator that W5.1 is unstarted.

## Concurrent Autonomous Research: Do Not Duplicate Or Promote

The owner separately **submitted** a bounded, research-only **future W5.2 local evidence discovery** investigation (maintained WARC/CDXJ metadata tools, exact URL bytes, uncertain capture time, duplicate/conflict groups, cross-collection candidates, private SQLite discovery indexes, preservation ethics). In addition the owner received an overnight **strategic research** prompt covering long-term preservation/storage, adjudication intelligence, QA, public access and technical sustainability. Actual completion, deliverables and machine/session placement are **not verified**; do not invent their outputs or treat the provisional W6–W10 research labels as approved milestones. These assignments prohibit implementation, real scans, packages, GitHub writes and N100 interference. Avoid overlapping instructions; review actual reports when presented.

## Hard Holds And Custody

- **GEO59.1:** separate private, proposed external-evidence request manifest only, no owner approval, no retrieval, preflight or external requests. Its private targets, digests/locators and proposed manifest must not be republished here.
- **R10/R3:** frozen 200-target sample, private truth, Stage A/A2/M0–M4, holdout, adjudication and real scoring remain HOLD. W4 synthetic results do not resolve those targets; no bulk manual review requested.
- **W3 activation, W4 G2, W5.2 real metadata scans, real disclosure, reconstruction integration, production, live fallback, automatic substitution, infrastructure changes, NAS/planned-drive changes, Mainframe and Restricted** remain HOLD.
- N100 Ubuntu 26.04.1, 4 cores/16 GiB RAM, no GPU, Samsung LUKS-backed `/srv/geocities`, existing loopback GeoCities service. Preserve the 32 migrated research trees, original archive bytes, backup/receipts, and seven reported untracked GEO58 drafts. No host reboot, mount/service/Docker/privileged changes, source/archive execution, destructive cleanup, package/model installation or heavy concurrent benchmark without explicit new permission. No publication of private evidence. Keep temperature/noise and disk costs controlled.
- Maintain source/derived separation, evidence uncertainty, no unsupported historical authenticity claims, licence/attribution boundaries, no automatic identity reconciliation.

## Next Chat: Exact Working Procedure

1. Read this public note and the newest appended **private controlling Drive checkpoint** in full. Reconcile `main` **at the time of reading**, not the pinned hash above, and distinguish committed records from the user's latest running-job report.
2. Obtain the **actual W5.1 official Run B completion**, the two-run comparison, results commit, hosted CI, signed or hashed review receipt and self-contained ZIP. If still running, **do not interrupt or duplicate** it.
3. Independently verify frozen protocol version/hash, scenario roots across runs, W5-AC1..AC12 evidence, cumulative wall/memory/storage budgets, six CI jobs, symlink-only harness exception, streamed hashing, parent/child RSS accounting, fault-safety, deterministic hashes and all preserved failures. Record negative results. Request at most one bounded correction if warranted; do not rubber-stamp a passing summary.
4. Review the separate W5.2 research and overnight strategic report only if actually delivered. Resolve overlap and use research-first comparisons; **no implementation or roadmap promotion by implication**.
5. Update private/public milestone status only when genuinely complete and safe. DeepSeek normally owns active public engineering/result drafts, ChatGPT owns independent verification and private Google Drive continuity. Never silently alter active worktrees or bypass HOLDs.

**Editorial/owner preferences:** Nix McRetro in prose, `NixMcRetro` for GitHub account/paths; Australian English, Title Case headings, selective emojis, concise practical instructions, Instant/low cost, preserve all negative findings and original bytes; only executable commands intended for immediate owner use. No unnecessary owner manual tasks.

**Suggested first new-chat instruction:** “Continue GeoCities from the GEO62.1→GEO63 private Google Drive handover and public restart checkpoint. Read both fully, verify live GitHub main and W5.1 Run A/B state, then independently review the actual final W5.1 results and ZIP when available. The separate W5.2 and overnight strategic research tasks may still be running. Preserve all GEO59.1/R10/R3/production/infrastructure HOLDs; avoid duplicate work or touching active DeepSeek drafts.”

_This document records the observations available at publication, not permission to execute a new stage._
