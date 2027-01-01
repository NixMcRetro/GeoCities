# GEO49 deployment package

Unprivileged implementation package for persistent GeoCities research mounts,
native OpenCode service startup, non-destructive migration and independent backup
verification. See [docs/GEO49-RECOVERY-AND-MIGRATION.md](../../docs/GEO49-RECOVERY-AND-MIGRATION.md)
for the controlling plan, exact runbooks, validation results, assumptions and
privileged approval gate.

- `systemd/geocities-research-mounts.service.in` — root oneshot mount manager
- `systemd/geocities-opencode.service.in` — unprivileged OpenCode service
- `install.py` — owner-operated single install/rollback command
- `migrate.py` — manifest/verify/staged-copy/backup precheck CLI

No live installation is authorised by this directory; run only after explicit
owner approval. Do not commit private inventories, secrets or historical data.
