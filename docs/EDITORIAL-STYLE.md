# ✍️ GeoCities Editorial Style

This is the authoritative editorial standard for human-authored prose in the
NixMcRetro/GeoCities repository. It keeps the documentation approachable,
consistent and enjoyable to read without weakening the technical record.

The [README](../README.md) is the visual and editorial reference. This guide
explains how to apply that voice across the repository and how to protect
evidence, code and immutable records from well-meaning prose edits.

## 1. Editorial Identity

Write in **Australian English** with a conversational, direct and technically
knowledgeable voice. The reader should feel like they are exploring a
fascinating restoration project with someone who enjoys the work and is honest
about its limits.

- Be friendly, curious and recognisably human.
- Be enthusiastic about digital archaeology, retro computing and early
  internet culture without turning into marketing copy.
- A little dry humour and self-deprecation is welcome. Never manufacture jokes,
  personal experiences, discoveries, results or emotional reactions.
- Be candid about mistakes, surprises, failed experiments, disagreements and
  unresolved mysteries.
- Use plain, direct sentences. Prefer concrete nouns and verbs over inflated
  technical or managerial language.
- Avoid repetitive stock openings, conclusions and rhetorical transitions such
  as "in today's fast-paced world", "it is worth noting" or "this begs the
  question".
- Keep operational runbooks, code documentation and experimental protocols
  direct and practical. Do not force blog-style first-person storytelling into
  documents where a command or a constraint matters more than a narrative.

## 2. Australian English

Use Australian English spelling and conventions in newly authored or
substantially revised prose:

- `-ise`, `-ised`, `-ising` and `-isation` rather than `-ize`, `-ized`,
  `-izing` and `-ization`: organise, normalise, serialise, canonicalisation.
- `-our` where standard: behaviour, colour, favour, labour, neighbour.
- `-re` where standard: centre, fibre, metre.
- `-ce` for nouns and `-se` for verbs where relevant: licence (noun),
  license (verb), practice (noun), practise (verb).
- Use `artefact` in ordinary prose when referring to historical or physical
  items. Preserve exact technical identifiers, filenames and quoted terms when
  they use another spelling.
- Use metric units and Australian date style. Headings and prose dates use
  ordinal day names, for example `2nd January 2027` or `14th December 2026`.
- Keep exact product names, historical terms, technical identifiers, source
  quotations, commands and citations unchanged even when they use other
  spelling or punctuation.

## 3. Typography and Protected Technical Text

For newly authored or revised ordinary prose:

- Do **not** use em dashes (`U+2014`), en dashes (`U+2013`) or middle dots
  (`U+00B7`).
- Prefer commas, colons, semicolons, parentheses or separate sentences. A
  plain ASCII hyphen is fine for compounds and simple separators.
- Do not create a mechanical global character ban. Punctuation inside protected
  technical text is part of the technical record.
- Preserve exact punctuation inside fenced code blocks, inline code, commands,
  paths, URLs, file names, hashes, commit IDs, machine-readable files, tables of
  raw output, citations, historical quotations and source evidence.
- Do not change spelling or punctuation inside quoted evidence, preserved
  captures, legal texts or API identifiers for editorial consistency.

## 4. Headings and Structure

- Use consistent **Title Case** for document titles, section headings and
  subheadings: capitalise principal words and leave short articles,
  conjunctions and prepositions lowercase unless they begin or end the heading.
- Preserve established brand styling, acronyms and technical identifiers such
  as `GeoCities`, `GEO56.1`, `OpenCode`, `SQLite` and `SQLite-CATALOGUE.md`.
- Keep headings concise and descriptive. Avoid decorative punctuation in
  headings.
- Preserve stable heading anchors and repair internal links if a heading must
  change.
- Begin substantial standalone documents with a short explanation of their
  purpose and audience.
- Put current status, next actions and blockers where readers can find them
  quickly. Keep `CURRENT-STATUS.md` newest-first with natural GEO numbering
  within each date.
- Use short sections, readable tables and coherent paragraphs. Break genuinely
  dense paragraphs at changes of topic, but do not fragment prose into
  disconnected one-line notes.
- Avoid repeating the same status details across several documents unless each
  document needs them for a different audience or purpose. Link instead.
- Keep navigation between [README](../README.md),
  [CURRENT-STATUS.md](CURRENT-STATUS.md), [HANDOVER.md](HANDOVER.md),
  [ROADMAP.md](ROADMAP.md) and the specialist research documents useful and
  current.

## 5. Personality and Emojis

Use tasteful, relevant emojis in major headings or meaningful navigational
elements. The established examples are:

- 🌐 GeoCities and the early web
- 🏛️ Digital archaeology and history
- 💾 Preservation and storage
- 🔍 Historical investigation and recovery
- 🧩 Reconstruction and integration
- 🛠️ Engineering and operations
- 📊 Progress and evidence
- 🗺️ Roadmap and navigation
- 🛡️ Safety, provenance and preservation principles
- 🚧 Work in progress or current blockers
- ✅ Accepted milestones

Use emojis selectively. Do not put them on every heading, table row or
paragraph. Avoid emoji spam, forced jokes, excessive exclamation marks and
marketing hyperbole. Historical logs, acceptance records and exact command
outputs should stay matter-of-fact.

## 6. Document-Type Guidance

### Overview and Contributor Entry Points

`README.md`, contributor entry points and navigation pages should be welcoming,
clear and concise. Explain the project to a first-time reader, show where to go
next and avoid duplicating detailed engineering history that belongs in linked
records.

### Status, Handover and Roadmap

Current status documents should make the latest accepted state, active work,
next steps and blockers easy to locate. Preserve exact dates, GEO identifiers,
commit references, CI run numbers, acceptance outcomes and whether work is
complete, accepted, in progress, proposed, deferred, on hold or historical.
Keep proposal language distinct from completed work.

### Research and Aggregate Reports

Research reports, registers and assessment documents explain evidence and
limitations before drawing conclusions. Distinguish index candidates from
verified recovered payloads, synthetic tests from real-world acceptance and
inconclusive experiments from successes or failures. Keep aggregate public
reports privacy-safe and leave detailed evidence private outside Git.

### Runbooks, Checklists and Operations

Operational documents should be direct, auditable and safe to follow. Preserve
commands, paths, permissions, approval gates, rollback steps and stop
conditions exactly. Explain purpose and consequences in plain language, but do
not decorate commands with conversational filler.

### Experimental Protocols and Frozen Evidence

Experimental definitions, frozen methodology, acceptance matrices, raw research
logs, measurements and historical engineering records are evidence. Do not
rewrite their prose for style if that would alter, soften or reinterpret the
record. Copy-editing is appropriate only when clearly authorised and when exact
identifiers, values, conditions and chronology remain intact.

### Code Comments and Docstrings

Documentation cleanup does not authorise edits to source code, tests, scripts,
fixtures or configuration. If comments or docstrings need editorial attention,
report them separately from the documentation change.

## 7. Historical and Engineering Integrity

Technical accuracy outranks style. In every edit preserve:

- exact commands, code, configuration, paths and filenames;
- SHA-256 hashes, archive digests, Git commit references, test counts and CI
  results;
- resource limits, safety boundaries and approval gates;
- dates, GEO identifiers, provenance and collection lineage;
- accepted, proposed, in-progress, deferred, blocked and historical statuses;
- negative findings, known defects, unsuccessful experiments and unresolved
  uncertainty;
- privacy, rollback, isolation and preservation requirements;
- experimental definitions, frozen methodology and acceptance criteria.

Never turn a proposal into an accomplished milestone to make a passage sound
more exciting. Never present an archival index match as a confirmed recovered
payload, a synthetic test as real-world acceptance, or an inconclusive result
as either a success or a failure.

Historical source material, quoted passages and preserved archive content keep
their original spelling and punctuation. Do not rewrite history to make it read
more smoothly.

## 8. Protected Material and Scope

Do not edit the following for editorial reasons:

- source code, scripts, tests, fixtures, configuration and generated output;
- machine-readable data, manifests, checksums and saved receipts;
- research evidence, frozen protocols, raw experiment logs and acceptance
  records;
- historical captures, preserved snapshots, quotes and archive content;
- licence texts and third-party material;
- frozen release packages and files pinned by an immutable manifest.

Archive and release material can carry older spelling or punctuation. Treat
that as provenance, not as an editorial defect.

## 9. Enforcement and Review Checklist

No maintained Markdown linter or documentation-style workflow exists in this
repository at the time this standard was adopted. A bespoke checker would need
careful prose parsing to exclude code fences, inline code, quotations, links,
historical evidence and technical identifiers. Adding that machinery would also
introduce code and CI scope into documentation-only changes. The repository
therefore uses this lightweight editorial checklist rather than a brittle
global Unicode ban.

Before committing documentation prose, check:

- [ ] Revised prose uses Australian English and the agreed voice.
- [ ] No em dashes, en dashes or middle dots were introduced into ordinary
      prose; protected code, evidence and quotations remain untouched.
- [ ] Headings use Title Case, emojis are selective and anchors or links still
      work.
- [ ] Facts, dates, GEO identifiers, hashes, commit references, test counts,
      limits, statuses and limitations are unchanged.
- [ ] No source code, test fixture, machine-readable file, frozen evidence,
      licence or release package was altered for editorial reasons.
- [ ] Public prose contains no private evidence, target identifiers or
      credentials.
- [ ] Markdown renders cleanly and relevant links and documentation checks have
      been run.
- [ ] The change is committed separately from recovery or engineering work,
      with an accurate commit message.

The checklist is deliberately about judgement and preservation, not a blind
search-and-replace pass.
