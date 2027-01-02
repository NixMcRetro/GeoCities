# 📋 GEO49.1 Production Acceptance Checklist

1st January 2027. **Status: NOT ACCEPTED; production deployment on HOLD.**
Every checkbox must be evidenced by actual owner-approved deployment/validation;
synthetic or read-only results do not satisfy live items.

## A. Release Candidate and Operator Gate

- [ ] Approved release package `geo49-1.1.0` copied to root-controlled staging
      (`/root/geo49-staging/...`, root-owned, not group/world writable).
- [ ] `sha256sum -c MANIFEST.sha256` passes in staged package.
- [ ] `sha256sum MANIFEST.sha256` matches owner-reviewed published
      `deploy/geo49/release/geo49-1.1.0.sha256`.
- [ ] Owner approval recorded for maintenance window; current work checkpointed.
- [ ] Console/root independent recovery path available; no reliance on OpenCode
      being available for recovery.
- [ ] Private 32-entry inventory staged root-owned `0600` and checksum compared
      with owner's private record.
- [ ] Approved Samsung filesystem UUID confirmed by owner and passed to install
      without publishing it.

## B. Dry-Run and Privileged Installation

- [ ] Package/root-control/expected-manifest validation succeeds.
- [ ] Dry-run reports `DRY_RUN`, release package kind, live storage identity
      match, valid scripts/unit syntax, no live changes.
- [ ] Production install returns `PASS`, `production: true`, backup ID.
- [ ] Installation does not start or restart OpenCode (current manual session
      untouched unless separate controlled cutover performed).
- [ ] Unit syntax verification (`systemd-analyze verify` on staged units) passed;
      recorded logs show no GEO49 unit errors.
- [ ] Unit failure tests in live environment (missing/wrong storage, mount loss,
      nested/unexpected mount, symlink/ownership unsafe path) documented; service
      fails closed with no writes to underlying Ubuntu system SSD.
- [ ] Existing manually established research mounts remain mounted and are not
      unmounted by GEO49 stop/rollback.

## C. Storage Identity and Mounts

- [ ] `/srv/geocities` mounted ext4 with `rw,nosuid,nodev,noexec`; approved UUID
      device major/minor and root device match storage identity.
- [ ] `BindsTo=srv-geocities.mount`/`RequiresMountsFor=/srv/geocities` active;
      mount loss after startup stops OpenCode (tested as far as safe/approved).
- [ ] Managed research mount unit creates/verifies mounts; owned state separates
      manual mounts; partial rollback retry safe.
- [ ] Access matrix verified: `sources` read/traverse no write, `work`
      read/write/traverse, `preservation` denied to geocities.
- [ ] Direct-source mode (if used) recursive read-only/no-write, safe internal
      symlink, no escaping/broken/special entries validated.
- [ ] No fallback writes on Ubuntu system SSD under any missing/misconfigured
      storage path.

## D. OpenCode Recovery, Credentials and Continuation

- [ ] Controlled cutover performed only after saving/checkpointing active work and
      queued operations; no destructive/externally billed/externally mutating/
      non-idempotent operation blindly replayed.
- [ ] Managed service starts as unprivileged `geocities` with exact
      `serve --service --hostname 127.0.0.1 --port 49374`, preserved home/config/
      data/state paths; no second server/database conflict.
- [ ] Existing sessions and queued work validated after restart; upstream
      automatic recovery behaviour documented (at-least-once provider/tool
      effects acknowledged; not treated as exactly-once).
- [ ] Authentication persists across systemd restart/reboot via existing service
      config or owner-provided root-only env file; no secrets printed/committed;
      private Tailscale HTTPS Desktop connection validated.
- [ ] Isolated OpenCode v2.7.0 interruption harness run approved and recorded
      (graceful SIGTERM and SIGKILL session persistence); synthetic fake result
      alone does not satisfy this live item.

## E. Rollback and Reboot

- [ ] Rollback tested against real systemd: stop/disable verification, backup
      validation refusal, pre-existing active/enablement restoration, manual
      OpenCode recovery if needed.
- [ ] Controlled reboot performed with owner consent and console access.
- [ ] Cold-boot verification: LUKS/Samsung unmount/remount auto, 32 research
      mounts restored read-only, preflight PASS, port 49374, sessions/auth,
      no fallback directories.
- [ ] Mainframe guest/VM and intentionally held components verified independently;
      no Mainframe modification caused by GEO49.
- [ ] Reboot persistence declared PASS only from actual post-reboot results, not
      from process startup alone.

## F. Preservation, Migration and Cleanup

- [x] Independent off-N100 backups confirmed present by the owner on 2nd January
      2027; further backup auditing, checksum verification and backup creation
      waived for Gate 2 (backup requirement satisfied). No deletion performed.
- [ ] Staged migration dry-run/inventory and copy verification (SHA-256 content,
      metadata, ACL/xattrs, hardlinks, nanosecond timestamps) demonstrated on
      bounded subset; source unchanged; no `--delete`.
- [ ] Canonical `/srv/geocities` layout validated; preservation owner-only.
- [ ] OpenCode state relocation pilot (if performed) validated isolated with
      rollback copy; no split-brain database.
- [x] Exact cleanup inventory reviewed and separately owner-approved; owner
      executed the hardened cleanup and accepted Gate 2 PASS on 2nd January 2027
      (aggregate reclaim approximately 25.75 GiB on Ubuntu SSD; root-only
      receipts retained).
- [ ] Migration/cleanup completion does not declare full project completion;
      research-first reconstruction and future capacity remain separate.

## Sign-Off

- Owner: __________________  Date/time (AEDT): __________________
- Approved deployment scope: __________________________________________
- Rollback backup ID / evidence run IDs: _______________________________
- Exceptions/conditions: ______________________________________________
