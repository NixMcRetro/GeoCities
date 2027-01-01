# R10/R3 Phase 0 — independent reproducibility verification

2nd January 2027. **Result: PASS — zero discrepancies.** This sanitised receipt
contains aggregate counts, match results, resource measurements and limitations
only. Private target strings, occurrence IDs, seed material, manifest/summary
pins, artifact checksums and the detailed private verification receipt remain
local outside Git.

## Scope and method

An independent verifier reconstructed the deterministic Phase 0 selection from
the read-only `Geo24-JCN` manifest and summary only. It derived the ranking seed
from the pinned workspace digests, rebuilt source-site and target metadata,
applied the registered eight-stratum priority rules and 25-target quotas, ranked
unique targets by SHA-256, and produced the full expected selection **before**
opening the stored registration, sample manifest or aggregate output. Only then
were the stored outputs compared row by row.

The verification also checked registered input digests, baseline-file digests,
sampler digest/version, study-plan commit, stored pre/post integrity outputs,
frozen Phase 1 method/temporal configuration, repository cleanliness, private
artifact permissions/regular-file integrity, exclusion from Git, and absence of
Phase 2 candidate/scoring/adjudication artifacts. A fresh read-only
`verify-workspace` run confirmed the workspace remains unchanged.

## Verification results

| Check | Result |
| --- | --- |
| Recomputed selection result | PASS |
| Selected unique targets | 200 / 200 |
| Strata / quota | 8 strata, 25 each = 200 |
| Shortfalls | 0 |
| Selected missing-reference occurrences | 6,127 |
| Largest selected target occurrence count | 4,925 |
| Targets matching multiple strata (overlap) | 22,548 |
| Stored sample rows matched exactly (all fields, occurrence counts and ordering) | 200 / 200 |
| Stored stratum counts and shortfalls matched | PASS |
| Raw/assigned stratum counts and overlap matched stored aggregate | PASS |
| Manifest/summary input pins matched registration | PASS |
| Derived seed matched registration (seed value withheld) | PASS |
| Baseline audit file digests matched registration | PASS |
| Frozen method fingerprint and configuration matched | PASS |
| Frozen temporal-policy fingerprint matched | PASS |
| Study-plan commit and unchanged Phase 1/plan sources | PASS |
| Stored pre/post `verify-workspace` results identical and PASS | PASS |
| Fresh read-only `verify-workspace` confirmation | PASS |
| Private directory mode `0700`; artifacts regular, single-link, mode `0600` | PASS |
| Private artifacts outside Git / zero tracked private artifacts | PASS |
| Phase 2 candidate, scoring, adjudication or label artifacts found | None |
| Discrepancies | 0 |

The selected sample's largest target accounts for 4,925 of 6,127 occurrences
(80.4% of sampled occurrence weight). This concentration is intrinsic to the
frozen target-level sample and must be reported separately from target-level
results in any future Phase 2 analysis; it is not a basis for extrapolation.

## Resource measurements

Sequential, low-priority, read-only steps on the N100:

| Step | Wall s | User s | Sys s | Max RSS KiB | Exit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Independent selection reconstruction and comparison | 11.96 | 10.94 | 1.01 | 1,233,412 | 0 |
| Fresh `verify-workspace` | 17.14 | 14.12 | 3.00 | 925,888 | 0 |
| **Total** | **29.10** | **25.06** | **4.01** | **max 1,233,412** | **0** |

Peak RSS was approximately 1.18 GiB and wall time 29.10 s, within the Phase 0
2 GiB peak-RSS and 15-minute wall limits. Read-only integrity reading is
separately accounted and did not alter the workspace.

## Confirmation and limitations

- The independent verifier did not use stored sample output during selection;
  comparison occurred only after the deterministic selection was reconstructed.
- No Phase 2 candidate evaluation, scoring, label freezing or adjudication has
  occurred, and no such outputs exist in the private workspace.
- Private pins, seed material, target strings, occurrence IDs and detailed
  hashes remain unpublished and outside Git.
- This verification confirms reproducibility and integrity of Phase 0 only; it
  does not accept Phase 2 or justify collection-wide extrapolation.
