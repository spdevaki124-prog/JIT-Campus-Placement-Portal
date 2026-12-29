#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PORTAL_LOCAL=1
.venv/bin/flask db upgrade
exec .venv/bin/gunicorn --bind 127.0.0.1:8080 app:app
