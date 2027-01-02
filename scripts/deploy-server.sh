#!/usr/bin/env bash
set -euo pipefail

commit=${1:?A tested commit is required}
compose_base64=${2:?Compose configuration is required}
[[ "$commit" =~ ^[0-9a-f]{40}$ ]] || { echo 'Invalid commit.' >&2; exit 1; }
project_dir=/home/morgan/web/holdem-game
cd "$project_dir"
test -f .env || { echo 'Server .env is missing.' >&2; exit 1; }
sudo -n docker info >/dev/null || { echo 'Docker is unavailable or passwordless Docker access is missing.' >&2; exit 1; }

# Keep the temporary file beside .env so Compose resolves relative paths normally.
compose_file=$(mktemp "$project_dir/.compose-deploy.XXXXXX.yaml")
image_env=$(mktemp "$project_dir/.compose-image.XXXXXX.env")
trap 'rm -f "$compose_file" "$image_env"' EXIT
printf '%s' "$compose_base64" | base64 -d > "$compose_file"
compose() {
  printf 'RIVER_IMAGE=%s\n' "$1" > "$image_env"
  sudo -n docker compose --project-directory "$project_dir" --env-file "$image_env" -f "$compose_file" "${@:2}"
}

image="ghcr.io/shjung0812/holdem-game:$commit"
previous_container=$(compose "$image" ps -q app)
[[ -n "$previous_container" ]] || { echo 'No existing app container found; refusing to deploy without a rollback target.' >&2; exit 1; }
previous_image=$(sudo -n docker inspect --format '{{.Image}}' "$previous_container")
[[ -n "$previous_image" ]] || { echo 'Could not determine the previous image.' >&2; exit 1; }

# Pull before replacing the running container. The server must already be logged in to GHCR.
sudo -n docker pull "$image"

healthy() {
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
}

if compose "$image" up -d --no-build --no-deps app && healthy; then
  echo "Deployed $image"
else
  echo 'Deployment failed; restoring the previous image.' >&2
  if compose "$previous_image" up -d --no-build --no-deps app && healthy; then
    echo 'Previous image restored.' >&2
  else
    echo 'Rollback failed; inspect the server container and logs.' >&2
  fi
  exit 1
fi
