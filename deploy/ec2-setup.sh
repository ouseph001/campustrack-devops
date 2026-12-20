#!/usr/bin/env bash
# One-time setup for a fresh Ubuntu 24.04 EC2 instance.
# Run on the server:  bash ec2-setup.sh
set -euo pipefail

echo "==> Installing Docker and Docker Compose"
sudo apt-get update -y
sudo apt-get install -y docker.io docker-compose-v2 curl
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"

echo "==> Preparing ~/campustrack"
mkdir -p "$HOME/campustrack"

if [ -f "$HOME/campustrack/.env" ]; then
  echo "~/campustrack/.env already exists, leaving it unchanged."
else
  read -rp "Public port for the app [80]: " PORT_IN
  PORT_IN=${PORT_IN:-80}
  while true; do
    read -rsp "Choose the login password for the website (8+ letters/numbers/_/-): " PW; echo
    [[ "$PW" =~ ^[A-Za-z0-9_-]{8,}$ ]] && break
    echo "Use at least 8 characters: letters, numbers, _ or - only."
  done
  cat > "$HOME/campustrack/.env" <<ENVEOF
PORT=5000
FRONTEND_PORT=${PORT_IN}
DEMO_EMAIL=ouseph@example.com
DEMO_PASSWORD=${PW}
ENVEOF
  chmod 600 "$HOME/campustrack/.env"
  echo "Created ~/campustrack/.env (kept only on this server)."
fi

echo
echo "Done. Log out and log back in so the docker group applies, then check:"
echo "  docker --version && docker compose version"
