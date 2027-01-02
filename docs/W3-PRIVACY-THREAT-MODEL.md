# 🛡️ W3 Privacy Threat Model and Public Disclosure Policy

**Status:** research-only threat model and correction specification (2nd January 2027), produced for GEO60.3. It applies to synthetic W3 records and public disclosure experiments only. It does not authorise publication of real private evidence or projection of the retained baseline.

## 1. Scope, Assets and Assumptions

Protected assets include:

- original historical payload bytes and preserved source archives;
- private target URLs, hostnames, paths, lookup entries, payload digests and archive identifiers;
- private record IDs, occurrence IDs, reference IDs, source bundle root hashes and provenance locators;
- private audit mappings linking a source bundle to any disclosed material;
- reviewer identities, policy parameters, arbitrary reason strings and extension values that may encode sensitive context.

Assumptions:

- public outputs are distributed to an adversary who can read, copy, hash, compare and correlate every public disclosure and compare guesses against deterministic hashes;
- private source bundles and private audit receipts remain outside public distribution and are protected by host access controls;
- SHA-256 is preimage-resistant for high-entropy values, but deterministic hashes of low-entropy or guessable historical values enable confirmation attacks;
- public content may be reused or linked across releases, so public identities need an explicit scope;
- the current prototype has no public-key signing, trusted timestamping or key-management service.

## 2. Original GEO60.2 Projection Risks

The original `geocities.public-projection` design in the preserved 1.0 prototype was not sufficient for public disclosure:

| Risk | Evidence in the original design | Consequence |
| --- | --- | --- |
| Private record IDs retained | Each projected record contained `projection.source_record_id` equal to the private record hash | An adversary who guesses private content can hash it and confirm the private record exists; disclosures can be linked to all other uses of that ID |
| Private source bundle root published | Public manifest contained `projection.source_bundle_root_sha256` | Confirms an entire guessed private bundle and links disclosures from the same bundle |
| Private occurrence/reference/payload IDs retained | Public records kept occurrence IDs derived from private archive digest and ordinal, reference IDs derived from private reference bytes, and payload SHA-256 references | Dictionary confirmation of low-entropy historical paths/content and cross-release correlation |
| Field-name redaction only | The policy removed a fixed list of field paths | Any private value in another permitted field could leak: provenance producer/rule descriptors, policy parameters, reviewer IDs/limitations, reason codes, rationale codes, temporal values, arbitrary strings |
| Public verifier could not establish safety | Public-only verification checked classifications and a narrow set of key names | A structurally valid record with private content in an unexpected field could pass |
| Cross-bundle correlation | Deterministic IDs and source root hashes were stable across projections | Repeated publication linked the same source history and documented relationships |

## 3. Alternative Designs Considered

| Alternative | Assessment | Decision |
| --- | --- | --- |
| Keep field-name redaction and add more fields to the removal list | Fails open whenever new fields or arbitrary strings are added; public verifier still cannot judge private string safety; cross-bundle deterministic IDs remain | Rejected |
| Deterministic pseudonyms or keyed HMACs of private IDs | Deterministic pseudonyms still permit equality/correlation; HMAC requires a secret key and a public verifier cannot verify without key management or a designated verifier | Rejected for public standalone verification; private audit keys may be considered later |
| Public-key signatures or selective-disclosure credentials | Could provide authenticity and selective disclosure, but require key management, revocation, trust anchors and a different governance model; not justified for this bounded prototype | Deferred; document as future option if authenticity requirements emerge |
| Publish full private records or rely on obfuscated fields | Directly leaks private evidence or low-entropy guesses | Rejected |
| Separately scoped public identities, allowlisted sanitised records, public disclosure receipt and private-only derivation mapping | Removes private-derived IDs and source root from public output; creates new public-scope IDs that do not encode private values; reconstructs public records from a fixed safe allowlist; lets public verifier check internal integrity and profile compliance while private audit verifier checks the private mapping | **Selected for W3 1.1 disclosure profile** |

## 4. Corrected Public Disclosure Profile

### 4.1 Separately Scoped Public Identities

Public disclosure records use a new public scope identifier `pubscope:v1:<64 hex>` and public-only typed references:

- `public-occurrence` (`pubocc:v1:<64 hex>`);
- `public-reference` (`pubref:v1:<64 hex>`);
- `public-payload` (`pubpayload:v1:<64 hex>`).

Each public ID is derived only from `scope_id`, public ID kind and an ordinal:

```text
public_id = prefix + SHA-256(canonical({"kind": kind_name, "scope_id": scope_id, "ordinal": ordinal}))
```

No private record ID, occurrence ID, reference ID, payload digest, archive hash or source root is hashed into the public ID. Different scopes produce different public IDs even for the same source. The public receipt contains the scope and public ID registry; the private audit receipt maps source IDs to public IDs and remains outside public distribution.

### 4.2 Positive Allowlist Sanitisation

Public disclosure records are rebuilt from scratch rather than edited by deletion:

- allowed record types: `ObservationRecord`, `RelationshipRecord`, `DecisionRecord`, `ReviewRecord`; private `VerificationReceipt` records are withheld and listed in the private audit mapping;
- public record schema version is `1.1`;
- `privacy.classification` is fixed to `public`;
- provenance is the fixed public disclosure provenance (`geocities-public-disclosure-producer` and fixed public rule identity); no private producer, rule descriptor, source locator or migration mapping is copied;
- decision policy, reviewer identity, reviewer limitations and rationale/reason vocabulary are fixed public values or a reviewed public allowlist;
- original references, payload identities, temporal values, resolutions, extensions and all unlisted optional fields are omitted;
- internal record references are remapped to public record IDs in dependency order;
- public record identities are recomputed from the sanitised content;
- arbitrary private strings are never copied into public content.

The verifier enforces the same positive allowlist: public disclosure records with an unapproved field, a private classification, private reference type, non-allowlisted reason/rationale string or non-fixed provenance/policy/reviewer fail closed.

### 4.3 Independently Verifiable Public Disclosure Receipt

A public disclosure bundle contains `records.jsonl`, `manifest.json` and `disclosure-receipt.json`. The receipt pins:

- `disclosure_id` derived from public scope, policy identity, public record count and public record root;
- `scope_id`, disclosure policy and public record count/root;
- the complete public ID registry with kind and ordinal, allowing the verifier to recompute every public ID from the public scope;
- a fixed statement identifying sanitised public disclosure records.

The manifest pins the canonical receipt bytes by SHA-256. A public verifier independently validates canonical bytes, policy identity, receipt hash, disclosure ID, public ID derivation, record identities, allowed fields and references. It does **not** claim that structural validation proves absence of private knowledge: safety depends on the allowlist construction and private audit process.

### 4.4 Private Audit Mapping

When one is requested, a private-only audit receipt is written outside the public disclosure directory and contains:

- source bundle root hash and public bundle root hash;
- source and public record counts and a source-to-public record mapping, including withheld receipt records;
- source-reference to public-reference ID mappings;
- policy and scope identifiers.

The disclosure builder refuses to place the audit receipt inside the public disclosure directory. The independent verifier has a separate `verify-disclosure-audit` operation that checks source/public bundle pins, mapping bijection, withheld records and public ID registry correspondence. The private audit receipt is not included in public bundles or the public repository.

### 4.5 Threat Outcomes and Residual Risks

| Threat | Mitigation | Regression evidence | Residual risk |
| --- | --- | --- | --- |
| Guessing private content confirms via private IDs/root | No private IDs, source hashes, payload hashes or source root appear in public output | `test_public_disclosure_is_sanitised_scoped_and_independently_verifiable`, marker and private-ID scans | Public content itself may still be historically identifying if intentionally disclosed; policy review remains required |
| Cross-disclosure linkage through deterministic IDs | New public scope produces fresh public IDs; reusing the same scope would link disclosures and is therefore a caller responsibility | Different-scope test asserts different disclosure ID, root and IDs | Random scope generation/reuse policy is procedural; no key rotation or revocation service exists |
| Leakage through arbitrary strings or metadata | Positive allowlist rebuild and verifier enforcement; no extensions, temporal, reviewer IDs, policy parameters, original references or payload identities in public records | Disclosure marker scan, injection tests for extra fields, altered provenance, private classification and forbidden reason codes | Human/process review must confirm that selected public-safe values and disclosure scope are appropriate; verifier cannot judge semantics of allowed enum combinations beyond profile rules |
| Field-name redaction bypass | Replaced by positive reconstruction; old projection rejected by default | Old `projection-public` fixture raises `deprecated-unsafe-public-projection` | Preserved historical 1.0 fixtures still exist as unsafe research artefacts and must not be published or activated |
| Public verifier mistakes structural validity for safety | Public profile validation is explicitly bounded; private audit verification is separate and public docs state limits | Public-only checks and private audit checks separated in verifier CLI | No formal non-interference proof or independent security audit of implementation beyond synthetic tests and review |
| Private audit receipt accidentally published | Builder refuses audit path inside public output; docs and package layout keep it outside | Test asserting rejected inside path and output cleanup | Operators could still copy an audit file separately; procedural control remains |
| Disclosure authenticity/repudiation | Content hashes and canonical receipts detect alteration; no digital signature or trusted timestamp | Receipt hash mismatch tests | An attacker who can replace both manifest and receipt can create a different self-consistent disclosure; signatures/key management remain future work |
| Resource exhaustion during privacy verification | Bounded manifest/receipt/record reads and streaming records | Record-size/manifest limits tests | Large valid public disclosures still consume linear disk/time; no service is exposed |
| Correlation through public graph structure or permitted semantic categories | Minimised public IDs, positive allowlist and no private graph publication | GEO61 independent acceptance finding; no real disclosure authorised | Even sanitised graph topology and allowed semantic categories may enable correlation; real private disclosure remains prohibited pending review and mitigation |
| Collection-wide memory during disclosure/verification | Bounded per-record reads and explicit limits | GEO60.3 tests; GEO61 acceptance findings | Public disclosure generation loads complete collections in memory and verifier graph holds identities/relationships in memory; strictly bounded record-count-independent memory is unestablished and carried to W5 |

## 5. Safe Usage Rules

1. Do not publish the preserved 1.0 `projection-public` fixture or use the deprecated projection API; it is retained only for historical reproducibility and rejects by default.
2. Use a fresh, random public scope for each public disclosure. Do not reuse a scope unless disclosures are intended to be linkable.
3. Keep private source bundles, private audit receipts, sidecars and logs outside Git and outside public disclosure directories.
4. Review public disclosure content and policy allowlists before release; verifier PASS means structural/profile conformance, not ethical or archival approval.
5. Keep this research-only profile unactivated in production browsing and reconstruction until separately accepted.
