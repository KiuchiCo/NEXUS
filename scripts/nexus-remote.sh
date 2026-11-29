#!/bin/bash
# Makes NEXUS reachable from your own devices (iPhone, iPad, other computers), and only from them, through Tailscale:
# a private, encrypted network between devices signed in to your Tailscale account. NEXUS stays bound to 127.0.0.1;
# Tailscale's "serve" adds HTTPS with a real certificate at https://<this-mac>.<your-tailnet>.ts.net.
# Never use "tailscale funnel" for NEXUS: that would publish it to the whole internet.
#   scripts/nexus-remote.sh          turn remote access on (stays on across reboots)
#   scripts/nexus-remote.sh off      turn it off
#   scripts/nexus-remote.sh status   show the address
set -euo pipefail
TS="$(command -v tailscale || true)"
[ -z "$TS" ] && [ -x /Applications/Tailscale.app/Contents/MacOS/Tailscale ] && TS=/Applications/Tailscale.app/Contents/MacOS/Tailscale
if [ -z "$TS" ]; then
  echo "Tailscale is not installed. Install it from https://tailscale.com/download/mac (or the Mac App Store),"
  echo "open it, sign in, then run this script again."; exit 1
fi
if ! "$TS" status >/dev/null 2>&1; then
  echo "Tailscale is installed but not connected. Open it from the menu bar and sign in, then run this again."; exit 1
fi
case "${1:-on}" in
  off) "$TS" serve --https=443 off; echo "Remote access is off. NEXUS is only reachable on this Mac."; exit 0 ;;
  status) "$TS" serve status; exit 0 ;;
esac
curl -fsS http://127.0.0.1:8000/api/health >/dev/null || { echo "NEXUS is not running on this Mac (port 8000). Start it first."; exit 1; }
"$TS" serve --bg --https=443 http://127.0.0.1:8000
NAME="$("$TS" status --json | /usr/bin/python3 -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))')"
echo
echo "NEXUS is available to your Tailscale devices at:  https://$NAME"
echo "On your iPhone: install Tailscale, sign in with the same account, then open that address in Safari."
