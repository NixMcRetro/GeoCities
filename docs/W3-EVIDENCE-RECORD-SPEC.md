# 📐 W3 Evidence Record Specification 1.0

**Status:** research-only, synthetic prototype specification (2nd January 2027). This specification is not activated in production reconstruction, browsing, selection policy or frozen studies. It records the resolved design decisions and the minimal versioned contract implemented by the research-only producer, bounded read-only adapter and independent verifier. [W3 architecture proposal](W3-EVIDENCE-AND-UNCERTAINTY-ARCHITECTURE-PROPOSAL.md), [standards research](W3-STANDARDS-RESEARCH.md) and [prototype results](W3-RESEARCH-PROTOTYPE-RESULTS.md) provide context and measured evidence.

## 1. Scope and Non-Goals

The W3 prototype tests one small, portable way to preserve evidence, uncertainty, policy decisions, review events and verification receipts alongside, but never inside, the existing reconstruction workspace. It demonstrates:

- content-derived record and bundle identity;
- append-only corrections and retractions without rewriting earlier records;
- deterministic restricted JSON canonicalisation and independent verification;
- separate public projections with new identities and replayable derivation;
- streaming/disk-backed projection and verification with bounded memory;
- stable identifiers for occurrences, references, payloads, records and bundles;
- explicit separation of observations, relationships, policy decisions, review, verification and historical claims.

It does **not**:

- modify `manifest.json`, `summary.json`, `payloads/sha256`, presentation trees or the existing pilot CLI;
- select versions, substitute missing resources, activate live fallback or alter browsing;
- assert capture times from archive mtime, author claims or inferred periods;
- publish private evidence, real target identities, payloads or locators;
- implement a production database, UI, RDF/OWL endpoint, WACZ/BagIt/OCFL package or cloud service;
- change GEO59.1, R10/R3, infrastructure or production holds.

## 2. Normative Artifacts and Vocabulary

- Machine-readable record schema: [`schemas/w3/evidence-record-v1.schema.json`](../schemas/w3/evidence-record-v1.schema.json), using JSON Schema 2020-12.
- Synthetic conformance fixtures: [`fixtures/w3/golden/`](../fixtures/w3/golden/), [`fixtures/w3/projection-source/`](../fixtures/w3/projection-source/), [`fixtures/w3/projection-public/`](../fixtures/w3/projection-public/) and [`fixtures/w3/legacy-0.9.jsonl`](../fixtures/w3/legacy-0.9.jsonl). All fixtures are invented synthetic data.
- Research-only implementation: `geocities_rebuild/w3_evidence.py` (producer, projection, migration), `geocities_rebuild/w3_adapter.py` (bounded read-only manifest adapter) and `geocities_rebuild/w3_verifier.py` (independent verifier).
- Tests: `tests/test_w3_evidence.py`, `tests/test_w3_verifier.py` and `tests/test_w3_adapter.py`.
- The synthetic golden fixture contains all five record families: seven `ObservationRecord`s, three `RelationshipRecord`s, five `DecisionRecord`s, two `ReviewRecord`s and one `VerificationReceipt`.

A **bundle** is a directory containing `manifest.json` and `records.jsonl`. `records.jsonl` is UTF-8, one canonical JSON record per line ending in LF, with no blank lines and no byte-order mark. Records are sorted by ascending `record_id`. The bundle manifest records the record count and the SHA-256 of the exact `records.jsonl` bytes.

## 3. Resolved Identity, Timestamp and Canonicalisation Decisions

### 3.1 Content-Derived Record and Bundle Identity

A record envelope has exactly five fields:

```json
{
  "schema": "geocities.evidence.record",
  "schema_version": "1.0",
  "record_type": "ObservationRecord",
  "record_id": "rec:v1:<64 lowercase hex>",
  "content": {}
}
```

`record_id` is:

```text
rec:v1: + SHA-256(canonical_json({"schema", "schema_version", "record_type", "content"}))
```

Volatile creation timestamps are **not part of records**. There is no `created_at` field in a record, and no timestamp is included in `record_id` or bundle root identity. Semantic observation time belongs in `content.temporal` or `content.provenance` when it is evidence; producer timing and resource measurements belong in separate non-record report files. This prevents the same evidence content from receiving different identities merely because it was produced at different times, and avoids duplicate IDs whose canonical record bytes disagree.

A **bundle root** is the SHA-256 of the exact concatenated canonical record lines (each record followed by LF). The bundle manifest is itself canonical JSON followed by LF. A bundle reference has the form `bundle:v1:<bundle root hex>`.

`records.jsonl` must be canonically ordered; duplicate IDs, reordered records, noncanonical bytes and manifest/root/length mismatches fail closed.

### 3.2 Restricted RFC 8785 Canonical JSON Profile

Records use a restricted profile of RFC 8785 JSON Canonicalization Scheme (JCS):

- allowed values are `null`, booleans, exact integers in the range `-(2^53 - 1)` to `2^53 - 1`, Unicode scalar strings, arrays and objects with string keys;
- floating-point numbers, `NaN`, infinities, lone surrogates and non-string keys are rejected;
- object keys are sorted by UTF-16 code units, as in RFC 8785;
- strings use ECMAScript-compatible escapes: quote, backslash, `\b`, `\t`, `\n`, `\f`, `\r`, and `\u00xx` for other U+0000 to U+001F controls; other Unicode scalar values are emitted as literal UTF-8;
- no insignificant whitespace, UTF-8 encoding, LF line endings and no byte-order mark.

This profile is JCS-compatible for the restricted data model used here, but is deliberately not advertised as a general floating-point JCS implementation. The producer and independent verifier implement canonicalisation in separate modules; tests compare them on normal, control-character, Unicode-order and invalid-value vectors.

### 3.3 Append-Only Supersession and Retraction

Earlier records are never modified. Corrections and retractions are new records carrying backward pointers in `content.reversibility`:

- `supersedes`: record IDs replaced by this record;
- `retracts`: record IDs withdrawn by this record.

`superseded_by` is **not stored** in immutable records because populating it would require rewriting a hashed record. The verifier derives superseded and retracted sets from the append-only graph. Self-references, cycles, dangling targets and multiple active records superseding or retracting the same target fail closed. Retired records remain present and verifiable; they are not deleted or rewritten.

### 3.4 Stable Identifier Scheme

| Object | Stable form | Derivation |
| --- | --- | --- |
| Occurrence | `occ:v1:<64 hex>` | SHA-256 of canonical `{"kind":"occurrence-v1","source_archive_sha256","member_ordinal"}` |
| Reference | `ref:v1:<64 hex>` | SHA-256 of canonical `{"kind":"reference-v1","occurrence_id","role","original_reference_bytes_hex","context"}` |
| Payload | `sha256:<64 hex>` | SHA-256 of raw payload bytes |
| Evidence record | `rec:v1:<64 hex>` | SHA-256 of canonical record identity body in Section 3.1 |
| Bundle | `bundle:v1:<64 hex>` | The bundle record root hex |

Reference `context` distinguishes repeated or separately projected reference occurrences without changing the raw reference bytes. Occurrence identity binds source archive digest and member ordinal rather than a workspace path, so the same immutable archive occurrence has the same identity across copies.

## 4. Record Families and Common Contract

Every record `content` requires the following fields:

- `status`: one of `observed`, `candidate-only`, `unresolved`, `ambiguous`, `conflicting`, `inferred`, `refused`, `verified-exact`, `verified-byte-identical`, `verified-context`.
- `evidence_tier`: one of the six evidence layers (`layer-1-original-recorded-identity` through `layer-6-ambiguous-or-unresolved`) plus `policy-decision`, `review-adjudication` and `verification-receipt`.
- `reason_codes`: non-empty unique lower-case hyphenated codes matching `^[a-z0-9][a-z0-9-]{0,63}$`.
- `provenance`: `producer` (`id`, `version`), `rule` (`id`, `version`, `descriptor`, `identity_sha256`) and optional `source` and `migration`. Rule identity is `SHA-256(canonical({"id","version","descriptor"}))` and is recomputed by the verifier.
- `privacy`: `{"classification": "public" | "public-synthetic" | "private" | "private-synthetic" | "public-projection"}`.
- `reversibility`: `{"supersedes": [...], "retracts": [...]}`.
- `defines`: typed IDs introduced by the record (occurrences and references).
- `subject_refs`: non-empty typed reference list. Optional `object_refs` and `alternatives` preserve other candidates.

Common optional fields preserve original bytes and uncertainty without forcing premature interpretation:

- `original_reference`: lossless hex bytes plus `raw_bytes_available` and `source_encoding`. For manifest projections derived from strings, `raw_bytes_available` is false; the source encoding and hex representation remain explicit.
- `resolution`: `basis` (`manifest-recorded`, `standards-compliant` or `unresolved`) and optional `resolved` string. Resolution never substitutes for evidence of historical identity.
- `payload_identity`: `sha256`, `byte_length` and optional archival `archive_digest`. Archived SHA-1 digests remain provenance, not modern collision-resistant identity.
- `temporal`: `kind` (`archive-member-mtime`, `authored-claim`, `capture-evidence`, `inferred-period`, `unknown`), nullable `start` and `end`, `precision` (`instant`, `day`, `month`, `year`, `unknown`), `timezone_known` and `capture_time_claim`. Calendar-validity and `start <= end` are enforced. A capture claim is allowed only for `capture-evidence`; archive mtime, author claims and inferred periods can never claim to be capture time.
- `projection`: public projection metadata described in Section 6.
- `extensions`: namespaced extension object with keys shaped `prefix:name`; unknown extension content cannot alter core semantics.

Typed references have exact shape `{"type", "id"}` where type is `occurrence` (`occ:v1:`), `reference` (`ref:v1:`), `payload` (`sha256:`), `record` (`rec:v1:`) or external `bundle` (`bundle:v1:`). The verifier rejects dangling occurrence, reference and record references, duplicate definitions and malformed IDs.

### 4.1 Family-Specific Fields

- **ObservationRecord** requires `observation_kind`: `occurrence`, `missing-reference`, `temporal-claim` or `payload-observation`.
- **RelationshipRecord** requires `relationship` (`reference-unresolved`, `conflicting-versions`, `contextual-candidate`, `temporal-ambiguity`, `source-affine-policy`, `case-variant-candidate`) and non-empty `basis_record_ids`.
- **DecisionRecord** requires `policy` (`id`, `version`, `parameters`, `identity_sha256` computed over the first three fields), `outcome` (`preserve-unresolved`, `preserve-conflict`, `preserve-ambiguity`, `show-alternatives-refuse-selection`, `refuse-equivalence`, `display-exact-capture`, `display-byte-identical`, `defer` or `show-temporal-uncertainty`) and non-empty `basis_record_ids`.
- **ReviewRecord** requires `reviewer` (`kind`: `human`, `independent` or `automated`; `id`; explicit `limitations`), `verdict` (`confirm`, `correct`, `retract` or `refuse`), non-empty `target_record_ids`, non-empty `rationale_codes` and `confidence_category` (`not-assessed`, `low`, `medium` or `high`; numeric confidence is not used).
- **VerificationReceipt** requires `verifier` (`id`, `version`, `implementation`), `result` (`PASS` or `FAIL`), `input_bundle_root_sha256`, non-empty `checks` and `record_count`. Receipts contain deterministic verification facts; elapsed time and memory measurements live in separate verification reports so timing does not change receipt identity.

### 4.2 Synthetic End-to-End Coverage

The golden fixture demonstrates missing references, conflicting versions, temporal uncertainty, correction, retraction, explicit refusal, alternatives, policy decisions and a verification receipt using invented content only. The synthetic generator also demonstrates a private-synthetic source and a public projection.

## 5. Evidence, Uncertainty, Policy and Historical Claim Separation

- Observations describe what was recorded, without claiming more than the parser or manifest can establish.
- Relationships describe candidate identity, conflict, temporal ambiguity or policy linkage and retain alternatives.
- Decisions apply an explicitly pinned policy to basis record IDs; they do not become historical facts.
- Reviews document correction, retraction or confirmation, with reviewer class and limitations.
- Verification receipts record independent verification outcomes, not historical truth.
- Temporal claims remain labelled by kind, precision, timezone certainty and capture-claim status.
- Missing, ambiguous, conflicting, unsupported, malformed and refused outcomes remain explicit statuses with reason codes. No record implies live fallback, automatic substitution, winner selection or nearest-date ranking.

## 6. Public and Private Projections

The public projection policy is pinned as `geocities.public-projection` version `1.0` with parameters:

```json
{
  "remove_paths": [
    "/extensions",
    "/original_reference",
    "/payload_identity",
    "/provenance/source",
    "/resolution/resolved"
  ],
  "target_classification": "public-projection"
}
```

Its `identity_sha256` is recomputed from the canonical policy body. Projection is deterministic and non-destructive:

1. copy the source record content;
2. remove the listed fields when present and record the actually removed paths;
3. remap internal record-to-record references (including `basis_record_ids`, `target_record_ids`, typed `record` references and `reversibility` links) to projected record IDs in dependency order; unresolved or cyclic references fail closed;
4. set privacy classification to `public-projection`;
5. add `projection` metadata with the pinned policy, the opaque source record ID and sorted `redacted_paths`;
6. recompute the record identity from the projected content.

Projected records therefore have **distinct identities** from their private source records. The public bundle manifest records the projection policy, source bundle root pin and policy redaction paths. The verifier enforces:

- every public-projection record has projection metadata and no policy-removed path may exist publicly;
- record identities differ from their source identities;
- public-only verification rejects private classifications and forbidden private key names;
- with the source bundle supplied, the verifier verifies the source bundle, checks its root against the public manifest pin, independently projects every source record and checks exact projected identity set equality.

Synthetic privacy tests include invented marker strings in source URLs, locators, payload digests, extensions and resolved fields; the public projection contains none of them. Real private baseline projections are not published.

## 7. Compatibility, Versioning and Migration

- Major schema versions are breaking; unsupported major versions fail closed. Minor additive versions (`1.x`) are readable when they retain the required 1.0 semantics and place additive data in `extensions` or other additive optional fields.
- Existing pilot workspace formats are unchanged and read-only. The adapter emits separate sidecar bundles and never writes into the workspace.
- Migration from legacy `0.9` records to `1.0` is a derived transformation:
  - `created_at` is dropped because it was volatile envelope metadata;
  - derived `superseded_by` is removed;
  - migration provenance records `from_schema_version` and `source_record_id`;
  - record IDs are recomputed;
  - dry-run produces a plan without creating output;
  - apply requires a new output directory, writes a deterministic bundle and `migration-receipt.json`, rejects truncated JSONL, missing fields, unsupported versions and forward links, and leaves the input unchanged.
- Deterministic repeated migration produces byte-identical records; unrelated existing pilot formats are not migrated.

## 8. Streaming, Disk-Backed Operation and Interfaces

### 8.1 Bounded Read-Only Adapter

`w3_adapter.py` implements these interfaces:

- `ManifestStream`: incremental UTF-8 JSON reader over the top-level pilot manifest object with configurable chunk size; streams array items without loading the whole manifest.
- Disk-backed occurrence lookup using a temporary SQLite database with bounded cache and file-backed TempStore; removed after success.
- `ExternalBundleWriter`: external merge sort of canonical record lines in bounded chunks (default 4,000 records) using disk-backed run files, producing deterministic sorted `records.jsonl` and bundle manifest.
- Sidecar output must be a new directory outside the read-only workspace. Source archives and workspace files are never modified.

The adapter maps manifest `records` to `ObservationRecord`s, `missing` to unresolved/conflicting/refused `RelationshipRecord`s, and `source_affine` entries to explicitly inferred policy `RelationshipRecord`s. Manifest strings are recorded as `raw_bytes_available: false`; source archive and manifest pins and temporal archive-member-mtime evidence are retained without claiming capture time.

### 8.2 Interfaces and Commands

- Producer CLI: `python3 -m geocities_rebuild.w3_evidence synthetic <new-dir>`, `project <source-bundle> <new-dir>`, `migrate <legacy.jsonl> <new-dir> [--dry-run]`.
- Adapter CLI: `python3 -m geocities_rebuild.w3_adapter project-baseline --workspace <read-only-workspace> --output <new-sidecar-dir>`.
- Independent verifier CLI: `python3 -m geocities_rebuild.w3_verifier verify <bundle> [--schema <schema>] [--public] [--source-bundle <source>] [--payload-store <store>] [--emit-receipt <new-file>]`.

### 8.3 Independent Verification

`w3_verifier.py` deliberately does not import the producer or adapter. It independently implements canonical JSON, schema/record-family semantics, identity recomputation, cross-reference resolution through a disk-backed SQLite index, reversibility graph checks, optional payload-store fixity, privacy-boundary checks and projection replay. It validates the schema document identity and version when supplied. Failure codes are specific and fail closed.

## 9. Acceptance Evidence and Remaining Limits

Measured synthetic and retained-baseline results, adversarial test coverage, resource use and scaling limitations are recorded in [W3 research prototype results](W3-RESEARCH-PROTOTYPE-RESULTS.md). This specification remains proposal-only until separately reviewed and accepted; it does not authorise production schema activation, UI/browsing changes, reconstruction policy changes or additional data processing beyond the bounded read-only measurements reported there.
