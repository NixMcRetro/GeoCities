# 📐 W3 Evidence Record Specification 1.1

**Status:** research-only specification and synthetic prototype (updated 2nd January 2027 after GEO60.3 independent conformance, privacy and integrity review). This version is **not activated** in production reconstruction, browsing, selection policy or frozen studies. It records the minimal versioned contract implemented by the research-only producer, bounded read-only adapter and independent verifier. The original 1.0 specification/schema/fixtures remain preserved at commit history, [`schemas/w3/evidence-record-v1.schema.json`](../schemas/w3/evidence-record-v1.schema.json) and the preserved fixture paths. [W3 architecture proposal](W3-EVIDENCE-AND-UNCERTAINTY-ARCHITECTURE-PROPOSAL.md), [standards research](W3-STANDARDS-RESEARCH.md), [prototype results](W3-RESEARCH-PROTOTYPE-RESULTS.md), [privacy threat model](W3-PRIVACY-THREAT-MODEL.md) and [independent review](W3-INDEPENDENT-CONFORMANCE-REVIEW.md) provide context and evidence.

## 1. Scope and Non-Goals

The W3 prototype tests one small, portable way to preserve evidence, uncertainty, policy decisions, review events and verification receipts alongside, but never inside, the existing reconstruction workspace. It demonstrates:

- content-derived record and bundle identity without volatile timestamps;
- append-only active-source correction and retraction without rewriting records;
- deterministic restricted JSON canonicalisation, strict duplicate-key rejection and independent verification;
- separately scoped public identities, positive-allowlist sanitised public disclosure, independently verifiable disclosure receipts and private-only audit mappings;
- streaming/disk-backed projection and verification with bounded memory/files and atomic output staging;
- stable identifiers for occurrences, references, payloads, records and bundles;
- explicit separation of observations, relationships, policy decisions, review, verification and historical claims.

It does **not**:

- modify `manifest.json`, `summary.json`, `payloads/sha256`, presentation trees or the pilot CLI;
- select versions, substitute missing resources, activate live fallback or alter browsing;
- assert capture times from archive mtime, author claims or inferred periods;
- publish private evidence, real target identities, payloads or locators;
- implement a production database, UI, RDF/OWL endpoint, WACZ/BagIt/OCFL package, signing/key service or cloud service;
- activate the withdrawn 1.0 public-projection path or change GEO59.1, R10/R3, infrastructure or production holds.

## 2. Normative Artifacts and Vocabulary

- Current machine-readable record schema (1.1): [`schemas/w3/evidence-record-v1.1.schema.json`](../schemas/w3/evidence-record-v1.1.schema.json), using JSON Schema 2020-12.
- Preserved 1.0 schema: [`schemas/w3/evidence-record-v1.schema.json`](../schemas/w3/evidence-record-v1.schema.json).
- Synthetic conformance fixtures: [`fixtures/w3/golden/`](../fixtures/w3/golden/), new [`fixtures/w3/disclosure-source/`](../fixtures/w3/disclosure-source/), [`fixtures/w3/disclosure-public/`](../fixtures/w3/disclosure-public/), [`fixtures/w3/disclosure-expected.json`](../fixtures/w3/disclosure-expected.json) and [`fixtures/w3/legacy-0.9.jsonl`](../fixtures/w3/legacy-0.9.jsonl). The original 1.0 `projection-source` and `projection-public` fixtures remain preserved but the public projection is deprecated and rejected by default. All fixtures are invented synthetic data.
- Research-only implementation: `geocities_rebuild/w3_evidence.py` (producer, public disclosure, migration), `geocities_rebuild/w3_adapter.py` (bounded read-only manifest adapter) and `geocities_rebuild/w3_verifier.py` (independent verifier).
- Tests: `tests/test_w3_evidence.py`, `tests/test_w3_verifier.py` and `tests/test_w3_adapter.py`; development-only cross-check `scripts/w3_dev_conformance.py`.

A **bundle** is a directory containing `manifest.json` and `records.jsonl`; public disclosure bundles additionally contain `disclosure-receipt.json`. `records.jsonl` is UTF-8, one canonical JSON record per line ending in LF, with no blank lines, duplicate keys or byte-order mark. Records are sorted by ascending `record_id`. The bundle manifest records the record count and SHA-256 of the exact `records.jsonl` bytes.

## 3. Identity, Timestamps and Canonicalisation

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

`record_id` is `rec:v1:` plus SHA-256 of canonical `{schema, schema_version, record_type, content}`.

Volatile creation timestamps are **not part of records**. There is no `created_at` field, and no timestamp is included in `record_id` or bundle root identity. Semantic observation time belongs in `content.temporal` or provenance when it is evidence; timing measurements belong in separate non-record reports.

A **bundle root** is SHA-256 of the exact concatenated canonical record lines (each followed by LF). A bundle reference has the form `bundle:v1:<bundle root hex>`. Duplicate IDs, reordered records, noncanonical bytes, duplicate object keys and manifest/root/count mismatches fail closed.

### 3.2 Restricted RFC 8785 Canonical JSON Profile

Records use a restricted profile of RFC 8785 JSON Canonicalization Scheme (JCS), not a claim of unrestricted JCS support:

- allowed values are `null`, booleans, exact integers in `[- (2^53 - 1), 2^53 - 1]`, Unicode scalar strings, arrays and objects with string keys;
- floating-point numbers, `NaN`, infinities, lone surrogates and non-string keys are rejected;
- duplicate object keys are rejected while parsing or canonicalising;
- object keys are sorted by UTF-16 code units;
- strings use ECMAScript-compatible escapes: quote, backslash, `\b`, `\t`, `\n`, `\f`, `\r`, and `\u00xx` for other U+0000 to U+001F controls; other Unicode scalar values are emitted as literal UTF-8;
- compact UTF-8 bytes, LF line endings and no byte-order mark; invalid UTF-8 fails;
- extension values also reject floating-point numbers.

The producer and independent verifier implement canonicalisation separately and compare vectors. Development-only cross-checks use available maintained libraries and never add a dependency; unrestricted floating-point JCS is explicitly not claimed.

### 3.3 Append-Only Supersession and Retraction Semantics

Earlier records are never modified. Corrections and retractions are new records carrying backward pointers in `content.reversibility`:

- `supersedes`: record IDs replaced by this record;
- `retracts`: record IDs withdrawn by this record.

`superseded_by` is never stored in immutable records. Intended derived semantics:

1. only links from **active** records are effective;
2. active status is derived from the acyclic removal graph from records with no incoming effective/removal source downward: an active source retires its targets; a target whose incoming sources are all inactive is not retired by them;
3. self-references, cycles, duplicate links, dangling targets and multiple active sources targeting one record fail closed;
4. retired records remain present and verifiable and are never rewritten;
5. correction of a correction, retraction of a correction/retraction, mixed chains and cross-family correction follow this same rule;
6. Review verdict links must match targets (`correct` supersedes target IDs; `retract` retracts target IDs; `confirm`/`refuse` carry no removal links), and active contradictory review verdicts on one target fail;
7. derived state is order-independent.

### 3.4 Stable Identifier Scheme

| Object | Stable form | Derivation |
| --- | --- | --- |
| Occurrence | `occ:v1:<64 hex>` | SHA-256 of canonical `{"kind":"occurrence-v1","source_archive_sha256","member_ordinal"}` |
| Reference | `ref:v1:<64 hex>` | SHA-256 of canonical `{"kind":"reference-v1","occurrence_id","role","original_reference_bytes_hex","context"}` |
| Payload | `sha256:<64 hex>` | SHA-256 of raw payload bytes |
| Evidence record | `rec:v1:<64 hex>` | SHA-256 of canonical record identity body |
| Bundle | `bundle:v1:<64 hex>` | Bundle record root hex |
| Public occurrence | `pubocc:v1:<64 hex>` | SHA-256 of canonical `{"kind":"public-occurrence-v1","scope_id","ordinal"}` |
| Public reference | `pubref:v1:<64 hex>` | SHA-256 of canonical `{"kind":"public-reference-v1","scope_id","ordinal"}` |
| Public payload | `pubpayload:v1:<64 hex>` | SHA-256 of canonical `{"kind":"public-payload-v1","scope_id","ordinal"}` |

Private occurrence/reference/payload identifiers must not appear in public disclosure records. Public identifiers depend only on the public disclosure scope and public ordinal, not on private IDs or content.

## 4. Record Families and Semantic Contract

Every record `content` requires:

- `status`: `observed`, `candidate-only`, `unresolved`, `ambiguous`, `conflicting`, `inferred`, `refused`, `verified-exact`, `verified-byte-identical`, `verified-context`;
- `evidence_tier`: six evidence layers (`layer-1-original-recorded-identity` through `layer-6-ambiguous-or-unresolved`) plus `policy-decision`, `review-adjudication`, `verification-receipt`;
- `reason_codes`: non-empty unique lower-case hyphenated codes matching `^[a-z0-9][a-z0-9-]{0,63}$`;
- `provenance`: producer (`id`, `version`), rule (`id`, `version`, `descriptor`, `identity_sha256`) and optional source/migration; rule identity is SHA-256 of canonical `{"id","version","descriptor"}` and is recomputed;
- `privacy`: `{"classification": "public" | "public-synthetic" | "private" | "private-synthetic" | "public-projection"}` (`public-projection` is deprecated and rejected);
- `reversibility`: `{"supersedes": [...], "retracts": [...]}` with no conflicting link to the same target;
- `defines`: typed IDs introduced by the record (private occurrence/reference in private records; public-occurrence/public-reference in disclosure records);
- `subject_refs`: non-empty typed reference list; optional `object_refs` and `alternatives`.

Private-record optional fields: `original_reference`, `resolution`, `payload_identity`, `temporal`, `extensions` (namespaced keys only; no float extension values). `projection` is deprecated and rejected.

Semantic constraints include:

- **ObservationRecord:** allowed tiers exclude policy/review/verification; `missing-reference` must be unresolved/ambiguous/conflicting/refused, layer 6 and have no payload identity; `occurrence` cannot be unresolved/refused; temporal-claim and payload-observation status limits apply; byte-identical status requires layer 4.
- **RelationshipRecord:** relationship names map to permitted statuses/tiers. Conflicts and contextual candidates require alternatives; temporal ambiguity requires temporal data; source-affine relationships remain inferred/candidate-only layer 5, require the `source-affine-policy` reason and cannot be promoted to historical alias/byte-identical claims.
- **DecisionRecord:** must be `policy-decision`; outcome/status pairs are constrained; conflict/alternative-preserving outcomes require alternatives; non-empty basis IDs are required and must include at least one non-decision evidence record (policy decision cannot rest only on another decision).
- **ReviewRecord:** must be `review-adjudication`; reviewer kind/id/limitations required; verdict/reversibility/target consistency and active contradictory verdict rules apply; self-target fails.
- **VerificationReceipt:** must be `verification-receipt`; PASS requires verified-context and all checks PASS; FAIL requires refused and at least one failed check; check names unique.
- **Temporal:** kind/precision consistency; unknown kind requires unknown precision with null bounds; capture claim only for `capture-evidence`, requires known timezone; archive mtime/authored/inferred periods cannot claim capture; calendar validity and start <= end enforced.
- **Raw bytes/source:** a manifest-derived string (`international_pilot_manifest_v1`) cannot claim `raw_bytes_available: true`.

**Schema 1.1 is structural and adjacent semantic constraints; the independent verifier remains authoritative for identities, references, graphs, provenance/rule/policy hashes, receipts, privacy allowlists and other semantic checks.** Schema validation alone is never claimed sufficient.

### 4.1 Synthetic Coverage

The golden fixture contains all five families with missing references, conflicts, temporal uncertainty, correction, retraction, refusal and a verification receipt. New disclosure fixtures use schema 1.1 sanitised records and a public scope; the private audit mapping is exercised in tests and is not committed in public bundles.

## 5. Evidence, Uncertainty, Policy and Historical Claim Separation

Observations describe only what was recorded; relationships preserve alternatives/conflict; decisions apply pinned policy to basis records and do not become historical facts; reviews document correction/retraction/confirmation with limitations; verification receipts record verification only. Missing, ambiguous, conflicting, unsupported, malformed and refused outcomes remain explicit. No record implies live fallback, automatic substitution, winner selection or nearest-date ranking.

## 6. Public Disclosure Profile 1.1

The unsafe 1.0 `geocities.public-projection` architecture is **withdrawn**: it retained private source IDs/root hashes and private-derived occurrence/reference/payload IDs and relied on field-name deletion. The preserved 1.0 public fixture is rejected by default (`deprecated-unsafe-public-projection`). Details and threat analysis are in [W3 privacy threat model](W3-PRIVACY-THREAT-MODEL.md).

The corrected public disclosure profile uses:

- bundle schema `geocities.evidence.disclosure` version `1.0`, record schema version `1.1`;
- pinned disclosure policy `geocities.public-disclosure-policy` 1.0 with profile `public-disclosure-v1`;
- public scope `pubscope:v1:<64 hex>` (fresh random by default; explicit seed supported for reproducible synthetic fixtures);
- positive allowlist reconstruction: only Observation/Relationship/Decision/Review records, fixed public provenance/policy/reviewer/rationale/reason vocabularies, no original_reference, payload_identity, temporal, resolution, extensions, migration source, private reviewer/policy/provenance values or verification receipt;
- public-only typed references; internal record references remapped, never private source IDs;
- fixed public provenance `geocities-public-disclosure-producer` / `geocities.public-disclosure-rule`, fixed public decision policy and fixed public reviewer marker;
- `disclosure-receipt.json` canonical record schema, version, disclosure ID derived from public scope/policy/count/root, complete public ID registry and fixed statement, pinned by SHA-256 in the disclosure manifest;
- private-only audit receipt written outside the public bundle, containing source/public root pins, source/public record mapping, source/public ID mapping, withheld receipt records and scope/policy/disclosure ID.

Public verifier enforces canonical bytes, manifest/receipt hashes, disclosure ID and scope, public ID derivation and registry completeness, allowed fields/enums/vocabularies, fixed provenance/decision policy/reviewer, public privacy classification, no private reference types and no deprecated projection. It rejects additional private-looking fields rather than assuming structural validity implies privacy. Private audit verifier checks source/public mappings and pins separately.

## 7. Compatibility, Versioning and Migration

- Record schema major versions are breaking; unsupported majors fail. Minor additive `1.x` records remain readable when required semantics hold; public disclosure requires schema 1.1. Schema 1.0 remains preserved; new schema is 1.1.
- Normal evidence records require no `projection`; `public-projection` classification/field is rejected. Public disclosure requires `geocities.evidence.disclosure` bundle schema and schema 1.1.
- Unknown fields are rejected fail-closed; namespaced `extensions` are allowed only in private record mode and preserved by migration. Public disclosure has no extensions.
- Legacy `0.9` migration is a derived transformation:
  - dry-run produces a plan only and creates no output;
  - apply requires a new output path and writes atomically through staging; partial failure cleans staging;
  - `created_at` and derived `superseded_by` are dropped; migration provenance records source version/ID;
  - linked record references (`basis_record_ids`, `target_record_ids`, typed record refs, reversibility links) are remapped in dependency order after new identities are computed;
  - dangling, self or cyclic links, unknown envelope fields, duplicate keys, truncated input, unsupported versions, forward links and legacy projection content fail closed;
  - repeated migration is byte-deterministic and input bytes remain unchanged.
- Existing pilot workspace formats remain unchanged; adapter output is a separate sidecar.

## 8. Streaming, Disk-Backed Operation and Interfaces

### 8.1 Bounded Adapter and Safety Limits

- `ManifestStream` incrementally parses the top-level manifest with configurable chunk size, duplicate-key rejection, invalid-constant rejection, nesting/error conversion and `max_item_chars`/manifest byte limits.
- Adapter output must be a new directory outside the resolved read-only workspace including symlink/parent aliases; manifest symlinks rejected; manifest byte/record item size checked.
- Temporary SQLite occurrence map uses bounded cache/file TempStore and is removed before final atomic staging rename; partial staging is removed on failure.
- `ExternalBundleWriter` uses bounded chunks and multi-pass fan-in merge with `max_open_files` (default 64) so file descriptors stay bounded; temporary chunks are removed.
- `write_bundle`, public disclosure and migration use staging plus atomic rename and refuse existing outputs.

### 8.2 Commands

- Producer CLI: `python3 -m geocities_rebuild.w3_evidence synthetic <new-dir>`, `disclose <source-bundle> <new-dir> [--scope-hex <64hex>] [--private-audit <path>]`, `migrate <legacy.jsonl> <new-dir> [--dry-run]`.
- Adapter CLI: `python3 -m geocities_rebuild.w3_adapter project-baseline --workspace <read-only-workspace> --output <new-sidecar-dir>` with optional limits (`--max-open-files`, `--max-manifest-bytes`, `--max-item-chars`).
- Independent verifier CLI: `python3 -m geocities_rebuild.w3_verifier verify <bundle> [--schema <schema>] [--public] [--payload-store <store>] [--work-dir <dir>] [--emit-receipt <new-file>]` and `verify-disclosure-audit <source-bundle> <disclosure-bundle> <audit-receipt>`.

### 8.3 Independent Verification

`w3_verifier.py` does not import producer or adapter. It independently implements strict parsing, canonical bytes, schema identity/version check, record identities, semantic family rules, bounded record streaming, SQLite reference index, reversibility active-source graph, disclosure receipt/allowlist/public-ID checks, optional payload fixity and private disclosure audit verification.

## 9. Acceptance Evidence and Remaining Limits

Synthetic/adversarial tests, development conformance checks, resource safety findings, migration assessment and privacy analysis are recorded in [GEO60.3 review](W3-INDEPENDENT-CONFORMANCE-REVIEW.md), [privacy threat model](W3-PRIVACY-THREAT-MODEL.md) and [prototype results](W3-RESEARCH-PROTOTYPE-RESULTS.md). The retained-baseline measurement from GEO60.2 remains the only bounded real-sidecar measurement; no material output change required repeating it, and no full-collection or production claim is made. This specification remains research-only until separately reviewed and accepted; it authorises no production schema activation, browsing change, reconstruction policy change, frozen-study change or additional retrieval.
