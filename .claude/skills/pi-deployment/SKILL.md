---
name: pi-deployment
description: Installing, updating, backing up and troubleshooting Gradeually on DietPi. Use when changing deploy files, settings or anything that runs on the Pi.
---

# Raspberry Pi deployment

**Covers:** systemd, settings, updates, backup, Tailscale, DietPi.
**Read:** `docs/deployment.md`, and Security and Settings in `docs/architecture.md`.

## Workflow
1. Make changes in `deploy/` or settings, never only on the Pi.
2. Scripts use `set -euo pipefail`, quote variables, and are safe to run twice.
3. Any command that touches the live database is preceded by a copy.
4. Say how to undo the change.
5. Update `docs/deployment.md`, then run its Pi checks.

## Watch for
- Copying `db.sqlite3` while the app runs. Use SQLite's backup function.
- Packages without a ready-made `aarch64` build.
- Real addresses, hostnames or secrets in the repository.
- Anything that exposes the app to the internet.

Ask before running commands on the Pi itself.
