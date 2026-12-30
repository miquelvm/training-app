# Deployment

Raspberry Pi 3B+, 1 GB RAM, 64 GB microSD, DietPi 64-bit (`aarch64`), Python 3.13.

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

Run as root on the Pi.

**1. Get the app**

```
apt update && apt install -y git python3-venv curl
useradd --system --home-dir /var/lib/gradeually --create-home --shell /usr/sbin/nologin gradeually
chmod 750 /var/lib/gradeually
git clone https://github.com/miquelvm/training-app.git /opt/gradeually
cd /opt/gradeually
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

**2. Settings**

```
install -m 640 -g gradeually deploy/env.example /etc/gradeually.env
python3 -c 'import secrets; print(secrets.token_urlsafe(50))'
nano /etc/gradeually.env
```

Fill in the secret key, allowed hosts and time zone.

**3. Database and account**

```
set -a; source /etc/gradeually.env; set +a
.venv/bin/python manage.py collectstatic --noinput
runuser -u gradeually -- .venv/bin/python manage.py migrate
runuser -u gradeually -- .venv/bin/python manage.py createsuperuser
```

**4. Service**

```
cp deploy/gradeually.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now gradeually
systemctl status gradeually
```

Open it from another device, then reboot and check again.

If `deploy/gradeually.service` changes later, repeat step 4 and restart the service.

`ALLOWED_HOSTS` needs `localhost`, which the update script uses, and the Pi's home network address or name and its Tailscale address or name. Give the Pi a fixed address in the router. These values stay out of the repository.

## Remote access

Install Tailscale on the Pi and phone with the same account. Use the Pi's Tailscale name with port 8000; it also works at home while Tailscale is on. **Do not forward router ports or enable Tailscale Funnel.**

Consider disabling key expiry for the Pi in Tailscale, so access does not stop unexpectedly.

## Updates

Run `/opt/gradeually/deploy/update.sh` as root. It stops at the first error:

1. Refuse to run with local changes
2. Copy the database with SQLite's backup function; keep the last 5
3. `git pull --ff-only`
4. Install `requirements.txt`
5. Stop the service, `migrate`, remove expired sign-ins, `collectstatic`, start the service
6. Request the login page and report success or failure

**Undo an update:** stop the service, check out the previous commit, reinstall requirements, restore the matching database copy (its name ends with the commit it came from), then start the service. Anything logged since the update is lost.

## Backup and restore

- **Download my data** creates a consistent copy with SQLite's backup function. Copying the live file directly can lose recent changes.
- The file contains all training data and the hashed password, but no sign-ins. Keep it private.
- Chrome may warn about the download because the app uses HTTP.
- Copies on the Pi do not protect against a failed microSD. Only downloads do.

**Restore:** copy the file to the Pi, for example with `scp`. Then run as root, with the real file name:

```
systemctl stop gradeually
cd /var/lib/gradeually && mkdir before-restore && mv db.sqlite3* before-restore/ &&
  install -o gradeually -g gradeually -m 640 /root/gradeually-YYYY-MM-DD.sqlite3 db.sqlite3
cd /opt/gradeually
set -a; source /etc/gradeually.env; set +a
runuser -u gradeually -- .venv/bin/python manage.py migrate
systemctl start gradeually
```

If `before-restore` already exists, nothing is replaced: rename it and start again.

Log in again and check the latest session. Then delete the copy in `/root` and, once everything is right, `before-restore`.

To go back, stop the service, delete the restored `db.sqlite3*` files, move the files from `before-restore` back, and start it.

## Pi checks

After each roadmap step:
- [ ] Pages meet the [performance budgets](architecture.md#performance-budgets)
- [ ] `free -h` shows memory to spare and no steady swapping
- [ ] The service returns after a reboot
- [ ] It opens on the phone at home, and with Wi-Fi off through Tailscale
