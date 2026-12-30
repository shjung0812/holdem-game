"""Opt-in MySQL integration; all synthetic data stays in a rolled-back transaction."""
import json
import os
import secrets
import unittest
from contextlib import contextmanager
from unittest.mock import patch

import pymysql
from dotenv import load_dotenv

from backend.infra import auth_repository, game_history_repository as history
from backend.infra.rooms import rooms
from backend.services import game


@unittest.skipUnless(os.environ.get('RIVER_MYSQL_ROLLBACK_TEST') == '1', 'MySQL rollback test is opt-in')
class ModeAMysqlRollbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_departure_snapshot_restores_and_rejoins_with_saved_chips(self):
        load_dotenv(override=False)
        db = pymysql.connect(**auth_repository.connection_options())
        ids = [secrets.token_hex(16) for _ in range(2)]
        code = None

        @contextmanager
        def same_transaction():
            yield db

        try:
            with db.cursor() as cursor:
                for uid in ids:
                    cursor.execute('INSERT INTO river_auth_users (id,email,nickname,password_hash) VALUES (%s,%s,%s,%s)',
                                   (uid, uid + '@example.test', 'test', 'hash'))
            with patch.object(history, 'connect', same_transaction), \
                 patch.dict(os.environ, {'RIVER_HISTORY_ENABLED': '1'}), \
                 patch.object(game, 'schedule'), patch.object(game, 'schedule_chat'):
                host = await game.create_room('host', False, ids[0], show_hand_probabilities=True)
                code = host['code']
                guest = await game.join_room(code, 'guest', ids[1])
                room = rooms.rooms[code]
                player = next(p for p in room['players'] if p['id'] == guest['id'])
                old_participant = player['historyId']
                player['chips'] = 735
                await game.leave_room(code, guest['id'], ids[1])
                self.assertEqual((await game.last_game(ids[1]))['gameId'], room['gameId'])
                with db.cursor() as cursor:
                    cursor.execute('SELECT left_at FROM river_game_participants WHERE participant_id=%s', (old_participant,))
                    self.assertIsNotNone(cursor.fetchone()['left_at'])
                    cursor.execute('SELECT state FROM river_game_snapshots WHERE game_id=%s', (room['gameId'],))
                    saved = cursor.fetchone()['state']
                saved = json.loads(saved) if isinstance(saved, str) else saved
                rooms.rooms.pop(code)
                with patch.object(history, 'load_active_snapshots', return_value=[saved]):
                    await game.restore_rooms()
                restored = rooms.rooms[code]
                self.assertTrue(restored['showHandProbabilities'])
                self.assertEqual(restored['departedPlayers'][ids[1]]['chips'], 735)
                returned = await game.resume_game(ids[1], room['gameId'])
                player = next(p for p in restored['players'] if p['id'] == returned['id'])
                self.assertEqual(player['chips'], 735)
                self.assertNotEqual(player['historyId'], old_participant)
        finally:
            if code:
                rooms.rooms.pop(code, None)
            db.rollback()
            db.close()
