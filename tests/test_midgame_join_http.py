"""Exercise mid-game joining over HTTP with an isolated in-memory server."""
import json
import os
import re
import socket
import subprocess
import sys
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
SERVER = r'''
import os
import uvicorn
from fastapi import Request
from backend.api.auth import current_user
from backend.main import app
from backend.services import game

async def test_user(request: Request):
    name = request.headers['x-test-user']
    return {'id': name, 'nickname': name}

app.dependency_overrides[current_user] = test_user
game.schedule_chat = lambda *args, **kwargs: None
game.DEAL_SECONDS = 0
game.TURN_TRANSITION_SECONDS = 0
uvicorn.run(app, host='127.0.0.1', port=int(os.environ['RIVER_TEST_PORT']), log_level='error')
'''


class MidgameJoinHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            cls.port = sock.getsockname()[1]
        env = os.environ.copy()
        env.update(RIVER_TEST_PORT=str(cls.port), RIVER_HISTORY_ENABLED='')
        cls.server = subprocess.Popen([sys.executable, '-c', SERVER], cwd=ROOT, env=env,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.base = f'http://127.0.0.1:{cls.port}'
        for _ in range(100):
            try:
                with urlopen(cls.base + '/api/health', timeout=.2):
                    return
            except (HTTPError, URLError, TimeoutError):
                if cls.server.poll() is not None:
                    break
                time.sleep(.05)
        cls.server.terminate()
        cls.server.wait(timeout=5)
        raise RuntimeError('테스트 HTTP 서버를 시작하지 못했습니다.')

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate()
        cls.server.wait(timeout=5)

    def request(self, path, user, body=None):
        headers = {'x-test-user': user, 'x-river-request': '1'}
        data = None
        if body is not None:
            headers['content-type'] = 'application/json'
            data = json.dumps(body).encode()
        req = Request(self.base + path, data=data, headers=headers)
        try:
            with urlopen(req, timeout=3) as response:
                return response.status, json.load(response)
        except HTTPError as error:
            return error.code, json.load(error)

    def state(self, session, user):
        status, result = self.request('/api/state?' + urlencode(session), user)
        self.assertEqual(status, 200, result)
        return result

    def test_configured_sponsor_asset_is_served_by_the_production_app(self):
        dist = ROOT / 'dist'
        config_path = ROOT / 'src/config/tableSponsor.js'
        if not (dist / 'index.html').exists():
            self.skipTest('프런트엔드 빌드가 없습니다. npm run build를 먼저 실행하세요.')
        config = config_path.read_text(encoding='utf-8')
        if re.search(r'tableSponsor\s*=\s*null\s*;', config):
            self.skipTest('스폰서 표시가 비활성화되어 있습니다.')
        logo = re.search(r"import\s+\w+\s+from\s+['\"]([^'\"]+\.(?:png|jpe?g|webp|svg))['\"]", config, re.I)
        if not logo:
            self.skipTest('설정에 가져온 스폰서 이미지가 없습니다.')
        original = (config_path.parent / logo.group(1)).resolve()
        self.assertTrue(original.is_file())
        html = (dist / 'index.html').read_text(encoding='utf-8')
        bundle = re.search(r'src="(/assets/index-[^" ]+\.js)"', html)
        self.assertIsNotNone(bundle)
        script = (dist / bundle.group(1).lstrip('/')).read_text(encoding='utf-8')
        assets = list((dist / 'assets').glob(f'{original.stem}-*{original.suffix}'))
        if not assets and original.stat().st_size < 4096:
            self.assertIn('data:image/', script)
            return
        self.assertEqual(len(assets), 1)
        url = '/assets/' + assets[0].name
        self.assertIn(url, script)
        with urlopen(self.base + url, timeout=3) as response:
            self.assertEqual(response.status, 200)
            self.assertTrue(response.headers['Content-Type'].startswith('image/'))
            self.assertEqual(response.read(), original.read_bytes())

    def test_probability_setting_is_shared_with_invited_player(self):
        status, host = self.request('/api/create', 'guide-host', {'name': 'host', 'ai': False, 'showHandProbabilities': True})
        self.assertEqual(status, 200)
        host_state = self.state(host, 'guide-host')
        self.assertTrue(host_state['showHandProbabilities'])
        status, guest = self.request('/api/games/join-invitation', 'guide-guest', {'gameId': host_state['gameId']})
        self.assertEqual(status, 200)
        self.assertTrue(self.state(guest, 'guide-guest')['showHandProbabilities'])
        status, _ = self.request('/api/create', 'invalid-guide', {'name': 'host', 'showHandProbabilities': 'true'})
        self.assertEqual(status, 422)

    def test_invitation_waits_until_next_hand_over_http(self):
        status, host = self.request('/api/create', 'host', {'name': 'host', 'ai': False})
        self.assertEqual(status, 200)
        status, other = self.request('/api/join', 'other', {'name': 'other', 'code': host['code']})
        self.assertEqual(status, 200)
        status, _ = self.request('/api/action', 'host', {**host, 'action': 'start', 'handNumber': 0})
        self.assertEqual(status, 200)
        before = self.state(host, 'host')
        status, guest = self.request('/api/games/join-invitation', 'guest', {'gameId': before['gameId']})
        self.assertEqual(status, 200)
        waiting = self.state(guest, 'guest')
        me = next(p for p in waiting['players'] if p['id'] == guest['id'])
        self.assertTrue(me['waitingNextHand'])
        self.assertEqual((me['chips'], me['holeCards']), (1000, []))
        self.assertEqual(waiting['pot'], before['pot'])
        self.assertEqual(self.state(host, 'host')['turnPlayerId'], before['turnPlayerId'])
        status, _ = self.request('/api/action', 'guest', {**guest, 'action': 'fold', 'handNumber': 1})
        self.assertEqual(status, 400)
        current = 'host' if before['turnPlayerId'] == host['id'] else 'other'
        current_session = host if current == 'host' else other
        status, _ = self.request('/api/action', current, {**current_session, 'action': 'fold', 'handNumber': 1})
        self.assertEqual(status, 200)
        after = self.state(guest, 'guest')
        self.assertEqual(after['phase'], 'showdown')
        self.assertFalse(next(p for p in after['result']['players'] if p['id'] == guest['id'])['played'])
        status, _ = self.request('/api/action', 'host', {**host, 'action': 'start', 'handNumber': 1})
        self.assertEqual(status, 200)
        active = self.state(guest, 'guest')
        me = next(p for p in active['players'] if p['id'] == guest['id'])
        self.assertFalse(me['waitingNextHand'])
        self.assertEqual(len(me['holeCards']), 2)

    def test_call_after_reraise_with_waiting_invitee(self):
        _, host = self.request('/api/create', 'raise-host', {'name': 'host', 'ai': False})
        _, other = self.request('/api/join', 'raise-other', {'name': 'other', 'code': host['code']})
        status, _ = self.request('/api/action', 'raise-host', {**host, 'action': 'start', 'handNumber': 0})
        self.assertEqual(status, 200)
        before = self.state(host, 'raise-host')
        status, guest = self.request('/api/games/join-invitation', 'raise-guest', {'gameId': before['gameId']})
        self.assertEqual(status, 200)
        status, result = self.request('/api/action', 'raise-host', {
            **host, 'action': 'raise', 'amount': 60, 'handNumber': 1, 'turnVersion': before['turnVersion'],
        })
        self.assertEqual(status, 200, result)
        state = self.state(other, 'raise-other')
        status, result = self.request('/api/action', 'raise-other', {
            **other, 'action': 'raise', 'amount': 120, 'handNumber': 1, 'turnVersion': state['turnVersion'],
        })
        self.assertEqual(status, 200, result)
        state = self.state(host, 'raise-host')
        self.assertEqual(state['turnPlayerId'], host['id'])
        status, result = self.request('/api/action', 'raise-host', {
            **host, 'action': 'call', 'handNumber': 1, 'turnVersion': state['turnVersion'],
        })
        self.assertEqual(status, 200, result)
        state = self.state(host, 'raise-host')
        self.assertEqual(state['phase'], 'flop')
        self.assertEqual(state['pot'], 240)
        guest_state = self.state(guest, 'raise-guest')
        self.assertTrue(next(p for p in guest_state['players'] if p['id'] == guest['id'])['waitingNextHand'])


if __name__ == '__main__':
    unittest.main()
