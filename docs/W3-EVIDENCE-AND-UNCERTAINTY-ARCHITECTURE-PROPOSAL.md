# 🧭 W3 - Research-First Evidence and Uncertainty Architecture Proposal

**Status:** research-first architecture proposal (2nd January 2027), followed by GEO60.2 research and a research-only prototype on 2nd January 2027. The W3 conceptual direction was accepted for research and bounded synthetic prototyping only. Resolved decisions and implementation are recorded in the [W3 Evidence Record Specification 1.0](W3-EVIDENCE-RECORD-SPEC.md), [W3 standards research](W3-STANDARDS-RESEARCH.md) and [W3 research prototype results](W3-RESEARCH-PROTOTYPE-RESULTS.md). **This remains research-only: no schema, storage format, evidence store, UI change, policy rule, browsing behaviour or production architecture is activated.** No retrieval, external access, frozen-study change or reconstruction substitution is authorised. GEO59.1, R10/R3, infrastructure and production HOLD conditions remain unchanged. W4 (selective automation-first adjudication protocol) and W5 (local supplement and scale-readiness design) remain on the roadmap but are not commenced.

## 1. Purpose and Problem Statement

The current bounded reconstruction preserves raw bytes, occurrences, payloads, missing references and conservative source-affine decisions, and exposes useful private browsing views. It does not yet provide a first-class, reversible, independently verifiable evidence record that a researcher or future tool can inspect for each reference, conflict, candidate, version or decision.

This proposal defines the research questions, standards to consult, conceptual model, reusable interface boundaries, versioned schema direction, compatibility/migration policy, provenance and uncertainty semantics, independent-verification requirements and measurable acceptance criteria for a possible future W3 implementation. It is deliberately conservative: evidence records describe observations, candidates and decisions; they never rewrite original bytes, silently choose versions or turn a candidate into a historical claim.

## 2. Prior Art, Standards and Existing Project Research

The proposal builds on existing project research ([HISTORICAL-ADDRESSING-AND-RESOLUTION](HISTORICAL-ADDRESSING-AND-RESOLUTION.md), [HISTORICAL-COHERENCE](HISTORICAL-COHERENCE.md), [RESEARCH-REGISTER](RESEARCH-REGISTER.md), [GEO58.3 six-layer methodology](GEO58.3-RESEARCH-CLOSURE.md), [GEO59 context-bound comparator](GEO59-OFFLINE-EVIDENCE-SAFETY-CENSUS.md) and [PRESERVATION-AUDIT](PRESERVATION-AUDIT.md)). The following established standards and specifications are identified from that research and are candidates for a targeted public-document review before schema freeze. This document does not claim fresh verification of current versions, maintenance status or licences for any external standard or tool; a later research step must record exact references, versions and licence terms.

| Standard / prior work | Relevant concepts | Potential use in W3 | Research cautions |
| --- | --- | --- | --- |
| **W3C PROV-O / PROV-DM** provenance model | Entities, activities, agents, derivations, attribution and bundles | Conceptual vocabulary for evidence production, derivation, decision provenance and review events | RDF/OWL interoperability may be useful for export, but adopting RDF/JSON-LD as a mandatory runtime dependency would be overengineering; consider a plain JSON mapping and optional export |
| **ISO 14721 OAIS reference model** | Preservation packages, representation information, provenance, fixity, context and access | Architectural separation of immutable archival objects, evidence metadata, derived presentations and access views | Conceptual model, not an implementation prescription; avoid claiming OAIS certification |
| **PREMIS preservation metadata** | Objects, events, agents, rights, fixity and provenance | Naming and completeness checklist for object/event/agent/rights provenance fields | PREMIS is broader than needed for a per-reference evidence record; map only useful concepts, do not create a heavyweight registry prematurely |
| **BagIt RFC 8493** | Payload/tag manifests, checksums, package portability | Export package structure and independent fixity verification for evidence bundles and fixtures | BagIt describes packaging and fixity, not semantic evidence or decision logic |
| **OCFL 1.1** | Versioned object storage layout, transparent versioning, fixity and digest algorithms | Future model for versioned evidence bundles and migration/rollback design | Do not impose directory layout or storage infrastructure on the current pilot; investigate for extraction/backup rather than immediate adoption |
| **WARC (ISO 28500 / WARC 1.1)** | Web archive records, revisit records, headers, digests and capture metadata | Reference model for external capture/revisit semantics and payload identity provenance | Current local test bed is mostly compressed TAR; revisit relationships remain inferred; WARC headers are not a current source of truth |
| **Memento RFC 7089** | Datetime negotiation, TimeMaps and archival resource versions | Temporal context and future version-selection UX concepts | W3 records temporal evidence; it does not activate Memento negotiation, live services or default version selection |
| **RFC 3986 URI syntax and resolution; WHATWG URL and HTML standards** | Standards-based URL resolution, browser URL differences, HTML parsing contexts and meta-refresh behaviour | Reference for standards-resolution evidence and parser-dependent observations | Historical browsers and archived HTML differ from current WHATWG parsing; retain original references, parser identity/version and limitations rather than treating current browser resolution as historical fact |
| **RFC 3339 / ISO 8601 date and time representations** | Timestamp syntax, offsets, precision | Structured timestamp fields with explicit precision and timezone/unknown states | Archive mtime, author claims, inferred dates and capture dates are different evidence types and must remain labelled separately |
| **JSON Schema 2020-12 (and current JSON Schema drafts)** | Machine-readable validation of JSON documents | Versioned public schema, instance validation, compatibility and negative fixtures | Validate schema normative semantics and tooling plain-data compatibility; do not require a proprietary validator; canonical serialisation needs separate review |
| **RFC 8785 JSON Canonicalization Scheme (JCS)** | Deterministic JSON byte serialisation | Candidate canonicalisation for record hashing and signatures | Needs compatibility assessment against Python/JSON handling; if not adopted, define a narrow, documented canonical encoding and keep hashes over raw serialized records explicit |
| **SHA-256; archived SHA-1 digests** | Fixity, content addressing and archive provenance | Payload and record hashing; archive digest retained as provenance | SHA-1 archive digests are not collision-resistant security; never present them as modern authenticity proof |

**Existing project constraints that govern design:** the six evidence layers must remain distinct; originals are immutable; no automatic version selection or live fallback; private target evidence stays outside Git; public outputs are aggregate or synthetic; and the existing `sha256-v1` payload layout and v1 pilot manifest must continue to work unchanged.

## 3. Design Principles and Non-Goals

### 3.1 Principles

1. **Evidence before decision; decision before display:** do not collapse a candidate into a resolved resource or let presentation imply historical certainty that the evidence does not support.
2. **Raw bytes and original references remain authoritative:** evidence records reference immutable payload/occurrence identities; they never modify originals or derived presentation trees in place.
3. **Fail closed under uncertainty:** missing, conflicting, malformed, unsupported or context-uncertain cases remain explicit statuses rather than being guessed.
4. **Reversible and appendable:** revisions, retractions and corrections are new records linked by supersession/predecessor identifiers; earlier evidence is preserved.
5. **Portable and dependency-light:** plain UTF-8 JSON/JSONL records, ordinary hashes, optional SQLite indexes, no mandatory proprietary database or network service.
6. **Domain neutrality with explicit adapters:** generic evidence/fixity/verification contracts stay separate from GeoCities URL, neighbourhood/vanity and archive-history rules.
7. **Design for extraction, not premature abstraction:** publish clean interfaces and synthetic fixtures for internal use and possible future reuse, without building a general framework now.
8. **Measured complexity:** each new field, index or interface must map to a concrete preservation/provenance requirement and be testable independently.
9. **Privacy by construction:** public and private evidence views are separated; private target locators, payload data and identities stay outside Git.

### 3.2 Non-Goals for W3

- No activation of a production evidence store, UI redesign, selection policy, automatic substitution or timeline synthesis.
- No change to existing pilot manifest/summary formats, `sha256-v1` object layout, verification commands or raw archive handling.
- No modification of GEO59.1, R10/R3, truth labels, holdout data or frozen study protocols.
- No external retrieval, network service, package installation, vendor dependency or cloud storage.
- No premature extraction of a standalone generic framework before a second concrete use case.
- No assumption that one schema will solve all historical-web projects; profiles/adapters are expected.

## 4. Proposed Conceptual Model

The model is a proposal for discussion and synthetic prototyping, not an implemented schema. It contains five small record families and a common envelope.

### 4.1 Record Families

| Family | Purpose | Minimum content |
| --- | --- | --- |
| **ObservationRecord** | Records an original reference, archive occurrence, payload identity or capture/date observation | Subject occurrence/payload reference, original reference bytes, source archive/member/offset or payload digest, parser/tool identity and version, temporal observation with type/precision/uncertainty, result status |
| **RelationshipRecord** | Records an evidenced relationship between two or more identities or resources (exact match, case variant, alias/redirect evidence, byte identity, contextual candidate, conflict) | Subject/object references, relationship vocabulary, evidence tier, basis/provenance references, temporal validity bounds, status (`observed`, `inferred`, `ambiguous`, `conflicting`, `refused`), reason codes |
| **DecisionRecord** | Records how a derived view treats a reference/resource: preserve as unresolved, show candidate list, display exact capture, refuse equivalence, defer, or future approved selection policy | Input evidence record IDs, policy/rule identity and version, outcome, reason codes, alternatives retained, reversibility link |
| **ReviewRecord** | Records human/independent adjudication or correction | Target evidence/decision IDs, reviewer identity class (human/independent/automated with limitations), verdict, confidence category, rationale, timestamp and supersession link |
| **VerificationReceipt** | Records independent verification of schema, hashes, references, policy replay or package contents | Input bundle/record roots, verifier identity/version and independent path, checks performed, results, counts, resource use, errors and overall status |

Evidence and decision records should be append-only in the logical model. Physical storage may be JSONL files, SQLite indexes or another portable representation, provided that export/import round-trips preserve canonical bytes or documented equivalent representation and hashes.

### 4.2 Common Envelope and Candidate Fields

A future schema should start small and versioned. Candidate top-level fields for an evidence record:

- `schema`: fixed identifier such as `geocities.evidence.record`.
- `schema_version`: explicit major.minor version; readers reject unsupported major and may accept additive minor versions.
- `record_type`: one of the record families above.
- `record_id`: canonical content-derived identifier such as `sha256:<hex>` computed over the canonical record body excluding the ID field; exact canonicalisation method must be frozen before implementation.
- `created_at` and `producer`: creation time and producer/tool identity, with version and optional profile.
- `subject_refs` / `object_refs`: references to occurrences, payloads, URLs, evidence records or decisions, using documented stable identifiers and types.
- `original_reference`: for reference records, raw reference bytes encoded losslessly (for example hex or base64) plus declared source encoding and any decoded display string kept separate; never replace raw bytes with a normalised URL.
- `resolution`: candidate documentation fields separating (2) standards-compliant resolution from (3) demonstrated historical aliases and (6) unresolved status; preserve the original reference.
- `payload_identity`: raw payload SHA-256, archive digest if available, byte length, and storage locator type (without exposing private locator in public projections).
- `temporal`: structured time evidence with `kind` (capture evidence, archive member mtime, filesystem/archive metadata, authored claim, inferred period, unknown), optional `start`/`end` interval, precision, timezone/offset, and explicit `unknown` representations. Never imply capture time from mtime.
- `provenance`: source archive/occurrence references, upstream tool/rule identifiers and hashes, verification receipt references and derivation links.
- `evidence_tier` / `status`: explicit categorical vocabulary aligned with the six layers and uncertainty states; optional numeric confidence only after a documented, validated rubric exists, never a fabricated percentage.
- `reason_codes`: controlled plus profile-defined codes explaining each status or decision.
- `alternatives`: preserved list of other candidates/occurrences when ambiguity exists.
- `reversibility`: `supersedes`, `retracts`, `superseded_by` links and migration provenance; no destructive overwrite.
- `privacy`: public/private classification and redaction/projection metadata; public records must validate with no private target identities or payload content.
- `extensions`: optional namespaced extension object for profile-specific data; unknown extension content must not alter generic semantics.

### 4.3 Example Shape (Non-Normative Illustration)

The following is an illustrative shape only and must not be treated as an implemented schema:

```json
{
  "schema": "geocities.evidence.record",
  "schema_version": "0.1-proposal",
  "record_type": "RelationshipRecord",
  "subject_refs": [
    {"type": "occurrence", "id": "synthetic-occurrence-1"}
  ],
  "object_refs": [
    {"type": "payload", "id": "sha256:<synthetic-digest>"}
  ],
  "relationship": "contextual-candidate",
  "evidence_tier": "probable-contextual-candidate",
  "status": "ambiguous",
  "temporal": {
    "kind": "archive-member-mtime",
    "value": "<synthetic-date>",
    "precision": "day",
    "capture_time_claim": false
  },
  "reason_codes": ["candidate-not-confirmed", "temporal-validity-unknown"],
  "provenance": {
    "rule": {"id": "synthetic-rule", "identity_sha256": "<synthetic-pin>"},
    "source": "synthetic-fixture"
  },
  "alternatives": ["synthetic-payload-2"],
  "reversibility": {"supersedes": null, "superseded_by": null},
  "privacy": {"classification": "public-synthetic"}
}
```

## 5. Reusable Interfaces and Module Boundaries

W3 should define contracts, not a new framework. Proposed interfaces are language-neutral JSON/CLI contracts and pure Python module boundaries:

| Interface | Inputs | Outputs / guarantees | Current analogue |
| --- | --- | --- | --- |
| **SourceAdapter** | Read-only source archive or workspace | Enumerated source identities, occurrence metadata, raw path/payload references, fixity pins; never mutates source | `source_inventory`, `source_manifest`, `international_pilot` build readers |
| **EvidenceProducer** | Read-only occurrence/audit data plus declared rule/profile version | Append-only Observation/Relationship records with provenance and reason codes; deterministic given inputs and rule pins | `reference-audit`, `redirect-audit`, `missing-audit`, conflict/missing manifest fields |
| **DecisionPolicy** | Evidence records, profile policy identity/version | DecisionRecord describing display/candidate/refusal outcome and alternatives; no hidden mutation or network access | Current exact/source-affine resolution and conflict logic |
| **EvidenceStore / Exporter** | Records and indexes | Canonical JSONL export, optional SQLite read model, deterministic ordering, integrity receipts; rebuildable indexes | Current JSON manifest, SQLite prototype patterns |
| **IndependentVerifier** | Public spec, records, referenced payloads/fixtures and receipts | Schema validation, hash/reference checks, policy replay checks, tamper detection and resource measurements; no dependency on private store implementation | `verify-workspace`, `verify-browse`, test receipts |
| **PresentationAdapter** | Verified evidence/decision view and derived site files | Read-only display of uncertainty, provenance, alternatives and recovery paths; scripts disabled, no live fallback | Current browse/replay/missing/conflict/date/version views |

**Boundary rule:** the generic evidence/fixity/verification record model must not contain GeoCities-specific parsing, URL, neighbourhood/vanity, archive-format or footer-template assumptions. Those belong in profile/adapters (for example a GeoCities evidence profile) and are referenced by immutable identity/version pins. This keeps potential reuse by other historical web preservation projects possible without forcing other collections into GeoCities rules.

## 6. Compatibility, Versioning and Migration

### 6.1 Versioning Policy (Proposed)

- Use explicit `schema_version` and `profile_version` identifiers. Major version changes are breaking; minor versions are additive and must be readable by older readers that ignore documented optional fields, or else must raise a new major version.
- Unknown fields: a strict verifier validates against the declared schema; production readers should preserve unknown optional fields in exports where practical and must not silently discard evidence. Unsupported major versions are rejected with a clear reason.
- Canonical ordering and serialisation are defined in the specification (sort order for records/arrays, UTF-8, newline conventions, number/date constraints and canonicalisation method). If RFC 8785 JCS is adopted after review, it must be pinned; otherwise a narrow custom canonical encoding must be documented and tested independently.
- Schema version changes require migration notes, public synthetic fixture updates, backward-compatibility matrix and a frozen schema-revision record. New rules include rule identity/version pins, as demonstrated by GEO59's complete canonical rule identity.

### 6.2 Compatibility with Existing Pilot Layouts

- Existing pilot `manifest.json`, `summary.json`, `payloads/sha256` and presentation trees remain unchanged. W3 would read them through a read-only adapter and write projected evidence records to a separate location or export bundle.
- Existing v1 records without evidence records remain valid; absence of evidence projection is not an error and must not trigger rewriting of old workspaces.
- Existing accepted commands and tests (`verify-workspace`, `verify-browse`, audits) must continue to pass with identical outputs where they are not explicitly extended under a separately reviewed change.
- GEO59 rule identity and protocol pins remain untouched; if evidence records reference GEO59-style rules, they use the complete rule identity rather than a version string alone.
- Public synthetic fixtures must remain privacy-safe; private target evidence remains in private overlays and never enters public example bundles.

### 6.3 Migration Policy (Proposed)

1. Migrations are derived transformations, not destructive edits: source records/workspaces are retained and hashed before and after.
2. Each migration produces a plan (record counts, source roots, schema versions, expected operations), a dry-run report, a deterministic append-only derived output and a receipt with input/output pins.
3. Migrated records retain `migrated_from` provenance and explicit `superseded` relationships; original records remain addressable.
4. Rollback means reverting consumers to the previous read path; original data and old derived bundles remain untouched.
5. Synthetic migration fixtures cover same-major additive additions, minor schema migration, unsupported-major refusal, missing-required-field failure, partial/truncated export refusal and round-trip deterministic parity.
6. A migration is accepted only after independent verification on synthetic fixtures and a bounded read-only trial on an existing workspace copy or sidecar without modifying it.

## 7. Provenance and Uncertainty Semantics

- **Provenance dimensions:** object/payload identity, source occurrence, producer/tool and version, rule/profile identity, input evidence references, derivation activity, verification events and supersession history. A record without complete provenance must be marked invalid or refused rather than silently accepted.
- **Uncertainty categories:** `unresolved`, `ambiguous`, `conflicting`, `candidate-only`, `inferred`, `refused`, `verified-exact`, `verified-byte-identical`, `verified-context` (where appropriate), each with explicit reason codes and alternatives. These are semantic categories, not probabilities.
- **Temporal evidence:** represent start/end uncertainty intervals, precision (year, month, day, instant), timezone/offset uncertainty and basis (`archive_mtime`, `author_claim`, `capture_evidence`, `unknown`). Never equate mtime with capture time and never rank candidate versions by nearest date.
- **Independence and evidence class:** distinguish direct observation, standards resolution, historical alias/redirect evidence, byte identity, contextual inference and unresolved ambiguity. Do not infer source independence from hostname or metadata similarity.
- **Confidence:** default to categorical evidence tiers and reason codes. Numeric confidence is permitted only with a documented rubric, calibration data and validation; it must not be invented or displayed as certainty.
- **Privacy:** evidence records may contain private locators/identities; projections must enforce a public/private boundary and leak-check synthetic fixtures. Generic record core carries privacy classification, not raw private payload content.
- **No automatic truth:** evidence and decision records describe evidence and policy outcomes; neither a candidate nor a source-affine match becomes an asserted historical fact.

## 8. Independent Verification Requirements

A future W3 implementation must be verifiable without trusting the producer:

- Publish the normative schema/specification and synthetic golden fixtures separately from implementation code; document canonical ordering and hashing.
- Provide an independent verifier implementation (separate code path, or an independently written verification script) that validates schema, recomputes canonical record hashes, resolves every reference, verifies input/output payload pins, checks temporal-field consistency, checks privacy projections and replays documented deterministic policy decisions.
- Provide a negative-test corpus: tampered record body, wrong record ID, dangling reference, wrong schema major, malformed date/interval, impossible time bounds, altered rule identity, duplicate IDs in a bundle, truncated JSONL, reordered records with nondeterministic output, private field leakage and unsupported migration. Every negative case must fail closed.
- Verification receipts record verifier identity/version, input pins, checks performed, pass/fail counts, exact errors and resource measurements. A verifier failure or incomplete output cannot be accepted as PASS.
- Determinism: two independent runs over the same fixture and declared parameters must produce identical canonical records/order and identical root pins, except explicitly excluded timing/telemetry fields.
- Reuse compatibility check: a developer outside the original implementation should be able to implement a minimal reader/validator from the public spec and synthetic examples and pass the conformance fixtures.

## 9. Measurable Acceptance Criteria for a Future W3 Implementation

These criteria are proposed for a later authorised implementation; they are not achieved by this proposal. Thresholds should be frozen with baseline measurements before implementation and cannot be relaxed without documented review.

| Area | Proposed measurable acceptance criterion |
| --- | --- |
| Schema and conformance | 100% of public synthetic record fixtures validate against the published versioned schema; 100% of a defined negative schema/tamper corpus (at least 20 cases covering the categories in Section 8) are rejected with specific reason codes |
| Determinism | Two independent runs on the same synthetic fixture and rule pins produce byte-identical canonical JSONL export/root hash; record ordering and timestamps excluded only where explicitly documented |
| Existing compatibility | All existing repository tests relevant to pilot manifests/audits/verification pass unchanged; existing v1 workspace and manifest fixtures remain read-only with identical pre/post hashes; no existing output field is altered without a separately reviewed versioned change |
| Provenance completeness | For every projected record in covered synthetic and retained-fixture tests, 100% contain original reference (where applicable), evidence tier/status, reason codes, producer/rule identity and provenance references; 0 records show automatic substitution or unstated version selection; all missing/conflict/ambiguous cases are explicitly represented |
| Independent verification | An independent verifier reproduces 100% of golden-fixture PASS results and rejects 100% of the negative corpus; a second independent reviewer/developer can run the public conformance fixtures from documentation alone and record the result |
| Migration | Synthetic migration tests cover additive minor changes, major-version refusal, missing required fields, truncation and round-trip export/import; dry-run and apply leave source inputs unchanged (pre/post hashes match); derived output pins are deterministic |
| Privacy | Public example/projection bundles contain 0 private target identities, private URLs, credentials or payload bodies from leak-scan fixtures; private/companion separation is tested |
| Performance and resources | On the fixed synthetic W2 fixture, evidence projection/verification completes within 1 s wall and 128 MiB peak RSS on the reference host. On the retained 82,071-record baseline, W3 must first measure a documented baseline; proposed acceptance is no more than 25% wall-time increase and no more than 256 MiB extra peak RSS over the corresponding existing audit/verification operation under the same conditions, with exact output bytes recorded. Missing either threshold stops acceptance for review rather than silently relaxing it |
| Documentation and reuse | Public documentation includes schema specification, field/scenario semantics, compatibility/migration guide, verifier guide, at least one fully synthetic end-to-end example and explicit non-goals; a newcomer checklist and architecture/interface boundaries are published before implementation acceptance |
| Safety and holds | All existing HOLD conditions, GEO59.1 unapproved status, R10/R3 frozen inputs and original/private evidence immutability checks remain PASS before and after; no network retrieval or archived-code execution occurs |

## 10. Open Research Questions

1. Which minimal subset of PROV/PREMIS/OAIS concepts should be mapped directly versus kept as documentation guidance, and what exact namespace/identifier conventions should be used?
2. Should canonicalisation use RFC 8785 JCS or a narrower deterministic JSON encoding after compatibility testing?
3. What is the smallest stable identifier scheme for occurrences, payloads, references and evidence records that works across archive sources and independent tools?
4. How should temporal intervals, timezone uncertainty and confidence categories be represented without implying unsupported precision?
5. What exact privacy projection mechanism ensures independently verifiable public bundles without revealing private locators or target identities?
6. Which parts of the model are genuinely generic across historical web collections, and which should remain GeoCities profile adapters?
7. What is the appropriate migration and long-term schema-evolution policy for a project intended to remain understandable over decades?
8. Which existing open-source validators/libraries, if any, should be used rather than bespoke parsing, subject to licence, maintenance and portability review?
9. How should evidence records reference GEO59-style rule identities and future validation outcomes without making research claims into production policy?
10. What external second use case, if any, would justify extracting reusable components into a separate package?

## 11. Proposed W3 Research Sequence (Not Commenced)

1. **Public-document standards and licence review:** verify current versions, terms and maintenance of candidate standards/tools; record exact citations and licence conclusions; select minimal concepts and canonicalisation approach.
2. **Schema and synthetic proof-of-concept:** draft versioned JSON Schema/specification and synthetic fixtures in a private branch/work area; implement a small read-only adapter and independent verifier for a synthetic reconstruction; run negative/tamper/privacy tests.
3. **Bounded baseline measurement:** project evidence records read-only from a copy or sidecar of the retained baseline; measure resource thresholds and confirm no original/workspace mutation; do not change production browsing path.
4. **Independent review and owner acceptance:** document limitations, unresolved questions and measured results; seek separate acceptance before any product integration or schema activation.

**GEO60.2 follow-up status (2nd January 2027):** steps 1 to 3 were performed as research-only work with a published restricted specification, synthetic golden fixtures, a read-only bounded adapter, a research-only producer, an independent verifier and bounded sidecar measurements against the retained baseline. Step 4 independent review and owner acceptance has not yet been given. No production activation, browsing change, substitution or frozen-study change occurred.

**Explicit stop conditions:** any conflict with existing compatibility, privacy, deterministic-verification or performance criteria; any need to modify original evidence or frozen studies; any proposal for automatic historical selection; any extraction/generalisation without a second concrete use case.
