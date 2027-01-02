# 🔎 W3 Standards and Maintained-Implementation Research

**Status:** public-document research completed 2nd January 2027 for the research-only W3 prototype. This note records what was checked, exact versions and dates observed, licence/access findings, what was adopted or rejected and the remaining verification limits. It is research evidence, not legal advice or a production dependency approval.

## 1. Verification Method and Limits

- Sources were checked through public web pages, RFC Editor texts, W3C and WHATWG pages, Library of Congress pages, PyPI JSON metadata and the public GitHub API on 2nd January 2027 (UTC/AEDT as observed).
- No package was installed, no external code was executed and no third-party code, data or payload was copied into the repository. The prototype remains Python standard library only.
- ISO full texts are paywalled and the direct ISO page returned HTTP 403 to the research client. ISO 14721:2025 and ISO 28500:2017 status, edition and dates were confirmed from public catalogue metadata and previews, not from a full-text licence review.
- Living standards (WHATWG HTML and URL) change over time; their observed dates are recorded rather than treated as immutable versions.
- Licence findings are metadata observations. Redistribution or deployment adoption still requires the licence, attribution, security and maintenance review described in [Licensing and Attribution](LICENSING-AND-ATTRIBUTION.md).

## 2. Standards and Specifications Reviewed

| Standard or specification | Version and date observed | Licence or access position | Relevance and W3 decision |
| --- | --- | --- | --- |
| W3C PROV-O and PROV-DM | W3C Recommendations, 30th April 2013 | Public W3C documents; W3C document licence applies to specification text | Concepts of entities, activities, agents, derivations and bundles informed provenance fields and the append-only event model. W3 deliberately did not adopt RDF/OWL/JSON-LD as a runtime dependency; plain JSON fields carry the minimal provenance needed by this profile. |
| ISO 14721 OAIS | ISO 14721:2025, edition 3, published March 2025 (CCSDS 650.0-M-3, December 2024), replacing withdrawn ISO 14721:2012 | ISO standard is paid/paywalled; public abstract, catalogue metadata and CCSDS preview summaries reviewed | Informed separation of immutable source objects, evidence metadata, derived views and fixity. No OAIS conformance or certification claim is made. W3 does not implement a full archival information package. |
| PREMIS Data Dictionary | Version 3.0, maintained by Library of Congress PREMIS Maintenance Activity | Public Library of Congress documentation | Object/event/agent/rights and fixity vocabulary informed completeness checks for provenance and receipts. No full PREMIS registry or XML serialisation is implemented; only the small subset needed for evidence records is mapped conceptually. |
| BagIt | RFC 8493, October 2018 | IETF RFC, freely accessible | Payload/tag manifest and checksum package concepts informed bundle manifest/root pin design. No BagIt package or validator dependency was added; the current bundle is a minimal JSONL format, not a BagIt bag. |
| OCFL | OCFL 1.1.1 patch release announced 7th November 2024 (1.1 series) | Public specification and implementation notes; OCFL specification repository is maintained publicly | Transparent versioning, fixity and migration concepts informed append-only policy and future export/backup design. W3 does not adopt OCFL directory layout or storage infrastructure at prototype stage. |
| WARC | ISO 28500:2017, edition 2, published August 2017 and confirmed in 2023 | ISO standard is paid/paywalled; public catalogue metadata and previews reviewed | Revisit, digest, capture metadata and archive provenance concepts informed payload/occurrence identity and inferred-revisit caution. Current local test bed is mostly compressed TAR; no WARC parser is changed or implemented by W3. |
| Memento | RFC 7089, December 2013 (metadata updated May 2026) | IETF RFC, freely accessible | TimeMaps, datetime negotiation and version concepts informed temporal evidence fields and future access thinking. W3 does not activate Memento negotiation, live access or automatic version selection. |
| RFC 3986 URI syntax and resolution | RFC 3986 / STD 66, January 2005; updated by RFC 7320 and RFC 8820 | IETF RFC, freely accessible | Reference syntax, original reference preservation and standards-resolution layer. W3 keeps original references and resolution basis separate and does not treat standards resolution as historical alias evidence. |
| WHATWG URL and HTML Living Standards | Living standards observed 2nd January 2027 (HTML page showed last update 1st January 2027) | Creative Commons Attribution 4.0 International, per WHATWG pages | Modern URL/HTML parser behaviour and meta-refresh context are reference points, with explicit caution that current browser behaviour is not historical browser equivalence. W3 records parser-dependent observations conservatively. |
| RFC 3339 timestamps | RFC 3339, July 2002; updated by RFC 9557 | IETF RFC, freely accessible | Date-time syntax informed instant values with explicit timezone offsets. W3 adds separate precision, uncertainty, kind and capture-claim fields for mtime, author claims, inferred periods and unknown time. |
| JSON Schema | JSON Schema 2020-12 is the current published dialect per json-schema.org | Public specification and meta-schema; JSON Schema initiative terms apply | W3 publishes a 2020-12 schema document (`schemas/w3/evidence-record-v1.schema.json`) with explicit schema version. The independent verifier implements the same structural and semantic checks without adding the `jsonschema` runtime dependency. Future conformance runs could validate with a maintained validator after licence review. |
| RFC 8785 JSON Canonicalization Scheme (JCS) | RFC 8785, June 2020 | IETF RFC, freely accessible | W3 adopts a restricted JCS-compatible profile for its no-float data model: UTF-16 key ordering, ECMAScript string escaping, compact UTF-8 output and exact-integer bounds. It is not advertised as a general floating-point JCS library. Producer and verifier implement it independently and compare test vectors. |

## 3. Maintained Implementations Checked

The following maintained Python projects were checked as candidates. None was installed, imported or added as a dependency for this prototype.

| Project | Version and release date observed | Licence observed | Maintenance observation | W3 decision and rationale |
| --- | --- | --- | --- | --- |
| `rfc8785` (`trailofbits/rfc8785.py`) | 0.1.4, uploaded 27th September 2024; requires Python >=3.8 | Apache-2.0 (PyPI classifier and GitHub API metadata) | GitHub repository not archived; last push 27th December 2026 | Not adopted. The restricted W3 data model has no floating-point numbers, so a small independent standard-library implementation is sufficient and avoids adding a runtime dependency to the zero-dependency pilot. A future general JCS export should reuse this maintained implementation after review and cross-check against its vectors. |
| `jsonschema` (`python-jsonschema/jsonschema`) | 4.26.0, uploaded 7th January 2026; requires Python >=3.10 | MIT (PyPI metadata and GitHub API licence) | GitHub repository not archived; active push 1st January 2027 | Not adopted for runtime or CI. The schema is published in JSON Schema 2020-12; the independent verifier implements the subset and semantic rules directly. A later conformance job may use this maintained validator if adding a reviewed dependency is justified. |
| `bagit` (`LibraryOfCongress/bagit-python`) | 1.9.0, uploaded 13th June 2025 | Public Domain / CC0 (PyPI classifier and repository README) | GitHub repository not archived; last push 18th June 2026 | Not adopted. W3 does not produce BagIt packages and a packaging dependency is unnecessary for a minimal sidecar record bundle. BagIt concepts remain a candidate for future export receipts. |
| `ocfl-py` (`zimeon/ocfl-py`) | 2.1.0, uploaded 26th June 2026; requires Python >=3.8 | MIT (GitHub API licence metadata) | GitHub repository not archived; last push 26th June 2026 | Not adopted. OCFL layout is a storage/versioning candidate for future backup and migration work, not required for synthetic records. The prototype keeps a plain JSONL-only contract to avoid imposing storage infrastructure prematurely. |

## 4. Decisions Taken from the Research

1. **Plain JSON and RFC 8785-derived restricted canonicalisation** are used rather than RDF/OWL or a general JCS dependency. This keeps records readable, deterministic, portable and implementable in standard-library Python. The restriction to no floats is explicit and tested.
2. **No volatile creation timestamps in hashed records.** Record IDs derive from `schema`, `schema_version`, `record_type` and `content`; timing belongs in separate verification and adapter reports. This directly resolves the content-identity versus timestamp question.
3. **Append-only backward links only.** Immutable records carry `supersedes` and `retracts`; a verifier derives retired state. `superseded_by` is rejected as an immutable-record field because maintaining it would require rewriting hashed history.
4. **JSON Schema 2020-12 is the published schema dialect**, with a specific schema version and explicit compatibility rule for additive minor versions. The verifier is deliberately independent of the producer and of optional validator libraries.
5. **PREMIS, PROV, OAIS, BagIt, OCFL, WARC and Memento are conceptual standards references**, not bundled implementations. Their terminology informs separation, provenance, fixity and versioning without adding frameworks or claims of certification.
6. **WHATWG living standards and RFC 3339/3986 are cited with caution.** Historical browser behaviour and author claims are not equivalent to current standard parsing or capture times; W3 records parser-dependent observations and temporal uncertainty explicitly.
7. **Maintained implementations were not added without a concrete need.** Each candidate's version, licence and activity were recorded so a future implementation choice can be made with evidence instead of assuming a library is unmaintained or automatically suitable.

## 5. Unresolved Verification Questions

- Full ISO text and licence review for ISO 14721:2025 and ISO 28500:2017 remains unverified because the text is paywalled and direct ISO page access was blocked (HTTP 403).
- `rfc8785`, `jsonschema`, `bagit` and `ocfl-py` versions were verified from public package metadata and repository API metadata, not by installing or executing them. Compatibility with the project's Ubuntu 26.04 Python 3.14 environment remains to be tested if any is proposed as a dependency.
- WHATWG living standards are mutable; any future conformance claim must pin a dated snapshot and test corpus.
- W3 does not yet map its plain JSON records to RDF/PROV-O, PREMIS XML or BagIt/OCFL packages. Export mappings require separate design, licence review and synthetic fixtures before publication or adoption.
