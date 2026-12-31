#!/usr/bin/env bash
set -euo pipefail

commit=${1:?A tested commit is required}
[[ "$commit" =~ ^[0-9a-f]{40}$ ]] || { echo 'Invalid commit.' >&2; exit 1; }
cd /home/morgan/web/holdem-game
export PATH="/home/morgan/.local/bin:/usr/local/bin:/usr/bin:/bin"
export GIT_TERMINAL_PROMPT=0

[[ "$(git branch --show-current)" == main ]] || { echo 'Server branch is not main.' >&2; exit 1; }
[[ -z "$(git status --porcelain)" ]] || { echo 'Server has uncommitted changes.' >&2; exit 1; }
sudo -n /usr/bin/systemctl is-active --quiet river.service || { echo 'Service is not active or passwordless sudo is unavailable.' >&2; exit 1; }
git fetch origin main
[[ "$(git rev-parse FETCH_HEAD)" == "$commit" ]] || { echo 'main changed since this run started; run the workflow again.' >&2; exit 1; }
git merge --ff-only "$commit"
npm ci
uv sync --locked
npm run build
sudo -n /usr/bin/systemctl restart river.service
sudo -n /usr/bin/systemctl is-active --quiet river.service

python3 - <<'PY'
import time
from urllib.request import urlopen

for attempt in range(15):
    try:
        with urlopen('http://127.0.0.1:5000/api/health', timeout=2) as response:
            if response.status == 200:
                print('Application responded to health check.')
                break
    except OSError:
        pass
    time.sleep(2)
else:
    raise SystemExit('Application did not respond to health check.')
PY
