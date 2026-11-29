#!/bin/bash
# Writes the allowlist rule for EGRESS_MODE, then hands over to the base image's
# entrypoint (which tails the logs and starts squid).
set -euo pipefail

case "${EGRESS_MODE:-observe}" in
  observe)
    echo "http_access allow clients" > /etc/squid/mode.conf
    echo "[egress] observe mode: any public destination, all requests logged" >&2
    ;;
  enforce)
    echo "http_access allow clients allowed_domains" > /etc/squid/mode.conf
    domains=$(grep -cvE '^\s*(#|$)' /etc/squid/allowed_domains.txt || true)
    echo "[egress] enforce mode: $domains allowlisted domain entries" >&2
    ;;
  *)
    echo "[egress] EGRESS_MODE must be observe or enforce, got '${EGRESS_MODE}'" >&2
    exit 1
    ;;
esac

exec entrypoint.sh "$@"
