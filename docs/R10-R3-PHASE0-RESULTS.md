# R10/R3 missing-reference and shared-resource recovery — Phase 0 results

1st January 2027. **Phase 0 baseline freeze, integrity verification and
deterministic sampling are complete. This report is aggregate-only; detailed
targets, occurrence IDs, private pins, seed material and the regression/baseline
artifacts remain local outside Git. Phase 2 candidate evaluation has not
started and requires independent review/approval.**

## 1. Scope and host capacity preflight

Phase 0 operated read-only on the retained `Geo24-JCN` completed reconstruction
workspace on Samsung ext4. No original archive, research tree, completed
workspace or database was modified; no network fallback, substitution or
Mainframe access occurred.

Host-capacity preflight before processing: **PASS** (no reasons):

- Available memory: `10,980,540,416` bytes; required allowance: `4,294,967,296`
  bytes (2 GiB process peak allowance plus 2 GiB host reserve).
- Available Samsung workspace space: `469,224,677,376` bytes; required
  allowance: `1,375,731,712` bytes (scratch/ledger allowance plus 1 GiB host
  reserve).
- Mainframe untouched; one bounded process at a time at low CPU priority.

## 2. Input integrity verification

`verify-workspace` was run before and after Phase 0 and returned **PASS** both
times; manifest and summary pins (recorded privately) were unchanged.

| Integrity aggregate | Result |
| --- | ---: |
| Result | PASS |
| Records | 82,071 |
| Regular files | 77,521 |
| Distinct payloads | 70,310 |
| Payload objects verified | 70,310 |
| Presentation files verified | 77,519 |
| Missing references | 604,346 |
| Source-affine references | 9,362 |

## 3. Refreshed aggregate baseline

Existing maintained pilot audits were executed read-only and returned PASS with
results matching the established aggregate baseline.

### Missing-reference population (`missing-audit`)

- **604,346** missing reference occurrences to **264,729** unique exact-string
  targets.
- **71,779** repeated targets covering **411,396** occurrences; maximum
  references for one target: **29,638**.
- Targets by reference count: `1`: 192,950; `2-4`: 57,990; `5-9`: 8,678;
  `10-49`: 4,669; `50-99`: 297; `100-499`: 124; `500+`: 21.
- Targets by distinct candidate source-site count: `1`: 234,439; `2-4`: 28,980;
  `5-9`: 998; `10-49`: 291; `50+`: 21.
- By reason (unique targets / occurrences): `not-captured` 232,464 / 550,757;
  `unsupported-url` 32,207 / 53,090; `conflicting-candidates` 44 / 483;
  `malformed-url` 14 / 16.
- By target host category (unique targets): `other_external` 140,325;
  `www_geocities` 78,475; `invalid` 29,982; `visit_geocities` 14,623;
  `yimg` 89; `bare_geocities` 534; `regional_geocities` 343;
  `geocities_yahoo` 175; `pic_geocities` 173; `other_sub_geocities` 10.
- Shared path prefixes (unique targets): `/images/` 1,430; `/clipart/` 172;
  `/pictures/` 89.
- Cross-source spread: 4,719 targets referenced from multiple archives; 137
  from multiple source hosts; 30,290 from multiple candidate source sites
  (241,213 occurrences).

### Reference/identity and redirect aggregates

- `reference-audit`: PASS on 82,071 records; 3,099 payload digests at multiple
  URLs (7,873 occurrences), 23 across multiple hosts (110 occurrences), 2,793
  across candidate site prefixes (6,786 occurrences), and 978 exact-URL
  conflicting-payload keys.
- `redirect-audit`: PASS across 30,959 pages; 191 pages with authored
  meta-refresh, 192 elements, 190 extractable targets and 2 delay-only/no-target
  elements. Observation-only; no redirect was followed or applied. Statuses:
  34 exact, 2 unique-case, 1 directory-index, 153 not-captured.

## 4. Deterministic Phase 0 sampling frame

Sampling used only manifest metadata and existing `international_pilot` URL/site
helpers. Ranking is deterministic SHA-256 of the selected target with a private
seed derived from the pinned manifest and summary digests; it is independent of
any recovery score. Quota was **25 unique targets per non-empty stratum** with
fixed overlap priority and no biased backfilling.

Priority order was chosen to preserve negative-control strata before overlap:
`S7 conflicting-candidates`, `S8 unsupported/malformed`, `S1 platform/shared
host`, `S2 shared path prefixes`, `S3 high source-site spread`, `S4
cross-archive or source-host spread`, `S5 same-host repeated/basename-or-case`,
`S6 singleton not-captured baseline`. **22,548** targets matched multiple
strata; **35,633** unique targets did not match any defined stratum and were not
sampled. The post-priority assigned population is stratified heuristic, not a
probability sample.

| Stratum | Raw candidates | Assigned after priority | Selected | Shortfall |
| --- | ---: | ---: | ---: | ---: |
| S7 conflicting candidates | 44 | 44 | 25 | 0 |
| S8 unsupported/malformed controls | 32,221 | 32,221 | 25 | 0 |
| S1 platform/shared host categories | 15,070 | 15,069 | 25 | 0 |
| S2 shared path prefixes | 1,646 | 1,481 | 25 | 0 |
| S3 high source-site spread (5+) | 1,310 | 1,184 | 25 | 0 |
| S4 cross-archive or source-host spread | 4,810 | 3,102 | 25 | 0 |
| S5 same-host repeated/basename-or-case | 29,721 | 28,830 | 25 | 0 |
| S6 singleton not-captured baseline | 167,103 | 147,165 | 25 | 0 |
| **Total selected** | | | **200** | **0** |

Selected sample contains **200** unique targets covering **6,127** missing
reference occurrences; the largest selected target contributes 4,925
occurrences. The private registration and sample manifest are stored locally
with mode `0600` outside Git; aggregate leakage checks found zero selected target
strings or URL markers in the public aggregate.

Frozen pre-registration details (recorded privately): study plan commit
`557db57cda26612fe2b548d8711e1c5ecb12a59a`, Phase 1 method fingerprint
`89eb7a8ef83b14bb8e802139ae32e1aac2e102eeb4a3f89026a464d513815b83`,
temporal-policy fingerprint
`d3ed7be65de9a52a86a35e3d9f7a34ce29b52751a954851044dafdf0e3b288d7`,
per-method retention limit 5, global row limit 2,000. Candidate methods, scoring
formulas and independent adjudication instructions remain as specified in the
study plan; no candidate evaluation was performed in Phase 0.

## 5. Resource measurements

All steps ran sequentially with Linux timing/RSS measurement on the Samsung
workspace:

| Step | Wall s | User s | Sys s | Max RSS KiB | Exit |
| --- | ---: | ---: | ---: | ---: | ---: |
| `verify-workspace` before | 31.99 | 16.76 | 5.61 | 926,112 | 0 |
| `missing-audit` | 9.37 | 8.54 | 0.82 | 1,104,464 | 0 |
| `reference-audit` | 89.35 | 87.76 | 1.57 | 926,092 | 0 |
| `redirect-audit` | 35.26 | 33.95 | 1.30 | 925,992 | 0 |
| Phase 0 deterministic sampler | 11.89 | 10.80 | 1.06 | 1,310,660 | 0 |
| `verify-workspace` after | 17.19 | 14.20 | 2.97 | 925,976 | 0 |
| **Total** | **195.05** | **172.01** | **13.33** | **max 1,310,660** | **0** |

Limits were respected: wall **195.05 s ≤ 900 s**; peak RSS **1,310,660 KiB
(1.25 GiB) ≤ 2 GiB**; private output total **190,772 bytes (186 KiB) ≤ 32 MiB**;
no Phase 2 payload-read budget was used (integrity-verification reads are
separately accounted in the two `verify-workspace` runs); sampling read
manifest metadata only.

## 6. Limitations and recommended next steps

Limitations:

- Phase 0 only; no candidates generated, no labels created, no adjudication or
  precision/false-positive measurement performed.
- The sample is stratified and bounded, not a probability sample; no recovery
  rate or collection-wide extrapolation is justified.
- Priority ordering intentionally places specialized negative-control strata
  before overlapping recovery-lead strata; 35,633 targets fit none of the eight
  strata and remain outside this sampling frame.
- Private target strings, occurrence IDs, manifest/summary pins and seed
  material remain local and must not be published or committed.

Recommended next steps for independent review:

1. Review the private Phase 0 registration/sample manifest and confirm the eight
   strata, priority order, 200-target selection and frozen method/temporal
   fingerprints.
2. Approve Phase 2 separately before any candidate evaluation: use only the
   frozen methods and pre-registered scoring/adjudication protocol, create
   independent labels before scoring, and enforce the planned candidate,
   payload-read, wall-time and private-ledger limits.
3. Keep Phase 2 evidence private; publish only sanitised aggregate results with
   confirmed URL availability separated from temporally compatible recovery and
   inferred substitutions.
4. Do not automatically substitute resources, modify original archives or start
   Gate 2 cleanup; Gate 2 remains HOLD and Mainframe remains untouched.
