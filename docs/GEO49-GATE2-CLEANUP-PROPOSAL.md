# GEO49 Gate 2 cleanup — owner-approved inventory and verification proposal

2nd January 2027. **Status: prepared, NOT executed. No file, mount or source tree
has been deleted or unmounted. Gate 2 cleanup remains pending explicit owner
approval of the exact private inventory and commands.**

The owner has confirmed that independent off-device backups exist and has waived
further backup auditing, backup checksum verification and backup creation for
Gate 2. The backup requirement is therefore treated as satisfied. This document
and the private owner-review inventory record the exact deletion scope proposed
to conclude GEO49; further infrastructure development is not proposed.

## 1. Current Samsung-backed runtime and redundancy verification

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

## 2. Exact proposed deletion inventory (aggregate)

The exact owner-review inventory with all 32 source paths, per-path sizes and
mount records is retained locally outside Git in a mode-`0600` private JSON file
under `/srv/geocities/work/geo49-cleanup-private` (directory mode `0700`). The
following aggregate is sanitised for publication.

| Category | Paths / entries | Allocated bytes | Expected reclaim |
| --- | ---: | ---: | --- |
| 32 legacy `/home/n100` source trees | 32 dirs | 27,986,767,872 (26.07 GiB) | Ubuntu SSD |
| Legacy repository rollback `/home/geocities/GeoCities.geo49-rollback` (agent-accessible portion) | 584 files; 775 entries | 12,623,872 (12.04 MiB) | Ubuntu SSD |
| Old OpenCode home state/cache dirs (`.local/share`, `.local/state`, `.config`, `.cache`) | 4 dirs | 31,952,896 (30.47 MiB) | Ubuntu SSD |
| Residual Gate 1 shell rollback files (`.bashrc.geo49-rollback`, `.profile.geo49-rollback`) | 2 files | 8,192 (8 KiB) | Ubuntu SSD — owner confirmation requested |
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

### Paths explicitly retained

- `/srv/geocities/sources/research` (32 migrated research trees), `/srv/geocities/work/GeoCities`, `/srv/geocities/work/opencode`, `/srv/geocities/work/tmp`;
- `/srv/geocities/preservation` including the preserved private package/directive, migration manifest and essential recovery/provenance records;
- frozen `deploy/geo49/release/geo49-1.1.0` package and its manifest, repository docs and historical provenance;
- `/home/geocities/GeoCities` symlink, `/tmp/opencode` symlink, `/home/geocities/.opencode` runtime, `.ssh` credentials, shell account tooling and `opencode-install.sh`;
- `/home/n100` parent directory and all unlisted entries; `/etc/geocities` and `/usr/local/libexec/geocities` helpers.

## 3. Narrow cleanup and post-cleanup commands for owner approval

The private root script `/srv/geocities/work/geo49-cleanup-private/gate2-cleanup.sh`
is mode `0600`, requires root, defaults to a **read-only dry-run**, and only
deletes with explicit `--apply`. Run from an independent owner/root console:

```sh
# Read-only dry-run: validates everything, prints exact root-measured sizes; no changes.
sudo bash /srv/geocities/work/geo49-cleanup-private/gate2-cleanup.sh

# ONLY after owner review and approval of the dry-run/inventory:
sudo bash /srv/geocities/work/geo49-cleanup-private/gate2-cleanup.sh --apply
```

The script reuses the installed `geo49_preflight.py` and `geo49_mounts.py`
validation for direct-source/mount verification. Before any deletion it requires:
root; active OpenCode service; frozen release manifest unchanged; preserved
mandatory records (`migration-plan.json`, `inventory-2027-01-01.json`,
`backup-priority-plan.json`, `preservation-2027-01-01.tar.xz.sha256`) present and
non-empty; PASS direct preflight; exact 32-entry inventory validation; no
unexpected/stacked/nested/mismatched legacy mounts; real non-symlink targets; no
mount at/below deletion paths; no path users; valid Samsung symlinks; and
unchanged `/home/n100` parent/unlisted entries.

It unmounts only the 32 validated legacy bindfs mounts with ordinary `umount`
(no lazy/force), removes the empty `/run/geocities-research` root, deletes only
the inventoried SSD copies with `rm -rf --one-file-system`, deletes the tmpfs
rollback, and deletes only the 32 inventoried `/home/n100/<name>` trees—never
`/home/n100` itself. It aborts on the first failure. After deletion it rechecks
target absence, retained symlinks/runtime, unlisted `/home/n100` entries,
frozen/preserved records, direct preflight, OpenCode service state/PID and
Mainframe unit state/PID.

### Post-cleanup verification

Run as the unprivileged `geocities` user (read-only):

```sh
bash /srv/geocities/work/geo49-cleanup-private/gate2-postcheck.sh
```

It verifies: no legacy paths or `/home/n100` mounts remain; retained symlinks,
runtime and preservation directory remain; 32 Samsung research directories exist;
frozen manifest and direct-source preflight PASS; fresh `verify-workspace` PASS
on `Geo24-JCN`; Samsung ext4 mount identity/options unchanged; exactly one
OpenCode listener on `127.0.0.1:49374` with the same service PID/state and
Samsung DB fd, without old-copy fds; Mainframe units/PIDs unchanged from the
pre-cleanup snapshot; and prints post-cleanup `df` for `/`, `/tmp` and
`/srv/geocities`.

## 4. Genuine discrepancies / items requiring owner confirmation

1. **No deletion performed.** The exact private inventory and scripts await
   explicit owner approval; Gate 2 is not yet complete.
2. **Owner-only private subtree size.** The agent cannot traverse
   `.geocities-private`; the root dry-run provides its exact allocated size
   (documented prior approximate 25,980,000 file bytes) before approval. The
   cleanup script also fails closed unless the preserved Samsung records exist.
3. **Two residual shell rollback files.** `.bashrc.geo49-rollback` and
   `.profile.geo49-rollback` are not named in the original Gate 2 prose. They are
   clearly superseded by the live `.bashrc`/`.profile`; the proposal includes
   their deletion (8 KiB), flagged for explicit owner confirmation.
4. **Legacy mounts are manual, not systemd-managed.** `geocities-research-mounts.service`
   is absent/inactive; the existing `geo49_mounts.py stop` intentionally leaves
   pre-existing/manual mounts alone. The owner script therefore validates with
   the existing tool and uses strict validated ordinary `umount` for those 32
   mounts only.
5. **Tmpfs vs SSD.** The 427 MiB `/tmp` rollback copy is on tmpfs and is reported
   separately from the Ubuntu SSD reclaim estimate.
6. No additional backup work is required or proposed; owner confirmation of
   independent off-device backups satisfies the backup gate.
