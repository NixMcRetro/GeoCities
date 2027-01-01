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
- **Runtime metadata lifecycle (v2.7.0, verified from live observation):**
  `xdg-config/opencode/service.json` is persistent service credential/config
  metadata (present across server shutdown). `xdg-state/opencode/service.json`
  is runtime metadata containing server id/url/pid/version state: it is
  created while `serve --service` runs and removed by a clean shutdown; the
  observed failed activation had no `xdg-state/opencode/service.json` after
  graceful shutdown. `xdg-data/opencode/opencode.db` is persistent session
  database metadata. Therefore runtime state `service.json` may be absent
  before startup, while config `service.json` and `opencode.db` remain required
  and all metadata that is present must pass path/type/owner/device/permission
  checks.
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
    `183f99eb76a78f41fdf3ab860354b833f4a34d60d22a335673aef39ac210b22f`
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
     Persistent config `service.json` and `opencode.db` are required; runtime
     state `service.json` may be absent before startup and, when present, is
     validated for path/type/owner/device/permissions.
  2. Existing `geo49_preflight.py` direct mode: verifies approved storage
     identity, actual mount info/UUID device/mount options, access matrix,
     runtime metadata (optional runtime state `service.json`; persistent config
     and database remain required) and read-only research sources; emits only
     aggregate JSON.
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

All owner blocks below are fail-closed: each is wrapped in
`sudo bash -euo pipefail -s` (or `sudo -u geocities bash -euo pipefail -s` for
the legacy restart) and prints its success marker only after every assertion
passes. Run them **one at a time** from an independent owner console/SSH shell,
beginning with the non-disruptive staging and validation blocks. Do not paste
raw journal contents, `systemctl show -p Environment`, service JSON files or
environment dumps; validation reads only specific marker strings or structured
metadata so credentials are not disclosed through terminal or journal output.

The reviewed staged-file SHA-256 pins are:

```text
82aa83ecefe873bee180d198cf42986d3129a965d07fb2f8f18899a8348bf092  geocities-opencode.service
5492e898ebd330b0b10d9bb3ad02ac0c16a6f9e64fa92351833380a598d8e1b7  geo51_service_guard.py
183f99eb76a78f41fdf3ab860354b833f4a34d60d22a335673aef39ac210b22f  geo49_preflight.py
0655e315ccdfcd6189cdce80284a925b4165eabe73cfec3b789f74893285dc87  geo49_mounts.py
```

### Block 1 — non-disruptive root-only staging, hash and layout validation

This creates only `/root/geo51-staging` (root-owned `0700`), runs
`systemd-analyze verify`, and uses a disposable synthetic temporary directory
for the exact installed preflight module layout with `-I -P -B`. It does not
write `/etc`, systemd units, or change the running server. The guard is
expected to fail while the legacy server occupies port 49374; that conflict
check is validated in post-activation reads.

```sh
sudo bash -euo pipefail -s <<'GEO51_STAGE_AND_VALIDATE'
set -euo pipefail
repo=/srv/geocities/work/GeoCities
stage=/root/geo51-staging
test ! -L "$repo"
test -d "$repo"
test "$(findmnt -T /srv/geocities -no TARGET)" = "/srv/geocities"
if [ -e "$stage" ] || [ -L "$stage" ]; then
  test ! -L "$stage"
  test -d "$stage"
  test "$(stat -c '%U:%G:%a' "$stage")" = "root:root:700"
else
  install -d -o root -g root -m 0700 "$stage"
fi
install -o root -g root -m 0644 \
  "$repo/deploy/geo51/geocities-opencode.service" "$stage/geocities-opencode.service"
install -o root -g root -m 0755 \
  "$repo/deploy/geo51/geo51_service_guard.py" "$stage/geo51_service_guard.py"
install -o root -g root -m 0755 \
  "$repo/geocities_rebuild/geo49/preflight.py" "$stage/geo49_preflight.py"
install -o root -g root -m 0755 \
  "$repo/geocities_rebuild/geo49/mounts.py" "$stage/geo49_mounts.py"
chown -R root:root "$stage"
chmod -R go-w "$stage"
chmod 0700 "$stage"
cat > "$stage/SHA256SUMS" <<'EOF'
82aa83ecefe873bee180d198cf42986d3129a965d07fb2f8f18899a8348bf092  geocities-opencode.service
5492e898ebd330b0b10d9bb3ad02ac0c16a6f9e64fa92351833380a598d8e1b7  geo51_service_guard.py
183f99eb76a78f41fdf3ab860354b833f4a34d60d22a335673aef39ac210b22f  geo49_preflight.py
0655e315ccdfcd6189cdce80284a925b4165eabe73cfec3b789f74893285dc87  geo49_mounts.py
EOF
chown root:root "$stage/SHA256SUMS"
chmod 0600 "$stage/SHA256SUMS"
test "$(stat -c '%U:%G:%a' "$stage/geocities-opencode.service")" = "root:root:644"
test "$(stat -c '%U:%G:%a' "$stage/geo51_service_guard.py")" = "root:root:755"
test "$(stat -c '%U:%G:%a' "$stage/geo49_preflight.py")" = "root:root:755"
test "$(stat -c '%U:%G:%a' "$stage/geo49_mounts.py")" = "root:root:755"
test "$(stat -c '%U:%G:%a' "$stage/SHA256SUMS")" = "root:root:600"
(cd "$stage" && sha256sum -c --strict SHA256SUMS)
/usr/bin/python3 -I -P -B -c \
  'compile(open("/root/geo51-staging/geo51_service_guard.py", encoding="utf-8").read(), "geo51_service_guard.py", "exec")'
/usr/bin/python3 -I -P -B -c \
  'compile(open("/root/geo51-staging/geo49_preflight.py", encoding="utf-8").read(), "geo49_preflight.py", "exec")'
if ! verify_out=$(systemd-analyze verify --man=no \
    "$stage/geocities-opencode.service" /run/systemd/generator/srv-geocities.mount 2>&1); then
  printf '%s\n' "$verify_out" >&2
  exit 1
fi
if printf '%s\n' "$verify_out" | grep -q 'geocities-opencode.service'; then
  printf '%s\n' "$verify_out" >&2
  exit 1
fi
layout=$(mktemp -d /srv/geocities/work/tmp/opencode/geo51-layout.XXXXXX)
cleanup_layout() { rm -rf -- "$layout"; }
trap cleanup_layout EXIT
chown geocities:geocities "$layout"
chmod 0700 "$layout"
install -o geocities -g geocities -m 0755 "$stage/geo49_preflight.py" "$layout/geo49_preflight.py"
install -o geocities -g geocities -m 0755 "$stage/geo49_mounts.py" "$layout/geo49_mounts.py"
layout_json=$(sudo -u geocities env \
  HOME=/home/geocities \
  XDG_CONFIG_HOME=/srv/geocities/work/opencode/xdg-config \
  XDG_DATA_HOME=/srv/geocities/work/opencode/xdg-data \
  XDG_STATE_HOME=/srv/geocities/work/opencode/xdg-state \
  XDG_CACHE_HOME=/srv/geocities/work/opencode/xdg-cache \
  TMPDIR=/srv/geocities/work/tmp \
  OPENCODE_DB=/srv/geocities/work/opencode/xdg-data/opencode/opencode.db \
  /usr/bin/python3 -I -P -B "$layout/geo49_preflight.py" \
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
printf '%s' "$layout_json" | /usr/bin/python3 -I -P -B -c \
  'import json,sys; d=json.load(sys.stdin); assert d["result"]=="PASS" and d["research_mode"]=="direct" and d["research_entries"]==32 and d["research_mounts"]==32 and d["research_dangling_symlinks_permitted"]==2 and d["srv_mount"]=="verified" and d["storage_identity"]=="verified" and d["access_matrix"]=="verified" and d["runtime_metadata"]=="verified"'
rm -rf -- "$layout"
trap - EXIT
echo "GEO51_STAGING_AND_VALIDATION_OK"
GEO51_STAGE_AND_VALIDATE
```

### Block 2 — install root-owned files and validate installed layout

This writes root-owned modules/unit and the two private `/etc/geocities` admin
copies, reloads systemd, and validates the installed `-I -P -B` layout. It does
not stop or start OpenCode. It refuses to overwrite pre-existing target paths.

```sh
sudo bash -euo pipefail -s <<'GEO51_INSTALL'
set -euo pipefail
stage=/root/geo51-staging
test -d "$stage"
test ! -L "$stage"
test "$(stat -c '%U:%G:%a' "$stage")" = "root:root:700"
(cd "$stage" && sha256sum -c --strict SHA256SUMS)
test "$(findmnt -T /srv/geocities -no TARGET)" = "/srv/geocities"
test "$(findmnt -T /srv/geocities -no FSTYPE)" = "ext4"
for target in \
  /etc/systemd/system/geocities-opencode.service \
  /usr/local/libexec/geocities/geo51_service_guard.py \
  /usr/local/libexec/geocities/geo49_preflight.py \
  /usr/local/libexec/geocities/geo49_mounts.py \
  /etc/geocities/research-mounts.tsv \
  /etc/geocities/storage-identity.json; do
  test ! -e "$target"
  test ! -L "$target"
done
for directory in /usr/local/libexec /etc; do test ! -L "$directory"; done
install -d -o root -g root -m 0755 /usr/local/libexec/geocities
install -d -o root -g geocities -m 0750 /etc/geocities
test ! -L /usr/local/libexec/geocities
test ! -L /etc/geocities
test "$(stat -c '%U:%G:%a' /usr/local/libexec/geocities)" = "root:root:755"
test "$(stat -c '%U:%G:%a' /etc/geocities)" = "root:geocities:750"
install -o root -g root -m 0755 "$stage/geo49_preflight.py" /usr/local/libexec/geocities/geo49_preflight.py
install -o root -g root -m 0755 "$stage/geo49_mounts.py" /usr/local/libexec/geocities/geo49_mounts.py
install -o root -g root -m 0755 "$stage/geo51_service_guard.py" /usr/local/libexec/geocities/geo51_service_guard.py
install -o root -g geocities -m 0640 \
  /srv/geocities/work/geo49/research-mounts.tsv /etc/geocities/research-mounts.tsv
install -o root -g geocities -m 0640 \
  /srv/geocities/work/geo49/storage-identity.json /etc/geocities/storage-identity.json
install -o root -g root -m 0644 \
  "$stage/geocities-opencode.service" /etc/systemd/system/geocities-opencode.service
check_hash() {
  expected=$1
  path=$2
  actual=$(sha256sum "$path" | awk '{print $1}')
  test "$actual" = "$expected" || { echo "Hash mismatch: $path" >&2; exit 1; }
}
check_hash 82aa83ecefe873bee180d198cf42986d3129a965d07fb2f8f18899a8348bf092 \
  /etc/systemd/system/geocities-opencode.service
check_hash 5492e898ebd330b0b10d9bb3ad02ac0c16a6f9e64fa92351833380a598d8e1b7 \
  /usr/local/libexec/geocities/geo51_service_guard.py
check_hash 183f99eb76a78f41fdf3ab860354b833f4a34d60d22a335673aef39ac210b22f \
  /usr/local/libexec/geocities/geo49_preflight.py
check_hash 0655e315ccdfcd6189cdce80284a925b4165eabe73cfec3b789f74893285dc87 \
  /usr/local/libexec/geocities/geo49_mounts.py
test "$(stat -c '%U:%G:%a' /etc/geocities/research-mounts.tsv)" = "root:geocities:640"
test "$(stat -c '%U:%G:%a' /etc/geocities/storage-identity.json)" = "root:geocities:640"
preflight_json=$(sudo -u geocities env \
  HOME=/home/geocities \
  XDG_CONFIG_HOME=/srv/geocities/work/opencode/xdg-config \
  XDG_DATA_HOME=/srv/geocities/work/opencode/xdg-data \
  XDG_STATE_HOME=/srv/geocities/work/opencode/xdg-state \
  XDG_CACHE_HOME=/srv/geocities/work/opencode/xdg-cache \
  TMPDIR=/srv/geocities/work/tmp \
  OPENCODE_DB=/srv/geocities/work/opencode/xdg-data/opencode/opencode.db \
  /usr/bin/python3 -I -P -B /usr/local/libexec/geocities/geo49_preflight.py \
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
  --opencode-bin /home/geocities/.opencode/bin/opencode --json)
printf '%s' "$preflight_json" | /usr/bin/python3 -I -P -B -c \
  'import json,sys; d=json.load(sys.stdin); assert d["result"]=="PASS" and d["research_mode"]=="direct" and d["research_entries"]==32 and d["research_mounts"]==32 and d["research_dangling_symlinks_permitted"]==2 and d["srv_mount"]=="verified" and d["storage_identity"]=="verified" and d["access_matrix"]=="verified" and d["runtime_metadata"]=="verified"'
/usr/bin/python3 -I -P -B -c \
  'compile(open("/usr/local/libexec/geocities/geo51_service_guard.py", encoding="utf-8").read(), "geo51_service_guard.py", "exec")'
if ! verify_out=$(systemd-analyze verify --man=no \
    /etc/systemd/system/geocities-opencode.service \
    /run/systemd/generator/srv-geocities.mount 2>&1); then
  printf '%s\n' "$verify_out" >&2
  exit 1
fi
if printf '%s\n' "$verify_out" | grep -q 'geocities-opencode.service'; then
  printf '%s\n' "$verify_out" >&2
  exit 1
fi
systemctl daemon-reload
test "$(systemctl --no-pager show geocities-opencode.service -p LoadState --value)" = "loaded"
test "$(systemctl --no-pager show geocities-opencode.service -p ActiveState --value)" = "inactive"
test "$(systemctl --no-pager show geocities-opencode.service -p UnitFileState --value)" != "enabled"
echo "GEO51_INSTALL_AND_VALIDATION_OK"
GEO51_INSTALL
```

### Block 3 — stop the legacy manual server in an approved window

This is disruptive and must be run only after checkpointing work from an
independent console/SSH shell. It runs as root and uses `pgrep -u geocities`
plus `ss`; it does not use unprivileged `n100` `kill -0` checks (which can
return EPERM for a geocities-owned process).

```sh
sudo bash -euo pipefail -s <<'GEO51_STOP_LEGACY'
set -euo pipefail
pattern='^/home/geocities/\.opencode/bin/opencode serve --service --hostname 127\.0\.0\.1 --port 49374$'
command -v pgrep >/dev/null
command -v ss >/dev/null
test "$(systemctl --no-pager show geocities-opencode.service -p LoadState --value)" = "loaded"
test "$(systemctl --no-pager show geocities-opencode.service -p ActiveState --value)" = "inactive"
mapfile -t legacy_pids < <(pgrep -u geocities -f "$pattern" || true)
test "${#legacy_pids[@]}" -eq 1 || { echo "Expected exactly one legacy OpenCode process" >&2; exit 1; }
legacy_pid="${legacy_pids[0]}"
test "$(ps -ww -p "$legacy_pid" -o user= | tr -d ' ')" = "geocities"
test "$(ps -ww -p "$legacy_pid" -o args=)" = "/home/geocities/.opencode/bin/opencode serve --service --hostname 127.0.0.1 --port 49374"
sudo -u geocities kill -TERM "$legacy_pid"
deadline=$((SECONDS + 60))
while [ -n "$(pgrep -u geocities -f "$pattern" || true)" ]; do
  if [ "$SECONDS" -ge "$deadline" ]; then
    echo "Legacy OpenCode process did not stop within 60s" >&2
    exit 1
  fi
  sleep 1
done
test -z "$(pgrep -u geocities -f "$pattern" || true)"
listeners=$(ss -H -ltn '( sport = :49374 )')
test -z "$listeners" || { echo "Port 49374 still has a listener" >&2; exit 1; }
test "$(systemctl --no-pager show geocities-opencode.service -p ActiveState --value)" = "inactive"
echo "GEO51_LEGACY_STOPPED"
GEO51_STOP_LEGACY
```

### Block 4 — enable and start the systemd unit

This is the activation block. It re-verifies root-owned installed files and
the Samsung mount, enables the unit with `WantedBy=srv-geocities.mount`, starts
it, and checks the process, cgroup, loopback listener and sanitized journal
markers before emitting its marker.

```sh
sudo bash -euo pipefail -s <<'GEO51_ACTIVATE'
set -euo pipefail
pattern='^/home/geocities/\.opencode/bin/opencode serve --service --hostname 127\.0\.0\.1 --port 49374$'
check_hash() {
  expected=$1
  path=$2
  actual=$(sha256sum "$path" | awk '{print $1}')
  test "$actual" = "$expected" || { echo "Hash mismatch: $path" >&2; exit 1; }
}
check_hash 82aa83ecefe873bee180d198cf42986d3129a965d07fb2f8f18899a8348bf092 /etc/systemd/system/geocities-opencode.service
check_hash 5492e898ebd330b0b10d9bb3ad02ac0c16a6f9e64fa92351833380a598d8e1b7 /usr/local/libexec/geocities/geo51_service_guard.py
check_hash 183f99eb76a78f41fdf3ab860354b833f4a34d60d22a335673aef39ac210b22f /usr/local/libexec/geocities/geo49_preflight.py
check_hash 0655e315ccdfcd6189cdce80284a925b4165eabe73cfec3b789f74893285dc87 /usr/local/libexec/geocities/geo49_mounts.py
test "$(findmnt -T /srv/geocities -no TARGET)" = "/srv/geocities"
test "$(findmnt -T /srv/geocities -no FSTYPE)" = "ext4"
test -z "$(pgrep -u geocities -f "$pattern" || true)"
listeners=$(ss -H -ltn '( sport = :49374 )')
test -z "$listeners" || { echo "Port 49374 is already occupied" >&2; exit 1; }
systemctl daemon-reload
systemctl enable geocities-opencode.service
if [ ! -L /etc/systemd/system/srv-geocities.mount.wants/geocities-opencode.service ]; then
  systemctl add-wants srv-geocities.mount geocities-opencode.service
fi
test -L /etc/systemd/system/srv-geocities.mount.wants/geocities-opencode.service
systemctl start geocities-opencode.service
deadline=$((SECONDS + 30))
while [ "$SECONDS" -lt "$deadline" ]; do
  active=$(systemctl --no-pager is-active geocities-opencode.service || true)
  listeners=$(ss -H -ltn '( sport = :49374 )')
  if [ "$active" = "active" ] && [ -n "$listeners" ]; then break; fi
  sleep 1
done
test "$(systemctl --no-pager is-active srv-geocities.mount)" = "active"
test "$(systemctl --no-pager is-active geocities-opencode.service)" = "active"
main_pid=$(systemctl show -p MainPID --value geocities-opencode.service)
test "$main_pid" -gt 1
test "$(ps -ww -p "$main_pid" -o user= | tr -d ' ')" = "geocities"
test "$(ps -ww -p "$main_pid" -o group= | tr -d ' ')" = "geocities"
test "$(ps -ww -p "$main_pid" -o args=)" = "/home/geocities/.opencode/bin/opencode serve --service --hostname 127.0.0.1 --port 49374"
grep -q '/system.slice/geocities-opencode.service$' "/proc/$main_pid/cgroup"
listeners=$(ss -H -ltn '( sport = :49374 )')
test "$(printf '%s\n' "$listeners" | sed '/^$/d' | wc -l)" -eq 1
printf '%s\n' "$listeners" | grep -q '127\.0\.0\.1:49374'
mapfile -t service_pids < <(pgrep -u geocities -f "$pattern" || true)
test "${#service_pids[@]}" -eq 1
test "${service_pids[0]}" = "$main_pid"
journalctl -u geocities-opencode.service -b --no-pager | grep -F 'GEO51_SERVICE_GUARD_PASS' >/dev/null
journalctl -u geocities-opencode.service -b --no-pager | grep -F '"srv_mount": "verified"' >/dev/null
echo "GEO51_SERVICE_ACTIVATED"
GEO51_ACTIVATE
```

### Block 5 — post-activation read-only validation

No service restart or signal is sent. Journal output is only searched for
specific markers and never printed wholesale, so credentials cannot leak
through activation diagnostics.

```sh
sudo bash -euo pipefail -s <<'GEO51_POST_ACTIVATION_VALIDATE'
set -euo pipefail
pattern='^/home/geocities/\.opencode/bin/opencode serve --service --hostname 127\.0\.0\.1 --port 49374$'
test "$(systemctl --no-pager is-active srv-geocities.mount)" = "active"
test "$(systemctl --no-pager is-active geocities-opencode.service)" = "active"
main_pid=$(systemctl show -p MainPID --value geocities-opencode.service)
test "$main_pid" -gt 1
test "$(ps -ww -p "$main_pid" -o user= | tr -d ' ')" = "geocities"
test "$(ps -ww -p "$main_pid" -o args=)" = "/home/geocities/.opencode/bin/opencode serve --service --hostname 127.0.0.1 --port 49374"
grep -q '/system.slice/geocities-opencode.service$' "/proc/$main_pid/cgroup"
listeners=$(ss -H -ltn '( sport = :49374 )')
test "$(printf '%s\n' "$listeners" | sed '/^$/d' | wc -l)" -eq 1
printf '%s\n' "$listeners" | grep -q '127\.0\.0\.1:49374'
mapfile -t service_pids < <(pgrep -u geocities -f "$pattern" || true)
test "${#service_pids[@]}" -eq 1
test "${service_pids[0]}" = "$main_pid"
journalctl -u geocities-opencode.service -b --no-pager | grep -F 'GEO51_SERVICE_GUARD_PASS' >/dev/null
journalctl -u geocities-opencode.service -b --no-pager | grep -F '"srv_mount": "verified"' >/dev/null
echo "GEO51_POST_ACTIVATION_VALIDATION_OK"
GEO51_POST_ACTIVATION_VALIDATE
```

### Block 6 — controlled crash-recovery validation (only with explicit window approval)

This sends `SIGKILL` to the verified service MainPID and waits a bounded
deadline derived from the unit settings: `RestartSec=5s` plus
`TimeoutStartSec=120s` plus a 5s margin (**130s**). It emits its marker only
after the replacement process, cgroup, exact command and single loopback
listener are verified.

```sh
sudo bash -euo pipefail -s <<'GEO51_CRASH_RECOVERY_TEST'
set -euo pipefail
pattern='^/home/geocities/\.opencode/bin/opencode serve --service --hostname 127\.0\.0\.1 --port 49374$'
test "$(systemctl --no-pager is-active geocities-opencode.service)" = "active"
old_pid=$(systemctl show -p MainPID --value geocities-opencode.service)
test "$old_pid" -gt 1
test "$(ps -ww -p "$old_pid" -o user= | tr -d ' ')" = "geocities"
test "$(ps -ww -p "$old_pid" -o args=)" = "/home/geocities/.opencode/bin/opencode serve --service --hostname 127.0.0.1 --port 49374"
kill -KILL "$old_pid"
deadline=$((SECONDS + 130))
new_pid=0
while [ "$SECONDS" -lt "$deadline" ]; do
  new_pid=$(systemctl show -p MainPID --value geocities-opencode.service || true)
  active=$(systemctl --no-pager is-active geocities-opencode.service || true)
  listeners=$(ss -H -ltn '( sport = :49374 )')
  if [ "$active" = "active" ] && [ "${new_pid:-0}" -gt 1 ] \
     && [ "$new_pid" != "$old_pid" ] && [ -n "$listeners" ]; then
    break
  fi
  sleep 2
done
test "$(systemctl --no-pager is-active geocities-opencode.service)" = "active"
test "${new_pid:-0}" -gt 1
test "$new_pid" != "$old_pid"
test "$(ps -ww -p "$new_pid" -o user= | tr -d ' ')" = "geocities"
test "$(ps -ww -p "$new_pid" -o args=)" = "/home/geocities/.opencode/bin/opencode serve --service --hostname 127.0.0.1 --port 49374"
grep -q '/system.slice/geocities-opencode.service$' "/proc/$new_pid/cgroup"
listeners=$(ss -H -ltn '( sport = :49374 )')
test "$(printf '%s\n' "$listeners" | sed '/^$/d' | wc -l)" -eq 1
printf '%s\n' "$listeners" | grep -q '127\.0\.0\.1:49374'
mapfile -t service_pids < <(pgrep -u geocities -f "$pattern" || true)
test "${#service_pids[@]}" -eq 1
test "${service_pids[0]}" = "$new_pid"
echo "GEO51_CRASH_RECOVERY_OK new_pid=$new_pid"
GEO51_CRASH_RECOVERY_TEST
```

### Block 7 — delayed manual storage unlock recovery

Run only after the owner has unlocked the encrypted storage using the existing
owner procedure. This block does not alter encryption, fstab or crypttab; it
resets failed state only for the two named units, starts the mount, starts the
wanted service if it did not activate automatically, and validates the loopback
service.

```sh
sudo bash -euo pipefail -s <<'GEO51_DELAYED_UNLOCK_RECOVERY'
set -euo pipefail
systemctl --no-pager reset-failed srv-geocities.mount geocities-opencode.service 2>/dev/null || true
if [ "$(findmnt -T /srv/geocities -no TARGET || true)" != "/srv/geocities" ]; then
  systemctl start srv-geocities.mount
fi
test "$(findmnt -T /srv/geocities -no TARGET)" = "/srv/geocities"
test "$(findmnt -T /srv/geocities -no FSTYPE)" = "ext4"
if [ "$(systemctl --no-pager is-active geocities-opencode.service || true)" != "active" ]; then
  systemctl start geocities-opencode.service
fi
deadline=$((SECONDS + 130))
while [ "$SECONDS" -lt "$deadline" ]; do
  if [ "$(systemctl --no-pager is-active geocities-opencode.service || true)" = "active" ] \
     && [ -n "$(ss -H -ltn '( sport = :49374 )')" ]; then
    break
  fi
  sleep 2
done
test "$(systemctl --no-pager is-active geocities-opencode.service)" = "active"
main_pid=$(systemctl show -p MainPID --value geocities-opencode.service)
test "$main_pid" -gt 1
test "$(ps -ww -p "$main_pid" -o user= | tr -d ' ')" = "geocities"
test "$(ps -ww -p "$main_pid" -o args=)" = "/home/geocities/.opencode/bin/opencode serve --service --hostname 127.0.0.1 --port 49374"
listeners=$(ss -H -ltn '( sport = :49374 )')
test "$(printf '%s\n' "$listeners" | sed '/^$/d' | wc -l)" -eq 1
printf '%s\n' "$listeners" | grep -q '127\.0\.0\.1:49374'
echo "GEO51_DELAYED_UNLOCK_RECOVERY_OK"
GEO51_DELAYED_UNLOCK_RECOVERY
```

## 4. Rollback

### Block 8 — fail-closed rollback of the systemd installation

This stops/disables only the new unit, removes unit/helper/preflight and the
private config copies installed by Block 2, reloads systemd, and asserts no
listener or matching process remains. It does not modify Samsung `service.json`,
session database, attachments, historical data or Gate 2.

```sh
sudo bash -euo pipefail -s <<'GEO51_ROLLBACK'
set -euo pipefail
if [ "$(systemctl --no-pager show geocities-opencode.service -p LoadState --value 2>/dev/null || true)" = "loaded" ]; then
  if [ "$(systemctl --no-pager is-active geocities-opencode.service || true)" = "active" ]; then
    systemctl stop geocities-opencode.service
  fi
  if systemctl --no-pager is-enabled --quiet geocities-opencode.service 2>/dev/null; then
    systemctl disable geocities-opencode.service
  fi
fi
test "$(systemctl --no-pager is-active geocities-opencode.service || true)" != "active"
rm -f /etc/systemd/system/srv-geocities.mount.wants/geocities-opencode.service
test ! -e /etc/systemd/system/srv-geocities.mount.wants/geocities-opencode.service
rmdir /etc/systemd/system/srv-geocities.mount.wants 2>/dev/null || true
rm -f /etc/systemd/system/geocities-opencode.service
rm -f /usr/local/libexec/geocities/geo51_service_guard.py
rm -f /usr/local/libexec/geocities/geo49_preflight.py
rm -f /usr/local/libexec/geocities/geo49_mounts.py
rm -f /etc/geocities/research-mounts.tsv
rm -f /etc/geocities/storage-identity.json
rmdir /etc/geocities 2>/dev/null || true
rmdir /usr/local/libexec/geocities 2>/dev/null || true
systemctl daemon-reload
systemctl --no-pager reset-failed geocities-opencode.service 2>/dev/null || true
test ! -e /etc/systemd/system/geocities-opencode.service
test -z "$(ss -H -ltn '( sport = :49374 )')"
test -z "$(pgrep -u geocities -f '^/home/geocities/\.opencode/bin/opencode serve --service' || true)"
echo "GEO51_ROLLBACK_OK"
GEO51_ROLLBACK
```

### Block 9 — restore legacy manual server after rollback (only if required)

This restores the prior manual process only after confirming no unit listener
or process remains. It redirects service output to the existing Samsung log and
writes the prior helper PID file, then verifies process identity and loopback
port before emitting its marker.

```sh
sudo -u geocities bash -euo pipefail -s <<'GEO51_RESTORE_MANUAL'
set -euo pipefail
pattern='^/home/geocities/\.opencode/bin/opencode serve --service --hostname 127\.0\.0\.1 --port 49374$'
test -z "$(pgrep -u geocities -f "$pattern" || true)"
test -z "$(ss -H -ltn '( sport = :49374 )')"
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
new_pid=$!
echo "$new_pid" > /srv/geocities/work/opencode/service.pid
deadline=$((SECONDS + 30))
while [ "$SECONDS" -lt "$deadline" ]; do
  listeners=$(ss -H -ltn '( sport = :49374 )')
  if [ -n "$listeners" ]; then break; fi
  sleep 1
done
test "$(ps -ww -p "$new_pid" -o user= | tr -d ' ')" = "geocities"
test "$(ps -ww -p "$new_pid" -o args=)" = "/home/geocities/.opencode/bin/opencode serve --service --hostname 127.0.0.1 --port 49374"
listeners=$(ss -H -ltn '( sport = :49374 )')
test "$(printf '%s\n' "$listeners" | sed '/^$/d' | wc -l)" -eq 1
printf '%s\n' "$listeners" | grep -q '127\.0\.0\.1:49374'
echo "GEO51_MANUAL_RESTORED"
GEO51_RESTORE_MANUAL
```

## 5. Runtime-state metadata correction and minimal repair/activation block

The first Block 4 attempt failed because both the guard and the GEO49 preflight
required `xdg-state/opencode/service.json` before startup. OpenCode v2.7.0
creates that file while the service is running and removes it on clean
shutdown; the file was observed absent after graceful shutdown and present
again while a manual server was running (with pid/url matching the live
process). Config `service.json` and `opencode.db` remained present and are
still required. Both checks are corrected to allow absent runtime state
metadata and validate it fully (real path, regular non-symlink type, Samsung
device, geocities ownership, no group/other permissions) when present.

Updated reviewed file pins:

```text
82aa83ecefe873bee180d198cf42986d3129a965d07fb2f8f18899a8348bf092  geocities-opencode.service
5492e898ebd330b0b10d9bb3ad02ac0c16a6f9e64fa92351833380a598d8e1b7  geo51_service_guard.py
183f99eb76a78f41fdf3ab860354b833f4a34d60d22a335673aef39ac210b22f  geo49_preflight.py
0655e315ccdfcd6189cdce80284a925b4165eabe73cfec3b789f74893285dc87  geo49_mounts.py
```

The following minimal owner-executable block stages, hash-verifies and installs
the corrected guard/preflight and reviewed unit, validates the installed
`-I -P -B` layout, stops the verified legacy manual server if present, enables
and starts the unit, and validates the service. It is disruptive during the
switchover and requires explicit owner approval. It installs a bounded failure
fallback that attempts to restart the legacy manual server if systemd startup
validation fails, prioritising GeoCities availability. It never reads or
prints credentials, never modifies service state/database/attachments, and
does not touch Tailscale, encryption, fstab/crypttab, original storage,
Mainframe or Gate 2.

```sh
sudo bash -euo pipefail -s <<'GEO51_REPAIR_ACTIVATE'
set -euo pipefail
repo=/srv/geocities/work/GeoCities
stage=/root/geo51-repair-staging
pattern='^/home/geocities/\.opencode/bin/opencode serve --service --hostname 127\.0\.0\.1 --port 49374$'
test ! -L "$repo"
test -d "$repo"
test "$(findmnt -T /srv/geocities -no TARGET)" = "/srv/geocities"
test "$(findmnt -T /srv/geocities -no FSTYPE)" = "ext4"
if [ -e "$stage" ] || [ -L "$stage" ]; then
  test ! -L "$stage"
  test -d "$stage"
  test "$(stat -c '%U:%G:%a' "$stage")" = "root:root:700"
else
  install -d -o root -g root -m 0700 "$stage"
fi
install -o root -g root -m 0644 "$repo/deploy/geo51/geocities-opencode.service" "$stage/geocities-opencode.service"
install -o root -g root -m 0755 "$repo/deploy/geo51/geo51_service_guard.py" "$stage/geo51_service_guard.py"
install -o root -g root -m 0755 "$repo/geocities_rebuild/geo49/preflight.py" "$stage/geo49_preflight.py"
install -o root -g root -m 0755 "$repo/geocities_rebuild/geo49/mounts.py" "$stage/geo49_mounts.py"
chown -R root:root "$stage"
chmod -R go-w "$stage"
chmod 0700 "$stage"
cat > "$stage/SHA256SUMS" <<'EOF'
82aa83ecefe873bee180d198cf42986d3129a965d07fb2f8f18899a8348bf092  geocities-opencode.service
5492e898ebd330b0b10d9bb3ad02ac0c16a6f9e64fa92351833380a598d8e1b7  geo51_service_guard.py
183f99eb76a78f41fdf3ab860354b833f4a34d60d22a335673aef39ac210b22f  geo49_preflight.py
0655e315ccdfcd6189cdce80284a925b4165eabe73cfec3b789f74893285dc87  geo49_mounts.py
EOF
chown root:root "$stage/SHA256SUMS"
chmod 0600 "$stage/SHA256SUMS"
(cd "$stage" && sha256sum -c --strict SHA256SUMS)
/usr/bin/python3 -I -P -B -c 'compile(open("/root/geo51-repair-staging/geo51_service_guard.py", encoding="utf-8").read(), "geo51_service_guard.py", "exec")'
/usr/bin/python3 -I -P -B -c 'compile(open("/root/geo51-repair-staging/geo49_preflight.py", encoding="utf-8").read(), "geo49_preflight.py", "exec")'
test -d /usr/local/libexec/geocities
test -d /etc/geocities
test ! -L /usr/local/libexec/geocities
test ! -L /etc/geocities
test "$(stat -c '%U:%G:%a' /usr/local/libexec/geocities)" = "root:root:755"
test "$(stat -c '%U:%G:%a' /etc/geocities)" = "root:geocities:750"
for private in /etc/geocities/research-mounts.tsv /etc/geocities/storage-identity.json; do
  test -f "$private"
  test ! -L "$private"
  test "$(stat -c '%U:%G:%a' "$private")" = "root:geocities:640"
done
install -o root -g root -m 0755 "$stage/geo49_preflight.py" /usr/local/libexec/geocities/geo49_preflight.py
install -o root -g root -m 0755 "$stage/geo49_mounts.py" /usr/local/libexec/geocities/geo49_mounts.py
install -o root -g root -m 0755 "$stage/geo51_service_guard.py" /usr/local/libexec/geocities/geo51_service_guard.py
install -o root -g root -m 0644 "$stage/geocities-opencode.service" /etc/systemd/system/geocities-opencode.service
check_hash() {
  expected=$1
  path=$2
  actual=$(sha256sum "$path" | awk '{print $1}')
  test "$actual" = "$expected" || { echo "Hash mismatch: $path" >&2; exit 1; }
}
check_hash 82aa83ecefe873bee180d198cf42986d3129a965d07fb2f8f18899a8348bf092 /etc/systemd/system/geocities-opencode.service
check_hash 5492e898ebd330b0b10d9bb3ad02ac0c16a6f9e64fa92351833380a598d8e1b7 /usr/local/libexec/geocities/geo51_service_guard.py
check_hash 183f99eb76a78f41fdf3ab860354b833f4a34d60d22a335673aef39ac210b22f /usr/local/libexec/geocities/geo49_preflight.py
check_hash 0655e315ccdfcd6189cdce80284a925b4165eabe73cfec3b789f74893285dc87 /usr/local/libexec/geocities/geo49_mounts.py
preflight_json=$(sudo -u geocities env \
  HOME=/home/geocities \
  XDG_CONFIG_HOME=/srv/geocities/work/opencode/xdg-config \
  XDG_DATA_HOME=/srv/geocities/work/opencode/xdg-data \
  XDG_STATE_HOME=/srv/geocities/work/opencode/xdg-state \
  XDG_CACHE_HOME=/srv/geocities/work/opencode/xdg-cache \
  TMPDIR=/srv/geocities/work/tmp \
  OPENCODE_DB=/srv/geocities/work/opencode/xdg-data/opencode/opencode.db \
  /usr/bin/python3 -I -P -B /usr/local/libexec/geocities/geo49_preflight.py \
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
  --opencode-bin /home/geocities/.opencode/bin/opencode --json)
printf '%s' "$preflight_json" | /usr/bin/python3 -I -P -B -c \
  'import json,sys; d=json.load(sys.stdin); assert d["result"]=="PASS" and d["research_mode"]=="direct" and d["research_entries"]==32 and d["research_mounts"]==32 and d["research_dangling_symlinks_permitted"]==2 and d["srv_mount"]=="verified" and d["storage_identity"]=="verified" and d["access_matrix"]=="verified" and d["runtime_metadata"]=="verified"'
if ! verify_out=$(systemd-analyze verify --man=no \
    /etc/systemd/system/geocities-opencode.service /run/systemd/generator/srv-geocities.mount 2>&1); then
  printf '%s\n' "$verify_out" >&2
  exit 1
fi
if printf '%s\n' "$verify_out" | grep -q 'geocities-opencode.service'; then
  printf '%s\n' "$verify_out" >&2
  exit 1
fi
systemctl daemon-reload
systemctl --no-pager reset-failed geocities-opencode.service 2>/dev/null || true
systemctl enable geocities-opencode.service
if [ ! -L /etc/systemd/system/srv-geocities.mount.wants/geocities-opencode.service ]; then
  systemctl add-wants srv-geocities.mount geocities-opencode.service
fi
test -L /etc/systemd/system/srv-geocities.mount.wants/geocities-opencode.service
fallback() {
  rc=$?
  trap - EXIT
  if [ "$rc" -ne 0 ]; then
    echo "GEO51_REPAIR_ACTIVATION_FAILED; attempting manual availability fallback" >&2
    systemctl disable geocities-opencode.service >/dev/null 2>&1 || true
    systemctl stop geocities-opencode.service >/dev/null 2>&1 || true
    stop_deadline=$((SECONDS + 30))
    while systemctl --no-pager is-active --quiet geocities-opencode.service 2>/dev/null; do
      if [ "$SECONDS" -ge "$stop_deadline" ]; then break; fi
      sleep 1
    done
    systemctl --no-pager reset-failed geocities-opencode.service 2>/dev/null || true
    active_state=$(systemctl --no-pager show geocities-opencode.service -p ActiveState --value 2>/dev/null || true)
    unit_state=$(systemctl --no-pager show geocities-opencode.service -p UnitFileState --value 2>/dev/null || true)
    main_pid=$(systemctl --no-pager show geocities-opencode.service -p MainPID --value 2>/dev/null || true)
    if [ "$active_state" = "active" ] || [ "$unit_state" = "enabled" ] \
       || [ "${main_pid:-1}" != "0" ]; then
      echo "GEO51_MANUAL_FALLBACK_FAILED: systemd service not stopped/disabled" >&2
      exit "$rc"
    fi
    test ! -L /etc/systemd/system/srv-geocities.mount.wants/geocities-opencode.service
    if [ "$(findmnt -T /srv/geocities -no TARGET || true)" != "/srv/geocities" ] \
       || [ "$(findmnt -T /srv/geocities -no FSTYPE || true)" != "ext4" ]; then
      echo "GEO51_MANUAL_FALLBACK_FAILED: Samsung mount revalidation failed" >&2
      exit "$rc"
    fi
    mount_options=$(findmnt -T /srv/geocities -no OPTIONS || true)
    for required in rw nosuid nodev noexec; do
      case ",$mount_options," in
        *",$required,"*) ;;
        *) echo "GEO51_MANUAL_FALLBACK_FAILED: Samsung mount options mismatch" >&2
           exit "$rc" ;;
      esac
    done
    if [ -n "$(pgrep -u geocities -f "$pattern" || true)" ] \
       || [ -n "$(ss -H -ltn '( sport = :49374 )')" ]; then
      echo "GEO51_MANUAL_FALLBACK_FAILED: existing process or listener blocks fallback" >&2
      exit "$rc"
    fi
    sudo -u geocities env \
      HOME=/home/geocities \
      XDG_CONFIG_HOME=/srv/geocities/work/opencode/xdg-config \
      XDG_DATA_HOME=/srv/geocities/work/opencode/xdg-data \
      XDG_STATE_HOME=/srv/geocities/work/opencode/xdg-state \
      XDG_CACHE_HOME=/srv/geocities/work/opencode/xdg-cache \
      TMPDIR=/srv/geocities/work/tmp \
      OPENCODE_DB=/srv/geocities/work/opencode/xdg-data/opencode/opencode.db \
      bash -c 'cd /srv/geocities/work/GeoCities; nohup /home/geocities/.opencode/bin/opencode serve --service --hostname 127.0.0.1 --port 49374 >> /srv/geocities/work/opencode/service.log 2>&1 & echo $! > /srv/geocities/work/opencode/service.pid'
    fallback_deadline=$((SECONDS + 30))
    manual_ok=0
    manual_pid=""
    while [ "$SECONDS" -lt "$fallback_deadline" ]; do
      manual_pid=$(cat /srv/geocities/work/opencode/service.pid 2>/dev/null || true)
      manual_pids=$(pgrep -u geocities -f "$pattern" || true)
      manual_listeners=$(ss -H -ltn '( sport = :49374 )')
      if [ -n "$manual_pid" ] && [ "$manual_pids" = "$manual_pid" ] \
         && [ "$(ps -ww -p "$manual_pid" -o user= | tr -d ' ')" = "geocities" ] \
         && [ "$(ps -ww -p "$manual_pid" -o group= | tr -d ' ')" = "geocities" ] \
         && [ "$(ps -ww -p "$manual_pid" -o args=)" = "/home/geocities/.opencode/bin/opencode serve --service --hostname 127.0.0.1 --port 49374" ] \
         && [ "$(printf '%s\n' "$manual_listeners" | sed '/^$/d' | wc -l)" -eq 1 ] \
         && printf '%s\n' "$manual_listeners" | grep -q '127\.0\.0\.1:49374'; then
        manual_ok=1
        break
      fi
      sleep 1
    done
    active_state=$(systemctl --no-pager show geocities-opencode.service -p ActiveState --value 2>/dev/null || true)
    unit_state=$(systemctl --no-pager show geocities-opencode.service -p UnitFileState --value 2>/dev/null || true)
    if [ "$manual_ok" -eq 1 ] && [ "$active_state" != "active" ] \
       && [ "$unit_state" = "disabled" ] \
       && [ "$(pgrep -u geocities -f "$pattern" || true)" = "$manual_pid" ]; then
      echo "GEO51_MANUAL_FALLBACK_RESTORED pid=$manual_pid" >&2
    else
      echo "GEO51_MANUAL_FALLBACK_FAILED: manual identity/listener/duplicate verification failed" >&2
    fi
  fi
  exit "$rc"
}
trap fallback EXIT
mapfile -t legacy_pids < <(pgrep -u geocities -f "$pattern" || true)
if [ "${#legacy_pids[@]}" -gt 1 ]; then
  echo "Unexpected multiple legacy OpenCode processes" >&2
  exit 1
fi
if [ "${#legacy_pids[@]}" -eq 1 ]; then
  legacy_pid="${legacy_pids[0]}"
  test "$(ps -ww -p "$legacy_pid" -o user= | tr -d ' ')" = "geocities"
  test "$(ps -ww -p "$legacy_pid" -o args=)" = "/home/geocities/.opencode/bin/opencode serve --service --hostname 127.0.0.1 --port 49374"
  sudo -u geocities kill -TERM "$legacy_pid"
  deadline=$((SECONDS + 60))
  while [ -n "$(pgrep -u geocities -f "$pattern" || true)" ]; do
    if [ "$SECONDS" -ge "$deadline" ]; then
      echo "Legacy OpenCode process did not stop within 60s" >&2
      exit 1
    fi
    sleep 1
  done
fi
test -z "$(pgrep -u geocities -f "$pattern" || true)"
test -z "$(ss -H -ltn '( sport = :49374 )')"
systemctl start geocities-opencode.service
deadline=$((SECONDS + 30))
while [ "$SECONDS" -lt "$deadline" ]; do
  active=$(systemctl --no-pager is-active geocities-opencode.service || true)
  listeners=$(ss -H -ltn '( sport = :49374 )')
  if [ "$active" = "active" ] && [ -n "$listeners" ]; then break; fi
  sleep 1
done
test "$(systemctl --no-pager is-active srv-geocities.mount)" = "active"
test "$(systemctl --no-pager is-active geocities-opencode.service)" = "active"
main_pid=$(systemctl show -p MainPID --value geocities-opencode.service)
test "$main_pid" -gt 1
test "$(ps -ww -p "$main_pid" -o user= | tr -d ' ')" = "geocities"
test "$(ps -ww -p "$main_pid" -o group= | tr -d ' ')" = "geocities"
test "$(ps -ww -p "$main_pid" -o args=)" = "/home/geocities/.opencode/bin/opencode serve --service --hostname 127.0.0.1 --port 49374"
grep -q '/system.slice/geocities-opencode.service$' "/proc/$main_pid/cgroup"
listeners=$(ss -H -ltn '( sport = :49374 )')
test "$(printf '%s\n' "$listeners" | sed '/^$/d' | wc -l)" -eq 1
printf '%s\n' "$listeners" | grep -q '127\.0\.0\.1:49374'
mapfile -t service_pids < <(pgrep -u geocities -f "$pattern" || true)
test "${#service_pids[@]}" -eq 1
test "${service_pids[0]}" = "$main_pid"
journalctl -u geocities-opencode.service -b --no-pager | grep -F 'GEO51_SERVICE_GUARD_PASS' >/dev/null
journalctl -u geocities-opencode.service -b --no-pager | grep -F '"srv_mount": "verified"' >/dev/null
trap - EXIT
echo "GEO51_REPAIRED_AND_ACTIVATED"
GEO51_REPAIR_ACTIVATE
```

## 6. Review limitations and safety notes

- This is a proposed deployment; systemd activation, delayed-unlock behavior
  and controlled reboot have not been executed or claimed as verified.
- `WantedBy=srv-geocities.mount` relies on systemd propagating wants when the
  generated mount unit activates; the owner validation checks the symlink and
  delayed-unlock recovery uses explicit `systemctl start geocities-opencode.service`
  if needed. No fallback application-write path is permitted.
- The guard ignores unrelated OpenCode instances by uid and exact executable
  path (for example Mainframe's uid-1000/other-binary instances), checks only
  loopback/global listener state for port 49374, and fails closed if listener
  or process inspection is unavailable.
- Existing native `opencode service` CLI remains installed; operational policy
  forbids native start/stop/restart under systemd. The guard rejects an already
  running server or occupied port, but does not delete or rewrite native
  `service.json` state.
- Activation and validation commands never print environment dumps, service
  JSON, credentials or raw journal contents; journal checks use silent marker
  searches only.
- No credentials or private identifiers are in the proposal; private inventory
  and storage identity files must remain root-owned and non-public on the host.
- Gate 2 cleanup, encryption/fstab/crypttab changes, Tailscale changes,
  original-storage removal and Mainframe work are explicitly out of scope.
