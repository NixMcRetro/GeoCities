# GEO49 — persistent recovery, preservation and migration package

1st January 2027. Status: **implementation and synthetic validation complete;
privileged deployment has NOT been run**. This document is the controlling
GEO49 plan and cold-boot runbook pending owner approval. It does not authorise
service, mount, storage, permission, reboot, deletion or migration changes.

Safety boundaries remain: no sudo for the GeoCities account, no privilege
escalation, no live service/mount/firewall/Tailscale/storage changes, no reboot,
no deletion or live migration, no reading/disclosure of authentication secrets,
no private historical content in public repositories or hosted models. Mainframe
infrastructure is not modified. Stop at the privileged deployment gate.

## 1. Upstream research and design basis

Reviewed 1st January 2027; no packages installed and no live configuration
changed.

| Source | Relevant verified finding | Design use |
| --- | --- | --- |
| systemd.unit(5), <https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html> | `RequiresMountsFor=` adds `Requires=` and `After=` dependencies for all mount units needed to access listed paths; `Requires=` fails activation with a required unit; `BindsTo=` stops a unit when a bound unit stops; `ConditionPathIsMountPoint=` checks mount points | Fail-closed ordering for `/srv/geocities` and research mounts; bind OpenCode lifetime to the research mount unit; preflight independently verifies mount state |
| systemd.service(5), <https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html> | `Type=oneshot` + `RemainAfterExit=yes` keeps a completed setup unit active; `ExecStartPre=`, `ExecStop=`, `Restart=on-failure`, `RestartSec=`, `KillMode=`, `TimeoutStopSec=` control lifecycle and shutdown | Research mounts are a deterministic oneshot setup/stop unit; OpenCode has bounded restart and graceful shutdown |
| systemd.exec(5), <https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html> | `User=`, `Group=`, `WorkingDirectory=` and automatic mount dependencies for working directory; explicit `HOME`/`PATH` environment controls the service environment without reading shell secrets | OpenCode runs as unprivileged `geocities` from the persistent repository path using the same durable home/config/state locations |
| bindfs(1) 1.18.4, <https://bindfs.org/docs/bindfs.1.html> | `-r` is strictly read-only; `-u`/`-g` force presented ownership; `-p` maps permission bits; `--xattr-none`; `-o nodev,nosuid,noexec`; root is needed for the current forced ownership/read-only presentation | A single root-owned manager reproduces the exact observed manual command for all 32 entries, never a broader/writable substitute |
| rsync(1) 3.5.2, <https://download.samba.org/pub/rsync/rsync.1> | `--archive`/explicit metadata flags, `--checksum`, `--hard-links`, `--acls`, `--xattrs`, `--numeric-ids`, `--one-file-system`, `--fsync`, `--dry-run`; `--delete` is unnecessary for non-destructive staging | Maintained copy engine; no custom file copier and no delete mode in migration/backup staging |
| OpenCode CLI/service/troubleshooting docs, <https://opencode.ai/docs/cli/web/>, <https://opencode.ai/docs/troubleshooting/>, <https://opencode.ai/docs/config/> | `opencode serve` is the supported foreground service mode; it reads `OPENCODE_PASSWORD` or otherwise generates a password per start; persistent session data lives under `~/.local/share/opencode`, service config/state under `~/.config/opencode` and `~/.local/state/opencode`; do not delete/edit service files or the database; `opencode debug paths` reports paths without starting a server | Preserve the exact existing launch command/user/home/state paths; do not edit or read service secrets; treat password persistence across service restarts and XDG relocation as assumptions requiring approved validation |

Existing project evidence used: the 32 observed read-only bindfs mounts and their
exact active command arguments; owner-verified reboot result showing `/srv/geocities`
unlocks/mounts and the three-area access matrix; the prior preservation audit and
package; the aggregate storage inventory recorded below.

## 2. Stage A — persistent recovery implementation

### 2.1 Package contents

- `geocities_rebuild/geo49/mounts.py` → installed root-owned as
  `/usr/local/libexec/geocities/geo49_mounts.py` (0755):
  - strict inventory parser: marker `# geo49-research-mounts-v1`, exactly three
    tab fields (`name`, absolute canonical source, absolute canonical target),
    expected count (32 production), duplicate/name/traversal/symlink/writable-file
    refusal, source under explicit source root and target under explicit target root;
  - fixed bindfs command matching the verified live command:
    `bindfs -r -u geocities -g geocities -p 0000:u+rD --xattr-none -o nodev,nosuid,noexec <source> <target>`;
  - `verify`: every target must have exactly one `fuse.bindfs` mount from the
    inventory source with `ro,nosuid,nodev,noexec`;
  - `apply`: idempotently accepts exact existing mounts (skips without touching
    them), refuses conflicting/stacked mounts, checks real source directories,
    creates the root-owned `0750` target root only when applying, mounts missing
    entries, verifies each appeared, rolls back only newly created mounts on any
    failure, and verifies all entries after apply;
  - `stop`: unmounts only single mounts matching inventory source/fstype/target;
    refuses unexpected/stacked mounts; reports absent entries idempotently.
- `geocities_rebuild/geo49/preflight.py` → installed root-owned as
  `/usr/local/libexec/geocities/geo49_preflight.py` (0755): runs as unprivileged
  `geocities`; verifies inventory + 32 mounts (or, in explicit post-migration
  `--research-mode direct`, the 32 canonical read-only directories under
  `/srv/geocities/sources/research`), `/srv/geocities` ext4 mount with
  `rw,nosuid,nodev,noexec`, three-area access matrix (`sources` read/traverse
  no-write; `work` read/write/traverse; `preservation` denied), home/workdir,
  OpenCode binary, config/state directories, and metadata-only checks for
  `service.json` files and `opencode.db` (ownership + `0600`-style no group/other
  bits). It never reads secrets or database content and writes nothing.
- `geocities_rebuild/geo49/install.py` → owner-run single command via
  `deploy/geo49/install.py`:
  - validates inventory and real source directories, renders the two unit
    templates, stages five root-owned files with atomic writes and modes,
    backs up any replaced file under `/var/lib/geocities/geo49/backups/<id>/`,
    records `/var/lib/geocities/geo49/install-state.json`, refuses production
    without root, does not start OpenCode, and supports `--dry-run` and
    `--rollback <id>`;
  - production path runs `systemctl daemon-reload`, `systemd-analyze verify` on the
    two installed units, `systemctl enable` for both units (skip with `--no-enable`),
    and optionally `--start-mounts` (adopts exact existing mounts idempotently;
    never starts OpenCode);
  - `--root-prefix` staging exists for synthetic tests only and skips systemd.
- `deploy/geo49/systemd/geocities-research-mounts.service.in`:
  `Type=oneshot`, `RemainAfterExit=yes`, `RequiresMountsFor=<source-root>`,
  `After=local-fs.target`, `Before=geocities-opencode.service`, explicit
  apply/stop/reload commands, bounded start/stop timeouts.
- `deploy/geo49/systemd/geocities-opencode.service.in`:
  `User=geocities`, `Group=geocities`, persistent home/working directory,
  `Requires=geocities-research-mounts.service`,
  `BindsTo=geocities-research-mounts.service`,
  `RequiresMountsFor=/srv/geocities`,
  `After=network.target geocities-research-mounts.service`,
  `ExecStartPre=<preflight>`, exact observed command
  `/home/geocities/.opencode/bin/opencode serve --service --hostname 127.0.0.1 --port 49374`,
  `Restart=on-failure`, `RestartSec=5`, `KillMode=mixed`, `TimeoutStopSec=60`,
  journal output, `WantedBy=multi-user.target`.
- `geocities_rebuild/geo49/migration.py` and `deploy/geo49/migrate.py`: Stage B
  manifest, verification, rsync staging copy, inventory and backup precheck tools
  (Section 3).
- `tests/test_geo49_recovery.py` and `tests/test_geo49_migration.py`: synthetic
  tests described in Section 5.

The explicit production inventory is owner-private outside Git at local
`.geocities-private/geo49/research-mounts.tsv` (32 entries generated read-only
from the verified live mount table; local SHA-256
`60b612c0c9f669357065fdfd410da502a18f4f39d8229d7f6673e3551fd9aebb`,
validated by the manager against live `/proc/self/mountinfo`: **0 failures**).
It is installed root-owned `0640 root:geocities` at
`/etc/geocities/research-mounts.tsv` so the unprivileged preflight can read it;
it contains only source/target path names, no historical content or credentials.

### 2.2 Owner-operated installation (privileged approval gate; NOT YET RUN)

Prerequisites: owner/root approval; current live manual OpenCode remains running
and untouched during install; `/srv/geocities` and 32 research mounts remain
intact; no Mainframe changes.

```sh
cd /home/geocities/GeoCities

# 1. Review-only dry run (root required for source-root visibility):
sudo /usr/bin/python3 deploy/geo49/install.py \
  --inventory /home/geocities/GeoCities/.geocities-private/geo49/research-mounts.tsv \
  --dry-run --json

# 2. Install files, verify unit syntax, enable both units; does NOT start OpenCode:
sudo /usr/bin/python3 deploy/geo49/install.py \
  --inventory /home/geocities/GeoCities/.geocities-private/geo49/research-mounts.tsv \
  --json
```

Expected result: JSON `"result": "PASS"`, `production: true`, `changed` listing
five installed files (or `[]` on repeat), a `backup_id`, no OpenCode process
started or interrupted. Optional safe adoption of existing mounts during the
approved window (does not restart OpenCode; existing exact mounts are skipped):

```sh
sudo systemctl start geocities-research-mounts.service
systemctl status geocities-research-mounts.service --no-pager
sudo -u geocities /usr/bin/python3 \
  /usr/local/libexec/geocities/geo49_preflight.py \
  --inventory /etc/geocities/research-mounts.tsv
# Expected: GEO49_PREFLIGHT_PASS
```

Controlled OpenCode cutover (only in an owner-approved maintenance window;
interrupts the current manual OpenCode session; do not do this from inside that
session without an independent recovery path): save the current checkpoint,
gracefully stop the manually launched OpenCode process, then:

```sh
sudo systemctl start geocities-opencode.service
systemctl status geocities-opencode.service --no-pager
journalctl -u geocities-opencode.service -n 100 --no-pager
```

Validate existing sessions/config and private Tailscale HTTPS client auth. The
unit does not read or modify `~/.config/opencode/service.json`,
`~/.local/state/opencode/service.json` or `opencode.db`. Password persistence
under `--service` is an **unverified assumption** for systemd restarts until this
approved validation; do not delete service state. If a fixed password is needed,
the owner may supply a root-only environment file/drop-in later without
committing its contents to Git; this package does not create or read one.

### 2.3 Stage A rollback

```sh
sudo /usr/bin/python3 deploy/geo49/install.py --rollback <BACKUP_ID>
```

This stops/disables the two managed units, restores replaced files from
`/var/lib/geocities/geo49/backups/<id>/`, removes newly installed files, restores
or removes install state, and runs `systemctl daemon-reload`. Stopping the mount
unit runs the manager's strict stop (unmounts only matching inventory mounts;
busy/unexpected mounts cause refusal rather than lazy/forced unmount). Manual
fallback: inspect the backup `manifest.json`, copy recorded `files/...` back with
original mode, remove newly installed files, `systemctl disable geocities-opencode.service geocities-research-mounts.service`,
`systemctl daemon-reload`. Restarting manual OpenCode after rollback is an owner
action using the preserved command.

## 3. Stage B — preservation and migration plan

### 3.1 Read-only inventory results (1st January 2027)

Private detailed inventory: `.geocities-private/geo49/inventory-2027-01-01.json`
(SHA-256 `60fbc62449e736426b73a5b2213b0564aac80ff1a747378928a71e478e2d7784`).
Exact proposed mapping/cleanup list:
`.geocities-private/geo49/migration-plan.json` (SHA-256
`b22e17acfac858d58cf522c0e884229402292ebef614094dd78bfa1d1ace8e4a`);
private prioritised backup list of the four restricted supplements and essential
recovery materials: `.geocities-private/geo49/backup-priority-plan.json`
(17,523,763,033 supplement bytes; SHA-256
`2874294d4b249ff1b94fd5cc87daecf63ae58873c13057aaca4cb8fb150d094c`). These are
private, owner-approved artifacts; do not publish contents.

Observed metadata-only aggregates:

| Location | Entries | Files | File bytes | Disposition |
| --- | ---: | ---: | ---: | --- |
| 32 research bindfs mounts (`/run/geocities-research`) | 350,109 (120,291 dirs, 2 symlinks) | 229,816 | 26,992,259,290 | Copy from underlying originals by owner/root to canonical `sources/research`; retire bindfs after cutover |
| `/home/geocities/GeoCities` repository/working tree | 529 (126 dirs) | 403 | 34,625,959 | Relocate to `work/GeoCities`; preserve Git history; move `.geocities-private` separately |
| `/home/geocities/GeoCities/.geocities-private` | preserved package + directive | | 25,980,000 approx | Owner-only `preservation/geocities-private`; verify package SHA-256 |
| `/home/geocities/.local/share/opencode` | 910 (192 dirs) | 718 | 17,674,815 | Relocate only during approved staged cutover to `work/opencode/data`; preserve sessions |
| `/home/geocities/.local/state/opencode` | 11 (6 dirs) | 5 | 848 | Relocate with state; keep with service stopped; preserve metadata |
| `/home/geocities/.config/opencode` | 1 | 1 | 64 | Relocate with config metadata; do not read/print contents; 0600 |
| `/home/geocities/.cache/opencode` | 7 (5 dirs) | 2 | 8,873,576 | Regenerable cache; migrate or recreate; validate |
| `/home/geocities/.opencode` | 3 | 2 | 274,725,087 | **Retain** as OpenCode runtime software on system SSD (not archival/working data); optional future separate move |
| `/srv/geocities/sources`, `/srv/geocities/work` | 0 | 0 | 0 | Existing canonical empty directories; free ~464 GiB verified |
| `/srv/geocities/preservation` | owner-only `0700 n100`; denied to agent | unknown | unknown | Owner/root must inventory before merging; never weaken permissions |
| `/tmp/opencode` | ephemeral tmpfs | | | No unique required evidence remains only there; safe to lose; future work temp under `/srv/geocities/work/tmp` |

Credentials (`~/.ssh`) and account shell/config files are retained in place and
are not copied to preservation/public Git. `/home/n100` parent is unreadable to
the unprivileged agent; underlying source metadata must be inventoried/copied by
owner/root, not through the bindfs view (to avoid losing original uid/gid/mode).

### 3.2 Canonical layout and relocation decisions

```
/srv/geocities/
  sources/                         root:geocities 0750; geocities read/traverse, no write
    research/<name>/               32 migrated historical research trees (no bindfs after cutover)
  work/                           geocities-owned writable processing workspace
    GeoCities/                    repository checkout after validation
    opencode/{data,state,config,cache}/  validated OpenCode state relocation target
    tmp/                          explicit temporary artifacts
  preservation/                   owner-only 0700; private package/directive, manifests, recovery metadata
```

- **Sources:** copy from `/home/n100/<name>` with owner/root `migrate.py copy`
  preserving metadata/content, verify against an independent manifest, record
  original metadata manifest under `preservation/manifests/`, then apply the
  explicit read-only `geocities` access policy for the canonical sources layer.
  Until that post-copy permission/adjustment is approved and validated, keep the
  existing exact read-only bindfs presentation. Preserve originals until
  independent off-N100 backups are verified; do not remove `/home/n100` copies
  solely because a copy exists on the same-host Samsung.
  After canonical direct sources validate, the installer supports an explicit
  direct-source mode that removes the OpenCode unit's mount-unit dependency and
  verifies the 32 canonical read-only research directories directly:

  ```sh
  sudo /usr/bin/python3 deploy/geo49/install.py \
    --inventory .geocities-private/geo49/research-mounts.tsv \
    --research-mode direct --direct-source-root /srv/geocities/sources/research
  # then, only if direct preflight/service validation passes:
  sudo systemctl disable --now geocities-research-mounts.service
  ```

  This direct mode is synthetically tested but not live-tested; rollback restores
  the previous mount-mode unit and existing mounts remain available until the
  approved cutover disables them.
- **Repository:** relocate to `work/GeoCities`; keep Git history; exclude
  `.geocities-private` (to preservation). Update the installed unit's
  `--workdir` using `install.py` in an approved window and validate from new
  path; then remove the old tree after cleanup approval.
- **Preservation:** move `.geocities-private` package/directive to owner-only
  `preservation/geocities-private`; owner/root must also inventory the existing
  preservation directory and LUKS recovery materials. Do not copy credentials.
- **OpenCode state:** treat relocation as a separate controlled cutover after
  Stage A is proven. OpenCode docs document `OPENCODE_DB` override and default
  XDG-style directories; exact XDG environment behaviour for all config/state/cache
  paths must be validated on an isolated copy before switching the live unit.
  Keep the old system-SSD state as rollback until sessions/auth validate; do not
  run two service processes against one database. If validation fails, restore
  original paths and unit configuration.
- **Runtime/software:** `.opencode` binary/launcher remains installed runtime
  software on the system SSD (not archival data); moving it would require PATH and
  unit changes without preservation benefit. Optional later if owner requires
  literal full-disk separation.
- **Independent backups:** Samsung on the same host is not independent. Prioritise
  off-N100 verified copies of the four restricted supplement archives
  (`17,523,763,033` bytes total), private package, and LUKS header/recovery
  materials. Use `migrate.py backup` with `--independent-off-n100-confirmed`;
  tool enforces different filesystem/device, refuses destination inside
  `/srv/geocities`, uses rsync without delete, and verifies SHA-256 manifests; it
  cannot technically prove physical independence—owner must confirm detached/
  offline/off-host custody. Keep originals until verified.

### 3.3 Staged copy/verification procedure (owner approval; NOT YET RUN)

Use only on an approved maintenance window with owner/root; no `--delete`; no
source mutation. Example for one research tree (repeat or script after review;
do not paste private names into public issues):

```sh
# Metadata-only inventory first (read-only)
/usr/bin/python3 deploy/geo49/migrate.py inventory /home/n100/<name> --json

# Dry-run copy command (default without --apply is read-only dry-run)
/usr/bin/python3 deploy/geo49/migrate.py copy /home/n100/<name> \
  /srv/geocities/sources/research/.staging-<name>

# Actual non-destructive copy into a fresh staging path, verify, record manifest
sudo /usr/bin/python3 deploy/geo49/migrate.py copy /home/n100/<name> \
  /srv/geocities/sources/research/.staging-<name> --apply --resume \
  --check-metadata --manifest-out /srv/geocities/preservation/manifests/<name>.json

# Independent re-verification (read-only) before cutover
/usr/bin/python3 deploy/geo49/migrate.py verify /home/n100/<name> \
  /srv/geocities/sources/research/.staging-<name> --check-metadata --json
```

Only after `--apply` returns `PASS` (source unchanged during copy, destination
manifest identical) rename staging to final on the same filesystem, apply the
approved read-only `geocities` access policy, validate access matrix and update
consumers; keep originals. For independent backup:

```sh
sudo /usr/bin/python3 deploy/geo49/migrate.py backup \
  /srv/geocities/sources/research/Geo21-Archives.../<file-or-tree> \
  <independent-destination> --apply --independent-off-n100-confirmed \
  --manifest-out /srv/geocities/preservation/manifests/backup.json
```

Exact cleanup inventory is `migration-plan.json`; cleanup of superseded
system-SSD copies requires separate explicit owner approval after validation and
independent-backup verification; original research source removal is gated on
independent backup and never inferred from same-host Samsung copy.

## 4. Cold-boot recovery runbook (Stage C)

### Safe continuation and queued-work gate (owner GEO50 requirement)

Before any approved reboot, service cutover or migration stop window: checkpoint
active agent work, record queued/in-flight operations and confirm no irreversible,
externally billed or destructive action is pending; prefer maintained upstream
OpenCode checkpoint/resume support where available. The systemd unit preserves the
process, home/config/state paths and session database location, but **process
startup alone is not reboot acceptance**: validate restored sessions and queued
work, and never blindly replay interrupted operations. Intentionally held
Mainframe components must remain disabled; coordinate host-level requirements
without crossing account/VM/privilege boundaries. This continuation behaviour is
untested for the proposed unit until the approved deployment/reboot validation.

After reboot, owner at console: unlock Ubuntu LUKS as required; verify Samsung
auto-unlock/mount and services without weakening isolation.

```sh
# 1. Encrypted workspace mount and options
findmnt -no TARGET,SOURCE,FSTYPE,OPTIONS /srv/geocities
systemctl status srv-geocities.mount --no-pager

# 2. Research mounts and native service state
systemctl status geocities-research-mounts.service --no-pager
systemctl status geocities-opencode.service --no-pager
systemctl is-active geocities-research-mounts.service geocities-opencode.service

# 3. Count and verify the explicit mounts (root or geocities-readable inventory)
sudo /usr/bin/python3 /usr/local/libexec/geocities/geo49_mounts.py verify \
  --inventory /etc/geocities/research-mounts.tsv --json
sudo -u geocities /usr/bin/python3 \
  /usr/local/libexec/geocities/geo49_preflight.py \
  --inventory /etc/geocities/research-mounts.tsv
# Expected: GEO49_PREFLIGHT_PASS; research mount count 32, read-only flags
findmnt -rn -o TARGET,FSTYPE,OPTIONS | grep '^/run/geocities-research/' | wc -l

# 4. Logs and port/auth validation
journalctl -u geocities-research-mounts.service -b --no-pager
journalctl -u geocities-opencode.service -b -n 100 --no-pager
ss -ltn '( sport = :49374 )'
```

Validate the existing private Tailscale HTTPS Desktop connection and existing
session/authentication using the client, not by printing secrets. Do not start a
second server on port 49374 or against the same database.

### Failure handling (fail-closed; do not improvise permissions)

| Symptom | Safe action |
| --- | --- |
| `/srv/geocities` absent/not ext4/options mismatch | Do not start OpenCode; inspect `systemctl status systemd-cryptsetup@…`, `srv-geocities.mount`, `journalctl -b`; owner unlocks at console; preserve `nofail`/isolation; do not create a writable fallback directory |
| Research mount unit failed / count != 32 | Run `geo49_mounts.py verify`; inspect journal; source missing/conflict/readonly mismatch; fix inventory/source as approved; manager rolled back newly mounted entries on failure; never broaden mounts |
| OpenCode preflight failed | Run preflight as geocities for reason; verify `/srv/geocities` access matrix, metadata ownership/modes, `service.json`/`opencode.db` presence without printing contents; never chmod/chown home broadly; restore from approved backup if metadata damaged |
| Port 49374 already in use | Inspect `ss -ltnp` / `systemctl status`; do not kill unknown/active process; owner resolves duplicate manual agent instance before starting unit |
| Authentication fails after service restart | Stop managed unit; do not delete service config/db; restore previous paths/unit via rollback; owner may configure fixed secret in root-only env file outside repo after approval; test on client |
| Mount stop busy / unexpected mount | Manager refuses rather than force/lazy unmount; inspect processes; owner graceful stop order OpenCode then mounts; retry approved stop |
| Storage full/read-only | Do not migrate/delete to make room without approval; check `df -h /srv/geocities`; free-space gate; stop writes if full |

### Rollback and verification checks

- Stage A rollback: installer `--rollback <backup_id>` above; verify units
  disabled/absent, original files restored, `systemctl daemon-reload`; manual
  OpenCode can be relaunched exactly as before.
- Stage B rollback: stop consumers; staging paths renamed back/removed only after
  approval; original `/home/n100` sources and old repo/state remain untouched until
  cleanup approval, so rollback is switching consumers back; restore unit working
  directory/state env to original and verify content/checksum manifests.
- Mainframe: keep its VM/OpenCode services separate; GEO49 touches no Mainframe
  unit/config. Recommendation for an authorised Mainframe development environment
  (owner to schedule separately): dedicated persistent service definitions with
  explicit VM readiness/dependency and documented cold-boot runbook, independent
  of GeoCities unit names. Do not share credentials or storage.

## 5. Demonstrated results versus untested capabilities

Demonstrated on N100 (unprivileged, read-only/synthetic only):

- Private inventory: 32 entries parsed/verified against live mountinfo with 0
  failures; observed bindfs command matches `BINDFS_OPTIONS` exactly.
- Live read-only preflight as unprivileged `geocities` returned JSON
  `"result": "PASS"` (`research_mode: mounts`, `research_entries: 32`,
  `research_mounts: 32`, `srv_mount: verified`, `access_matrix: verified`,
  `runtime_metadata: verified`) without reading secrets/database content or
  changing state.
- `tests/test_geo49_recovery.py`: 7 tests pass (inventory validation, exact argv,
  idempotent apply/verify/conflict/stop with synthetic mountinfo/runner, failure
  rollback, preflight mounts/direct success/fail-closed cases, installer staging/
  backup/idempotence/rollback, direct-mode rendering; production non-root
  refusal).
- `tests/test_geo49_migration.py`: 4 tests pass (manifest/tamper detection,
  symlink/inventory metadata, rsync dry-run/refusal/actual copy/SHA-256 verify/
  fake failure, backup independence/device precheck). Total 11 GEO49 synthetic
  tests pass. Actual local synthetic rsync 3.5.2 copy with
  `--checksum --fsync --acls --xattrs --hard-links` passed.
- Rendered unit files: `systemd-analyze verify --man=no` reported no diagnostics
  for the two GEO49 units (exit 0; unrelated host diagnostics ignored).
- Ubuntu 26.04 full compatibility CI run `53092159038` completed **success** for
  all six jobs (non-scale fixture tests plus all five scale shards) at `4210cec`.
- Metadata inventory on live reads: research mounts 350,109 entries / 229,816
  files / 26,992,259,290 bytes; `/home/geocities` areas as table above; `/srv`
  sources/work empty, preservation denied as designed. No files changed.

Untested / requiring explicit approved deployment or owner action:

- **Privileged installation/activation, systemd live apply/stop, reboot recovery
  of the new units, and native authenticated OpenCode service restart are NOT
  tested.** Do not report GEO49 persistent recovery or cold-boot success until
  owner performs approved install/cutover and subsequent reboot validation.
- bindfs apply path exercised with synthetic runner only; live mounts currently
  already match inventory, but manager has not been allowed to mount/unmount live.
- Password persistence across `opencode serve --service` restarts is not verified
  on systemd; service config/state/database contents were not read.
- OpenCode state XDG relocation is a proposed staged pilot, not validated.
- Independent off-N100 backup media/custody not available/verified; tool enforces
  prechecks but physical independence requires owner confirmation.
- `/srv/geocities/preservation` contents and `/home/n100` underlying original
  metadata are owner/root-only; owner inventory required before migration.
- Large 25 GiB/multi-tree migration not executed; synthetic fixtures only; no
  throughput or migration-time claim.
- Mainframe recovery remains outside this package and is not modified.
