# 🧪 GEO49.1 Synthetic Test Results and Qualification Status

1st January 2027. This report separates **demonstrated local/synthetic results**
from **assumptions, pending live validation and privileged gates**. The release
package contains this report; CI run results for the release commit are recorded
in the repository `docs/CURRENT-STATUS.md` and linked GitHub Actions run.

## 1. Retained GEO49 Tests (11)

Existing tests were retained and continue to pass:

- `tests/test_geo49_recovery.py` (7 tests): inventory validation, exact bindfs
  argv, idempotent apply/verify/conflict/stop, rollback on mount failure,
  preflight mounts/direct success/failure, installer staging/idempotence/rollback,
  direct-mode rendering, production non-root refusal.
- `tests/test_geo49_migration.py` (4 tests): manifest/tamper detection,
  symlink/inventory metadata, rsync dry-run/refusal/copy/SHA-256 verification/
  fake failure, backup independence/device precheck.

## 2. New GEO49.1 Hardening Regression Tests (14)

### Security/Transactional (`tests/test_geo49_hardening_security.py`, 8 Tests)

- Manual mount vs GEO49-owned mount separation: manual exact mount is skipped,
  owned state records only newly created mounts, stop unmounts owned only and
  reports manual left mounted.
- Nested target/source mounts, symlink ancestor, existing target ownership/group
  write, and partial rollback failure (owned state retained for retry) fail closed.
- Directory replacement during mount (target replaced by symlink) detected via
  fd link/inode identity check and rejected.
- Storage identity negative matrix: missing mount/underlying fallback, wrong
  UUID device major/minor, wrong root device, wrong source, wrong options all fail.
- Recursive direct-source protection: nested readable hierarchy/internal symlink
  passes; writable descendant, escaping symlink or broken symlink fails.
- Transactional install with fake stateful systemd: pre-existing active/enabled
  OpenCode remains active and is not stopped by install/rollback; pre-existing
  disablement/active states restored; new GEO49 mount unit enablement reverted.
- Failure injection: unit syntax verify failure aborts before any live file
  change; backup corruption aborts rollback before any systemctl/file change;
  installation enable failure triggers rollback restoring previous files/states;
  rollback stop failure and disable failure abort before file restoration.
- Release package: manifest covers exact file set and rejects tamper/symlink;
  agent-writable package root rejected; malicious cwd/PYTHONPATH modules not
  imported by release entry even without `-I` (with `-I` also tested); rollback
  succeeds via installed root-owned script without repo checkout.

### Migration Safety (`tests/test_geo49_hardening_migration.py`, 4 Tests)

- Synthetic fixture covers user xattr, POSIX ACL `system.posix_acl_access` xattr,
  hard-link pair, nanosecond timestamp, actual rsync 3.5.2 copy/verify with
  `--checksum --hard-links --acls --xattrs --numeric-ids --fsync`, precise time
  restoration, inode/hardlink preservation, xattr tamper detection and broken
  hardlink detection.
- Metadata mutation matrix detects mode/uid/gid/mtime_ns/xattrs/link_group changes.
- Backup destination under `/srv/geocities` rejected regardless of source,
  including symlink route; missing independence confirmation rejected.
- Copy root check requires destination under a mounted required root; missing
  mount/outside-root refused; migration CLI default refuses non-`/srv` destination.

### OpenCode Interruption Harness (`tests/test_geo49_hardening_continuation.py`, 2 Tests)

- Synthetic fake OpenCode server exercises the isolated qualification harness:
  fresh temp paths/env, synthetic password, empty session creation, graceful
  SIGTERM restart, session persistence, SIGKILL restart, session persistence, no
  model/tool operations; rejects live `/home/geocities` or escaped env paths.
- Isolation guard rejects work roots under live paths and env variables escaping
  work root.

## 3. Demonstrated Commands/Results (Pre-Commit Local Run)

```text
PYTHONPATH=tests python3 -m unittest \
  test_geo49_recovery test_geo49_migration \
  test_geo49_hardening_security test_geo49_hardening_migration \
  test_geo49_hardening_continuation
Ran 25 tests in ~2.8 s — OK
```

- `python3 deploy/geo49/build_release.py --check`: PASS, manifest covers release
  package (check run after final documentation build).
- Rendered unit files for both `mounts` and `direct` modes:
  `systemd-analyze verify --man=no` with
  `SYSTEMD_UNIT_PATH=<temp-dir>:/run/systemd/generator:/etc/systemd/system:/usr/lib/systemd/system`
  exit 0 with no GEO49 diagnostics.
- Live read-only preflight as unprivileged `geocities` using a temporary
  identity file read from the actual mounted filesystem (UUID not printed) and
  the 32-entry owner-private inventory:
  `"result": "PASS"`, `research_mode: mounts`, `research_entries: 32`,
  `research_mounts: 32`, `srv_mount: verified`, `storage_identity: verified`,
  `access_matrix: verified`, `runtime_metadata: verified`. No secret/database
  content read and no live state changed.
- Installed OpenCode version reported by read-only `--version`: **v2.7.0**;
  `debug paths` produced data/cache/config/state/tmp/bin/log/repos/db paths
  without starting a server.

## 4. Pending / Not Demonstrated (Do Not Report as PASS)

- Privileged installation, unit activation/enablement/cutover and rollback against
  real systemd on the N100.
- Live bindfs apply/stop/nested/unmount failure and reboot persistence validation.
- Live wrong-storage/mount-loss/systemd BindsTo propagation test.
- Actual OpenCode v2.7.0 binary execution of the isolated interruption harness;
  only fake-server orchestration is locally demonstrated.
- Password persistence on systemd-managed `serve --service` restart and
  authenticated private Tailscale Desktop validation.
- Full 25 GiB migration, post-migration direct-source cutover/cleanup, and
  migration throughput/ACL/xattr behaviour on real historical trees.
- Independent off-N100 backup media custody/verification and LUKS recovery copy.
- Mainframe dependency recovery; intentionally separate and not modified.

The release commit's full Ubuntu 26.04 compatibility CI status (all shards) is
recorded in `CURRENT-STATUS.md`; a failed/pending run is not acceptance.

## GEO51 Post-Cutover Preflight Addendum (1st January 2027)

These are post-candidate local/synthetic and read-only results; privileged
Block 6 verification remains owner-operated.

- `geocities_rebuild/geo49/preflight.py` direct-source checking now classifies
  symlinks by resolving relative links within the same research tree: only
  relative, lexically internal, non-escaping, non-cyclic, non-special-target
  dangling links are permitted and counted; absolute, escaping, cyclic,
  overlong-chain and special-file targets remain rejected. Existing read-only
  descendant checks are unchanged. The regression fixture in
  `tests/test_geo49_hardening_security.py` covers permitted internal dangling
  links (including a two-link dangling chain), unchanged link targets, and
  rejection of escaping, absolute and cyclic links.
- Local GEO49 suite: `TMPDIR=/tmp PYTHONPATH=tests python3 -m unittest` over
  `test_geo49_recovery`, `test_geo49_migration`,
  `test_geo49_hardening_security`, `test_geo49_hardening_migration` and
  `test_geo49_hardening_continuation` passed **26 tests**.
- Live read-only unprivileged direct preflight returned `"result": "PASS"`,
  `research_mode: direct`, `research_entries: 32`, `research_mounts: 32`,
  `research_dangling_symlinks_permitted: 2`, with mount, storage identity,
  access matrix and runtime metadata verified (no secrets or database content
  read, no files or historical links changed).
- The pinned `geo49-1.1.0` release package remains frozen at manifest SHA-256
  `5a034c35666c0cf78871ba3141eefa62053f90ebae935e70edada60f7659c15d`; no new
  release candidate was created. `build_release.py --check` compares that
  frozen package with current sources and therefore reports expected drift
  after this post-candidate preflight fix; its PASS applies to candidate commit
  `abfa5f2`. Block 6 runs the corrected repository module directly.

## GEO51 Independent Owner Acceptance (1st January 2027)

**Independent owner terminal and OpenCode Desktop verification: PASS.** This is
owner-operated acceptance evidence, distinct from hosted CI and agent local
checks, which cannot substitute for it.

Owner-supplied final receipts:

- `GEO49_GATE1_VERIFICATION_OK`: exit 0; `GEO51_OLD_STORAGE_ISOLATION_OK`:
  exit 0.
- Active repository at acceptance:
  `ca8b845a3c952fb53e269c3f42ba31d74bf2b3de`.
- 32/32 research trees readable, traversable and read-only. All 31 populated
  trees were successfully sampled and hashed; the remaining tree was confirmed
  legitimately empty (0 entries, no access/traversal error), so the earlier
  **31/32** sampling result was an inappropriate assumption that every tree was
  populated, not an access defect.
- Both historical dangling symbolic links were preserved.
- Existing OpenCode Desktop conversations and DeepSeek responses were verified.
- A new attachment was uploaded, read correctly and physically stored on
  Samsung ext4.
- All five retained old-state directories reported zero entries newer than the
  migrated service PID file. Historical attachments were not individually
  identified, but original temporary storage passed checksum-based migration
  verification.

**CI versus independent verification:** the post-candidate Ubuntu 26.04
compatibility run
[53130811746](https://github.com/NixMcRetro/GeoCities/actions/runs/53130811746)
completed success for all six jobs at code commit `5d0145b`; that is hosted
automated/synthetic validation. The later docs-only commit `ca8b845` did not
trigger CI. Independent owner acceptance above was performed on the live
migrated environment at `ca8b845`.

**Frozen release and gate status:** `geo49-1.1.0` remains frozen at manifest
SHA-256 `5a034c35666c0cf78871ba3141eefa62053f90ebae935e70edada60f7659c15d`;
no new release candidate was created. **Gate 2 remains HOLD** pending verified
independent off-N100 backups and separate owner approval; originals and rollback
materials remain untouched.


## GEO51 Runtime-State Metadata Correction (1st January 2027)

OpenCode v2.7.0 creates `xdg-state/opencode/service.json` as runtime state while
the server runs and removes it on clean shutdown; persistent
`xdg-config/opencode/service.json` and `xdg-data/opencode/opencode.db` remain
required. The GEO51 service guard and corrected GEO49 preflight now permit the
runtime state file to be absent before startup while validating path, regular
file type, ownership, Samsung device and private permissions whenever present.
Regression coverage includes clean-shutdown absence, required persistent
metadata absence, unsafe mode/symlink/directory state metadata and mismatched
device checks. Local synthetic tests: **29 tests passed** across
`test_geo51_service_guard`, `test_geo49_recovery`, `test_geo49_migration`,
`test_geo49_hardening_security`, `test_geo49_hardening_migration` and
`test_geo49_hardening_continuation` (no live service stopped or modified while
testing).
