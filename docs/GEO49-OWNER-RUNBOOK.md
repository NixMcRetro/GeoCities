# 🛠️ GEO49.1 Owner-Operated Installation and Recovery Runbook

1st January 2027. **Production deployment is on HOLD pending explicit owner
approval and the acceptance checklist.** All commands below are for the owner at
a root console/SSH shell after approval; the unprivileged GeoCities agent must not
execute privileged commands. Never run Python from the agent-writable checkout as
root. Keep secrets, private inventory contents and host identifiers out of Git.

## 1. Versioned Release Candidate and Root-Controlled Staging

Release package: `deploy/geo49/release/geo49-1.1.0/` with
`MANIFEST.sha256` and pinned digest file
`deploy/geo49/release/geo49-1.1.0.sha256`.

```sh
# Stage without preserving agent ownership (root creates root-owned copies):
sudo install -d -m 0700 /root/geo49-staging
sudo rm -rf /root/geo49-staging/geo49-1.1.0
sudo cp -r /home/geocities/GeoCities/deploy/geo49/release/geo49-1.1.0 \
  /root/geo49-staging/geo49-1.1.0
sudo chown -R root:root /root/geo49-staging/geo49-1.1.0
sudo chmod -R go-w /root/geo49-staging/geo49-1.1.0

# Review and verify every package file:
cd /root/geo49-staging/geo49-1.1.0
sudo sha256sum -c MANIFEST.sha256
sudo sha256sum MANIFEST.sha256
# Compare the printed manifest digest with the owner-reviewed repository file:
#   deploy/geo49/release/geo49-1.1.0.sha256
```

Expected: every `MANIFEST.sha256` entry `OK`; digest equals the published
manifest digest. Do not continue if staging ownership/ancestors are writable by
any non-root user (the installer also enforces this).

Stage the private inventory as root-owned, mode `0600` (do not publish its
contents; review expected checksum `60b612c0...` in private records):

```sh
sudo install -o root -g root -m 0600 \
  /home/geocities/GeoCities/.geocities-private/geo49/research-mounts.tsv \
  /root/geo49-staging/research-mounts.tsv
```

## 2. Preconditions and Approved Storage Identity

- Owner approval recorded for this maintenance window; current checkpoint saved
  and no irreversible/externally billed operation in flight.
- Console/root recovery path available; do not depend on OpenCode being available.
- Verify `/srv/geocities` is the approved encrypted Samsung filesystem before
  reading its UUID; compare UUID with the owner's private approved record. Do not
  publish the UUID in logs/issues/Git.

```sh
findmnt -no TARGET,SOURCE,FSTYPE,UUID,OPTIONS /srv/geocities
APPROVED_UUID="<owner-approved-filesystem-UUID>"
MANIFEST_SHA="<digest verified in step 1>"
```

## 3. Dry-Run and Transactional Installation

```sh
sudo /usr/bin/python3 -I -P -B \
  /root/geo49-staging/geo49-1.1.0/install.py \
  --package-root /root/geo49-staging/geo49-1.1.0 \
  --expected-manifest-sha256 "$MANIFEST_SHA" \
  --inventory /root/geo49-staging/research-mounts.tsv \
  --storage-uuid "$APPROVED_UUID" \
  --dry-run --json
```

Dry-run validates package manifest/root control, inventory, live storage
identity, script compilation and staged unit syntax **without writing live
files/services**. Expected `"result": "DRY_RUN"`, `"package_kind": "release"`.

```sh
sudo /usr/bin/python3 -I -P -B \
  /root/geo49-staging/geo49-1.1.0/install.py \
  --package-root /root/geo49-staging/geo49-1.1.0 \
  --expected-manifest-sha256 "$MANIFEST_SHA" \
  --inventory /root/geo49-staging/research-mounts.tsv \
  --storage-uuid "$APPROVED_UUID" \
  --json
```

Expected: `"result": "PASS"`, `"production": true`, `"backup_id": "<id>"`.
Default install writes root-owned utilities/units/identity/inventory, verifies
unit syntax, reloads systemd and enables units. It **never starts OpenCode**; it
does not stop or restart a pre-existing active OpenCode unit. Existing manual
mounts are skipped and left manual unless explicitly adopted.

Optional adoption of existing research mounts (idempotent; manual mounts are
skipped and not claimed as GEO49-owned):

```sh
sudo systemctl start geocities-research-mounts.service
systemctl status geocities-research-mounts.service --no-pager
sudo -u geocities /usr/bin/python3 -I -P -B \
  /usr/local/libexec/geocities/geo49_preflight.py \
  --inventory /etc/geocities/research-mounts.tsv
```

## 4. Controlled OpenCode Cutover and Boot Persistence

Only during an owner-approved window; save/checkpoint active work and queued
operations first. Prefer upstream checkpoint/session recovery; never blindly
replay destructive, externally billed, externally mutating or non-idempotent
operations. Stop the manually launched OpenCode process gracefully, then:

```sh
sudo systemctl start geocities-opencode.service
systemctl status geocities-opencode.service --no-pager
journalctl -u geocities-opencode.service -b -n 100 --no-pager
```

Validate existing sessions/queued work and authenticated private Tailscale HTTPS
Desktop connection. Do not read or print `service.json` or session database
secrets; do not run two servers against the same database/port. If authentication
persistence differs, stop managed unit, restore previous state via rollback and
investigate before proceeding; an owner-created root-only
`/etc/geocities/opencode.env` may hold `OPENCODE_PASSWORD` if explicitly needed
(not created/read by installer, never committed).

After approval, a controlled reboot is the final validation: verify LUKS/Samsung
mount, `srv-geocities.mount`, mount unit state, preflight, port 49374, private
Tailscale client, restored sessions/queued work and held Mainframe components
remaining disabled.

## 5. Cold-Boot and Failure Handling

```sh
findmnt -no TARGET,SOURCE,FSTYPE,UUID,OPTIONS /srv/geocities
systemctl status srv-geocities.mount --no-pager
systemctl status geocities-research-mounts.service --no-pager
systemctl status geocities-opencode.service --no-pager
sudo /usr/bin/python3 -I -P -B /usr/local/libexec/geocities/geo49_mounts.py \
  verify --inventory /etc/geocities/research-mounts.tsv --json
sudo -u geocities /usr/bin/python3 -I -P -B \
  /usr/local/libexec/geocities/geo49_preflight.py \
  --inventory /etc/geocities/research-mounts.tsv --json
journalctl -u geocities-research-mounts.service -b --no-pager
journalctl -u geocities-opencode.service -b -n 100 --no-pager
```

- Missing/wrong storage, mount options, UUID device mismatch, missing/stacked/
  nested mounts, access-matrix failure, runtime metadata failure or unsafe
  direct-source descendant/symlink: service fails closed; do **not** create
  writable fallback directories on the Ubuntu system SSD. Inspect status/logs;
  fix approved root cause; never broaden permissions/mounts.
- Bindfs failure/conflict: manager rolls back only mounts created in that attempt;
  manual mounts remain; inspect `geo49_mounts.py verify`; retry only after root
  cause correction.
- Port/database conflict: inspect `systemctl status`/`ss -ltn '( sport = :49374 )'`;
  do not kill unknown processes or start a second server.
- Mount stop busy/unexpected: manager refuses force/lazy unmount; stop dependent
  processes gracefully and retry.

## 6. Transactional Rollback and Independent Recovery (No OpenCode Required)

Normal validated rollback from the root-owned installed utility or staged package
(validates all rollback materials before touching services/files):

```sh
sudo /usr/bin/python3 -I -P -B \
  /usr/local/libexec/geocities/geo49_install.py \
  --rollback <BACKUP_ID> --json
```

If unit automation itself is broken, recover from a root console/SSH shell without
OpenCode:

1. Record current state (`systemctl status` for the two Geo49 units, mount list).
2. Inspect `/var/lib/geocities/geo49/backups/<BACKUP_ID>/manifest.json` and verify
   each `files/...` object SHA-256 against the manifest.
3. Stop/disable only the two GEO49 units as required; check each command succeeds:
   `systemctl stop geocities-opencode.service geocities-research-mounts.service`
   and `systemctl disable geocities-opencode.service geocities-research-mounts.service`.
4. Restore each manifest file with `existed: true` from its verified backup object
   preserving recorded mode/owner, and remove files with `existed: false`. Restore
   `previous-install-state.json` if present or remove `install-state.json`.
5. `systemctl daemon-reload`; restore prior unit enable/active states from
   manifest `unit_states` (use `systemctl enable/disable/start/stop`, verify with
   `is-enabled`/`is-active`); leave pre-existing manual mounts mounted.
6. If needed restart manual OpenCode as `geocities` with the preserved command
   `.../.opencode/bin/opencode serve --service --hostname 127.0.0.1 --port 49374`;
   validate sessions/authentication before closing incident.

## 7. Staged Migration and Independent Backup (Stage B; Owner Approval Only)

Use installed root-owned migration utility, never checkout code as root:

```sh
MIG=/usr/local/libexec/geocities/geo49_migration.py
sudo /usr/bin/python3 -I -P -B "$MIG" inventory /home/n100/<name> --json
sudo /usr/bin/python3 -I -P -B "$MIG" copy /home/n100/<name> \
  /srv/geocities/sources/research/.staging-<name> --apply --resume \
  --check-metadata --manifest-out /srv/geocities/preservation/manifests/<name>.json
sudo /usr/bin/python3 -I -P -B "$MIG" verify /home/n100/<name> \
  /srv/geocities/sources/research/.staging-<name> --check-metadata --json
```

`copy` CLI enforces destination under mounted `/srv/geocities` (do not bypass with
`--allow-outside-srv` for production data). After PASS, approve rename/final
permissions/access policy; never remove originals until independently verified
off-N100 backups exist. Backup example (owner attests off-N100 independent
location; tool rejects `/srv/geocities` and same filesystem/device):

```sh
sudo /usr/bin/python3 -I -P -B "$MIG" backup <source-tree-or-file> \
  <independent-destination> --apply --independent-off-n100-confirmed \
  --manifest-out /srv/geocities/preservation/manifests/backup.json
```

After verified canonical direct source access, switch only in approved window:

```sh
sudo /usr/bin/python3 -I -P -B /usr/local/libexec/geocities/geo49_install.py \
  --package-root /root/geo49-staging/geo49-1.1.0 \
  --expected-manifest-sha256 "$MANIFEST_SHA" \
  --inventory /etc/geocities/research-mounts.tsv \
  --storage-uuid "$APPROVED_UUID" \
  --research-mode direct --direct-source-root /srv/geocities/sources/research --json
# After direct preflight/service validation only:
sudo systemctl disable --now geocities-research-mounts.service
```

## 8. Mainframe Boundary

Do not modify Mainframe infrastructure, VM state, units or sessions. Coordinate
host-level reboot/maintenance separately with owner consent and Mainframe guest
readiness; intentionally held components remain disabled. Separate Mainframe
development-environment recommendations belong in its own authorised review.
