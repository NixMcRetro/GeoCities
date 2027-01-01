# GEO51 persistent OpenCode service proposal

1st January 2027. **Status: implementation proposal for independent review and
owner approval before activation. No host unit was installed, no service was
stopped or started and no reboot was performed during preparation.** Gate 2
remains HOLD and Mainframe is untouched. Do not publish private deployment
identifiers, storage UUIDs, credentials, inventory contents or private host
details in this or any public document.

## 1. Research findings: installed OpenCode v2.7.0 native lifecycle

Bounded read-only diagnostics were run against the installed executable
`/home/geocities/.opencode/bin/opencode` (reported version `v2.7.0`), the active
OpenCode process and `systemctl --no-pager`; no service was interrupted and no
secret or database content was read.

- The CLI exposes `opencode service start|restart|status|stop|get|set|unset` and
  `opencode serve [--service] [--hostname] [--port]`.
- `opencode service` is a process-level background-server manager, not a
  systemd integration. No CLI subcommand installs, renders or registers a
  systemd unit, and no dedicated GeoCities systemd unit or user unit exists.
- The currently running server is a manually launched `nohup`/background
  process (`serve --service --hostname 127.0.0.1 --port 49374`), parent PID 1,
  outside a GeoCities systemd service cgroup. The migration helper PID file is
  under `/srv/geocities/work/opencode/service.pid`; native service metadata is
  in the configured XDG state directory.
- Native service queries with the verified Samsung environment returned blank
  `hostname` and `port`, `env={}`, and no storage key. Native service
  configuration therefore does not encode or verify the Samsung mount,
  XDG/OPENCODE_DB paths or working directory.
- `serve --service` is the supported persistent/server mode and preserves the
  existing service-password/service-state mechanism under XDG config/state. The
  state/config JSON files contain secret material and must never be read,
  printed, deleted or committed.
- Using native `opencode service start|stop|restart` while systemd supervises
  the same server would create competing supervisors. Systemd must be the sole
  supervisor and must invoke `serve --service` directly; native service
  lifecycle commands must not be used for start/stop/restart after activation.

## 2. Proposed minimal deployment

### 2.1 Files

Proposed repository artifacts (review before activation):

- `deploy/geo51/geocities-opencode.service`
- `deploy/geo51/geo51_service_guard.py`

Installed root-owned files after owner approval:

- `/etc/systemd/system/geocities-opencode.service`
- `/usr/local/libexec/geocities/geo51_service_guard.py` (0755 root:root)
- `/usr/local/libexec/geocities/geo49_preflight.py` and
  `/usr/local/libexec/geocities/geo49_mounts.py` from the reviewed corrected
  repository modules (not the older frozen release copy that predates the Gate
  1 historical dangling-symlink fix), installed 0755 root:root. Reviewed
  SHA-256 values:
  - `geocities_rebuild/geo49/preflight.py`:
    `fe1332c77ab2d57ae1001dd748b443fa52cdf20c45e7e1b7713ffa868bd837a8`
  - `geocities_rebuild/geo49/mounts.py`:
    `0655e315ccdfcd6189cdce80284a925b4165eabe73cfec3b789f74893285dc87`
- `/etc/geocities/research-mounts.tsv` and
  `/etc/geocities/storage-identity.json`, copied root-owned from the existing
  owner-private admin inputs under `/srv/geocities/work/geo49/` with directory
  `/etc/geocities` mode `0750 root:geocities` and files `0640 root:geocities`.
  Contents remain private and must not be printed or committed.

Optional root-only `/etc/geocities/opencode.env` (`0600 root:root`) is not
created and is not required for current authentication. No credentials or
private identifiers are stored in the unit file or public repository.

### 2.2 Proposed unit

See `deploy/geo51/geocities-opencode.service` for the exact file. Key behavior:

- Runs exclusively as `User=geocities`, `Group=geocities`, in Samsung path
  `WorkingDirectory=/srv/geocities/work/GeoCities`, with `UMask=0077`.
- Explicitly sets the verified environment:
  `HOME`, `PATH`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_STATE_HOME`,
  `XDG_CACHE_HOME`, `TMPDIR` and `OPENCODE_DB` exactly as accepted in Gate 1.
  `HOME` is `/home/geocities`; all app/config/data/state/cache/tmp/db paths are
  under `/srv/geocities/work/...`. Optional
  `EnvironmentFile=-/etc/geocities/opencode.env` is root-controlled and absent
  by default.
- Preserves loopback-only binding and the exact observed launch command:
  `/home/geocities/.opencode/bin/opencode serve --service --hostname 127.0.0.1 --port 49374`.
  It does not touch Tailscale routing or the existing HTTPS proxy.
- Mount dependency and verification:
  `RequiresMountsFor=/srv/geocities`, `Requires=srv-geocities.mount`,
  `BindsTo=srv-geocities.mount`, `After=local-fs.target srv-geocities.mount
  network.target`, and `ConditionPathIsMountPoint=/srv/geocities`.
- Two read-only `ExecStartPre` checks run as `geocities` before `ExecStart`:
  1. `geo51_service_guard.py`: verifies verified environment values, real mount
     directory/options/device (`ext4`, `rw,nosuid,nodev,noexec`, device matches
     mount), each required app/XDG/TMP/db path is on the Samsung mount with safe
     permissions, OpenCode binary is real/executable, and no competing
     `opencode serve --service` process or listener on port 49374 exists.
  2. Existing `geo49_preflight.py` direct mode: verifies approved storage
     identity, actual mount info/UUID device/mount options, access matrix,
     runtime metadata and read-only research sources; emits only aggregate JSON.
- Crash recovery: `Restart=on-failure`, `RestartSec=5`,
  `StartLimitIntervalSec=300`, `StartLimitBurst=5`, `TimeoutStartSec=120`,
  `TimeoutStopSec=60`, `KillMode=mixed`, `KillSignal=SIGTERM`, journal logging
  with `SyslogIdentifier=geocities-opencode`. Systemd sends SIGTERM directly;
  no `ExecStop` invokes the native service supervisor.
- Delayed-manual-unlock persistence: `[Install] WantedBy=srv-geocities.mount`.
  When Samsung storage is unavailable at boot, the mount unit is not active, the
  service is not started, and neither preflight nor OpenCode can write fallback
  application data to the Ubuntu root filesystem. After the owner unlocks
  storage and activates the mount (or starts the service explicitly with the
  mount active), the guard/preflight verify the actual Samsung mount before
  OpenCode runs. `BindsTo` stops the service if the mount later disappears.

## 3. Validation and diagnostic commands

### Pre-activation read-only checks (safe now; no changes)

```sh
systemctl --no-pager show srv-geocities.mount \
  -p Id -p LoadState -p ActiveState -p SubState -p Where -p What -p Options
systemctl --no-pager list-unit-files --no-legend '*geocities*' '*opencode*'
findmnt -T /srv/geocities -no TARGET,SOURCE,FSTYPE,OPTIONS
ps -o pid,ppid,user,group,lstart,args -C opencode
ss -ltn '( sport = :49374 )'
```

Expected before activation: Samsung mount active as ext4 with restricted
options; no `geocities-opencode.service` installed; existing manual server
still owned by `geocities` on `127.0.0.1:49374`. Do not print private mount
UUID/source or service JSON contents in logs.

### Post-staging unit validation (after owner approval and file installation)

```sh
sudo systemd-analyze verify --man=no \
  /etc/systemd/system/geocities-opencode.service \
  /run/systemd/generator/srv-geocities.mount
systemctl --no-pager show geocities-opencode.service \
  -p LoadState -p ActiveState -p UnitFileState -p Requires -p BindsTo -p After
```

The verify command may emit unrelated system-unit warnings on the host; it must
produce no `geocities-opencode.service` syntax/dependency error. Before stopping
the manual server, the installed preflight can be exercised read-only:

```sh
sudo -u geocities /usr/bin/python3 -I -P -B \
  /usr/local/libexec/geocities/geo49_preflight.py \
  --inventory /etc/geocities/research-mounts.tsv \
  --expected-count 32 \
  --storage-identity /etc/geocities/storage-identity.json \
  --research-mode direct \
  --direct-source-root /srv/geocities/sources/research \
  --workdir /srv/geocities/work/GeoCities \
  --config-dir /srv/geocities/work/opencode/xdg-config/opencode \
  --data-dir /srv/geocities/work/opencode/xdg-data/opencode \
  --state-dir /srv/geocities/work/opencode/xdg-state/opencode \
  --home /home/geocities \
  --opencode-bin /home/geocities/.opencode/bin/opencode --json
```

Expected JSON: `result: PASS`, `research_mode: direct`, `research_entries: 32`,
`research_dangling_symlinks_permitted: 2`, mount/storage identity/access
matrix/runtime metadata verified. While the manual server is still running,
`geo51_service_guard.py` is intentionally expected to fail with
`GEO51_SERVICE_GUARD_FAIL OpenCode port is already in use` or competing-process
message; this is a fail-safe conflict check, not a deployment fault.

### Post-activation validation (after approved activation)

```sh
systemctl --no-pager is-active srv-geocities.mount geocities-opencode.service
systemctl --no-pager status geocities-opencode.service
systemctl --no-pager show geocities-opencode.service \
  -p MainPID -p ActiveState -p SubState -p User -p Group \
  -p WorkingDirectory -p Restart -p RestartSec
ss -ltnp '( sport = :49374 )'
main_pid=$(systemctl show -p MainPID --value geocities-opencode.service)
ps -o pid,ppid,user,group,args -p "$main_pid"
cat "/proc/$main_pid/cgroup"
journalctl -u geocities-opencode.service -b -n 80 --no-pager
```

Expected: `srv-geocities.mount` active; `geocities-opencode.service` active
running as `geocities/geocities`, cgroup under
`/system.slice/geocities-opencode.service`, one OpenCode process matching the
exact loopback command; listener only `127.0.0.1:49374`; preflight JSON PASS
and guard PASS in journal; working directory and debug paths under Samsung;
existing Desktop/Tailscale authentication and conversations still work without
Tailscale changes. Verify no second OpenCode process:

```sh
pgrep -u geocities -a -f '^/home/geocities/\.opencode/bin/opencode serve'
```

Crash-recovery validation (only in the owner-approved maintenance window):
record the active `MainPID`, send `SIGKILL` only to that verified service PID,
wait up to 20 seconds and verify systemd brings up a new `MainPID`, port
49374 returns loopback-only, and journal records the restart. This is a
controlled process test; it is not executed during preparation.

Delayed-unlock validation (separate owner-approved reboot window): with the
unit enabled, perform a controlled reboot when storage is intentionally not
auto-mounted/locked; confirm service is not started and no application data
appears under root-filesystem fallback paths; unlock using the existing owner
procedure; then verify mount activation starts the wanted service or run the
explicit start below. Do not test by force-unmounting live storage.

## 4. Owner-executable activation procedure (after review approval only)

**Warning:** run from an independent root/owner console or SSH shell, not inside
the OpenCode session being stopped. Save/checkpoint active work and confirm no
irreversible/externally billed operation is in flight. Never run this from a
session whose recovery depends on OpenCode. Do not restart or reboot the host
without separate explicit owner approval.

### 4.1 Stage and install root-owned files

```sh
sudo install -d -m 0700 /root/geo51-staging
sudo install -o root -g root -m 0644 \
  /srv/geocities/work/GeoCities/deploy/geo51/geocities-opencode.service \
  /root/geo51-staging/geocities-opencode.service
sudo install -o root -g root -m 0755 \
  /srv/geocities/work/GeoCities/deploy/geo51/geo51_service_guard.py \
  /root/geo51-staging/geo51_service_guard.py
sudo install -o root -g root -m 0755 \
  /srv/geocities/work/GeoCities/geocities_rebuild/geo49/preflight.py \
  /root/geo51-staging/geo49_preflight.py
sudo install -o root -g root -m 0755 \
  /srv/geocities/work/GeoCities/geocities_rebuild/geo49/mounts.py \
  /root/geo51-staging/geo49_mounts.py
sudo chown -R root:root /root/geo51-staging
sudo chmod -R go-w /root/geo51-staging
(cd /root/geo51-staging && sha256sum \
  geocities-opencode.service geo51_service_guard.py geo49_preflight.py geo49_mounts.py)
```

Expected reviewed SHA-256 values:

```text
82aa83ecefe873bee180d198cf42986d3129a965d07fb2f8f18899a8348bf092  geocities-opencode.service
278d6e787722b7ffeacf68909fbdd5ff665b00e04c371d07bea852f0452df418  geo51_service_guard.py
fe1332c77ab2d57ae1001dd748b443fa52cdf20c45e7e1b7713ffa868bd837a8  geo49_preflight.py
0655e315ccdfcd6189cdce80284a925b4165eabe73cfec3b789f74893285dc87  geo49_mounts.py
```

Do not continue if any hash differs. Install root-owned:

```sh
sudo install -d -o root -g root -m 0755 /usr/local/libexec/geocities
sudo install -d -o root -g geocities -m 0750 /etc/geocities
sudo install -o root -g root -m 0755 \
  /root/geo51-staging/geo49_preflight.py /usr/local/libexec/geocities/geo49_preflight.py
sudo install -o root -g root -m 0755 \
  /root/geo51-staging/geo49_mounts.py /usr/local/libexec/geocities/geo49_mounts.py
sudo install -o root -g root -m 0755 \
  /root/geo51-staging/geo51_service_guard.py /usr/local/libexec/geocities/geo51_service_guard.py
sudo install -o root -g geocities -m 0640 \
  /srv/geocities/work/geo49/research-mounts.tsv /etc/geocities/research-mounts.tsv
sudo install -o root -g geocities -m 0640 \
  /srv/geocities/work/geo49/storage-identity.json /etc/geocities/storage-identity.json
sudo install -o root -g root -m 0644 \
  /root/geo51-staging/geocities-opencode.service /etc/systemd/system/geocities-opencode.service
sudo systemctl daemon-reload
```

Run the post-staging unit validation and installed preflight commands from
Section 3. Do not print or copy private inventory, identity or service JSON
contents.

### 4.2 Stop the legacy manual process in the approved window

Only after checkpoint and independent console confirmation:

```sh
mapfile -t legacy_pids < <(pgrep -u geocities -f \
  '^/home/geocities/\.opencode/bin/opencode serve --service --hostname 127\.0\.0\.1 --port 49374$')
test "${#legacy_pids[@]}" -eq 1 || { echo "Unexpected legacy process count"; exit 1; }
sudo -u geocities kill -TERM "${legacy_pids[0]}"
for _ in $(seq 1 60); do
  if ! kill -0 "${legacy_pids[0]}" 2>/dev/null \
     && ! ss -ltn '( sport = :49374 )' | grep -q ':49374'; then
    break
  fi
  sleep 1
done
! kill -0 "${legacy_pids[0]}" 2>/dev/null
! ss -ltn '( sport = :49374 )' | grep -q ':49374'
echo "GEO51_LEGACY_STOPPED"
```

If the process does not stop or port remains occupied, abort without starting a
second server; do not use forced unmount or start the unit.

### 4.3 Enable and start the systemd unit

```sh
sudo systemctl enable geocities-opencode.service
if [ ! -L /etc/systemd/system/srv-geocities.mount.wants/geocities-opencode.service ]; then
  sudo systemctl add-wants srv-geocities.mount geocities-opencode.service
fi
test -L /etc/systemd/system/srv-geocities.mount.wants/geocities-opencode.service
sudo systemctl start geocities-opencode.service
systemctl --no-pager is-active srv-geocities.mount geocities-opencode.service
systemctl --no-pager status geocities-opencode.service
echo "GEO51_SERVICE_ACTIVATED"
```

Run the post-activation validation and controlled crash-recovery test from
Section 3, then verify existing OpenCode Desktop/Tailscale authentication,
conversations and attachments in the owner client. Tailscale routing must not
be changed.

### 4.4 Delayed unlock recovery after reboot

If Samsung storage is locked/unavailable after a reboot, the service should not
be running and no fallback application data should be created on the root
filesystem. After unlocking through the existing owner procedure:

```sh
sudo systemctl reset-failed srv-geocities.mount geocities-opencode.service 2>/dev/null || true
sudo systemctl start srv-geocities.mount
systemctl --no-pager is-active srv-geocities.mount
# If the udev/filesystem was already mounted manually, verify:
findmnt -T /srv/geocities -no TARGET,FSTYPE,OPTIONS
# Start the wanted service explicitly only if it did not auto-start:
sudo systemctl start geocities-opencode.service
systemctl --no-pager is-active geocities-opencode.service
```

Verify port `127.0.0.1:49374`, journal preflight/guard PASS, no duplicate
OpenCode process, and existing Tailscale/Desktop authentication. Do not unlock
or change encryption/fstab/crypttab configuration as part of application
activation; owner recovery procedures remain separate.

## 5. Rollback (approved window or failed validation)

Stop and remove only the new unit/helper installation, leaving Samsung data,
service state, database, existing authentication, Tailscale, encryption,
original storage and Gate 2 untouched:

```sh
sudo systemctl disable --now geocities-opencode.service
sudo systemctl reset-failed geocities-opencode.service 2>/dev/null || true
sudo rm -f /etc/systemd/system/geocities-opencode.service \
  /usr/local/libexec/geocities/geo51_service_guard.py
sudo rm -f /etc/systemd/system/srv-geocities.mount.wants/geocities-opencode.service
sudo rmdir /etc/systemd/system/srv-geocities.mount.wants 2>/dev/null || true
sudo systemctl daemon-reload
! ss -ltn '( sport = :49374 )' | grep -q ':49374'
echo "GEO51_UNIT_ROLLED_BACK"
```

Optional removal of the newly copied root-owned preflight modules/private
config copies is permitted only if they did not pre-exist; do not delete any
Samsung `service.json`, session database, attachments or historical data.
Restore the legacy manual server only if required, after confirming port 49374
is free and using the preserved owner command/environment:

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
nohup /home/geocities/.opencode/bin/opencode serve --service \
  --hostname 127.0.0.1 --port 49374 \
  >> /srv/geocities/work/opencode/service.log 2>&1 &
echo $! > /srv/geocities/work/opencode/service.pid
'
```

Validate legacy loopback port, process user/args and existing Desktop auth
before closing rollback.

## 6. Review limitations

- This is a proposed deployment; systemd activation, delayed-unlock behavior
  and controlled reboot have not been executed or claimed as verified.
- `WantedBy=srv-geocities.mount` relies on systemd propagating wants when the
  generated mount unit activates; owner validation includes explicit symlink
  and delayed-unlock checks. If the local systemd version does not propagate
  wants as expected, the owner recovery instruction starts the service
  explicitly after verified mount activation; no automatic fallback write path
  is permitted.
- Existing native `opencode service` CLI remains installed; operational policy
  forbids native start/stop/restart under systemd. The guard rejects an already
  running server or occupied port, but does not delete or rewrite native
  `service.json` state.
- No credentials or private identifiers are in the proposal; private inventory
  and storage identity files must remain root-owned and non-public on the host.
- Gate 2 cleanup, encryption/fstab/crypttab changes, Tailscale changes,
  original-storage removal and Mainframe work are explicitly out of scope.
