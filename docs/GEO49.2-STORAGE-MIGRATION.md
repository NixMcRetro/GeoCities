# 💾 GeoCities Immediate Storage Migration Procedure

1st January 2027. **Owner-operated, single practical runbook.** Moves the existing
GeoCities environment from the Ubuntu system SSD to the encrypted Samsung
filesystem `/srv/geocities`, then resumes development. It does not introduce a
new development stage, release candidate or qualification programme.
Automatic reboot recovery, interrupted-work orchestration and further
infrastructure hardening are deferred; Mainframe is untouched.

No privileged or destructive command in this document has been executed by the
agent; those require explicit owner approval. Never publish private
inventory contents, the filesystem UUID, credentials or historical data.

**Unprivileged preparation already performed by the agent:** `/srv/geocities/work`
directories (`opencode/xdg-*`, `tmp/opencode`, `geo49`) created; repository
copy staged at `/srv/geocities/work/GeoCities`, HEAD/clean status verified. The
owner commands below re-sync the latest committed repository and perform all
root-only copies/cutover.

### Gate 1 Execution Findings and Corrections (1st January 2027)

- Root-staged release tools/inventory/identity, 32 historical research copies,
  repository copy, owner-only preservation and admin inputs were verified.
- Repository, OpenCode config/data/state/cache, SQLite database/attachments and
  temporary attachments were migrated to `/srv/geocities`; SQLite integrity
  returned `ok`, temporary attachments are accessible through both the Samsung
  path and the original `/tmp/opencode` compatibility path, and the service
  starts explicitly on `127.0.0.1:49374` with existing config authentication.
- **Direct research ACL correction:** initial direct-source preflight failed
  because original research permissions restricted the `geocities` account.
  The owner applied targeted POSIX ACLs granting `geocities` read/traverse on
  directories and read-only access on files. Original ownership was retained,
  write restrictions remain enforced, and a permission metadata backup exists
  in the root-only staging area.
- **Historical dangling symlink finding:** independent inspection confirmed
  exactly two historical dangling symlinks. Both exist as symbolic links in the
  original and migrated research trees, have relative targets resolving within
  their respective trees, and have nonexistent targets in both locations.
  They are preserved unchanged; do not delete, repair or rewrite them. Preflight
  now permits only relative, lexically internal, non-escaping, non-cyclic,
  non-special-target dangling links and reports
  `research_dangling_symlinks_permitted` (expected `2` here); absolute,
  escaping, cyclic, overlong-chain and special-file-target links remain
  rejected. This is a validator policy correction, not a migration alteration.
  The pinned `geo49-1.1.0` release package remains frozen for Gate 1 staging;
  Block 6 runs the corrected repository preflight directly. No new release
  candidate was built.
- Gate 1 was owner-accepted on 1st January 2027 (see below). The owner confirmed
  independent off-device backups exist and waived further backup auditing/checksum
  verification/creation. **Gate 2 cleanup was executed by the owner and accepted
  PASS on 2nd January 2027** (aggregate reclaim approximately 25.75 GiB on the
  Ubuntu SSD, 11% → 5%; tmpfs 6% → 1%; Samsung healthy at 6%); see the
  [Gate 2 cleanup completion record](GEO49-GATE2-CLEANUP-PROPOSAL.md). Root-only
  receipts remain private; preserved Samsung provenance and Mainframe were
  untouched.

### Gate 1 Owner Acceptance (1st January 2027)

**Gate 1 result: PASS; independently accepted by the owner.**

Independent owner terminal checks and OpenCode Desktop functional checks
completed successfully:

- `GEO49_GATE1_VERIFICATION_OK`: exit 0.
- `GEO51_OLD_STORAGE_ISOLATION_OK`: exit 0.
- Active repository at acceptance:
  `ca8b845a3c952fb53e269c3f42ba31d74bf2b3de`.
- Research access: 32/32 trees readable, traversable and read-only; 31/31
  populated trees sampled and hashed, with the remaining tree confirmed
  legitimately empty (not an access or traversal defect); both historical
  dangling symbolic links preserved.
- OpenCode Desktop: existing conversations and DeepSeek responses verified.
- Attachment path: a new attachment was uploaded, read correctly and physically
  stored on Samsung ext4.
- Old-state isolation: all five retained old-state directories reported zero
  entries newer than the migrated service PID file. Historical attachments were
  not individually identified, but original temporary storage passed checksum-
  based migration verification.

Owner acceptance is independent evidence from the hosted synthetic CI run
`53130811746` (success for all six jobs at code commit `5d0145b`; the later
docs-only commit `ca8b845` did not trigger CI) and from agent local checks. The
frozen `geo49-1.1.0` release package remains unchanged.

The blocks below are retained as the auditable Gate 1 procedure and rollback
reference; do not rerun migration blocks after acceptance. Gate 2 remains
**HOLD** pending verified independent off-N100 backups and separate owner
approval; do not delete originals or rollback materials.

Run blocks **one at a time from an independent root/owner console or SSH shell**
(not inside the OpenCode session being stopped); verify the printed markers
before proceeding. Every block is wrapped in `bash -euo pipefail` or a fail-fast
root script so failed verification stops that block instead of continuing.
`<OFF_N100_BACKUP>` means an owner-attached encrypted destination on another
device/off-host; a second filesystem on the N100 does not qualify.

Two owner approval gates:

- **Gate 1 (approved):** stop OpenCode briefly, copy/verify to Samsung, cut over
  paths/state, validate. Originals remain for rollback; no deletion.
- **Gate 2 (separate):** after validation and verified independent backups,
  remove superseded system-SSD copies and old mounts.

## Block 1: Stage Root-Owned Tools, Validate Inventory/Identity, Prepare Samsung Dirs

```sh
sudo bash -euo pipefail -s <<'GEO49_GATE1_BLOCK1'
set -euo pipefail
stage=/root/geo49-staging
pkg="$stage/geo49-1.1.0"

test -d /home/geocities/GeoCities/deploy/geo49/release/geo49-1.1.0
install -d -m 0700 "$stage"
test ! -e "$pkg"
cp -r /home/geocities/GeoCities/deploy/geo49/release/geo49-1.1.0 "$pkg"
chown -R root:root "$pkg"
chmod -R go-w "$pkg"
(cd "$pkg" && sha256sum -c MANIFEST.sha256)
manifest_digest=$(sha256sum "$pkg/MANIFEST.sha256" | awk '{print $1}')
test "$manifest_digest" = 5a034c35666c0cf78871ba3141eefa62053f90ebae935e70edada60f7659c15d
echo "GEO49_MANIFEST_VALID $manifest_digest"

# Stage and validate the root-consumed inventory from the agent-owned source.
test ! -e "$stage/research-mounts.tsv"
install -o root -g root -m 0600 \
  /home/geocities/GeoCities/.geocities-private/geo49/research-mounts.tsv \
  "$stage/research-mounts.tsv"
inv_digest=$(sha256sum "$stage/research-mounts.tsv" | awk '{print $1}')
test "$inv_digest" = 60b612c0c9f669357065fdfd410da502a18f4f39d8229d7f6673e3551fd9aebb
/usr/bin/python3 -I -P -B - <<'PY'
import sys
sys.path.insert(0, "/root/geo49-staging/geo49-1.1.0/lib")
import geo49_mounts
entries = geo49_mounts.load_inventory(
    "/root/geo49-staging/research-mounts.tsv", expected_count=32,
    source_root="/home/n100", target_root="/run/geocities-research")
print("GEO49_INVENTORY_VALID", len(entries))
PY

# Stage and validate approved storage identity input; never print UUID.
test ! -e "$stage/storage-identity.json"
install -o root -g root -m 0600 \
  /home/geocities/GeoCities/.geocities-private/geo49/storage-identity.json \
  "$stage/storage-identity.json"
id_digest=$(sha256sum "$stage/storage-identity.json" | awk '{print $1}')
test "$id_digest" = b28118e95617b724a579af28b9b2b9eeb77a564c552d4d44c51db4d53cbdbd09
/usr/bin/python3 -I -P -B - <<'PY'
import sys
sys.path.insert(0, "/root/geo49-staging/geo49-1.1.0/lib")
import geo49_preflight
identity = geo49_preflight.load_storage_identity("/root/geo49-staging/storage-identity.json")
print("GEO49_STORAGE_IDENTITY_VALID", identity["mountpoint"], identity["fstype"])
PY

# Create/secure Samsung directories.
install -d -o root -g geocities -m 0750 /srv/geocities/sources/research
install -d -o root -g geocities -m 0750 /srv/geocities/work/geo49
chown root:geocities /srv/geocities/work/geo49
chmod 0750 /srv/geocities/work/geo49
install -d -o geocities -g geocities -m 0700 \
  /srv/geocities/work/opencode \
  /srv/geocities/work/opencode/xdg-config/opencode \
  /srv/geocities/work/opencode/xdg-data/opencode \
  /srv/geocities/work/opencode/xdg-state/opencode \
  /srv/geocities/work/opencode/xdg-cache/opencode \
  /srv/geocities/work/tmp/opencode
install -d -o n100 -g n100 -m 0700 \
  /srv/geocities/preservation/geocities-private
for d in /srv/geocities/work/opencode /srv/geocities/work/tmp \
  /srv/geocities/work/opencode/xdg-config /srv/geocities/work/opencode/xdg-data \
  /srv/geocities/work/opencode/xdg-state /srv/geocities/work/opencode/xdg-cache \
  /srv/geocities/work/opencode/xdg-config/opencode /srv/geocities/work/opencode/xdg-data/opencode \
  /srv/geocities/work/opencode/xdg-state/opencode /srv/geocities/work/opencode/xdg-cache/opencode \
  /srv/geocities/work/tmp/opencode; do
  test -d "$d"
  chown geocities:geocities "$d"
  chmod 0700 "$d"
done
echo "GEO49_GATE1_BLOCK1_OK"
GEO49_GATE1_BLOCK1
```

Expected output includes `GEO49_MANIFEST_VALID`, `GEO49_INVENTORY_VALID 32`,
`GEO49_STORAGE_IDENTITY_VALID /srv/geocities ext4` and
`GEO49_GATE1_BLOCK1_OK`. Stop on any nonzero exit.

## Block 2: Copy/Verify Historical Research Sources

Uses root-validated `/root/geo49-staging/research-mounts.tsv`, verifies full tree
including top-directory metadata/xattrs/ACLs/content with `migrate.py verify` +
rsync checksum/metadata dry-run, and stops on any mismatch. Only incomplete
`.staging-*` directories under Samsung `sources/research` are cleared first
(use `rm -r`, never `rm -rf`).

```sh
sudo bash -euo pipefail -s <<'GEO49_GATE1_BLOCK2'
set -euo pipefail
MIG=/root/geo49-staging/geo49-1.1.0/migrate.py
INV=/root/geo49-staging/research-mounts.tsv

# Clear only incomplete staging directories from a previous failed attempt.
for stale in /srv/geocities/sources/research/.staging-*; do
  [ -e "$stale" ] || continue
  case "$stale" in
    /srv/geocities/sources/research/.staging-*) ;;
    *) echo "Unexpected staging path: $stale" >&2; exit 1 ;;
  esac
  echo "Removing incomplete staging: $stale"
  rm -r -- "$stale"
done

while IFS=$'\t' read -r name src target; do
  case "$name" in ''|\#*) continue ;; esac
  [ "$src" = "/home/n100/$name" ]
  [ "$target" = "/run/geocities-research/$name" ]
  dest="/srv/geocities/sources/research/$name"
  stage="/srv/geocities/sources/research/.staging-$name"
  [ -d "$src" ]
  [ ! -e "$dest" ]
  [ ! -e "$stage" ]
  mkdir -m 0750 "$stage"
  rsync -aHAX --numeric-ids --checksum --fsync "$src" "$stage/"
  /usr/bin/python3 -I -P -B "$MIG" verify "$src" "$stage/$name" \
    --check-metadata --json
  # Verify top-directory metadata/xattrs/ACLs/content as well (empty output = identical).
  root_check=$(rsync -aHAX --numeric-ids --checksum --dry-run --itemize-changes \
    "$src" "$stage/")
  if [ -n "$root_check" ]; then
    printf 'Root/tree verification mismatch for %s:\n%s\n' "$name" "$root_check" >&2
    exit 1
  fi
  mv "$stage/$name" "$dest"
  rmdir "$stage"
done < <(awk -F '\t' '!/^#/ && NF==3 {print $1 "\t" $2 "\t" $3}' "$INV")

echo "GEO49_GATE1_SOURCES_OK"
GEO49_GATE1_BLOCK2
```

Expected: thirty-two `"result": "PASS"` outputs from `verify`, no root-check
mismatch, final `GEO49_GATE1_SOURCES_OK`. Stop on any failure; originals remain
untouched. Do not recursively `chmod`/`chown` the copied source trees.

## Block 3: Sync Repository as GeoCities, Copy Owner-Only Preservation

Repository copy and Git checks run as `geocities`; failures halt the block:

```sh
sudo -u geocities bash -euo pipefail -s <<'GEO49_GATE1_REPO'
set -euo pipefail
old_head=$(git -C /home/geocities/GeoCities rev-parse HEAD)
rsync -aHAX --checksum --fsync --exclude=.geocities-private \
  /home/geocities/GeoCities/ /srv/geocities/work/GeoCities/
check=$(rsync -aHAX --checksum --dry-run --itemize-changes \
  --exclude=.geocities-private \
  /home/geocities/GeoCities/ /srv/geocities/work/GeoCities/)
if [ -n "$check" ]; then
  printf 'Repository verification mismatch:\n%s\n' "$check" >&2
  exit 1
fi
new_head=$(git -C /srv/geocities/work/GeoCities rev-parse HEAD)
test "$old_head" = "$new_head"
test -z "$(git -C /srv/geocities/work/GeoCities status --porcelain)"
echo "GEO49_REPO_OK $new_head"
GEO49_GATE1_REPO
```

Preservation copy (content verified; owner-only permissions intentionally differ
from source so verify content/symlinks without metadata; package sidecar must
pass):

```sh
sudo bash -euo pipefail -s <<'GEO49_GATE1_PRESERVATION'
set -euo pipefail
MIG=/root/geo49-staging/geo49-1.1.0/migrate.py
SRC=/home/geocities/GeoCities/.geocities-private
DEST=/srv/geocities/preservation/geocities-private
install -d -o n100 -g n100 -m 0700 "$DEST"
rsync -aHAX --numeric-ids --checksum --fsync "$SRC/" "$DEST/"
chown -R n100:n100 "$DEST"
chmod -R go-rwx "$DEST"
/usr/bin/python3 -I -P -B "$MIG" verify "$SRC" "$DEST" --json
(cd "$DEST" && sha256sum -c preservation-2027-01-01.tar.xz.sha256)
echo "GEO49_PRESERVATION_OK"
GEO49_GATE1_PRESERVATION
```

Also copy validated admin inputs from root staging (never agent-writable paths)
for later unprivileged preflight:

```sh
sudo bash -euo pipefail -s <<'GEO49_GATE1_ADMIN'
set -euo pipefail
install -o root -g geocities -m 0640 /root/geo49-staging/research-mounts.tsv \
  /srv/geocities/work/geo49/research-mounts.tsv
install -o root -g geocities -m 0640 /root/geo49-staging/storage-identity.json \
  /srv/geocities/work/geo49/storage-identity.json
test -r /srv/geocities/work/geo49/research-mounts.tsv
echo "GEO49_ADMIN_INPUTS_OK"
GEO49_GATE1_ADMIN
```

Expected: `GEO49_REPO_OK <head>`, preservation `"result": "PASS"`, sidecar OK,
`GEO49_ADMIN_INPUTS_OK`.

## Block 4: Stop Old OpenCode and Copy Quiescent State + Temporary Attachments

Checkpoint work first. Run from an independent shell; this stops the current
agent session. Proceed only after no old server/port remains:

```sh
sudo -u geocities /home/geocities/.opencode/bin/opencode service stop
pgrep -u geocities -af 'opencode serve' || true
ss -ltn '( sport = :49374 )'
```

After the old process is gone, copy config/state/data/cache and `/tmp/opencode`
temporary attachments into Samsung, verify, and retain old `/tmp/opencode` as a
rollback copy while making the original path resolve to Samsung:

```sh
sudo bash -euo pipefail -s <<'GEO49_GATE1_STATE'
set -euo pipefail
if pgrep -u geocities -af '[o]pencode serve' >/dev/null; then
  echo "Old OpenCode process is still running; stop it first" >&2
  exit 1
fi
for pair in \
  "/home/geocities/.config/opencode/ /srv/geocities/work/opencode/xdg-config/opencode/" \
  "/home/geocities/.local/share/opencode/ /srv/geocities/work/opencode/xdg-data/opencode/" \
  "/home/geocities/.local/state/opencode/ /srv/geocities/work/opencode/xdg-state/opencode/" \
  "/home/geocities/.cache/opencode/ /srv/geocities/work/opencode/xdg-cache/opencode/"; do
  set -- $pair
  rsync -aHAX --numeric-ids --checksum --fsync "$1" "$2"
done
rsync -aHAX --numeric-ids --checksum --fsync /tmp/opencode/ \
  /srv/geocities/work/tmp/opencode/
chown -R geocities:geocities /srv/geocities/work/opencode
chown -R geocities:geocities /srv/geocities/work/tmp/opencode

for pair in \
  "/home/geocities/.config/opencode/ /srv/geocities/work/opencode/xdg-config/opencode/" \
  "/home/geocities/.local/share/opencode/ /srv/geocities/work/opencode/xdg-data/opencode/" \
  "/home/geocities/.local/state/opencode/ /srv/geocities/work/opencode/xdg-state/opencode/" \
  "/home/geocities/.cache/opencode/ /srv/geocities/work/opencode/xdg-cache/opencode/" \
  "/tmp/opencode/ /srv/geocities/work/tmp/opencode/"; do
  set -- $pair
  check=$(rsync -aHAX --numeric-ids --checksum --dry-run --itemize-changes "$1" "$2")
  if [ -n "$check" ]; then
    printf 'State/attachment verification mismatch for %s:\n%s\n' "$1" "$check" >&2
    exit 1
  fi
done

db=/srv/geocities/work/opencode/xdg-data/opencode/opencode.db
result=$(sudo -u geocities /usr/bin/python3 -c \
  'import sqlite3; db="/srv/geocities/work/opencode/xdg-data/opencode/opencode.db"; c=sqlite3.connect("file:"+db+"?mode=ro", uri=True); print(c.execute("PRAGMA integrity_check").fetchone()[0]); c.close()')
test "$result" = "ok"

# Preserve old /tmp/opencode for rollback and make original path resolve to Samsung.
test -d /tmp/opencode
test ! -L /tmp/opencode
test ! -e /tmp/opencode.geo49-rollback
mv /tmp/opencode /tmp/opencode.geo49-rollback
ln -s /srv/geocities/work/tmp/opencode /tmp/opencode
test "$(readlink -f /tmp/opencode)" = "/srv/geocities/work/tmp/opencode"
test "$(stat -Lc '%d:%i' /tmp/opencode)" = "$(stat -Lc '%d:%i' /srv/geocities/work/tmp/opencode)"
echo "GEO49_STATE_AND_ATTACHMENTS_OK"
GEO49_GATE1_STATE
```

Expected: `GEO49_STATE_AND_ATTACHMENTS_OK`; old `/tmp/opencode` retained at
`/tmp/opencode.geo49-rollback`, and `/tmp/opencode` points to Samsung with the
same inode/device as the Samsung path.

## Block 5: Cut Over Repository Paths/Bootstrap Environment and Restart OpenCode

```sh
sudo bash -euo pipefail -s <<'GEO49_GATE1_CUTOVER'
set -euo pipefail
test -d /home/geocities/GeoCities
test ! -L /home/geocities/GeoCities
mv /home/geocities/GeoCities /home/geocities/GeoCities.geo49-rollback
chown -R n100:n100 /home/geocities/GeoCities.geo49-rollback/.geocities-private
chmod -R go-rwx /home/geocities/GeoCities.geo49-rollback/.geocities-private
ln -s /srv/geocities/work/GeoCities /home/geocities/GeoCities
chown -h geocities:geocities /home/geocities/GeoCities
test -L /home/geocities/GeoCities
echo "GEO49_REPO_SYMLINK_OK"
GEO49_GATE1_CUTOVER
```

Append Samsung environment exports, then start OpenCode explicitly with the
preserved config-backed authentication, loopback binding and port 49374 using
`serve --service` (retained runtime binary):

```sh
sudo -u geocities bash -euo pipefail -s <<'GEO49_GATE1_ENV'
set -euo pipefail
cp /home/geocities/.bashrc /home/geocities/.bashrc.geo49-rollback
cp /home/geocities/.profile /home/geocities/.profile.geo49-rollback
tee -a /home/geocities/.bashrc >/dev/null <<'EOF'

# GEO49 storage migration to /srv/geocities
export XDG_CONFIG_HOME=/srv/geocities/work/opencode/xdg-config
export XDG_DATA_HOME=/srv/geocities/work/opencode/xdg-data
export XDG_STATE_HOME=/srv/geocities/work/opencode/xdg-state
export XDG_CACHE_HOME=/srv/geocities/work/opencode/xdg-cache
export TMPDIR=/srv/geocities/work/tmp
export OPENCODE_DB=/srv/geocities/work/opencode/xdg-data/opencode/opencode.db
EOF
tee -a /home/geocities/.profile >/dev/null <<'EOF'

# GEO49 storage migration to /srv/geocities
export XDG_CONFIG_HOME=/srv/geocities/work/opencode/xdg-config
export XDG_DATA_HOME=/srv/geocities/work/opencode/xdg-data
export XDG_STATE_HOME=/srv/geocities/work/opencode/xdg-state
export XDG_CACHE_HOME=/srv/geocities/work/opencode/xdg-cache
export TMPDIR=/srv/geocities/work/tmp
export OPENCODE_DB=/srv/geocities/work/opencode/xdg-data/opencode/opencode.db
EOF
echo "GEO49_ENV_OK"
GEO49_GATE1_ENV

sudo -u geocities bash -euo pipefail -s <<'GEO49_GATE1_START'
set -euo pipefail
cd /srv/geocities/work/GeoCities
export HOME=/home/geocities
export XDG_CONFIG_HOME=/srv/geocities/work/opencode/xdg-config
export XDG_DATA_HOME=/srv/geocities/work/opencode/xdg-data
export XDG_STATE_HOME=/srv/geocities/work/opencode/xdg-state
export XDG_CACHE_HOME=/srv/geocities/work/opencode/xdg-cache
export TMPDIR=/srv/geocities/work/tmp
export OPENCODE_DB=/srv/geocities/work/opencode/xdg-data/opencode/opencode.db
nohup /home/geocities/.opencode/bin/opencode serve --service \
  --hostname 127.0.0.1 --port 49374 \
  >> /srv/geocities/work/opencode/service.log 2>&1 &
echo $! > /srv/geocities/work/opencode/service.pid
sleep 2
kill -0 "$(cat /srv/geocities/work/opencode/service.pid)"
/home/geocities/.opencode/bin/opencode debug paths
echo "GEO49_SERVICE_STARTED pid=$(cat /srv/geocities/work/opencode/service.pid)"
GEO49_GATE1_START
```

Wait for startup then verify loopback/port and process:

```sh
sudo bash -euo pipefail -s <<'GEO49_GATE1_PORT'
set -euo pipefail
for i in $(seq 1 30); do
  if ss -ltn '( sport = :49374 )' | grep -q '127\.0\.0\.1:49374'; then
    echo "GEO49_PORT_LOOPBACK_OK"
    exit 0
  fi
  sleep 1
done
echo "Port 49374 not listening on 127.0.0.1" >&2
exit 1
GEO49_GATE1_PORT
```

Expected: `GEO49_SERVICE_STARTED`, `debug paths` showing data/config/state/cache/db
under `/srv/geocities/work/opencode/...` and tmp under
`/srv/geocities/work/tmp/...`, then `GEO49_PORT_LOOPBACK_OK`. Existing
authentication remains from copied `~/.config/opencode/service.json`; do not
print or paste secrets.

## Block 6: Post-Cutover Verification (Owner-Accepted 1st January 2027)

```sh
sudo bash -euo pipefail -s <<'GEO49_GATE1_VERIFY'
set -euo pipefail
ss -ltn '( sport = :49374 )' | grep -q '127\.0\.0\.1:49374'
test -L /home/geocities/GeoCities
test "$(readlink /home/geocities/GeoCities)" = "/srv/geocities/work/GeoCities"
test -d /home/geocities/GeoCities.geo49-rollback
test ! -L /home/geocities/GeoCities.geo49-rollback
test -n "$(git -C /srv/geocities/work/GeoCities rev-parse --verify HEAD)"
git -C /srv/geocities/work/GeoCities merge-base --is-ancestor \
  "$(git -C /home/geocities/GeoCities.geo49-rollback rev-parse HEAD)" \
  "$(git -C /srv/geocities/work/GeoCities rev-parse HEAD)"
test -z "$(sudo -u geocities git -C /srv/geocities/work/GeoCities status --porcelain)"
for path in /srv/geocities/work/GeoCities \
  /srv/geocities/work/opencode/xdg-data/opencode \
  /srv/geocities/work/opencode/xdg-config/opencode \
  /srv/geocities/work/opencode/xdg-state/opencode \
  /srv/geocities/work/opencode/xdg-cache/opencode \
  /srv/geocities/work/tmp/opencode; do
  test "$(findmnt -T "$path" -no TARGET)" = "/srv/geocities"
  findmnt -T "$path" -no TARGET,SOURCE,FSTYPE
done
test "$(readlink -f /tmp/opencode)" = "/srv/geocities/work/tmp/opencode"
test "$(stat -Lc '%d:%i' /tmp/opencode)" = "$(stat -Lc '%d:%i' /srv/geocities/work/tmp/opencode)"
preflight_json=$(sudo -u geocities env -C /srv/geocities/work/GeoCities \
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
  --opencode-bin /home/geocities/.opencode/bin/opencode --json)
printf '%s\n' "$preflight_json"
printf '%s' "$preflight_json" | /usr/bin/python3 -I -P -B -c \
  'import json,sys; d=json.load(sys.stdin); assert d["result"]=="PASS" and d["research_mode"]=="direct" and d["research_entries"]==32 and d["research_mounts"]==32 and d["research_dangling_symlinks_permitted"]==2 and d["srv_mount"]=="verified" and d["storage_identity"]=="verified" and d["access_matrix"]=="verified" and d["runtime_metadata"]=="verified"'
sudo -u geocities env -C /srv/geocities/work/GeoCities \
  HOME=/home/geocities \
  XDG_CONFIG_HOME=/srv/geocities/work/opencode/xdg-config \
  XDG_DATA_HOME=/srv/geocities/work/opencode/xdg-data \
  XDG_STATE_HOME=/srv/geocities/work/opencode/xdg-state \
  XDG_CACHE_HOME=/srv/geocities/work/opencode/xdg-cache \
  TMPDIR=/srv/geocities/work/tmp \
  OPENCODE_DB=/srv/geocities/work/opencode/xdg-data/opencode/opencode.db \
  /home/geocities/.opencode/bin/opencode debug paths
echo "GEO49_GATE1_VERIFICATION_OK"
GEO49_GATE1_VERIFY
```

Then verify in the existing OpenCode Desktop/Tailscale client:
- Desktop connection works with existing authentication;
- existing conversations open;
- attachments/files display;
- new session in `/srv/geocities/work/GeoCities` can read repository and
  `/srv/geocities/sources/research/...` read-only;
- no new files appear under old home state paths (`~/.local/share/opencode`,
  `~/.local/state/opencode`, `~/.config/opencode`) or `/tmp/opencode` (now a
  compatibility symlink to Samsung).

## Rollback (Gate 1 Failure; Old Originals Retained)

Stop the new service and restore all paths/state, including `/tmp/opencode`:

```sh
sudo -u geocities bash -euo pipefail -c '
cd /srv/geocities/work/GeoCities
export HOME=/home/geocities
export XDG_CONFIG_HOME=/srv/geocities/work/opencode/xdg-config
export XDG_DATA_HOME=/srv/geocities/work/opencode/xdg-data
export XDG_STATE_HOME=/srv/geocities/work/opencode/xdg-state
export XDG_CACHE_HOME=/srv/geocities/work/opencode/xdg-cache
export TMPDIR=/srv/geocities/work/tmp
export OPENCODE_DB=/srv/geocities/work/opencode/xdg-data/opencode/opencode.db
/home/geocities/.opencode/bin/opencode service stop || true
if [ -s /srv/geocities/work/opencode/service.pid ]; then
  pid=$(cat /srv/geocities/work/opencode/service.pid)
  if kill -0 "$pid" 2>/dev/null; then kill "$pid"; fi
fi
'

sudo bash -euo pipefail -s <<'GEO49_GATE1_ROLLBACK'
set -euo pipefail
test -L /home/geocities/GeoCities
unlink /home/geocities/GeoCities
mv /home/geocities/GeoCities.geo49-rollback /home/geocities/GeoCities
chown -R geocities:geocities /home/geocities/GeoCities/.geocities-private
mv /home/geocities/.bashrc.geo49-rollback /home/geocities/.bashrc
mv /home/geocities/.profile.geo49-rollback /home/geocities/.profile
test -L /tmp/opencode
unlink /tmp/opencode
mv /tmp/opencode.geo49-rollback /tmp/opencode
test -d /tmp/opencode
test ! -L /tmp/opencode
echo "GEO49_ROLLBACK_FILESYSTEM_OK"
GEO49_GATE1_ROLLBACK

# Complete old-service restart on original system-SSD state and /tmp/opencode:
sudo -u geocities bash -euo pipefail -s <<'GEO49_GATE1_ROLLBACK_START'
set -euo pipefail
cd /home/geocities/GeoCities
export HOME=/home/geocities
export XDG_CONFIG_HOME=/home/geocities/.config
export XDG_DATA_HOME=/home/geocities/.local/share
export XDG_STATE_HOME=/home/geocities/.local/state
export XDG_CACHE_HOME=/home/geocities/.cache
export TMPDIR=/tmp
nohup /home/geocities/.opencode/bin/opencode serve --service \
  --hostname 127.0.0.1 --port 49374 \
  >> /home/geocities/opencode-rollback.log 2>&1 &
echo $! > /home/geocities/opencode-rollback.pid
sleep 2
kill -0 "$(cat /home/geocities/opencode-rollback.pid)"
echo "GEO49_OLD_SERVICE_STARTED pid=$(cat /home/geocities/opencode-rollback.pid)"
GEO49_GATE1_ROLLBACK_START
```

## Gate 2: Owner-Confirmed Backups and Cleanup Approval

**Backup requirement satisfied (2nd January 2027):** the owner explicitly confirmed
that independent off-device backups exist and waived further backup auditing,
backup checksum verification and backup creation for Gate 2. Do not repeat backup
work; the prior backup list/procedure below is retained only as historical
provenance.

**Cleanup COMPLETE: owner-accepted PASS (2nd January 2027).** The two dry-run
validation defects (explicit `read_mountinfo` path; expected pre-unmount bindfs
source pairing) were corrected and regression-tested before owner execution.
The owner ran the approved staged dry-run, apply and post-check with exit status
`0`; aggregate results and privacy-safe details are in
[GEO49 Gate 2 cleanup completion](GEO49-GATE2-CLEANUP-PROPOSAL.md). Root-only
receipts remain outside Git; historical provenance and Samsung working data
were preserved.

After Gate 2 approval, remove only superseded system-SSD copies: old repository
rollback `/home/geocities/GeoCities.geo49-rollback`, old OpenCode home state/cache
directories (`.local/share/opencode`, `.local/state/opencode`, `.config/opencode`,
`.cache/opencode`), old `/tmp/opencode.geo49-rollback`, old manual bindfs mounts
under `/run/geocities-research`, and the 32 explicitly inventoried `/home/n100`
source trees. Keep the `/home/geocities/GeoCities` symlink and `/tmp/opencode`
symlink (original session/attachment path references), and keep the `.opencode`
runtime binary, `.ssh` credentials and shell account tooling. Do not remove
`/home/n100` itself or unlisted entries. Mainframe is untouched.
