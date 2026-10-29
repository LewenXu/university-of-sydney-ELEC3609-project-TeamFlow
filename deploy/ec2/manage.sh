#!/bin/sh
# Run with sudo. This root-owned configuration must contain trusted assignments.
set -eu
if [ "$(id -u)" -ne 0 ]; then
    echo "Run with sudo to load /etc/teamflow/teamflow.env." >&2
    exit 1
fi
umask 0077
set -a
. /etc/teamflow/teamflow.env
set +a
export PYTHONDONTWRITEBYTECODE=1
cd /srv/teamflow/backend
exec runuser -u teamflow -g www-data -- /srv/teamflow/.venv/bin/python manage.py "$@"
