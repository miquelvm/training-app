# Deployment

Raspberry Pi 3B+, 1 GB RAM, 64 GB microSD, DietPi 64-bit (`aarch64`), Python 3.13.

Files in `deploy/` are created in roadmap step 1. Until then this describes the intended setup.

## Layout on the Pi

| Path | Contents |
|---|---|
| `/opt/gradeually/` | Git checkout and `.venv` |
| `/var/lib/gradeually/db.sqlite3` | Database |
| `/var/lib/gradeually/pre-update/` | Last 5 copies made before updates |
| `/etc/gradeually.env` | Settings, readable only by root and the service |

The service runs as its own `gradeually` user without a login shell. That user can write only to `/var/lib/gradeually`.

## Service

systemd runs Gunicorn: two workers, port 8000, all interfaces, restart on failure, logs to the journal. No nginx or Docker.

- Status: `systemctl status gradeually`
- Logs: `journalctl -u gradeually -n 100`

DietPi may keep logs only in memory, so they can disappear after a reboot.

## First installation

1. Install `git` and `python3-venv`.
2. Create the user and folders, then clone the repository into `/opt/gradeually`.
3. Create `.venv` and install `requirements.txt`.
4. Copy `deploy/env.example` to `/etc/gradeually.env`. Set a new secret key, time zone and allowed hosts.
5. Run `migrate`, `collectstatic` and `createsuperuser`.
6. Enable and start the service.
7. Open it from another device, then reboot and check again.

`ALLOWED_HOSTS` needs the Pi's home network address or name and its Tailscale address or name. Give the Pi a fixed address in the router. These values stay out of the repository.

## Remote access

Install Tailscale on the Pi and phone with the same account. Use the Pi's Tailscale name with port 8000; it also works at home while Tailscale is on. **Do not forward router ports or enable Tailscale Funnel.**

Consider disabling key expiry for the Pi in Tailscale, so access does not stop unexpectedly.

## Updates

`deploy/update.sh` does the following and stops at the first error:

1. Refuse to run with local changes
2. Copy the database with SQLite's backup function; keep the last 5
3. `git pull --ff-only`
4. Install `requirements.txt`
5. Stop the service, `migrate`, `collectstatic`, start the service
6. Request the login page and report success or failure

**Undo an update:** stop the service, check out the previous commit, reinstall requirements, restore the matching database copy, then start the service. Anything logged since the update is lost.

## Backup and restore

- **Download my data** creates a consistent copy with SQLite's backup function. Copying the live file directly can lose recent changes.
- The file contains all training data and the hashed password. Keep it private.
- Chrome may warn about the download because the app uses HTTP.
- Copies on the Pi do not protect against a failed microSD. Only downloads do.

**Restore:**
1. Stop the service.
2. Move the current `db.sqlite3` and any `-wal` and `-shm` files aside.
3. Put the downloaded file in place, owned by `gradeually`.
4. Run `migrate`, then start the service.

## Pi checks

After each roadmap step:
- [ ] Pages meet the [performance budgets](architecture.md#performance-budgets)
- [ ] `free -h` shows memory to spare and no steady swapping
- [ ] The service returns after a reboot
- [ ] It opens on the phone at home, and with Wi-Fi off through Tailscale
