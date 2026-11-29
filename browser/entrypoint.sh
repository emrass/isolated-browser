#!/usr/bin/env bash
# Starts the virtual display, the VNC server on it, and the Camoufox Playwright
# server. If any of the three exits, the container exits and Docker restarts it.
set -euo pipefail

: "${VNC_PASSWORD:?missing}"
: "${CAMOUFOX_WS_PATH:?missing}"
: "${EGRESS_PROXY:?missing}"

export DISPLAY=:99

# The root filesystem is read-only; /tmp is a tmpfs.
mkdir -p /tmp/.X11-unix && chmod 1777 /tmp/.X11-unix
Xvfb :99 -screen 0 "${SCREEN:-1920x1080x24}" -nolisten tcp -ac 2>/dev/null &
for _ in $(seq 1 100); do
  [ -e /tmp/.X11-unix/X99 ] && break
  sleep 0.1
done

x11vnc -storepasswd "$VNC_PASSWORD" /tmp/vncpass >/dev/null 2>&1
x11vnc -display :99 -rfbport 5900 -rfbauth /tmp/vncpass \
  -forever -shared -noxdamage -quiet >/dev/null 2>&1 &

unset VNC_PASSWORD
python /app/server.py &

wait -n
echo "[entrypoint] a process exited; stopping container" >&2
exit 1
