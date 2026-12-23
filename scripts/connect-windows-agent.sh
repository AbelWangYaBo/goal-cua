#!/usr/bin/env bash
set -euo pipefail

PAIRING_JSON="${1:?usage: connect-windows-agent.sh <pairing.json> <agent-cert.pem>}"
CERT_PATH="${2:?usage: connect-windows-agent.sh <pairing.json> <agent-cert.pem>}"

URL="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8-sig"))["url"])' "$PAIRING_JSON")"
TOKEN="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8-sig"))["token"])' "$PAIRING_JSON")"

export GOALCUA_WINDOWS_URL="$URL"
export GOALCUA_WINDOWS_TOKEN="$TOKEN"
export GOALCUA_WINDOWS_CA="$CERT_PATH"

uv run python - <<'PY'
import os
from goalcua.remote import RemoteWindowsDriver

driver = RemoteWindowsDriver(
    os.environ["GOALCUA_WINDOWS_URL"],
    token=os.environ["GOALCUA_WINDOWS_TOKEN"],
    ca_file=os.environ["GOALCUA_WINDOWS_CA"],
)
try:
    observation = driver.observe()
    print(f"active_app={observation.active_app}")
    print(f"elements={len(observation.elements)}")
    print(f"observation_id={observation.observation_id}")
finally:
    driver.close()
PY
