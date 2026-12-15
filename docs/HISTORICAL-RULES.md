# Historical Rule Registry – evidence edition

**Status note (15th December 2026 AEDT):** Historical rule evidence remains review-only; no automatic rule adoption, no legacy execution, and full adjudication remains outstanding. See [Current Project Status](CURRENT-STATUS.md) for controlling operational status. Dated entries below are preserved evidence, not current branch or approval instructions.

13th December 2026. This is an inert, review-only registry, not a shell interpreter
or executable reconstruction policy. All records remain review_required.
No original archive or host was accessed.

## Pinned sources and coverage

- 2022-archived: 7dbc1807692c909450c8b93bc9ee2827c819cd37.
- WIP-Ubuntu-22.04: bc139883ffa584b838452b0cb40de6705e79f8fe.
- [2022 evidence](../research/historical-rules/2022-archived.json)
- [22.04 evidence](../research/historical-rules/WIP-Ubuntu-22.04.json)

Every nonblank, non-comment physical line of the five priority scripts is
retained verbatim, with its 1-based line number, lexical tags, preceding
comment-line references, source path, branch, commit and blob SHA. A line can
contain several commands, part of a continued command, loop control, or text;
counts are evidence records, not independent rules or files affected.
Comments remain in pinned originals. Exact-text multiset comparison is per
script, retaining repeated lines. It is not semantic equivalence.

| Script | 2022 | 22.04 | Exact shared | 2022 only | 22.04 only |
|---|---:|---:|---:|---:|---:|
| 006a-more-merging.sh | 316 | 316 | 136 | 180 | 180 |
| 006b-merge-regions.sh | 130 | 129 | 77 | 53 | 52 |
| 007-fix-filename-encodings.sh | 215 | 213 | 213 | 2 | 0 |
| 009-case-insensitivity-dirs.sh | 335 | 7 | 6 | 329 | 1 |
| 010-symlink-cancer.sh | 171 | 161 | 161 | 10 | 0 |
| Total | 1167 | 826 | 593 | 574 | 233 |

Both committed JSON files were fetched back and compared with every included
physical line and blob SHA from the ten pinned source files: 1,993 exact
records verified. Lexical removal tags: 562 archived and 225 WIP; encoding
tags: 207 each. These are textual indicators, not validated destructive
operations or approved rules.

## Inspection

From the development checkout, Python standard library only:

    python3 -m geocities_rebuild.historical_rules
    python3 -m unittest discover -s tests -v

The reader validates pinned metadata, exact counts, line ordering, allowed
fields, lexical tags, duplicate JSON keys and review-only status. It reports
counts without executing any shell text. It does not independently prove
the source line contents match Git; the one-time readback comparison above
did that. It is not an archive scanner or resolver. Never pipe the evidence
into a shell or use text as executable code.

## From evidence to reviewed rules

Next, create a separate declarative policy catalogue; do not alter evidence
status or generate shell commands. Each candidate must cite exact source
records and relevant comments, specify scope and original bytes, describe
the historical intent, indicate disagreements/uncertainty, and have a
synthetic acceptance fixture and explicit review decision. Use only
non-destructive typed operations (e.g. propose_alias, classify_capture,
record_variant, propose_encoding); no remove/move/overwrite primitives.
Default to retaining all originals, even for previously deleted material.

Priorities:
1. 007: site-specific encoding evidence and ambiguous names.
2. 009: query/index classification and removed cleanup entries.
3. 006a/006b: logical host/collection mappings, differing conflict directories.
4. 010: repeated-subtree and symlink-loop hypotheses, not blanket deletions.

Review the surrounding source comments, not just line text. Preserve
conflicting rules and removed lines until evidence supports a decision.
Build the deterministic synthetic storage corpus in parallel with policy
review; no full corpus processing, hardware changes or downloads. The
remaining scripts are mapped in LEGACY-AUDIT.md but not in this line registry.
