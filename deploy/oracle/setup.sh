#!/bin/sh
# One-command setup for Sohogi on a fresh Oracle Cloud Ubuntu server (Ampere A1 / ARM or x86).
# Usage:  curl -fsSL https://raw.githubusercontent.com/ketu98/sohogi/main/deploy/oracle/setup.sh | sudo sh -s -- sohogi.indiainnumbers.org
set -eu
export DEBIAN_FRONTEND=noninteractive

DOMAIN="${1:-}"
REPO_DIR=/opt/sohogi

if [ "$(id -u)" -ne 0 ]; then echo "Run this with sudo."; exit 1; fi

echo "==> Adding 4 GB of swap (keeps the build from running out of memory)"
if ! swapon --show | grep -q /swapfile; then
  fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "==> Installing Docker and git"
apt-get update -qq
apt-get install -y -qq git curl ca-certificates iptables-persistent >/dev/null
command -v docker >/dev/null || curl -fsSL https://get.docker.com | sh

echo "==> Opening ports 80 and 443 in the server's own firewall"
for port in 80 443; do
  iptables -C INPUT -p tcp --dport "$port" -j ACCEPT 2>/dev/null || iptables -I INPUT 5 -p tcp --dport "$port" -j ACCEPT
done
netfilter-persistent save >/dev/null 2>&1 || true

echo "==> Getting the Sohogi code"
if [ -d "$REPO_DIR/.git" ]; then git -C "$REPO_DIR" pull --ff-only; else git clone https://github.com/ketu98/sohogi "$REPO_DIR"; fi

cd "$REPO_DIR/deploy/oracle"
if [ ! -f .env ]; then
  cp env.example .env
  sed -i "s|^SOHOGI_DOMAIN=.*|SOHOGI_DOMAIN=${DOMAIN:-:80}|" .env
fi

echo "==> Building and starting (first time takes 15-30 minutes: it downloads the 2.5 GB AI model)"
docker compose up -d --build

IP="$(curl -fsS https://api.ipify.org || echo YOUR_SERVER_IP)"
echo
echo "Done."
if [ -n "$DOMAIN" ]; then echo "Sohogi: https://$DOMAIN  (once its DNS record points to $IP)"; else echo "Sohogi: http://$IP"; fi
echo "Update later with:  sudo sh $REPO_DIR/deploy/oracle/update.sh"
