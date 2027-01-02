# 📖 GeoCities Project Glossary

This glossary defines the terms used by the GeoCities reconstruction project so that newcomers, researchers and developers can follow the documentation without assuming prior knowledge of its history. It describes current usage in the project. Where a term has a wider standard meaning, the project may impose stricter evidence or safety conditions than the general definition.

## Core Preservation Terms

| Term | Meaning in This Project |
| --- | --- |
| **Archive source** | An original compressed collection or index file treated as read-only evidence. Sources are never modified, and original compressed bytes are authoritative subject to fixity and provenance checks. |
| **Occurrence** | One archived appearance of a resource in a source archive, identified by source archive identity and member position plus raw path metadata. Repeated occurrences are preserved separately even when their payload bytes are identical. |
| **Payload** | The original raw bytes of an archived resource. Content-addressed storage keeps one byte object per verified digest while occurrence records retain every appearance. |
| **Content-addressed store** | A storage layout in which payloads are addressed by a cryptographic digest of their bytes. The current pilot uses SHA-256 paths under `payloads/sha256/`. |
| **Archive digest** | The Base32 SHA-1 payload digest recorded in CDXJ metadata. It is treated as archival provenance metadata, not as a modern collision-resistant security guarantee. |
| **SHA-256 digest** | The cryptographic digest used by the project for payload object addressing, integrity checks and manifest/receipt pins. |
| **Manifest** | The structured metadata file describing archives, occurrences, paths, payload references, missing references, source-affine decisions and pins for a reconstructed workspace. |
| **Pinned value** | A recorded digest or identity expected to remain unchanged. Processing stops rather than silently repairing or ignoring a mismatched pin. |
| **Reconstruction workspace** | A private output directory containing immutable payload objects, occurrence metadata and a derived presentation tree. It is not an original source archive. |
| **Presentation tree** | The derived static website generated from a verified workspace. It is separate from raw payload objects and may be regenerated; it is not authoritative over raw bytes. |
| **Integrity receipt** | A machine-readable record of hashes, counts, permissions and verification outcomes for a completed operation. |
| **Fixity** | Evidence that bytes have not changed, usually through cryptographic digests and independent re-verification. |

## Historical Web and Source Terms

| Term | Meaning in This Project |
| --- | --- |
| **GeoCities** | The historical personal web-hosting community whose archived material is the project's current subject and test bed. |
| **Archive Team collection** | The large community preservation collection of GeoCities material, including a patched public torrent and restricted Internet Archive items. Most of it is not present locally. |
| **Index (CDX/CDXJ)** | A metadata index describing archived web captures, URLs, timestamps, archive digests and WARC locators. An index hit is a lead, not a recovered payload. |
| **WARC** | Web ARChive format used by web archives for captured responses and related records. The project's local test-bed source files are mostly compressed TAR archives, not WARC files. |
| **Revisit record** | An archive record that refers to earlier stored content, often by digest and archive location. Observed revisit relationships are treated as inferred unless reference headers or payload linkage are independently verified. |
| **Exact-root replay** | Serving a directory's root URL directly through a replay interface. Directory-index payload verification does not prove exact-root replay behaviour. |
| **Capture time** | The actual time at which a historical resource was captured. It is distinct from archive member modification time, filesystem time, author claims and indexed conversion timestamps. |
| **Member modification time (mtime)** | Timestamp stored in a TAR/ZIP/archive member header. It is archive metadata, not verified capture time. |
| **Date claim** | A date stated inside preserved content, such as an HTML meta claim or labelled text update. It is authored evidence and not an independently verified capture date. |
| **Test bed** | The bounded current collection used to investigate historical quirks, validate methods and demonstrate capabilities. It is not the complete GeoCities web or a probability sample. |

## Identity, Resolution and Evidence Terms

| Term | Meaning in This Project |
| --- | --- |
| **Six evidence layers** | The required separation of: (1) original recorded URL identity, (2) standards-compliant URL resolution, (3) historically demonstrated aliases and redirects, (4) byte-identical content across different URLs, (5) probable intended resources inferred contextually, and (6) ambiguous or unresolved references. |
| **Original reference** | The literal reference string as preserved in raw archived content, including case, encoding, query, fragment and whitespace. |
| **Resolution** | Applying documented URL/HTML/CSS rules to a reference. It does not by itself prove historical identity or intended target. |
| **Source-affine resolution** | A conservative pilot policy that prefers a unique same-source candidate when resolving a missing reference, while retaining explicit conflict/provenance records. It is a replay policy, not capture-time evidence. |
| **Historical alias or redirect** | A URL relationship demonstrated by dated historical evidence such as HTTP redirect headers, archived listings or other records. It may be time-dependent and is never assumed permanent. |
| **Candidate** | A possible matching occurrence or resource. A candidate is not a confirmed recovery or selected substitution. |
| **Evidence tier** | A categorical description of the strength and kind of evidence supporting a relationship or decision. It is intended to be explicit, auditable and machine-readable in the proposed W3 schema. |
| **Uncertainty** | Explicit recording of missing, ambiguous, conflicting, temporal, encoding or parser limitations. Uncertainty must not be silently converted into a confident result. |
| **Refusal** | An outcome in which the system declines to classify or equate content because required context or identity checks fail. Refusal is a safe, expected result. |
| **Ambiguity** | A state with more than one plausible interpretation or candidate, such as multiple conflicting payloads or uncertain historical mapping. |
| **False equivalence** | Incorrectly treating content, URLs or pages as equivalent when authored or historical differences exist. |
| **Meta refresh** | An HTML `<meta>` tag that requests a browser redirect. In this project it is observed as authored evidence only and is not followed or applied. |
| **Unsupported URL scheme** | A reference whose scheme is outside the supported local parsing/resolution policy, recorded as unresolved rather than fetched. |
| **Impossible composite** | A reconstructed view that combines resources or versions from incompatible historical periods or contexts. Avoiding such composites is a core requirement. |

## Project Architecture and Operations Terms

| Term | Meaning in This Project |
| --- | --- |
| **International pilot (`international_pilot`)** | The bounded standard-library build, combine, extend, audit, verify and private browsing implementation in `geocities_rebuild/international_pilot.py`. |
| **Payload layout `sha256-v1`** | The current pilot payload storage layout using content-addressed SHA-256 objects with separate occurrence records. |
| **Loopback-only serving** | A private HTTP preview bound to `127.0.0.1` and accessed locally or through SSH forwarding, never publicly exposed. |
| **CSP and scripts-disabled presentation** | The security posture that serves derived pages with a restrictive content policy and does not execute archived scripts. |
| **Workspace verification** | Read-only checking of manifest/summary relationships, source pins, payload objects, presentation membership and missing/source-affine records (`verify-workspace`). |
| **Browse verification** | Automated read-only loopback HTTP acceptance checks over selected routes and headers (`verify-browse`). |
| **Private evidence layer** | Evidence kept outside Git, such as target identities, payloads, detailed manifests, seeds, collector receipts and private review packages. |
| **Public-safe aggregate** | Counts, conclusions and limitations that can be published without exposing private target URLs, payloads, digests, locators, credentials or archive contents. |
| **Synthetic fixture** | Deterministic invented test data used to exercise code paths without historical archive content. |
| **Deterministic seed** | A fixed private value used for reproducible sample selection or tests; the value remains private when selection relates to private evidence. |
| **Catalogues and dependency stores (V1/V2/V3)** | Experimental SQLite/query/publication and dependency-storage layouts explored on synthetic and selected metadata. V1 is the reference layout; V2/V3 remain research/opt-in unless separately approved. |
| **Synthetic capacity profile** | A generated workload used to measure storage, memory and time behaviour. Results are synthetic observations, not predictions for the full collection. |
| **Full-collection scalability** | Whether the full Archive Team collection can be processed within practical time, storage and memory limits. It is currently **unproven**; no full-collection ingestion or benchmark has been performed. |

## Research, Governance and Work-Package Terms

| Term | Meaning in This Project |
| --- | --- |
| **HOLD** | A condition in which work is paused pending explicit approval, evidence or another prerequisite. HOLD is not permission to proceed with a smaller version of a gated action. |
| **Owner decision** | A decision explicitly reserved for the project owner, such as approving retrieval, destructive actions, new acquisition, infrastructure changes or strategic direction. |
| **GEO59.1** | The proposed, unapproved future bounded external validation retrieval gate described in the GEO59 package. It is not approved or executed. |
| **R10/R3** | The frozen missing-reference and shared-resource recovery study, including its Phase 0 sample, synthetic trial, Phase 2 preparation and privately frozen target truth. Stage A and real Phase 2 execution remain HOLD. |
| **Stage A** | The candidate-generation stage of the frozen R10/R3 Phase 2 protocol. It has not been executed against the real sample. |
| **W1-W5** | The accepted development sequence from GEO60: W1 planning consolidation; W2 reproducible private test-bed demonstration; W3 evidence and uncertainty architecture proposal; W4 selective automation-first adjudication proposal; W5 local supplement and partitioned-scale design. W3 and W4 research/planning are complete with conditional research-only acceptance; W5 research and proposal are complete for independent review only with no W5 implementation, demonstration or real local metadata scan executed. |
| **Option C** | The accepted balanced incremental delivery strategy for the project, balancing practical reconstruction delivery with scientific rigour, engineering quality and long-term public benefit. |
| **Evidence and uncertainty record (W3)** | Research-only versioned record design (specification 1.1) connecting references, candidates, decisions, provenance, temporal context and uncertainty in a reversible, independently verifiable form; conditionally accepted research-only, not activated in production. |
| **Design for extraction** | Keeping domain-specific GeoCities adapters separate from general evidence, fixity and verification components so reusable parts can later be extracted without premature framework-building. |
| **Negative result register** | The explicit index of unsuccessful experiments, rejected approaches and unresolved questions retained so future work does not repeat them unknowingly. |
| **Reproducibility receipt** | A captured record of commands, inputs, outputs, resource use and environment sufficient for independent re-checking. |

## W3 Research Prototype Terms

| Term | Meaning in This Project |
| --- | --- |
| **Evidence record bundle** | A directory containing canonical `records.jsonl` and a deterministic `manifest.json` pinning record count and exact record root hash. |
| **Restricted JCS profile** | The W3 no-float, exact-integer subset of RFC 8785 JSON canonicalisation with UTF-16 key ordering and ECMAScript string escaping, implemented independently by producer and verifier. |
| **Append-only supersession and retraction** | New records carrying backward `supersedes` or `retracts` record IDs; earlier hashed records are never edited and retired state is derived by the verifier. |
| **Public projection (withdrawn)** | The original 1.0 derived-bundle design; withdrawn after GEO60.3 found correlation-prone private IDs/source root retention and insufficient field-name redaction. Preserved historical fixtures are rejected by default. |
| **Public disclosure** | The corrected profile: separately scoped public identifiers, positive allowlist sanitised records, fixed public metadata, a public disclosure receipt and a private-only audit mapping. |
| **Public scope identifier** | A `pubscope:v1:` scope value used with ordinal and kind to derive `pubocc`/`pubref`/`pubpayload` IDs without encoding private IDs or content. |
| **Disclosure receipt** | Canonical public receipt pinning scope, policy, public record count/root and complete public ID registry, checked independently by the verifier. |
| **Private audit receipt** | Private mapping of source records/public IDs/pins kept outside public disclosure bundles and Git. |
| **Active-source graph semantics** | Derived append-only state in which only links from active records retire targets; corrections/retractions can be corrected/retracted without mutating earlier records. |
| **Sidecar output** | A separate evidence output directory outside the read-only reconstruction workspace. It does not alter or replace workspace manifests, payloads or presentation files. |

## W4 Selective Adjudication Terms

| Term | Meaning in This Project |
| --- | --- |
| **Selective adjudication** | Research-only proposal for tiered deterministic verification, calibrated automated assessment/abstention, independent corroboration, human judgement and explicit unresolved outcomes rather than full manual review or unconditional automation. |
| **Deterministic verification tier** | Cases resolved by explicit rule-checkable facts within a bounded evidence packet, such as exact/byte matches, bounded no-evidence, explicit conflict or malformed/unsupported syntax; not historical truth outside the packet. |
| **Automated evidence assessment** | Calibrated scoring of structured evidence features for triage or abstention; not ground truth or authority for identity/alias/capture-time claims. |
| **Calibrated abstention** | Explicit refusal to give a definitive label when evidence is insufficient, uncertain or conflicting, with abstention rate and coverage-risk reported. |
| **Active learning (W4 proposal)** | Using uncertainty/risk/diversity/random quotas to select a bounded development-pool review batch; unsuitable as an unbiased evaluation sample without independent audit. |
| **Stratified quality assurance** | Predeclared random/stratified audit of automated decisions and high-risk strata with per-stratum error/coverage reporting. |
| **Blind control** | Review item shown without model suggestion to detect anchoring/confirmation bias. |
| **Candidate-output leakage** | Unauthorised presence of candidate method outputs, scores, rankings, truth labels or prior reviewer labels in reviewer/evidence inputs; prohibited and tested. |
| **Circular validation** | Using frozen evaluation truth or its derivative to train/tune the method claimed to be evaluated; prohibited by split and provenance controls. |
| **Simulated reviewer** | Scripted synthetic reviewer used only to test workflow/disagreement mechanics; does not establish real human workload or usability. |

## W5 Partitioned-Scale and Local Evidence Terms

| Term | Meaning in This Project |
| --- | --- |
| **Partitioned evidence store** | Proposed immutable canonical segment files grouped by deterministic logical partitions, with separately generated partition/segment/global manifests and rebuildable derived indexes; research-only and not implemented or activated. |
| **Logical hash bucket** | Fixed deterministic bucket assignment in a versioned hash domain derived from a stable content key; order-independent and independent of physical partition count when the logical record set and bucket rule are unchanged. |
| **Global record root** | Proposed deterministic root over sorted content-derived record identities and canonical record hashes, independent of physical layout, segment grouping, compression and processing order. |
| **Layout root** | Proposed deterministic root over partition/boundary/segment layout metadata; pins how the logical records were physically arranged without changing the logical global record root. |
| **Rebuildable index** | Derived SQLite metadata/reference/edge index that can be discarded and rebuilt deterministically from authoritative canonical segments; never evidence authority and never used to repair segment bytes. |
| **Disk-backed graph verification** | Proposed bounded-memory verification of cross-partition reference resolution, cycles, multiple active corrections and active-source reversibility using external sort/SQLite temporary tables rather than collection-wide in-memory graphs. |
| **Generation and commit marker** | Immutable set of committed segments and manifests published atomically by a generation manifest/commit marker; uncommitted staging is invisible to readers. |
| **Quarantine** | Explicit labelled retention of uncommitted, partial, stale or corrupt recovery material for inspection instead of silent deletion or acceptance. |
| **Streaming public disclosure** | Proposed partition-by-partition positive-allowlist public projection with fresh public scope, scoped public IDs, public receipt and private-only audit mapping; still subject to residual graph-correlation risk and not authorised for real private disclosure. |
| **Local evidence discovery index** | Proposed private rebuildable metadata index over already locally preserved collections for candidate discovery; distinct from evidence adjudication, version selection and reconstruction substitution. |
| **Exact original URL/path spelling** | Losslessly preserved original bytes/case/encoding/query of a recorded reference or path; derived lookup keys (casefold, SURT, percent-normalised) remain separate and never replace the original. |
| **Capture-time uncertainty** | Explicit separation of archive member mtime, index/CDXJ timestamp, authored date claim, inferred period and unknown time; none is automatically treated as verified capture time. |
| **Bounded-index absence** | A no-result outcome scoped to the supplied local discovery index and recorded coverage; never a global historical absence claim. |

## Reading and Navigation Terms

| Term | Meaning in This Project |
| --- | --- |
| **Authoritative current document** | A public document that states current decisions, status, requirements or architecture. Dated historical logs remain evidence but do not override current documents. |
| **Historical evidence record** | A dated report or log preserved for provenance, reproducibility and lessons learned. Instructions inside it may be superseded. |
| **Public-safe publication** | Committing documentation or code to the public repository only after ensuring no private evidence, target identities, payloads, credentials or restricted materials are included. |
| **Preservation-first** | Prioritising immutable originals, provenance and reversibility over speed, convenience or visually complete output. |
