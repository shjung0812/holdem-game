"""Exercise deployment ordering and rollback without a Docker daemon or server."""
import base64
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/deploy-server.sh'


class DockerDeployScriptTest(unittest.TestCase):
    def run_deploy(self, scenario):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / 'project'
            project.mkdir()
            (project / '.env').write_text('')
            mock_bin = root / 'bin'
            mock_bin.mkdir()
            log = root / 'calls'
            sudo = mock_bin / 'sudo'
            sudo.write_text('''#!/bin/bash
shift
printf '%s\\n' "$*" >> "$MOCK_LOG"
case "$*" in
  "docker info") exit 0 ;;
  "docker inspect "*) echo 'sha256:previous' ;;
  "docker pull "*) [[ "$SCENARIO" != pull_fail ]] ;;
  *" ps -q app") echo container-id ;;
  *" up -d --no-build --no-deps app")
    image_env=$(printf '%s\\n' "$@" | awk 'previous == "--env-file" {print; exit} {previous = $0}')
    cat "$image_env" >> "$MOCK_LOG"
    if [[ "$SCENARIO" == up_fail ]] && grep -q ghcr.io "$image_env"; then exit 1; fi ;;
  *) exit 1 ;;
esac
''')
            sudo.chmod(0o755)
            python = mock_bin / 'python3'
            python.write_text('''#!/bin/sh
if [ "$SCENARIO" = health_fail ] && [ ! -e "$MOCK_LOG.health" ]; then
  touch "$MOCK_LOG.health"
  exit 1
fi
exit 0
''')
            python.chmod(0o755)
            script = root / 'deploy.sh'
            script.write_text(SCRIPT.read_text().replace('/home/morgan/web/holdem-game', str(project)))
            env = dict(os.environ, PATH=f'{mock_bin}:{os.environ["PATH"]}', MOCK_LOG=str(log), SCENARIO=scenario)
            result = subprocess.run(['bash', str(script), 'a' * 40, base64.b64encode(b'services: {}').decode()],
                                    env=env, text=True, capture_output=True, check=False)
            return result, log.read_text().splitlines()

    def test_success_pulls_before_replacing_container(self):
        result, calls = self.run_deploy('success')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLess(next(i for i, call in enumerate(calls) if call.startswith('docker pull ')),
                        next(i for i, call in enumerate(calls) if ' up -d ' in call))

    def test_failed_pull_leaves_running_container_untouched(self):
        result, calls = self.run_deploy('pull_fail')
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(any(' up -d ' in call for call in calls))

    def test_failed_replacement_restores_previous_image(self):
        result, calls = self.run_deploy('up_fail')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('RIVER_IMAGE=sha256:previous', calls)

    def test_failed_health_check_restores_previous_image(self):
        result, calls = self.run_deploy('health_fail')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('RIVER_IMAGE=sha256:previous', calls)


if __name__ == '__main__':
    unittest.main()
