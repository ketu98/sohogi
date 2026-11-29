#!/bin/sh
# Pull the latest Sohogi from GitHub and restart it.
set -eu
cd /opt/sohogi && git pull --ff-only
cd deploy/oracle && docker compose up -d --build && docker image prune -f >/dev/null
echo "Sohogi updated."
