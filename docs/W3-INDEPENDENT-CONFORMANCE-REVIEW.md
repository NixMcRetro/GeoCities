# 🔬 GEO60.3 - W3 Independent Conformance, Privacy and Integrity Review

**Status:** research-only adversarial review and targeted corrections completed 2nd January 2027; **conditional research-only acceptance granted by independent ChatGPT review** as recorded in Section 10. Baseline reviewed: published HEAD `a60608f134a235b3fa9ef4f269a9b8730b7ccbdb` and code commit `4cb4ae2a9d146211eec91b3a92e0d27b4db71ff6`. Corrections are published in commit `db055fe0e5f5c2aac0fcdb3ce98cb69ebcb60534` and subsequent documentation-only commits. No production schema, browsing, reconstruction selection, frozen study or held external access was activated. All original 1.0 fixtures and schema remain preserved.

## 1. Review Scope and Method

The review tested the W3 research-only prototype against adversarial synthetic inputs, the public/private disclosure architecture, canonical JSON interoperability, record-family semantics, append-only graph behaviour, migration compatibility and filesystem/resource failure modes. It used invented synthetic data only; no private baseline evidence was projected or published and the expensive retained-baseline 14-minute adapter run was not repeated because the adapter's record-generation path and output semantics did not materially change (see Section 8).

Evidence gathered before corrections:

- standards and maintained implementation research in [W3 standards research](W3-STANDARDS-RESEARCH.md) and follow-up checks below;
- 1.0 specification/schema/producer/adapter/verifier at commit `4cb4ae2`;
- preserved synthetic fixtures and new disclosure fixtures;
- reproducible negative and semantic tests in the expanded W3 regression suite;
- development-only schema cross-check with preinstalled `jsonschema` 4.19.2 (`scripts/w3_dev_conformance.py`), validating 28 fixture records; `rfc8785` was not installed and no dependency was installed. No unrestricted RFC 8785 compliance is claimed.

### 1.1 Additional Research-First Assessment

The GEO60.2 standards review was rechecked against the new privacy/conformance findings: restricted JCS-compatible canonicalisation (RFC 8785, June 2020), JSON Schema 2020-12, PROV-O/PROV-DM (2013), PREMIS 3.0, OAIS ISO 14721:2025, BagIt RFC 8493, OCFL 1.1.1, WARC ISO 28500:2017, Memento RFC 7089, RFC 3986, RFC 3339/9557 and WHATWG living standards. Maintained Python packages checked were `rfc8785` 0.1.4 (Apache-2.0), `jsonschema` 4.26.0 (MIT), `bagit` 1.9.0 (Public Domain/CC0) and `ocfl-py` 2.1.0 (MIT). None was added as a dependency. `jsonschema` 4.19.2 was already present in the development environment and was executed only for development conformance checks; CI uses standard-library tests.

For privacy-preserving provenance, deterministic hashes and pseudonyms were rejected as public identifiers because low-entropy historical values are guessable; keyed HMAC/offline verifier designs require key management and were deferred; public-key signatures/selective-disclosure credentials require trust/key infrastructure beyond this prototype and were documented as future work. The selected design uses separately scoped public IDs, positive allowlist reconstruction, an independently verifiable public disclosure receipt and a private-only audit mapping. [W3 privacy threat model](W3-PRIVACY-THREAT-MODEL.md) records the full threat analysis and alternatives.

## 2. Findings and Resolution Register

| ID | Severity | Finding | Evidence and reproducible test | Affected implementation/specification | Practical consequence | Correction and alternatives | Compatibility implications | Regression coverage |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | **High** | Original public projection retained private record IDs, source bundle root hashes and private-derived occurrence/reference/payload IDs; field-name redaction could leak arbitrary strings | Original projected fixture contained private marker strings in selected fields and retained `projection.source_record_id`, source root and private-derived IDs; `test_public_disclosure_is_sanitised_scoped_and_independently_verifiable` scans for markers and private IDs/root after correction | `w3_evidence.py`, `w3_verifier.py`, `W3-EVIDENCE-RECORD-SPEC.md`, fixtures | Correlation, dictionary confirmation and private linkage across disclosures; structurally valid leaks could pass old verifier | **Corrected:** old public projection withdrawn and rejected by default (`deprecated-unsafe-public-projection`); new public disclosure profile with public-scope `pubocc/pubref/pubpayload` IDs derived from public scope/ordinal only, positive allowlist sanitisation, fixed public provenance/policy/reviewer, `disclosure-receipt.json` and private audit mapping. Alternatives (field-name expansion, deterministic pseudonyms, HMAC, signatures) assessed and rejected/deferred in threat model | Old 1.0 projection fixtures preserved unchanged but rejected by default rather than reinterpreted; new disclosure records use schema 1.1 and separate disclosure bundle schema; old private 1.0 records remain valid | `test_public_disclosure_is_sanitised_scoped_and_independently_verifiable`, `test_public_disclosure_privacy_injection_and_audit_rejections`, `test_golden_fixture_all_five_families_and_preserved_legacy_artifacts` |
| F2 | **High** | Canonical JSON parsers accepted duplicate object keys or could lose earlier values; malformed/oversized input limits were missing | `test_canonical_json_profile_and_duplicate_keys`, `test_duplicate_json_keys_encoding_and_integer_boundaries`, `test_manifest_stream_duplicate_key_and_record_size_failure`, `test_negative_envelope_and_bundle_structure_corpus` | producer, verifier, adapter strict loaders; canonical spec | Ambiguous parsing, duplicate-key smuggling and memory/disk pressure from hostile inputs | **Corrected:** duplicate-key rejection in producer/verifier/adapter; strict UTF-8, BOM rejection, invalid constants/floats rejection; integer boundary checks; bounded manifest/record/schema/receipt lines; restore `max_record_bytes`; canonical profile remains explicitly restricted, not unrestricted RFC 8785 | Existing canonical 1.0 fixtures unchanged; duplicate-key/hostile inputs now fail closed | New duplicate/encoding/integer/boundary/too-large tests |
| F3 | **High** | Structurally valid but semantically contradictory records passed verification | `test_semantic_family_status_and_claim_contradictions`, `test_decision_requires_non_decision_basis_and_graph_cycles_fail`, `test_negative_record_semantics_corpus` | verifier `_validate_content`, specification, schema 1.1 | Missing refs presented as resolved, source-affine promoted to historical equivalence, incompatible tiers/statuses, weak policy basis, conflicting review verdicts and receipt contradictions could pass | **Corrected:** family-specific tier/status maps, missing-reference constraints, source-affine restrictions, temporal kind/precision/claim/timezone checks, manifest raw-byte provenance rule, decision basis must include non-decision evidence, review verdict/reversibility link consistency, receipt result/status/check consistency, conflicting active review rejection | Tightens validation of prior 1.0 semantics; original golden and retained sidecar schemas remain compatible; no previously published private records reinterpreted | 30+ semantic negative cases plus receipt/review/missing/source-affine tests |
| F4 | **Medium** | Append-only semantics were under-specified and active-child checks did not implement reversible retraction/correction chains clearly | `test_append_only_graph_active_source_semantics_and_order_independence`, `test_competing_active_corrections_and_contradictory_verdicts`, direct graph helper self/cycle tests | verifier `_derive_reversibility_state`, specification | Retracting a correction or retraction, mixed chains and competing active corrections yielded ambiguous or incorrect derived state | **Corrected:** documented active-source semantics: only links from active records retire targets; retired records remain verifiable; self/cycles, duplicate links, multiple active replacements and contradictory active review verdicts fail closed; no forward pointers or mutations | Existing 1.0 graph data remains readable; derived state may differ for previously untested chains; original fixtures preserved | Active/retracted chains, order independence, competing corrections, contradictory verdicts and graph helper tests |
| F5 | **Medium** | Legacy migration did not remap linked record references after recomputing IDs; partial writes could leave partial output | `test_legacy_migration_remaps_linked_records_and_extensions`, `test_legacy_migration_negative_cases`, partial-failure mock test | producer migration; specification | Migrated linked records could dangle or reference old IDs; interrupted write left partial directory | **Corrected:** dependency-ordered legacy record conversion remaps `basis_record_ids`, `target_record_ids`, typed record refs and reversibility links; rejects dangling/self/cycle; preserves extensions; rejects unknown envelope fields/duplicate keys; atomic staging directory with cleanup on failure; dry-run still creates no output | Migration remains 0.9 -> 1.0 private record schema; original 0.9 fixture unchanged; new linked fixture/test added | Migration linked, extension, negative, deterministic and partial-failure tests |
| F6 | **Medium** | Resource and filesystem limits were incomplete: unbounded verifier line/manifest reads, adapter buffer/manifest limits, external sort opened all run files, direct output directories leaked partial state, symlink aliases needed explicit checks | `test_adapter_bounds_fds_manifest_limits_and_cleans_partial_output`, `test_adapter_rejects_symlink_alias_and_manifest_symlink`, `test_external_bundle_writer_matches_in_memory_writer_and_bounds_fds`, verifier size/record-limit tests | adapter, producer external writer/write paths, verifier | Memory blow-up on huge records, file-descriptor exhaustion on large sorts, partial output after failure, writes through aliases | **Corrected:** bounded manifest/receipt/record reads; max item/manifest/record limits; multi-pass bounded fan-in merge (`max_open_files` default 64); atomic staging directories with cleanup; symlink/path-alias checks for workspace roots, manifests and outputs; work SQLite removed before rename | Output records and baseline semantics unchanged; file-descriptor/merge control changes are operational and synthetic-tested only; no full-collection scale claim | Adapter/env/limit/symlink/partial-failure tests; baseline measurement not repeated (justified below) |
| F7 | **Low** | JSON Schema and handwritten verifier diverged; schema allowed overly broad `defines` refs, floats in extensions and omitted temporal conditionals | `scripts/w3_dev_conformance.py` validation of 28 fixture records; schema 1.1 review; semantic tests | `schemas/w3/evidence-record-v1.1.schema.json`, verifier | Schema validation alone could accept shapes rejected by semantic verifier or miss temporal constraints | **Corrected:** published schema 1.1 with public typed refs, restricted defines refs, temporal conditionals and no-float extension value schema; custom verifier remains authoritative for hash/reference/graph/allowlist semantics; differences documented | Original 1.0 schema preserved unchanged; new records use 1.1; verifier accepts schema documents declaring 1.0 or 1.1 | Development-only JSON Schema cross-check plus verifier tests; rfc8785 unavailable and not claimed |
| F8 | **Low** | Old `projection` API/CLI could still be called accidentally after the privacy correction | `test_golden_fixture_all_five_families_and_preserved_legacy_artifacts`, adapter/report terminology checks | producer/verifier/adapter docs/constants | Continued unsafe default usage | **Corrected:** unsafe projection API removed/rejected; CLI now uses `disclose` and `verify-disclosure-audit`; old fixtures/schema retained but clearly marked legacy and rejected by default | Old projection outputs require historical code commit for explicit audit; they are not silently reinterpreted | Legacy rejection and preserved fixture tests |
| F9 | **Informational** | Old projection fixtures preserve examples of unsafe architecture | Fixture hashes unchanged from 1.0 publication; default rejection confirmed | `fixtures/w3/projection-*`, old schema | Keeping them avoids destructive deletion but could confuse users | **Retained with explicit documentation and default rejection; no deletion** | Historical research only | Legacy rejection test and review docs |

## 3. Evidence Semantics and Historical Fidelity Assessment

The corrected verifier distinguishes:

- observation kinds and permitted statuses/tiers (missing references cannot be observed/resolved or carry payloads; occurrences cannot be unresolved);
- relationship semantics (conflicts/contextual candidates require alternatives; temporal ambiguity requires temporal evidence; source-affine policy remains inferred layer 5 and cannot become historical alias evidence);
- decisions require policy identity and at least one non-decision evidence basis; alternatives are required for conflict/alternative-preserving outcomes;
- review verdicts match target/reversibility links; confirm/refuse cannot carry removal links; active contradictory review verdicts fail;
- receipts bind status/result/check consistency and use verification-only evidence tiers;
- temporal kind/precision/unknown consistency, capture-claim/timezone rules, calendar validity and interval bounds;
- manifest-derived reference strings cannot claim raw-byte provenance;
- archive mtime, authored claims and inferred periods cannot become capture-time claims.

Original synthetic golden fixtures and the previously measured retained-baseline sidecar remain semantically compatible because those records satisfy the tightened rules (inferred relationship statuses, layer 6 missing references, manifest `raw_bytes_available: false`, no contradictory links or claims). Synthetic tests reproduce each newly rejected contradiction.

## 4. Append-Only Graph Semantics

Intended semantics are now explicit:

- records are append-only; `supersedes`/`retracts` are backward-only pointers; no `superseded_by` is persisted and earlier records are never rewritten;
- a removal link is effective only when its source record is active. Active status is computed deterministically from the acyclic graph from newest records with no incoming removal links downward;
- self-links, cycles, duplicate links, dangling targets and multiple active sources targeting one record fail closed;
- retracting a correction/retraction retires the active source and can restore earlier records whose only removal source is now inactive;
- correction of a correction follows the same active-source rule;
- mixed supersession/retraction chains, cross-family correction (for example a Review correcting a Relationship or Decision), order independence and derived superseded/retracted/active counts are tested;
- active Review verdicts targeting the same record with contradictory verdicts fail; confirm/refuse cannot carry removal links, while correct/retract must match their target links exactly.

Regression coverage includes synthetic chains A corrects B, C retracts A, D retracts C; order-reversed bundle writes; direct graph helper self/cycle checks; competing active corrections; and contradictory active verdicts.

## 5. Compatibility and Migration Assessment

| Topic | Assessment after GEO60.3 |
| --- | --- |
| Record schema 1.0 private fixtures | Preserved unchanged and still verify under the corrected verifier; schema file `evidence-record-v1.schema.json` remains untouched |
| Record schema 1.1 | New sanitised public disclosure records use schema 1.1 and public-scoped typed references; private evidence records remain 1.0-compatible; verifier accepts 1.x additive semantics and rejects unsupported majors |
| Old public-projection bundles | Preserved as historical synthetic fixtures but rejected by default (`deprecated-unsafe-public-projection`); this is deliberate non-reinterpretation of an unsafe v1 representation |
| Legacy 0.9 migration | Dry-run no output; apply atomic/new output; input bytes preserved; deterministic repeat; drops volatile `created_at` and derived `superseded_by`; remaps linked record references after ID recomputation; preserves extensions; rejects unknown envelope fields, duplicate keys, unsupported versions, forward links, dangling/self/cyclic links and partial failures |
| Unknown fields/extensions | Unknown content/envelope fields rejected fail-closed in normal and disclosure modes; namespaced extensions accepted only in private record mode with restricted no-float values and preserved by migration; public disclosure has no extension field at all |
| Schema versus verifier | Schema 1.1 enforces structural types, public ref types, extension value domain and temporal conditionals; handwritten verifier additionally enforces hashes, identities, cross references, graph, semantic vocabularies, privacy allowlist and receipts. Schema validation alone is not claimed sufficient |

The old schema and projection fixtures may be read for historical audit but are not migrated or silently rewritten. Any future production adoption would require an explicit versioned schema/migration decision and owner review.

## 6. Resource and Filesystem Safety Assessment

Implemented safeguards:

- verifier rejects bundle manifests/schema/receipts over configured byte bounds, streams records with a bounded per-record maximum (`max_record_bytes`, default 16 MiB), uses temporary SQLite with bounded cache and cleans it in `finally`;
- adapter checks manifest file size, enforces manifest item/record size bounds in `ManifestStream`, removes temporary occurrence SQLite before atomic staging rename and removes staging on any failure;
- external sort uses bounded memory chunks and multi-pass fan-in merge (`max_open_files`, default 64) instead of opening one file descriptor per run file; temporary run files are removed;
- output creation uses sibling staging directories and refuses existing/symlink targets; adapter rejects output paths inside the resolved workspace, including parent symlink aliases; manifest symlinks are rejected;
- malformed/truncated manifests, duplicate keys, oversized items, simulated write failures and invalid limits fail with no final partial output or leftover staging/sqlite files in tests.

Remaining limitations: staging directories can remain after a hard kill (`SIGKILL`) because no recovery sweep is implemented; temporary SQLite and merge amplification can still consume disk proportional to record volume; file-system race resistance is ordinary path checks, not an OS sandbox; valid huge public/private bundles still consume linear time/disk. No production service exposure, quota enforcement or authenticated multi-user isolation exists.

### 6.1 Retained-Baseline Measurement Non-Repetition Justification

The GEO60.2 retained-baseline measurement (695,779 records, 1,198.42 MiB JSONL, 837.88 s adapter, 53.88 MiB adapter peak RSS, 281.91 s verifier, 45.78 MiB verifier peak RSS) was not repeated. GEO60.3 changed verification strictness, privacy disclosure architecture, merge pass fan-in, staging atomicity and safety limits, but did not change the adapter's record content/canonical generation path or the retained baseline records' expected output bytes. The old sidecar records satisfy the tightened semantics, and no full-collection or production claim relies on renewed measurement. Re-running the expensive baseline would not add evidence for the privacy/conformance defects, which are exercised by synthetic failure tests. The earlier measurement remains documented as the GEO60.2 implementation baseline, not a claim that all new runtime edge paths were benchmarked at baseline scale.

## 7. Local Verification Results

| Check | Result |
| --- | --- |
| `python3 -m unittest -v tests.test_w3_evidence tests.test_w3_verifier tests.test_w3_adapter` | **28/28 passed** locally in 1.479 s (9 evidence, 12 verifier, 7 adapter) |
| `python3 -m unittest -v tests.test_international_pilot` | **20/20 passed** locally in 26.201 s |
| `python3 scripts/w3_dev_conformance.py` | **PASS**: 17 canonical vectors; `jsonschema` 4.19.2 validated 28 fixture records; `rfc8785` unavailable (not installed/claimed) |
| Existing 1.0 golden/projection/private fixtures and 1.0 schema | Preserved byte-for-byte; golden and private fixtures still verify; old public projection rejected by default |
| New disclosure fixture | 3 sanitised public records, 1 public-scoped occurrence/payload registry entry, public receipt and private audit replay PASS; all invented private markers removed from public output |
| Hosted CI | Run [`53290991868`](https://github.com/NixMcRetro/GeoCities/actions/runs/53290991868) succeeded for code commit `db055fe0e5f5c2aac0fcdb3ce98cb69cbeb60534`; all six Ubuntu 26.04 compatibility jobs succeeded (non-scale plus near-ceiling, dense, expanded, larger and other scale shards) and discovery reported 83 test modules / 545 test methods with the partition check passing. |

## 8. Limitations and Remaining Risks

- Synthetic conformance and adversarial tests are not a formal security proof or production acceptance; no real baseline public disclosure was created or tested.
- Public disclosure authenticity relies on content hashes/canonical receipts only; no signatures, trusted timestamps, key management or revocation exist.
- Scope reuse links disclosures; scope generation/rotation is procedural and fresh random scopes are required.
- Public verifier checks profile/allowlist structure, not whether an allowed public value is ethically appropriate for release.
- ISO full-text/licence verification, optional maintained validator execution beyond development `jsonschema`, and any full-collection scale/failure benchmark remain unresolved.
- Abrupt process kill cleanup and adversarial concurrency/race conditions remain unverified; no production deployment or service is authorised.

## 9. Review Conclusion

The GEO60.3 review found and corrected material privacy and conformance defects in the research-only W3 prototype. The corrected design is suitable as a **research-only baseline for further review and bounded synthetic work**, not for production activation, real private disclosure or browsing integration. A further narrow correction is recommended before any real-publication use to add formal review/user procedure for scope and allowlist selection, and optionally signatures/key management if disclosure authenticity is required. W4/W5 remain uncommenced and all GEO59.1, R10/R3, infrastructure, preservation and production HOLD conditions remain unchanged.


## 10. GEO61 Independent Acceptance Record and Additional Findings

**Acceptance status:** ChatGPT independently reviewed the GEO60.3 review archive and granted **conditional research-only acceptance** on 2nd January 2027. W3 remains research-only and is not activated in production browsing, reconstruction, selection policy, frozen studies or real private disclosure. W3 implementation should not be reopened unless a specific blocking defect emerges.

Independent review results recorded:

- GEO60.3 review archive SHA-256 matched the published value.
- All 30 internal manifest entries verified.
- 21/21 producer and verifier test methods passed in the independent review.
- 17/17 canonical conformance vectors passed.
- 28/28 schema fixture records validated using `jsonschema` 4.26.0.
- Live GitHub HEAD and all six hosted CI jobs were independently confirmed.

Additional findings recorded and carried forward:

1. **In-memory verifier graph:** verifier graph processing retains record identities and relationships in memory, so strictly bounded memory independent of record count is **not established**. Carry this resource finding to W5.
2. **In-memory public disclosure generation:** public disclosure generation currently loads complete record collections into memory. Carry this resource finding to W5.
3. **Residual correlation risk:** public graph structure and permitted semantic categories may still enable correlation even after private ID removal. This remains a documented privacy residual limitation; no real private disclosure or public graph publication is authorised, and any future real-disclosure proposal requires explicit review/mitigation.
4. **Independent test scope limitation:** seven adapter tests and the existing pilot regression suite were not independently rerun because the review archive lacked the required pilot implementation. Local/pilot test results remain recorded evidence, but independent archive verification is bounded to the included producer/verifier tests and fixtures.

These findings do not reopen W3 implementation. The W3 1.1 research-only baseline remains conditionally accepted; W4 research/proposal is separate, W5 carries the resource findings, and all production/frozen-study/retrieval HOLD conditions remain unchanged.
