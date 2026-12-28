import os
import re
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from backend.services import auth


class MemoryAuthRepository:
    """Isolated service-test double; MySQL behavior is checked by integration tests."""
    def __init__(self):
        self.users = {}
        self.tokens = {}
        self.sessions = {}

    def get_user(self, email):
        return self.users.get(email)

    def create_user(self, user_id, email, nickname, password_hash):
        old = self.users.get(email)
        if old and old['verified']:
            return False
        if old:
            user_id = old['id']
            self.tokens = {key:value for key,value in self.tokens.items() if value['user_id'] != user_id}
        self.users[email] = dict(id=user_id,email=email,nickname=nickname,password_hash=password_hash,verified=False)
        return True

    def issue_token(self, token_hash, user_id, purpose, expires):
        self.tokens = {key:value for key,value in self.tokens.items() if (value['user_id'],value['purpose']) != (user_id,purpose)}
        self.tokens[token_hash] = dict(user_id=user_id,purpose=purpose,expires=expires)

    def consume_token(self, token_hash, purpose, password_hash=None, user_id=None):
        item = self.tokens.get(token_hash)
        if not item or item['purpose'] != purpose or item['expires'] <= time.time() or (user_id and item['user_id'] != user_id):
            return False
        user = next(u for u in self.users.values() if u['id'] == item['user_id'])
        if purpose == 'verify':
            user['verified'] = True
        else:
            user['password_hash'] = password_hash
            self.sessions = {key:value for key,value in self.sessions.items() if value['user_id'] != user['id']}
        del self.tokens[token_hash]
        return True

    def create_session(self, token_hash, user_id, expires):
        self.sessions[token_hash] = dict(user_id=user_id,expires=expires)

    def session_user(self, token_hash):
        session = self.sessions.get(token_hash)
        if not session or session['expires'] <= time.time():
            return None
        user = next(u for u in self.users.values() if u['id'] == session['user_id'])
        return dict(id=user['id'],nickname=user['nickname'])


class AuthWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.repo = MemoryAuthRepository()
        self.environment = patch.dict(os.environ, {'RIVER_OUTBOX_DIR':str(self.base/'outbox'), 'RIVER_MAIL_MODE':'outbox', 'RIVER_APP_ENV':'development'})
        self.environment.start()
        self.repo_patch = patch.object(auth, 'repo', self.repo)
        self.repo_patch.start()

    def tearDown(self):
        self.repo_patch.stop()
        self.environment.stop()
        self.temp.cleanup()

    def code(self):
        path = max((self.base/'outbox').glob('*.txt'), key=lambda p:p.stat().st_mtime_ns)
        return re.search(r'확인 코드: (\S+)', path.read_text()).group(1)

    def test_four_character_password(self):
        with self.assertRaises(auth.AuthError):
            auth.register('short@example.test', '123', 'short')
        auth.register('short@example.test', '1234', 'short')
        auth.verify('short@example.test', '1234', self.code())
        auth.login('short@example.test', '1234')

    def test_pending_registration_cannot_verify_with_another_password(self):
        auth.register('one@example.test', 'attackerpassword1', 'one')
        old_code = self.code()
        auth.register('one@example.test', 'ownerpassword123', 'owner')
        new_code = self.code()
        with self.assertRaises(auth.AuthError):
            auth.verify('one@example.test', 'attackerpassword1', new_code)
        with self.assertRaises(auth.AuthError):
            auth.verify('one@example.test', 'ownerpassword123', old_code)
        auth.verify('one@example.test', 'ownerpassword123', new_code)
        token, user = auth.login('one@example.test', 'ownerpassword123')
        self.assertEqual(user['nickname'], 'owner')
        self.assertEqual(auth.current_user(token)['id'], user['id'])
        with self.assertRaises(auth.AuthError):
            auth.login('one@example.test', 'attackerpassword1')

    def test_expired_email_token_is_rejected(self):
        auth.register('two@example.test', 'testpassword123', 'two')
        code = self.code()
        self.repo.tokens[auth.digest(code)]['expires'] = 0
        with self.assertRaises(auth.AuthError):
            auth.verify('two@example.test', 'testpassword123', code)

    def test_reset_revokes_prior_sessions(self):
        auth.register('three@example.test', 'oldpassword123', 'three')
        auth.verify('three@example.test', 'oldpassword123', self.code())
        token, _ = auth.login('three@example.test', 'oldpassword123')
        auth.resend('three@example.test', 'reset')
        code = self.code()
        auth.reset_password(code, 'newpassword123')
        self.assertIsNone(auth.current_user(token))
        with self.assertRaises(auth.AuthError):
            auth.reset_password(code, 'newpassword123')
        auth.login('three@example.test', 'newpassword123')

    def test_outbox_is_not_available_in_production(self):
        with patch.dict(os.environ, {'RIVER_APP_ENV':'production','RIVER_MAIL_MODE':'outbox'}):
            with self.assertRaises(RuntimeError):
                auth.register('four@example.test', 'testpassword123', 'four')

if __name__ == '__main__': unittest.main()
