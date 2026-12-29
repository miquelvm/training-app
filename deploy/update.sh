#!/usr/bin/env bash
# Updates Gradeually on the Pi. Run as root. Undo steps: docs/deployment.md
set -euo pipefail

APP=/opt/gradeually
COPIES=/var/lib/gradeually/pre-update
PYTHON="$APP/.venv/bin/python"

as_app() { runuser -u gradeually -- "$@"; }

# Everything is in a function so that bash reads it all before git replaces this file.
main() {
  [[ $EUID -eq 0 ]] || { echo "Run as root." >&2; exit 1; }
  cd "$APP"
  [[ -z "$(git status --porcelain)" ]] || { echo "Local changes in $APP. Stopped." >&2; exit 1; }
  trap 'echo "Update failed. Previous version: $previous. See docs/deployment.md to undo." >&2' ERR
  previous=$(git rev-parse --short HEAD)

  set -a
  # shellcheck disable=SC1091
  source /etc/gradeually.env
  set +a

  echo "Copying database"
  as_app mkdir -p "$COPIES"
  as_app "$PYTHON" - "$DATABASE_PATH" "$COPIES/$(date +%Y%m%d-%H%M%S)-$previous.sqlite3" <<'PY'
import sqlite3
import sys

source = sqlite3.connect(f"file:{sys.argv[1]}?mode=rw", uri=True)
target = sqlite3.connect(sys.argv[2])
source.backup(target)
target.close()
source.close()
PY
  find "$COPIES" -name '*.sqlite3' | sort -r | tail -n +6 | xargs -r rm --

  echo "Downloading"
  git pull --ff-only
  "$APP/.venv/bin/pip" install --quiet -r requirements.txt

  echo "Installing"
  systemctl stop gradeually
  as_app "$PYTHON" manage.py migrate --noinput
  as_app "$PYTHON" manage.py clearsessions
  "$PYTHON" manage.py collectstatic --noinput --clear
  systemctl start gradeually

  curl --fail --silent --show-error --output /dev/null \
    --retry 10 --retry-delay 2 --retry-connrefused http://localhost:8000/login/
  echo "Updated: $previous -> $(git rev-parse --short HEAD)"
}

main "$@"
exit
