# GeoCities immediate storage migration procedure

1st January 2027. **Owner-operated, single practical runbook.** This prioritises
moving the existing GeoCities environment from the Ubuntu system SSD to the
encrypted Samsung filesystem `/srv/geocities`, then returning to GeoCities
development. It replaces further infrastructure/recovery engineering for now;
automatic reboot recovery and interrupted-work orchestration are deferred.

No command in this document has been executed by the agent. All privileged or
destructive commands require explicit owner approval. Mainframe is untouched.
Never publish private inventory contents, the filesystem UUID, credentials or
historical data.

There are **two owner approval gates**:

- **Gate 1 — migration/cutover:** stop OpenCode briefly, copy/verify to Samsung,
  switch paths/state, validate. Originals remain on Ubuntu SSD for rollback.
- **Gate 2 — cleanup:** after validation and verified independent backups,
  remove superseded system-SSD copies and unmount old research mounts.

Run commands from an independent root/owner console or SSH shell, **not from
inside the OpenCode session being stopped**. `<OFF_N100_BACKUP>` below means an
owner-attached encrypted destination on another device/off-host; a second
filesystem on the N100 does not qualify.

**Unprivileged preparation already performed by the agent:** `/srv/geocities/work`
directories (`opencode/xdg-*`, `tmp/opencode`, `geo49`) were created owned by
`geocities`; a repository copy (excluding `.geocities-private`) was staged at
`/srv/geocities/work/GeoCities` and matched repository HEAD/clean status at copy
time. The owner command in step 2 re-syncs the latest committed repository
documentation idempotently. Root-only source/preservation copies, quiescent
OpenCode-state copy after stopping OpenCode, path cutover and service restart
remain owner-executed below.

## 0. Checks and staging (Gate 1 approval; non-destructive)

```sh
# 1. Confirm approved Samsung mount and free space; record UUID privately.
findmnt -no TARGET,SOURCE,FSTYPE,UUID,OPTIONS /srv/geocities
df -h /srv/geocities

# 2. Confirm current repository state before moving.
git -C /home/geocities/GeoCities status --short --branch
git -C /home/geocities/GeoCities rev-parse HEAD

# 3. Stage the existing GEO49.1 release package root-owned for migration tools.
sudo install -d -m 0700 /root/geo49-staging
sudo rm -rf /root/geo49-staging/geo49-1.1.0
sudo cp -r /home/geocities/GeoCities/deploy/geo49/release/geo49-1.1.0 \
  /root/geo49-staging/geo49-1.1.0
sudo chown -R root:root /root/geo49-staging/geo49-1.1.0
sudo chmod -R go-w /root/geo49-staging/geo49-1.1.0
(cd /root/geo49-staging/geo49-1.1.0 && sudo sha256sum -c MANIFEST.sha256)
sudo sha256sum /root/geo49-staging/geo49-1.1.0/MANIFEST.sha256
# Expected manifest digest:
# 5a034c35666c0cf78871ba3141eefa62053f90ebae935e70edada60f7659c15d
```

Stop here if the manifest check differs. Prepare Samsung directories:

```sh
sudo install -d -o root -g geocities -m 0750 /srv/geocities/sources/research
sudo install -d -o geocities -g geocities -m 0700 \
  /srv/geocities/work/opencode \
  /srv/geocities/work/opencode/xdg-config/opencode \
  /srv/geocities/work/opencode/xdg-data/opencode \
  /srv/geocities/work/opencode/xdg-state/opencode \
  /srv/geocities/work/opencode/xdg-cache/opencode \
  /srv/geocities/work/tmp/opencode
sudo install -d -o root -g geocities -m 0750 /srv/geocities/work/geo49
sudo install -d -o n100 -g n100 -m 0700 /srv/geocities/preservation/geocities-private
sudo install -d -o n100 -g n100 -m 0700 \
  /srv/geocities/preservation/geocities-private/source-manifests
```

## 1. Copy historical research sources (verified staging)

Copy from underlying `/home/n100` originals (not through bindfs so original
owner/group/mode/xattrs/ACLs/timestamps/hardlinks are preserved), verify with the
existing migration manifest tool, then rename staging to final on the same
filesystem:

```sh
sudo bash -s <<'SCRIPT'
set -euo pipefail
MIG=/root/geo49-staging/geo49-1.1.0/migrate.py
while IFS=$'\t' read -r name src target; do
  case "$name" in ''|\#*) continue ;; esac
  dest="/srv/geocities/sources/research/$name"
  stage="/srv/geocities/sources/research/.staging-$name"
  [ -d "$src" ] || { echo "Missing source $src"; exit 1; }
  [ ! -e "$dest" ] || { echo "Destination already exists: $dest"; exit 1; }
  rm -rf "$stage"
  mkdir -m 0750 "$stage"
  # Preserve source top directory metadata too by copying the directory itself.
  rsync -aHAX --numeric-ids --checksum --fsync "$src" "$stage/"
  /usr/bin/python3 -I -P -B "$MIG" manifest "$src" \
    --output "/srv/geocities/preservation/geocities-private/source-manifests/$name.json"
  /usr/bin/python3 -I -P -B "$MIG" verify "$src" "$stage/$name" \
    --check-metadata --json
  mv "$stage/$name" "$dest"
  rmdir "$stage"
done < <(awk -F '\t' '!/^#/ && NF==3 {print $1 "\t" $2 "\t" $3}' \
  /home/geocities/GeoCities/.geocities-private/geo49/research-mounts.tsv)
SCRIPT
sudo chown -R n100:n100 /srv/geocities/preservation/geocities-private/source-manifests
sudo chmod -R go-rwx /srv/geocities/preservation/geocities-private/source-manifests
```

Expected: every `verify` returns `"result": "PASS"` with metadata checked. Stop
on any failure; source originals are untouched. After rename, source trees retain
their original ownership/modes and read-only protection. Do not `chmod -R` or
`chown -R` source trees blindly; verify direct access in step 5.

## 2. Copy repository and preservation materials

```sh
# Repository (exclude private preservation dir; preserve owner/mode/xattrs/times)
sudo rsync -aHAX --numeric-ids --checksum --fsync \
  --exclude=.geocities-private \
  /home/geocities/GeoCities/ /srv/geocities/work/GeoCities/
sudo chown -R geocities:geocities /srv/geocities/work/GeoCities

# Verify repository content and Git state.
old_head=$(git -C /home/geocities/GeoCities rev-parse HEAD)
new_head=$(git -C /srv/geocities/work/GeoCities rev-parse HEAD)
test "$old_head" = "$new_head"
git -C /srv/geocities/work/GeoCities status --porcelain
test -z "$(git -C /srv/geocities/work/GeoCities status --porcelain)"
sudo rsync -aHAX --numeric-ids --checksum --dry-run --itemize-changes \
  --exclude=.geocities-private \
  /home/geocities/GeoCities/ /srv/geocities/work/GeoCities/

# Preservation materials to owner-only Samsung directory (copy, verify, restrict).
sudo rsync -aHAX --numeric-ids --checksum --fsync \
  /home/geocities/GeoCities/.geocities-private/ \
  /srv/geocities/preservation/geocities-private/
sudo chown -R n100:n100 /srv/geocities/preservation/geocities-private
sudo chmod -R go-rwx /srv/geocities/preservation/geocities-private
(cd /srv/geocities/preservation/geocities-private && \
 sudo sha256sum -c preservation-2027-01-01.tar.xz.sha256)
```

Expected: `rsync --dry-run` shows no changes; repository HEAD/status clean;
preservation package SHA-256 verifies, owner-only `n100` permissions.

## 3. Copy OpenCode configuration/state and stop old service

Prepare readable work copies of the existing verified inventory/storage identity
for the unprivileged direct-source preflight later:

```sh
sudo install -o root -g geocities -m 0640 \
  /home/geocities/GeoCities/.geocities-private/geo49/research-mounts.tsv \
  /srv/geocities/work/geo49/research-mounts.tsv
sudo install -o root -g geocities -m 0640 \
  /home/geocities/GeoCities/.geocities-private/geo49/storage-identity.json \
  /srv/geocities/work/geo49/storage-identity.json
```

Checkpoint any active work, then stop the manually running OpenCode service
gracefully. This ends the current agent session, so execute from an independent
shell:

```sh
sudo -u geocities /home/geocities/.opencode/bin/opencode service stop
# Confirm the old listener/process is gone before copying state:
pgrep -u geocities -af 'opencode serve' || true
ss -ltn '( sport = :49374 )'
```

Copy configuration, session/database/attachments/persistent data and cache; the
old system-SSD copies remain untouched for rollback:

```sh
sudo rsync -aHAX --numeric-ids --checksum --fsync \
  /home/geocities/.config/opencode/ \
  /srv/geocities/work/opencode/xdg-config/opencode/
sudo rsync -aHAX --numeric-ids --checksum --fsync \
  /home/geocities/.local/share/opencode/ \
  /srv/geocities/work/opencode/xdg-data/opencode/
sudo rsync -aHAX --numeric-ids --checksum --fsync \
  /home/geocities/.local/state/opencode/ \
  /srv/geocities/work/opencode/xdg-state/opencode/
sudo rsync -aHAX --numeric-ids --checksum --fsync \
  /home/geocities/.cache/opencode/ \
  /srv/geocities/work/opencode/xdg-cache/opencode/
sudo chown -R geocities:geocities /srv/geocities/work/opencode

# Verify copies and copied SQLite database integrity (do not print message content).
for pair in \
  "/home/geocities/.config/opencode/ /srv/geocities/work/opencode/xdg-config/opencode/" \
  "/home/geocities/.local/share/opencode/ /srv/geocities/work/opencode/xdg-data/opencode/" \
  "/home/geocities/.local/state/opencode/ /srv/geocities/work/opencode/xdg-state/opencode/" \
  "/home/geocities/.cache/opencode/ /srv/geocities/work/opencode/xdg-cache/opencode/"; do
  set -- $pair
  test -z "$(sudo rsync -aHAX --numeric-ids --checksum --dry-run \
    --itemize-changes "$1" "$2")"
done
sudo -u geocities /usr/bin/python3 -c \
  'import sqlite3; db="/srv/geocities/work/opencode/xdg-data/opencode/opencode.db"; c=sqlite3.connect("file:"+db+"?mode=ro", uri=True); print(c.execute("PRAGMA integrity_check").fetchone()[0]); c.close()'
```

Expected: all dry-runs empty; SQLite returns `ok`.

## 4. Cutover paths and environment (Gate 1 continues)

Move old repo to a rollback directory, keep old path as a compatibility symlink
so existing OpenCode conversations/session locations continue resolving, and
make new shells/CLI use Samsung state:

```sh
sudo mv /home/geocities/GeoCities /home/geocities/GeoCities.geo49-rollback
sudo chown -R n100:n100 \
  /home/geocities/GeoCities.geo49-rollback/.geocities-private
sudo chmod -R go-rwx \
  /home/geocities/GeoCities.geo49-rollback/.geocities-private
sudo ln -s /srv/geocities/work/GeoCities /home/geocities/GeoCities
sudo chown -h geocities:geocities /home/geocities/GeoCities

sudo -u geocities cp /home/geocities/.bashrc /home/geocities/.bashrc.geo49-rollback
sudo -u geocities cp /home/geocities/.profile /home/geocities/.profile.geo49-rollback
sudo -u geocities tee -a /home/geocities/.bashrc >/dev/null <<'EOF'

# GEO49 storage migration to /srv/geocities (manual rollback: restore .geo49-rollback)
export XDG_CONFIG_HOME=/srv/geocities/work/opencode/xdg-config
export XDG_DATA_HOME=/srv/geocities/work/opencode/xdg-data
export XDG_STATE_HOME=/srv/geocities/work/opencode/xdg-state
export XDG_CACHE_HOME=/srv/geocities/work/opencode/xdg-cache
export TMPDIR=/srv/geocities/work/tmp
export OPENCODE_DB=/srv/geocities/work/opencode/xdg-data/opencode/opencode.db
EOF
sudo -u geocities tee -a /home/geocities/.profile >/dev/null <<'EOF'

# GEO49 storage migration to /srv/geocities
export XDG_CONFIG_HOME=/srv/geocities/work/opencode/xdg-config
export XDG_DATA_HOME=/srv/geocities/work/opencode/xdg-data
export XDG_STATE_HOME=/srv/geocities/work/opencode/xdg-state
export XDG_CACHE_HOME=/srv/geocities/work/opencode/xdg-cache
export TMPDIR=/srv/geocities/work/tmp
export OPENCODE_DB=/srv/geocities/work/opencode/xdg-data/opencode/opencode.db
EOF
```

Start OpenCode from the new repository/state (upstream-managed background
service; no secrets printed):

```sh
sudo -u geocities env -C /srv/geocities/work/GeoCities \
  HOME=/home/geocities \
  XDG_CONFIG_HOME=/srv/geocities/work/opencode/xdg-config \
  XDG_DATA_HOME=/srv/geocities/work/opencode/xdg-data \
  XDG_STATE_HOME=/srv/geocities/work/opencode/xdg-state \
  XDG_CACHE_HOME=/srv/geocities/work/opencode/xdg-cache \
  TMPDIR=/srv/geocities/work/tmp \
  OPENCODE_DB=/srv/geocities/work/opencode/xdg-data/opencode/opencode.db \
  /home/geocities/.opencode/bin/opencode service start
sudo -u geocities env -C /srv/geocities/work/GeoCities \
  HOME=/home/geocities \
  XDG_CONFIG_HOME=/srv/geocities/work/opencode/xdg-config \
  XDG_DATA_HOME=/srv/geocities/work/opencode/xdg-data \
  XDG_STATE_HOME=/srv/geocities/work/opencode/xdg-state \
  XDG_CACHE_HOME=/srv/geocities/work/opencode/xdg-cache \
  TMPDIR=/srv/geocities/work/tmp \
  OPENCODE_DB=/srv/geocities/work/opencode/xdg-data/opencode/opencode.db \
  /home/geocities/.opencode/bin/opencode debug paths
```

Expected `debug paths`: data/config/state/cache/db under
`/srv/geocities/work/opencode/...`, tmp under `/srv/geocities/work/tmp/...`; the
runtime binary `.opencode/bin/opencode` remains on system SSD as retained
software, not GeoCities data.

## 5. Post-cutover verification (before Gate 2)

```sh
# 1. Service/port and repository access via new canonical path.
ss -ltn '( sport = :49374 )'
git -C /srv/geocities/work/GeoCities status --short --branch
git -C /srv/geocities/work/GeoCities rev-parse HEAD
test -L /home/geocities/GeoCities

# 2. Direct research source protection/readability preflight (unprivileged).
sudo -u geocities env -C /srv/geocities/work/GeoCities \
  /usr/bin/python3 -B -m geocities_rebuild.geo49.preflight \
  --inventory /srv/geocities/work/geo49/research-mounts.tsv \
  --expected-count 32 \
  --storage-identity /srv/geocities/work/geo49/storage-identity.json \
  --research-mode direct \
  --direct-source-root /srv/geocities/sources/research \
  --workdir /srv/geocities/work/GeoCities \
  --config-dir /srv/geocities/work/opencode/xdg-config/opencode \
  --data-dir /srv/geocities/work/opencode/xdg-data/opencode \
  --state-dir /srv/geocities/work/opencode/xdg-state/opencode \
  --home /home/geocities \
  --opencode-bin /home/geocities/.opencode/bin/opencode --json
```

Expected: `"result": "PASS"`, `research_mode: direct`, `research_entries: 32`,
`storage_identity: verified`, `access_matrix: verified`,
`runtime_metadata: verified`.

If direct preflight reports unreadable/restrictive original permissions or
unsafe symlinks, **stop and review**; do not blindly weaken original source
metadata. Original source trees and metadata manifests remain on Samsung; owner
can resolve access policy explicitly before proceeding.

Then owner verifies in the existing OpenCode Desktop/Tailscale client:

- private Desktop connection works;
- existing conversations are present and openable;
- attachments/images/files displayed by existing sessions are present;
- a new conversation in `/srv/geocities/work/GeoCities` can read repository files
  and use `/srv/geocities/sources/research/...` read-only;
- no new files appear under old `/home/geocities/.local/share/opencode`,
  `.local/state/opencode`, `.config/opencode` or `/tmp/opencode`.

If any check fails, stop new service and roll back (section 7) before cleanup.

## 6. Minimum independent backups before Gate 2 cleanup

Before removing originals/system-SSD copies, owner must have **verified off-N100
copies** of the minimum irreplaceable data:

1. Four restricted supplement archives (`17,523,763,033` bytes total) from
   `Geo21-Archives.7hQCc9` (not publicly recoverable).
2. Current owner-only preservation package/directive and Samsung LUKS
   header/recovery materials.
3. OpenCode session DB/config/attachments state (small unique conversation data;
   copy from `/srv/geocities/work/opencode/{xdg-data,xdg-config,xdg-state}`).
4. Repository is already preserved at GitHub; verify remote matches new checkout
   (optional extra off-N100 copy).

Use the existing migration backup tool for each source/directory to owner-attached
encrypted `<OFF_N100_BACKUP>` (must not be inside `/srv/geocities` or same
filesystem); it rejects `/srv/geocities` and same-device destinations and verifies
manifests:

```sh
MIG=/root/geo49-staging/geo49-1.1.0/migrate.py
sudo /usr/bin/python3 -I -P -B "$MIG" backup \
  <SOURCE_PATH> <OFF_N100_BACKUP>/<NAME> --apply \
  --independent-off-n100-confirmed \
  --manifest-out /srv/geocities/preservation/geocities-private/backup-manifests/<NAME>.json
sudo /usr/bin/python3 -I -P -B "$MIG" verify \
  <SOURCE_PATH> <OFF_N100_BACKUP>/<NAME> --check-metadata --json
```

Verify each restricted supplement's SHA-256 against the owner-private
`backup-priority-plan`. Do not remove originals until owner confirms all backups
independently.

## 7. Gate 2 — cleanup and rollback

### Rollback before cleanup (if validation fails)

```sh
sudo -u geocities env -C /srv/geocities/work/GeoCities \
  HOME=/home/geocities \
  XDG_CONFIG_HOME=/srv/geocities/work/opencode/xdg-config \
  XDG_DATA_HOME=/srv/geocities/work/opencode/xdg-data \
  XDG_STATE_HOME=/srv/geocities/work/opencode/xdg-state \
  XDG_CACHE_HOME=/srv/geocities/work/opencode/xdg-cache \
  TMPDIR=/srv/geocities/work/tmp \
  /home/geocities/.opencode/bin/opencode service stop
sudo rm /home/geocities/GeoCities
sudo mv /home/geocities/GeoCities.geo49-rollback /home/geocities/GeoCities
sudo mv /home/geocities/.bashrc.geo49-rollback /home/geocities/.bashrc
sudo mv /home/geocities/.profile.geo49-rollback /home/geocities/.profile
# Old system-SSD OpenCode state/config/cache remain intact; restart old service
# exactly as before migration using HOME=/home/geocities default paths.
```

### Cleanup after validation + verified independent backups (Gate 2 owner approval)

Stop new service only if needed, then remove superseded system-SSD copies (old
system-SSD state/config/cache, old rollback repo, old temporary directory) and
old manual bindfs mounts/research originals. Keep the compatibility symlink
`/home/geocities/GeoCities -> /srv/geocities/work/GeoCities` for existing
session location compatibility; it is not duplicate storage.

```sh
# 1. Confirm no processes are using old paths / old bindfs mounts.
pgrep -u geocities -af opencode || true
findmnt -rn -o TARGET,FSTYPE | grep '^/run/geocities-research/' || true

# 2. Remove superseded old repo/state/temp copies (keep new Samsung paths and runtime .opencode).
sudo rm -rf /home/geocities/GeoCities.geo49-rollback
sudo rm -rf /home/geocities/.local/share/opencode \
  /home/geocities/.local/state/opencode \
  /home/geocities/.config/opencode \
  /home/geocities/.cache/opencode \
  /tmp/opencode
sudo rm -f /home/geocities/.bashrc.geo49-rollback \
  /home/geocities/.profile.geo49-rollback

# 3. Stop old manual bindfs mounts from the old system-SSD sources.
# Review list first; only unmount entries under /run/geocities-research.
sudo findmnt -rn -o TARGET | sed -n 's#^/run/geocities-research/##p' | while IFS= read -r name; do
  sudo umount "/run/geocities-research/$name"
done

# 4. Remove only the 32 explicitly inventoried old research source trees after
#    verified direct-source validation and independent backups. Do NOT remove
#    /home/n100 itself or unlisted entries.
sudo awk -F '\t' '!/^#/ && NF==3 {print $1}' \
  /srv/geocities/work/geo49/research-mounts.tsv | while IFS= read -r name; do
  sudo rm -rf "/home/n100/$name"
done
```

Do not delete anything outside the explicit list above without separate owner
review. Mainframe is untouched. After cleanup, verify one more time that new
OpenCode paths, sessions, attachments, repository access and direct research
sources still work, then resume GeoCities development from
`/srv/geocities/work/GeoCities`.

## 8. What is intentionally retained on the Ubuntu system SSD

- `/home/geocities/.opencode` runtime binary/launcher (and account shell config,
  `.ssh` credentials) — runtime/credential tooling, not archival/working data.
- `/home/geocities/GeoCities` compatibility symlink to
  `/srv/geocities/work/GeoCities` — path alias for existing session locations.

## 9. Deferred

Automatic reboot recovery/systemd installation, interrupted-work orchestration,
further infrastructure hardening, additional release candidates and
qualification programmes are deferred until after migration. Mainframe remains
untouched; intentionally held Mainframe components remain disabled.
