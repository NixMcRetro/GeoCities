# 🧹 GEO49 Gate 2 Cleanup: Completion Record

2nd January 2027. **Status: COMPLETE; owner execution accepted as PASS.**
Gate 2 cleanup was executed by the owner from root-owned staged scripts after
explicit approval of the root-measured inventory. The root-only dry-run, apply
and post-check receipts remain retained privately outside Git; this document
publishes only privacy-safe aggregate results. No further backup audit, storage
migration or infrastructure expansion is required.

## 0. Owner Execution Acceptance (2nd January 2027)

Owner terminal receipts reported:

- `GEO49_GATE2_CLEANUP_OK`
- `GEO49_GATE2_PREFLIGHT_OK 32`
- `GEO49_GATE2_WORKSPACE_OK 82071 70310`
- `GEO49_GATE2_OPENCODE_HEALTH_OK 445216`
- `GEO49_GATE2_MAINFRAME_ISOLATION_OK`
- `GEO49_GATE2_POSTCHECK_OK`
- `GEO49_GATE2_APPLY_AND_POSTCHECK_OK`
- exit status `0`

Aggregate storage outcome: Ubuntu system SSD usage decreased from **11% to 5%**
(approximately **25.75 GiB reclaimed**); tmpfs usage decreased from **6% to 1%**;
encrypted Samsung storage remained healthy at **6% usage**. The owner-verified
Gate 1 migration and canonical Samsung working data, preservation materials,
historical provenance and Mainframe isolation were preserved. Owner execution
receipts are root-only and are not committed. GEO51 crash-restart, delayed-unlock
and cold-boot tests remain deferred maintenance and do not block reconstruction
research.

The backup requirement was owner-confirmed satisfied with further backup
auditing, checksum verification and creation waived. The two dry-run validation
defects encountered before execution were corrected and regression-tested as
recorded in section 2; no mutation occurred during either failed dry-run.

## 1. Current Samsung-Backed Runtime and Redundancy Verification

Read-only preflight on the N100 confirmed:

- `geocities-opencode.service` is active with one localhost listener on
  `127.0.0.1:49374`; its unit environment, working directory, database and
  runtime fds resolve to Samsung paths under `/srv/geocities`. Its process cwd
  is `/home/geocities` (a retained account directory, not a deletion target).
- OpenCode fds include the Samsung database/log paths and no file under any
  proposed old-copy path. Command-line and unit references contain no old
  repository, home-state or `/home/n100` path; the only system-SSD path retained
  is the `/home/geocities/.opencode` runtime binary/tooling.
- `/home/geocities/GeoCities -> /srv/geocities/work/GeoCities` and
  `/tmp/opencode -> /srv/geocities/work/tmp/opencode` remain valid symlinks to
  Samsung.
- The current `geo49_preflight.py` direct-source check returns **PASS** with 32
  research entries, two permitted historical dangling symlinks, verified storage
  identity/access matrix and runtime metadata.
- `geo49_mounts.py verify` confirms the 32 legacy manual bindfs mounts are still
  present under `/run/geocities-research`, with sources under `/home/n100`.
  There is no active `geocities-research-mounts.service` unit; these are manual
  mounts and must be explicitly unmounted before deleting their sources.
- The 32 Samsung canonical research directories and the 32 legacy source trees
  match by name count (32/32). Their allocated totals differ by only 1,007,616
  bytes (about 0.96 MiB, under 0.004%), consistent with filesystem allocation
  differences. The owner-verified Gate 1 copy/hash acceptance remains the
  authoritative content validation.
- Direct path-user checks found no users on the old repository rollback, the
  four old OpenCode home-state directories or the old `/tmp` rollback; shell
  configs contain no references to those old paths. Current Mainframe unit states
  were captured read-only for post-cleanup comparison: `mainframe-opencode` and
  `mainframe-opencode-lab` active; `mainframe-opencode-d2-recovery` inactive.
  Mainframe was not modified or inspected beyond unit-state isolation checks.

## 2. Exact Proposed Deletion Inventory (Aggregate)

The exact owner-review inventory with all 32 source paths, per-path sizes and
mount records is retained locally outside Git in a mode-`0600` private JSON file
under `/srv/geocities/work/geo49-cleanup-private` (directory mode `0700`). The
following aggregate is sanitised for publication.

The first owner staging/dry-run attempt stopped safely before any mutation:
`read_mountinfo()` in the installed helper requires an explicit path argument.
The caller was corrected to pass `mod.DEFAULT_MOUNTINFO`, `verify_entries` now
also receives that explicit path, and all call sites in both cleanup and
post-check scripts were rechecked. Targeted regressions against the installed
helper interface and the exact embedded validation block passed against the
live 32-mount inventory (`entries=32`, `present_mounts=32`,
`already_absent=0`); no deletion or unmount occurred.

The second owner dry-run stopped safely before any mutation at pre-unmount
legacy-source validation: read-only topology inspection confirmed the flagged
path is the exact `SOURCE` of its inventoried `fuse.bindfs` mount, with 32/32
exact source-to-target pairings, no nested mounts and no unexpected mounts using
any expected legacy source or target. The pre-unmount check now allows only the
exact inventoried source-to-target read-only pairing while rejecting any
mountpoint on/inside a source, any other mount using a source or its
descendants, and any unexpected mount using a target; helper validation also
checks nested mounts explicitly. Post-unmount deletion retains the strict
generic no-mount-at-or-below guard. Live topology and negative guard regressions
passed; no deletion or unmount occurred.

| Category | Paths / entries | Allocated bytes | Expected reclaim |
| --- | ---: | ---: | --- |
| 32 legacy `/home/n100` source trees | 32 dirs | 27,986,767,872 (26.07 GiB) | Ubuntu SSD |
| Legacy repository rollback `/home/geocities/GeoCities.geo49-rollback` (agent-accessible portion) | 584 files; 775 entries | 12,623,872 (12.04 MiB) | Ubuntu SSD |
| Old OpenCode home state/cache dirs (`.local/share`, `.local/state`, `.config`, `.cache`) | 4 dirs | 31,952,896 (30.47 MiB) | Ubuntu SSD |
| Residual Gate 1 shell rollback files (`.bashrc.geo49-rollback`, `.profile.geo49-rollback`) | 2 files | 8,192 (8 KiB) | Ubuntu SSD: obsolete/unreferenced; owner confirmed inclusion |
| Legacy `/tmp/opencode.geo49-rollback` | 605 files; 815 entries | 447,725,568 (427.0 MiB) | tmpfs memory, **not** SSD |
| Legacy manual bindfs mounts and mount root `/run/geocities-research` | 32 mounts + empty dir | 0 bytes | mount/namespace cleanup |

**Measured Ubuntu SSD reclaim:** at least **28,031,352,832 bytes (26.11 GiB)**
for the agent-visible targets above. This excludes the owner-only
`/home/geocities/GeoCities.geo49-rollback/.geocities-private` subtree
(`n100:n100`, `0700`), which the agent cannot traverse. The prior documented
inventory recorded approximately 25,980,000 file bytes for that preserved
package/directive subtree; the root dry-run will measure its exact allocated
size before approval. Expected SSD reclaim is therefore about **28.06 GB
(26.13 GiB)** once that exact root measurement is included.

**Tmpfs reclaim:** 447,725,568 bytes (427.0 MiB) from `/tmp/opencode.geo49-rollback`,
separate from SSD storage.

### Paths Explicitly Retained

- `/srv/geocities/sources/research` (32 migrated research trees), `/srv/geocities/work/GeoCities`, `/srv/geocities/work/opencode`, `/srv/geocities/work/tmp`;
- `/srv/geocities/preservation` including the preserved private package/directive, migration manifest and essential recovery/provenance records;
- frozen `deploy/geo49/release/geo49-1.1.0` package and its manifest, repository docs and historical provenance;
- `/home/geocities/GeoCities` symlink, `/tmp/opencode` symlink, `/home/geocities/.opencode` runtime, `.ssh` credentials, shell account tooling and `opencode-install.sh`;
- `/home/n100` parent directory and all unlisted entries; `/etc/geocities` and `/usr/local/libexec/geocities` helpers.

## 3. Narrow Cleanup and Post-Cleanup Commands for Owner Approval

The private root scripts are mode `0600` and must be staged into a root-owned,
mode-`0700` directory with hash verification before use; they refuse to execute
from the user-writable private workspace. The owner staging block (provided in
the handover response) creates a fresh root staging directory, copies the four
approved files (`gate2-cleanup.sh`, `gate2_safe_delete.py`,
`gate2-postcheck.sh`, `gate2-deletion-inventory.json`), verifies their hashes,
runs the **read-only root dry-run**, and writes the root dry-run receipt there.
No deletion occurs in that block.

```sh
# After staging/copying into a root-owned 0700 directory and verifying hashes:
sudo bash <staged-dir>/gate2-cleanup.sh            # read-only dry-run
sudo bash <staged-dir>/gate2-cleanup.sh --apply    # ONLY after owner approval
sudo bash <staged-dir>/gate2-postcheck.sh          # after cleanup, read-only
```

Script-review hardening applied before staging:

- deletion now uses a staged `gate2_safe_delete.py` helper that opens every path
  component from `/` with `O_NOFOLLOW`/directory file descriptors, rejects dot,
  dot-dot, empty/noncanonical components, refuses symlinks at any component,
  never follows links inside trees, refuses filesystem boundaries, and verifies
  directory/file identity around deletion; no `rm -rf` or shell glob deletion;
- every deletion, mountpoint and dependency path is checked for real
  non-symlink components; mountpoint cleanup removes only the 32 exact empty
  legacy mount directories plus empty `/run/geocities-research`;
- root script refuses to run unless its staging directory is root `0700`, itself
  and the safe-delete helper are root `0600`, and installed preflight/mount tools
  and admin inputs are root-owned and non-group/world-writable;
- legacy mount unmounts revalidate real mountpoint, exact `fuse.bindfs` source,
  `ro` and `nosuid,nodev,noexec` options immediately before ordinary `umount`
  (no lazy/force); application also removes only validated empty mountpoint
  directories;
- before deletion it requires active OpenCode service; unchanged frozen release
  manifest; preserved mandatory records (`migration-plan.json`,
  `inventory-2027-01-01.json`, `backup-priority-plan.json`,
  `preservation-2027-01-01.tar.xz.sha256`) present/non-empty; PASS direct
  preflight; exact 32-entry inventory validation; no unexpected/stacked/nested/
  mismatched legacy mounts; no mount/source at or below deletion paths; no path
  users after unmount; valid Samsung symlinks; and unchanged `/home/n100`
  parent/unlisted entries;
- after deletion it rechecks target absence, retained symlinks/runtime, unlisted
  `/home/n100` entries, frozen/preserved records, direct preflight, OpenCode
  service state/PID and Mainframe unit state/PID; it aborts on first failure.

The dry-run prints every exact deletion path and allocated byte count, including
the separate `GEO49_GATE2_OWNER_ONLY_SUBTREE` measurement for
`.geocities-private`, and totals; this is the root-measured exact inventory for
approval.

### Post-Cleanup Verification

Run the staged root-owned post-check script (read-only; workspace/preflight
commands execute as unprivileged `geocities`, never repository code as root):

```sh
sudo bash <staged-dir>/gate2-postcheck.sh
```

It verifies: no legacy paths or `/home/n100` mounts remain; retained symlinks,
runtime, installer and preservation records remain; 32 Samsung research
directories exist; frozen manifest and direct-source preflight PASS; fresh
`verify-workspace` PASS on `Geo24-JCN`; Samsung ext4 mount identity/options
unchanged; exactly one OpenCode listener on `127.0.0.1:49374`, active service,
Samsung DB fd and no old-copy fds; Mainframe expected unit states unchanged and
root cleanup already asserted exact pre/post PID/state equality; and prints
post-cleanup `df` for `/`, `/tmp` and `/srv/geocities`.

## 4. Genuine Discrepancies / Items Requiring Owner Confirmation

1. **Execution completed.** The owner accepted Gate 2 PASS after staged
   dry-run, apply and post-check; receipts remain root-only.
2. **Owner-only private subtree size.** The agent could not traverse
   `.geocities-private`; the owner root dry-run measured the exact inventory
   before approval. The cleanup script also failed closed unless the preserved
   Samsung records existed.
3. **Residual shell rollback files:** verified obsolete and unreferenced (no
   active users/path references; live `.bashrc`/`.profile` supersede them) and
   included in the owner-approved deletion inventory and removed during cleanup (8 KiB).
4. **Legacy mounts are manual, not systemd-managed.** `geocities-research-mounts.service`
   is absent/inactive; the existing `geo49_mounts.py stop` intentionally leaves
   pre-existing/manual mounts alone. The owner script therefore validates with
   the existing tool and uses strict validated ordinary `umount` for those 32
   mounts only, then removes the exact empty mountpoint directories.
5. **Tmpfs vs SSD.** The 427 MiB `/tmp` rollback copy is on tmpfs and is reported
   separately from the Ubuntu SSD reclaim estimate.
6. No additional backup work is required or proposed; owner confirmation of
   independent off-device backups satisfies the backup gate.
7. **Exact private-subtree measurement** was produced by the read-only root
   dry-run; the agent could not traverse `.geocities-private`.
