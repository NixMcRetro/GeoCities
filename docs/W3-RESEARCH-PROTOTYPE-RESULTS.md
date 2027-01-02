# 🧪 W3 Evidence Architecture Research and Research-Only Prototype Results

**GEO61 independent acceptance note (2nd January 2027):** ChatGPT independently reviewed the GEO60.3 archive and granted conditional research-only acceptance; additional resource/correlation findings are recorded in [GEO60.3 independent review](W3-INDEPENDENT-CONFORMANCE-REVIEW.md) Section 10 and carried to W5. W3 remains unactivated and is not reopened without a specific blocking defect.

**GEO60.3 correction note (2nd January 2027):** the original 1.0 public projection described in Sections 2, 3 and 5 was reviewed and found to retain correlation-prone private IDs/source roots and rely on field-name redaction. It is withdrawn and rejected by default. Current specification and privacy-safe disclosure corrections are in [W3 Evidence Record Specification 1.1](W3-EVIDENCE-RECORD-SPEC.md), [privacy threat model](W3-PRIVACY-THREAT-MODEL.md) and [independent review](W3-INDEPENDENT-CONFORMANCE-REVIEW.md). Original 1.0 fixtures/schema and the GEO60.2 retained-baseline measurements are preserved as historical evidence; GEO60.3 did not materially change adapter record generation and did not repeat the expensive baseline run.

**Status:** research-only work completed 2nd January 2027 under the accepted W3 research and bounded synthetic prototyping direction. **Nothing is activated in production reconstruction, browsing, selection policy or frozen studies.** No automatic substitution, live fallback, network retrieval, package installation, original archive change or workspace mutation occurred. Detailed private sidecar outputs and timing receipts remain outside Git; this document publishes public-safe synthetic fixtures and aggregate measurements only.

## 1. Summary of Delivered Artifacts

- [W3 Evidence Record Specification 1.0](W3-EVIDENCE-RECORD-SPEC.md): resolved identity, canonicalisation, append-only, projection, migration, streaming and interface decisions.
- [W3 Standards Research](W3-STANDARDS-RESEARCH.md): verified standards, implementation versions, licences, maintenance observations and limitations.
- `schemas/w3/evidence-record-v1.schema.json`: JSON Schema 2020-12 machine-readable schema for all five record families.
- `fixtures/w3/`: deterministic synthetic golden bundle, synthetic projection source and public projection, legacy 0.9 migration fixture and expected verification summary.
- `geocities_rebuild/w3_evidence.py`: research-only canonical JSON, identifiers, record builders, synthetic scenario, external bundle writer, privacy projection and legacy migration.
- `geocities_rebuild/w3_adapter.py`: bounded read-only streaming manifest adapter with disk-backed SQLite lookup and external merge sort.
- `geocities_rebuild/w3_verifier.py`: independent verifier with its own canonical implementation, reference index, reversibility graph checks, projection replay, payload fixity and receipt generation.
- `tests/test_w3_evidence.py`, `tests/test_w3_verifier.py` and `tests/test_w3_adapter.py`: deterministic, adversarial, privacy, migration and conformance tests.

The original [W3 architecture proposal](W3-EVIDENCE-AND-UNCERTAINTY-ARCHITECTURE-PROPOSAL.md) remains as historical context; the specification and this results document record how its research questions were resolved.

## 2. Architectural Decisions

| Research question | Decision in W3 1.0 | Reason and boundary |
| --- | --- | --- |
| Content-derived identity versus volatile timestamps | `record_id` is SHA-256 over canonical `{schema, schema_version, record_type, content}` and records contain no `created_at`. Semantic time is evidence inside `content.temporal` or provenance; runtime timings live in separate reports. | Repeated production of the same evidence content is deterministic, and duplicate IDs cannot disagree because of creation time. |
| Append-only correction and retraction | New records carry backward `supersedes` and `retracts` record IDs. `superseded_by` is not stored in immutable records; verifier derives retired state and rejects cycles, dangling targets and multiple active replacements of one target. | Earlier hashed records remain byte-identical and auditable while new review or decision records preserve correction history. |
| Canonical JSON interoperability | Restricted no-float RFC 8785-compatible profile: exact integers only, UTF-16 key order, ECMAScript/JCS string escaping, compact UTF-8 and LF lines. Producer and verifier implement it independently. | Avoids floating-point ambiguity and a mandatory third-party dependency while retaining deterministic, independently implementable bytes. |
| Public/private projection | Pinned `geocities.public-projection` 1.0 policy removes declared private fields, remaps internal record references in dependency order, creates distinct content-derived public record IDs and pins the private source root. Public-only and source-bundle replay checks are separate. | Public bundles have no private target values and their derivation is independently reproducible without exposing source contents; public records cannot reuse source identities. |
| Streaming and bounded resource use | `ManifestStream` reads the large manifest incrementally; SQLite holds temporary occurrence and verification indexes; `ExternalBundleWriter` sorts records in bounded chunks; sidecar output is separate from the read-only workspace. | Avoids whole-manifest loading and keeps memory bounded on the retained baseline; sidecar output remains a separate, private-derived artefact. |
| Stable identifiers | `occ:v1:` for occurrence, `ref:v1:` for reference with explicit context, `sha256:` for payload, `rec:v1:` for evidence record and `bundle:v1:` for bundle root. | IDs bind immutable source/content relationships rather than workspace paths, and reference context distinguishes repeated references. |
| Separation of evidence, uncertainty, policy and claims | Five record families, six evidence layers plus policy/review/verification tiers, uncertainty statuses, reason codes, explicit temporal precision/timezone/capture-claim fields, alternatives and append-only links. | Observations, relationships, policy decisions, review, verification and historical claims cannot silently collapse into one asserted truth. |

### 2.1 Rejected or Deferred Alternatives

Recorded in [Negative Results and Rejected Approaches](NEGATIVE-RESULTS-AND-REJECTED-APPROACHES.md): volatile timestamps inside records, persisted `superseded_by`, unrestricted floating-point JSON, RDF/PROV runtime serialisation, immediate adoption of `rfc8785`, `jsonschema`, `bagit` or `ocfl-py`, reusing private identities in public projections, leaving private references dangling, whole-manifest `json.load`, and trusting hash validity without canonical and semantic checks. BagIt/OCFL packaging, RDF export and optional maintained validators remain deferred until a concrete need and review justify them.

## 3. Synthetic End-to-End Acceptance

The deterministic golden fixture contains **18 records across all five record families**:

| Family | Records | Synthetic coverage |
| --- | --- | --- |
| `ObservationRecord` | 7 | Occurrences with payload identities and archive-member-mtime uncertainty, a missing reference, and an authored date claim |
| `RelationshipRecord` | 3 | Conflicting versions, contextual candidate, and temporal ambiguity |
| `DecisionRecord` | 5 | Preserve unresolved, preserve conflict, initial candidate display, explicit refusal, and preserve temporal uncertainty |
| `ReviewRecord` | 2 | Correction superseding an initial decision and retraction of a contextual candidate |
| `VerificationReceipt` | 1 | Independent verification result for the four-family base bundle, included as a record in the final golden fixture |

Synthetic golden details:

- Golden bundle record root: `b485300c9b6ffc82b030efe89df7428fc53248b73dc410f696044272e9943bad`.
- The synthetic fixture is invented content only. Its verification receipt records an earlier base-bundle root; the final bundle independently verifies with all five families.
- The synthetic projection source contains invented `SYNTHETIC-PRIVATE-*` markers in URLs, resolved values, locator, payload digest and extensions. The public projection has two records with distinct identities, remapped internal record references, policy metadata and zero marker occurrences. Public-only and source-replay verification both return PASS.
- The legacy `0.9` fixture migrates one record to canonical `1.0`, drops volatile `created_at` and derived `superseded_by`, records migration provenance, leaves input bytes unchanged, and reproduces byte-identical output on repeated migration.
- During development, the preinstalled `jsonschema` 4.19.2 `Draft202012Validator` also validated all 18 golden records against the published schema. This was an exploratory check only; project tests and CI do not depend on that package.

## 4. Tests, Adversarial Cases and Independent Verification

Local command:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v \
  tests.test_w3_evidence tests.test_w3_verifier tests.test_w3_adapter
```

Result: **20/20 W3 tests passed** locally (8 evidence, 8 verifier, 4 adapter; 0.798 s in the final local run before the full suite check). The existing `tests.test_international_pilot` also passed **20/20** in 26.5 s, confirming no pilot regression. Hosted Ubuntu 26.04 compatibility run [`53285659504`](https://github.com/NixMcRetro/GeoCities/actions/runs/53285659504) passed all six jobs (non-scale plus near-ceiling, dense, expanded, larger and other scale shards) at code commit `4cb4ae2a9d146211eec91b3a92e0d27b4db71ff6`; the non-scale job includes the exhaustive discovered test-identity partition check, with 83 test modules and 537 methods discovered. Subsequent documentation-only commits do not trigger code CI.

Coverage includes:

- **Determinism and identity:** independent canonical JSON vectors (including Unicode order and control escapes), deterministic record identity without timestamps, identical repeated bundles, external writer equivalence with in-memory writer, and additive `1.1` acceptance with `2.0` rejection.
- **Golden conformance:** all five families, expected root and counts, reversibility state (`1` superseded, `1` retracted, `16` active in the final golden bundle), schema document acceptance/rejection and CLI receipt emission.
- **Adversarial fail-closed corpus:** 20 record semantic negative cases (unknown field, missing field, invalid status/tier/reason, duplicate reason, altered rule/policy identity, malformed temporal values, impossible bounds, capture-claim misuse, timezone error, malformed reference/resolution/payload identity, dangling record/occurrence/reversibility targets, duplicate definition, invalid projection metadata), 14 envelope/bundle negative cases (schema/type/id/tamper, noncanonical JSON, duplicate/unsorted records, truncated/empty/malformed JSONL, root/count mismatch and noncanonical manifest), multiple active supersessions, invalid schema document and payload-store missing/tampered objects.
- **Privacy:** private bundles rejected under public-only mode, source-root mismatch rejected, incomplete policy redaction rejected, unsupported projection policy rejected, private markers absent from public output, internal public record references remapped without dangling pointers and replay equality enforced.
- **Migration:** dry-run creates no output; apply preserves source, writes receipt, repeats deterministically and rejects existing output, truncated input, missing field, unsupported `2.0` and unsupported forward `superseded_by` links.
- **Bounded adapter/streaming:** tiny-chunk JSON parser equality including escaped punctuation and boundary numbers, truncation failure, read-only sidecar projection, unchanged workspace manifest/summary pins, private classification of retained baseline, rejection of output inside workspace or reuse, and self-affine basis deduplication.

### 4.1 Independent Verifier

`geocities_rebuild/w3_verifier.py` deliberately does not import the producer or adapter. It verifies:

1. canonical UTF-8 JSONL bytes, exact record schema/envelope, ordering, duplicate IDs and root/count manifest pins;
2. schema document identifier and version when supplied;
3. content-derived record IDs, rule and policy identities, status/tier/reason vocabularies and temporal interval/claim rules;
4. cross-record and typed occurrence/reference/record references through a disk-backed SQLite index;
5. append-only reversibility graph acyclicity and active-branch conflicts;
6. public-only privacy boundaries, redaction completeness, projection policy identity and full source-bundle projection replay;
7. optional payload-store presence and SHA-256 fixity;
8. deterministic `VerificationReceipt` generation with timing excluded from receipt identity.

The verifier's PASS report includes record counts by family, status counts, reversibility counts, checks performed, bundle root, manifest/schema hashes and projection/payload verification counts.

## 5. Bounded Read-Only Retained-Baseline Measurement

Method: the retained three-archive workspace was read only. The adapter wrote a new private sidecar output outside the workspace and outside Git; the independent verifier indexed and verified that sidecar with a temporary SQLite index in the private work directory. Original workspace paths and private sidecar roots are not published here. The workspace manifest and summary SHA-256 and stat metadata were identical before and after the run; the workspace was not opened for writing.

### 5.1 Adapter Projection Results

| Measure | Result |
| --- | --- |
| Input workspace manifest | `259,799,730` bytes, SHA-256 `c8b853c365689facdd7bb1ec1ded0dffb0cfed58dfba01b89641a3812579033e` (unchanged) |
| Input workspace summary | SHA-256 `8fd612388602e3829be2c858f0a75acf35c402dd75e8b5fe2e0bfe47937063f2` (unchanged) |
| Generated records | `695,779`: `82,071` ObservationRecords and `613,708` RelationshipRecords (`604,346` missing references and `9,362` source-affine references) |
| Sidecar records JSONL | `1,256,636,124` bytes (`1,198.42` MiB) |
| Sidecar manifest | `253` bytes |
| Total sidecar bundle files | `1,256,636,848` bytes (records, manifest and adapter report) |
| Evidence bytes relative to manifest | `4.837` x manifest bytes (`483.7`%) |
| Adapter wall time | `837.88` s (13:57.88) |
| Adapter peak RSS | `55,176` KiB (`53.88` MiB) |
| Adapter CPU | `99`% |
| Adapter throughput | `830.4` records/s; `1.43` MiB records/s |
| Adapter exit status | `0` (PASS) |

The adapter used 4,000-record disk-backed merge chunks and a temporary SQLite occurrence map with bounded cache. Temporary work files were removed after the successful sidecar write. Detailed private adapter receipts remain outside Git.

### 5.2 Independent Verification Results

| Measure | Result |
| --- | --- |
| Verifier wall time | `281.91` s (4:41.91) |
| Verifier peak RSS | `46,880` KiB (`45.78` MiB) |
| Verifier CPU | `99`% |
| Verifier throughput | `2,468.1` records/s; `4.25` MiB records/s |
| Verified records | `695,779` (`82,071` ObservationRecords, `613,708` RelationshipRecords) |
| Reversibility derived state | `0` superseded, `0` retracted, `695,779` active |
| Projection/payload checks | No public projection in private sidecar; `0` external payload objects checked (payload creation is outside this read-only projection scope) |
| Independent result | **PASS**, exit status `0`; canonical/schema/identity/reference/reversibility checks passed |
| Workspace integrity after measurement | Manifest/summary SHA-256 and stat metadata unchanged; independent post-measurement `verify-workspace` PASS (82,071 records, 70,310 payload objects, 77,519 presentation files, 604,346 missing references) in 32.63 s at 926,032 KiB peak RSS |

The verifier's temporary SQLite index was removed after verification. The detailed private verification report and timing log remain outside Git.

## 6. Storage, Performance and Scaling Limitations

- The retained baseline is a **three-archive non-probability test bed**, not full-collection coverage. These measurements do not predict or establish full-collection processing cost, completeness or feasibility.
- The sidecar JSONL is **`4.84` times** the source manifest size because it expands manifest records and missing references into explicit canonical evidence records with provenance, temporal and reason fields. Full-collection projection would require significantly more storage and partitioned/streaming design; no full-collection ingestion or benchmark was run.
- Adapter throughput is **`830.4` records/s** on this host and single process, dominated by per-record canonical JSON hashing and record writing. This is not suitable as a production or full-collection pipeline without partitioning, optimisation or a separately designed evidence store. Verification throughput is **`2,468.1` records/s**.
- Memory use was bounded well below the 248 MB source manifest: adapter peak RSS was about `53.88` MiB and verifier peak RSS about `45.78` MiB. Disk temp index and merge-chunk requirements still scale with record count and must be budgeted; current free capacity is not a full-collection forecast.
- The baseline adapter does not verify or copy payload objects into the sidecar and does not reconstruct missing resources. It projects manifest metadata and records `raw_bytes_available: false` for manifest-derived reference strings; it is not evidence of browser rendering, capture time or historical equivalence.
- Synthetic conformance does not establish production UI/usability, multi-user access, long-term schema migration at collection scale, external standards certification or permission for real public projections. The private sidecar contains real private-derived URLs and archive metadata and stays outside Git.
- Standards research has verification limits recorded in [W3 standards research](W3-STANDARDS-RESEARCH.md): ISO full texts were paywalled/HTTP 403, living standards are mutable, and maintained libraries were metadata-checked rather than installed or executed.

## 7. Recommended Next Decision

**Recommended:** accept the W3 specification, standards research, synthetic conformance evidence and bounded retained-baseline measurements as a **research-only baseline**, and keep the schema, producer, adapter and verifier **unactivated in production and browsing**. Before any production integration or schema activation, commission an independent review of the specification and an explicit decision on whether a separately bounded, read-only evidence-inspection prototype is justified within a future authorised package.

Do not start W4 or W5, change reconstruction substitution or frozen studies, publish private sidecars or treat synthetic conformance as production readiness. GEO59.1, R10/R3, infrastructure, preservation and production HOLD conditions remain unchanged.
