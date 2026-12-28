import json
import os
import re
import socket
import subprocess
import tempfile
import time
import unittest
from http.cookiejar import CookieJar
from unittest.mock import patch
import secrets
from backend.infra import auth_repository as repo
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, Request, build_opener

@unittest.skipUnless(os.environ.get('MYSQL_TEST_DATABASE'), 'MYSQL_TEST_DATABASE가 없어 MySQL HTTP 통합 테스트를 건너뜁니다.')
class AuthHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        cls.base = f'http://127.0.0.1:{port}'
        suffix = secrets.token_hex(8)
        cls.first_email = f'river-test-a-{suffix}@example.test'
        cls.second_email = f'river-test-b-{suffix}@example.test'
        env = dict(os.environ, MYSQL_DATABASE=os.environ['MYSQL_TEST_DATABASE'], RIVER_OUTBOX_DIR=str(cls.root/'outbox'), RIVER_APP_ENV='development', RIVER_MAIL_MODE='outbox')
        cls.server = subprocess.Popen([os.sys.executable, '-m', 'uvicorn', 'backend.main:app', '--host', '127.0.0.1', '--port', str(port)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                build_opener().open(cls.base+'/api/health', timeout=.5).close()
                return
            except (URLError, TimeoutError):
                time.sleep(.05)
        raise RuntimeError('test server did not start')

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate()
        cls.server.wait(timeout=5)
        with patch.dict(os.environ, {'MYSQL_DATABASE':os.environ['MYSQL_TEST_DATABASE']}):
            with repo.connect() as db, db.cursor() as cursor:
                cursor.execute('SELECT id FROM river_auth_users WHERE email IN (%s,%s)', (cls.first_email,cls.second_email))
                for row in cursor.fetchall():
                    cursor.execute('DELETE FROM river_auth_sessions WHERE user_id=%s', (row['id'],))
                    cursor.execute('DELETE FROM river_auth_email_tokens WHERE user_id=%s', (row['id'],))
                    cursor.execute('DELETE FROM river_auth_users WHERE id=%s', (row['id'],))
        cls.temp.cleanup()

    def client(self):
        return build_opener(HTTPCookieProcessor(CookieJar()))

    def call(self, client, route, body=None, headers=None):
        request = Request(self.base+route, data=json.dumps(body).encode() if body is not None else None,
            headers=headers if headers is not None else ({'Content-Type':'application/json','X-River-Request':'1'} if body is not None else {}))
        try:
            response = client.open(request, timeout=5)
        except HTTPError as exc:
            response = exc
        with response:
            return response.status, json.load(response), response.headers

    def latest_code(self):
        files = list((self.root/'outbox').glob('*.txt'))
        path = max(files, key=lambda f:f.stat().st_mtime_ns)
        return re.search(r'확인 코드: (\S+)', path.read_text()).group(1)

    def test_registration_game_authorization_reset_and_logout(self):
        first, second = self.client(), self.client()
        self.assertEqual(self.call(first,'/api/create',{'name':'위조','ai':True})[0],401)
        self.assertEqual(self.call(first,'/api/auth/register',{'email':self.first_email,'password':'1234','nickname':'첫번째'})[0],200)
        code = self.latest_code()
        self.assertEqual(self.call(first,'/api/auth/login',{'email':self.first_email,'password':'1234'})[0],401)
        self.assertEqual(self.call(first,'/api/auth/verify-email',{'email':self.first_email,'password':'1234','code':code})[0],200)
        self.assertEqual(self.call(first,'/api/auth/verify-email',{'email':self.first_email,'password':'1234','code':code})[0],400)
        status, user, headers = self.call(first,'/api/auth/login',{'email':self.first_email,'password':'1234'})
        self.assertEqual(status,200)
        self.assertIn('HttpOnly',headers['Set-Cookie'])
        self.assertIn('SameSite=lax',headers['Set-Cookie'])
        self.assertEqual(user['user']['nickname'],'첫번째')
        status, room, _ = self.call(first,'/api/create',{'name':'위조','ai':True})
        self.assertEqual(status,200)
        path = f"/api/state?code={room['code']}&id={room['id']}"
        self.assertEqual(self.call(first,path)[0],200)
        self.assertEqual(self.call(first,'/api/auth/register',{'email':self.second_email,'password':'1234','nickname':'두번째'})[0],200)
        self.assertEqual(self.call(second,'/api/auth/verify-email',{'email':self.second_email,'password':'1234','code':self.latest_code()})[0],200)
        self.assertEqual(self.call(second,'/api/auth/login',{'email':self.second_email,'password':'1234'})[0],200)
        self.assertEqual(self.call(second,path)[0],404)
        self.assertEqual(self.call(second,'/api/action',{'code':room['code'],'id':room['id'],'action':'start'})[0],404)
        status, human_room, _ = self.call(first,'/api/create',{'name':'ignored','ai':False})
        self.assertEqual(status,200)
        status, guest, _ = self.call(second,'/api/join',{'name':'ignored','code':human_room['code']})
        self.assertEqual(status,200)
        self.assertEqual(self.call(first,'/api/action',{'code':human_room['code'],'id':human_room['id'],'action':'start'})[0],200)
        self.assertEqual(self.call(second,'/api/chat',{'code':human_room['code'],'id':guest['id'],'text':'안녕하세요'})[0],200)
        self.assertEqual(self.call(first, f"/api/state?code={human_room['code']}&id={human_room['id']}")[1]['chat'][-1]['name'], '두번째')
        self.assertEqual(self.call(first,'/api/action',{'code':room['code'],'id':room['id'],'action':'start'})[0],200)
        self.assertEqual(self.call(first,'/api/join',{'name':'ignored','code':room['code']})[1]['id'],room['id'])
        self.assertEqual(self.call(first,'/api/auth/logout',{})[0],200)
        self.assertEqual(self.call(first,path)[0],401)
        self.assertEqual(self.call(second,'/api/auth/me')[0],200)
        status, _, _ = self.call(second,'/api/auth/password-reset/request',{'email':self.first_email})
        self.assertEqual(status,200)
        reset = self.latest_code()
        self.assertEqual(self.call(second,'/api/auth/password-reset/confirm',{'code':reset,'password':'newpassword1234'})[0],200)
        self.assertEqual(self.call(first,'/api/auth/login',{'email':self.first_email,'password':'1234'})[0],401)
        self.assertEqual(self.call(first,'/api/auth/login',{'email':self.first_email,'password':'newpassword1234'})[0],200)
        self.assertEqual(self.call(first,'/api/auth/logout',{},headers={'Content-Type':'application/json','X-River-Request':'1','Origin':'https://attacker.invalid'})[0],403)
        self.assertEqual(self.call(first,'/api/auth/logout',{},headers={'Content-Type':'application/json'})[0],403)

if __name__ == '__main__': unittest.main()
