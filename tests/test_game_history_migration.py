"""Integration checks for the game-history migration against an isolated MySQL server."""
import os
import asyncio
from contextlib import contextmanager
from pathlib import Path
import secrets
import unittest
from unittest.mock import patch

import pymysql

from backend.infra import auth_repository
from backend.infra import game_history_repository as history
from backend.infra.rooms import rooms
from backend.services import game as game_service
from backend.domain.game import GameError


SOCKET = os.environ.get('MYSQL_SCHEMA_TEST_SOCKET')


@unittest.skipUnless(SOCKET, 'MYSQL_SCHEMA_TEST_SOCKET가 없어 스키마 통합 테스트를 건너뜁니다.')
class GameHistoryMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database = 'river_migration_test_' + secrets.token_hex(8)
        cls.db = pymysql.connect(unix_socket=SOCKET, user='root', autocommit=True)
        created = False
        try:
            with cls.db.cursor() as cursor:
                cursor.execute('CREATE DATABASE `' + cls.database + '`')
                created = True
                cursor.execute('USE `' + cls.database + '`')
                for statement in auth_repository.SCHEMA:
                    cursor.execute(statement)
                cursor.execute(
                    "INSERT INTO river_auth_users (id,email,nickname,password_hash) VALUES (%s,%s,%s,%s)",
                    ('a' * 32, 'person@example.test', 'player', 'hash'),
                )
                cursor.execute(
                    'INSERT INTO river_auth_sessions (token_hash,user_id,expires) VALUES (%s,%s,%s)',
                    ('f' * 64, 'a' * 32, 1234567890),
                )
                migrations = Path(__file__).resolve().parents[1] / 'backend/migrations'
                for file in sorted(migrations.glob('*.sql')):
                    script = '\n'.join(line for line in file.read_text().splitlines() if not line.lstrip().startswith('--'))
                    for statement in script.split(';'):
                        if statement.strip():
                            cursor.execute(statement)
        except Exception:
            if created:
                with cls.db.cursor() as cursor:
                    cursor.execute('DROP DATABASE `' + cls.database + '`')
            cls.db.close()
            raise

    @classmethod
    def tearDownClass(cls):
        with cls.db.cursor() as cursor:
            cursor.execute('DROP DATABASE `' + cls.database + '`')
        cls.db.close()

    def test_migration_preserves_account_and_session(self):
        with self.db.cursor() as cursor:
            cursor.execute('SELECT email,nickname,last_a_game_id FROM river_auth_users WHERE id=%s', ('a' * 32,))
            self.assertEqual(cursor.fetchone(), ('person@example.test', 'player', None))
            cursor.execute('SELECT user_id FROM river_auth_sessions WHERE token_hash=%s', ('f' * 64,))
            self.assertEqual(cursor.fetchone(), ('a' * 32,))

    def test_entry_updates_pointer_only_when_entry_succeeds(self):
        @contextmanager
        def connect_to_test():
            db = pymysql.connect(unix_socket=SOCKET, user='root', database=self.database,
                                 cursorclass=pymysql.cursors.DictCursor, autocommit=False)
            try:
                yield db
                db.commit()
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()

        with self.db.cursor() as cursor:
            cursor.execute('INSERT INTO river_auth_users (id,email,nickname,password_hash) VALUES (%s,%s,%s,%s)',
                           ('7' * 32, 'other@example.test', 'other', 'hash'))
            for game_id, code in [('8' * 32, '5678'), ('9' * 32, '5679')]:
                cursor.execute('''INSERT INTO river_games
                    (game_id,room_code,mode,status,creator_id,host_id,created_at)
                    VALUES (%s,%s,'A','lobby',%s,%s,UTC_TIMESTAMP(6))''',
                    (game_id, code, 'a' * 32, 'a' * 32))
            cursor.execute('SELECT UTC_TIMESTAMP(6)')
            timestamp = cursor.fetchone()[0]

        with patch.object(history, 'connect', connect_to_test):
            history.record_a_entry('8' * 32, 'a' * 32, '8' * 32, 1, timestamp)
            history.record_a_entry('9' * 32, 'a' * 32, '9' * 32, 1, timestamp)
            history.record_a_entry('8' * 32, 'a' * 32, '8' * 32, 1, timestamp)
            self.assertEqual(history.last_a_entry('a' * 32)['game_id'], '8' * 32)
            with self.assertRaises(history.HistoryError):
                history.record_a_entry('9' * 32, 'a' * 32, '9' * 32, 2, timestamp)
            self.assertEqual(history.last_a_entry('a' * 32)['game_id'], '8' * 32)
            with self.assertRaises(pymysql.IntegrityError):
                history.record_a_entry('9' * 32, '7' * 32, '7' * 32, 1, timestamp)
            self.assertIsNone(history.last_a_entry('7' * 32))
            with connect_to_test() as db, db.cursor() as cursor:
                cursor.execute('UPDATE river_games SET status=%s,ended_at=UTC_TIMESTAMP(6) WHERE game_id=%s',
                               ('finished', '8' * 32))
            self.assertEqual(history.last_a_entry('a' * 32)['status'], 'finished')
            with connect_to_test() as db, db.cursor() as cursor:
                cursor.execute('UPDATE river_auth_users SET last_a_game_id=NULL WHERE id=%s', ('a' * 32,))

    def test_identity_game_and_seat_constraints(self):
        with self.db.cursor() as cursor:
            cursor.execute('INSERT INTO river_auth_users (id,model_provider,model_name) VALUES (%s,%s,%s)',
                           ('b' * 32, 'upstage', 'test-model'))
            with self.assertRaises(pymysql.MySQLError) as rejected:
                cursor.execute('INSERT INTO river_auth_users (id,model_provider) VALUES (%s,%s)', ('c' * 32, 'upstage'))
            self.assertEqual(rejected.exception.args[0], 3819)
            with self.assertRaises(pymysql.IntegrityError):
                cursor.execute('INSERT INTO river_auth_users (id,model_provider,model_name) VALUES (%s,%s,%s)',
                               ('c' * 32, 'upstage', 'test-model'))
            game_sql = '''INSERT INTO river_games
                (game_id,room_code,mode,status,creator_id,host_id,created_at)
                VALUES (%s,%s,'A','lobby',%s,%s,UTC_TIMESTAMP(6))'''
            cursor.execute(game_sql, ('d' * 32, '1234', 'a' * 32, 'a' * 32))
            with self.assertRaises(pymysql.IntegrityError):
                cursor.execute(game_sql, ('e' * 32, '1234', 'a' * 32, 'a' * 32))
            cursor.execute('UPDATE river_auth_users SET last_a_game_id=%s WHERE id=%s', ('d' * 32, 'a' * 32))
            with self.assertRaises(pymysql.IntegrityError):
                cursor.execute('UPDATE river_auth_users SET last_a_game_id=%s WHERE id=%s', ('e' * 32, 'a' * 32))
            with self.assertRaises(pymysql.MySQLError) as rejected:
                cursor.execute('UPDATE river_games SET closing_requested_at=UTC_TIMESTAMP(6) WHERE game_id=%s', ('d' * 32,))
            self.assertEqual(rejected.exception.args[0], 3819)
            seat_sql = '''INSERT INTO river_game_participants
                (participant_id,game_id,user_id,seat_no,joined_at)
                VALUES (%s,%s,%s,1,UTC_TIMESTAMP(6))'''
            cursor.execute(seat_sql, ('1' * 32, 'd' * 32, 'a' * 32))
            with self.assertRaises(pymysql.IntegrityError):
                cursor.execute(seat_sql, ('2' * 32, 'd' * 32, 'b' * 32))
            cursor.execute('UPDATE river_game_participants SET left_at=UTC_TIMESTAMP(6) WHERE participant_id=%s', ('1' * 32,))
            cursor.execute(seat_sql, ('2' * 32, 'd' * 32, 'b' * 32))
            cursor.execute('UPDATE river_auth_users SET last_a_game_id=NULL WHERE id=%s', ('a' * 32,))

    def test_game_flow_saves_facts_and_only_resumes_last_game(self):
        @contextmanager
        def connect_to_test():
            db = pymysql.connect(unix_socket=SOCKET, user='root', database=self.database,
                                 cursorclass=pymysql.cursors.DictCursor, autocommit=False)
            try:
                yield db
                db.commit()
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()

        with self.db.cursor() as cursor:
            cursor.execute('INSERT INTO river_auth_users (id,email,nickname,password_hash) VALUES (%s,%s,%s,%s)',
                           ('6' * 32, 'flow@example.test', 'flow', 'hash'))

        async def run_flow():
            with patch.object(history, 'connect', connect_to_test), \
                 patch.dict(os.environ, {'RIVER_HISTORY_ENABLED': '1'}), \
                 patch.object(game_service, 'schedule'), patch.object(game_service, 'schedule_chat'):
                first = await game_service.create_room('flow', True, '6' * 32)
                try:
                    room = rooms.rooms[first['code']]
                    found = await game_service.last_game('6' * 32)
                    self.assertEqual(found['gameId'], room['gameId'])
                    self.assertEqual(await game_service.resume_game('6' * 32, found['gameId']), first)
                    await game_service.take_action(first['code'], first['id'], 'start', None, 0, user_id='6' * 32)
                    await game_service.take_action(first['code'], first['id'], 'fold', None, 1, user_id='6' * 32)
                    with connect_to_test() as db, db.cursor() as cursor:
                        cursor.execute('SELECT status FROM river_games WHERE game_id=%s', (room['gameId'],))
                        self.assertEqual(cursor.fetchone()['status'], 'playing')
                        cursor.execute('SELECT end_reason FROM river_hands WHERE hand_id=%s', (room['historyHandId'],))
                        self.assertEqual(cursor.fetchone()['end_reason'], 'fold_win')
                        cursor.execute('SELECT event_type FROM river_hand_events WHERE hand_id=%s ORDER BY sequence_no',
                                       (room['historyHandId'],))
                        self.assertEqual([row['event_type'] for row in cursor.fetchall()],
                                         ['action', 'action', 'action', 'pot_award', 'pot_award'])
                    second = await game_service.create_room('flow', False, '6' * 32)
                    try:
                        with self.assertRaises(GameError):
                            await game_service.resume_game('6' * 32, found['gameId'])
                        self.assertEqual((await game_service.last_game('6' * 32))['code'], second['code'])
                    finally:
                        rooms.rooms.pop(second['code'], None)
                finally:
                    rooms.rooms.pop(first['code'], None)

        asyncio.run(run_flow())

    def test_storage_failure_pauses_room(self):
        async def run_flow():
            with patch.dict(os.environ, {'RIVER_HISTORY_ENABLED': '1'}), \
                 patch.object(history, 'create_a_game'), \
                 patch.object(history, 'last_a_entry') as last, \
                 patch.object(history, 'save_hand_progress', side_effect=RuntimeError('storage unavailable')):
                created = await game_service.create_room('player', True, '6' * 32)
                try:
                    room = rooms.rooms[created['code']]
                    last.return_value = {'game_id': room['gameId'],
                                         'participant_id': room['players'][0]['historyId']}
                    with self.assertRaises(RuntimeError):
                        await game_service.take_action(created['code'], created['id'], 'start', None, 0,
                                                       user_id='6' * 32)
                    self.assertTrue(room['historyFailed'])
                    with self.assertRaises(GameError):
                        await game_service.get_state(created['code'], created['id'], '6' * 32)
                finally:
                    rooms.rooms.pop(created['code'], None)

        asyncio.run(run_flow())

    def test_ai_cannot_use_human_login_session(self):
        @contextmanager
        def connect_to_test():
            db = pymysql.connect(unix_socket=SOCKET, user='root', database=self.database,
                                 cursorclass=pymysql.cursors.DictCursor, autocommit=False)
            try:
                yield db
                db.commit()
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()

        with self.db.cursor() as cursor:
            cursor.execute('INSERT INTO river_auth_users (id,model_provider,model_name) VALUES (%s,%s,%s)',
                           ('2' * 32, 'example', 'model'))
        with patch.object(auth_repository, 'connect', connect_to_test), \
             patch.dict(os.environ, {'RIVER_HISTORY_ENABLED': '1'}):
            with self.assertRaises(ValueError):
                auth_repository.create_session('b' * 64, '2' * 32, 9999999999)
            with connect_to_test() as db, db.cursor() as cursor:
                cursor.execute('INSERT INTO river_auth_sessions (token_hash,user_id,expires) VALUES (%s,%s,%s)',
                               ('b' * 64, '2' * 32, 9999999999))
            self.assertIsNone(auth_repository.session_user('b' * 64))

    def test_invitation_records_guest_and_respects_last_room_rule(self):
        @contextmanager
        def connect_to_test():
            db = pymysql.connect(unix_socket=SOCKET, user='root', database=self.database,
                                 cursorclass=pymysql.cursors.DictCursor, autocommit=False)
            try:
                yield db
                db.commit()
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()

        with self.db.cursor() as cursor:
            for user_id, email in [('c' * 32, 'invite-host@example.test'), ('d' * 32, 'invite-guest@example.test')]:
                cursor.execute('INSERT INTO river_auth_users (id,email,nickname,password_hash) VALUES (%s,%s,%s,%s)',
                               (user_id, email, 'player', 'hash'))

        async def run_flow():
            with patch.object(history, 'connect', connect_to_test), patch.dict(os.environ, {'RIVER_HISTORY_ENABLED': '1'}):
                host = await game_service.create_room('host', False, 'c' * 32)
                try:
                    room = rooms.rooms[host['code']]
                    guest = await game_service.join_room(None, 'guest', 'd' * 32, invitation_game_id=room['gameId'])
                    self.assertEqual(guest['code'], host['code'])
                    self.assertEqual(history.last_a_entry('d' * 32)['game_id'], room['gameId'])
                    other = await game_service.create_room('guest', False, 'd' * 32)
                    try:
                        with self.assertRaises(GameError):
                            await game_service.join_room(None, 'guest', 'd' * 32, invitation_game_id=room['gameId'])
                    finally:
                        rooms.rooms.pop(other['code'], None)
                finally:
                    rooms.rooms.pop(host['code'], None)

        asyncio.run(run_flow())

    def test_midgame_join_saves_waiting_seat_and_snapshot(self):
        @contextmanager
        def connect_to_test():
            db = pymysql.connect(unix_socket=SOCKET, user='root', database=self.database,
                                 cursorclass=pymysql.cursors.DictCursor, autocommit=False)
            try:
                yield db
                db.commit()
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()

        with self.db.cursor() as cursor:
            for user_id, email in [('0' * 32, 'midgame-host@example.test'), ('f' * 32, 'midgame-guest@example.test')]:
                cursor.execute('INSERT INTO river_auth_users (id,email,nickname,password_hash) VALUES (%s,%s,%s,%s)',
                               (user_id, email, 'player', 'hash'))

        async def run_flow():
            with patch.object(history, 'connect', connect_to_test), patch.dict(os.environ, {'RIVER_HISTORY_ENABLED': '1'}), \
                 patch.object(game_service, 'schedule'), patch.object(game_service, 'schedule_chat'):
                host = await game_service.create_room('host', True, '0' * 32)
                try:
                    room = rooms.rooms[host['code']]
                    await game_service.take_action(host['code'], host['id'], 'start', None, 0, user_id='0' * 32)
                    guest = await game_service.join_room(None, 'guest', 'f' * 32, invitation_game_id=room['gameId'])
                    participant = next(p for p in room['players'] if p['id'] == guest['id'])
                    self.assertTrue(participant['waitingNextHand'])
                    self.assertEqual(history.last_a_entry('f' * 32)['game_id'], room['gameId'])
                    restored = next(r for r in history.load_active_snapshots() if r['gameId'] == room['gameId'])
                    self.assertTrue(next(p for p in restored['players'] if p['id'] == guest['id'])['waitingNextHand'])
                    with connect_to_test() as db, db.cursor() as cursor:
                        cursor.execute('SELECT COUNT(*) AS n FROM river_hand_participants WHERE hand_id=%s AND participant_id=%s',
                                       (room['historyHandId'], participant['historyId']))
                        self.assertEqual(cursor.fetchone()['n'], 0)
                finally:
                    rooms.rooms.pop(host['code'], None)

        asyncio.run(run_flow())

    def test_restart_restores_cards_chips_and_turn(self):
        @contextmanager
        def connect_to_test():
            db = pymysql.connect(unix_socket=SOCKET, user='root', database=self.database,
                                 cursorclass=pymysql.cursors.DictCursor, autocommit=False)
            try:
                yield db
                db.commit()
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()

        with self.db.cursor() as cursor:
            cursor.execute("UPDATE river_games SET status='finished',ended_at=UTC_TIMESTAMP(6) WHERE status IN ('lobby','playing')")
            cursor.execute('INSERT INTO river_auth_users (id,email,nickname,password_hash) VALUES (%s,%s,%s,%s)',
                           ('5' * 32, 'restore@example.test', 'restore', 'hash'))

        async def run_flow():
            with patch.object(history, 'connect', connect_to_test), \
                 patch.dict(os.environ, {'RIVER_HISTORY_ENABLED': '1'}), \
                 patch.object(game_service, 'schedule'), patch.object(game_service, 'schedule_chat'):
                created = await game_service.create_room('restore', True, '5' * 32)
                try:
                    await game_service.take_action(created['code'], created['id'], 'start', None, 0, user_id='5' * 32)
                    original = rooms.rooms.pop(created['code'])
                    await game_service.restore_rooms()
                    restored = rooms.rooms[created['code']]
                    for key in ('deck', 'board', 'pot', 'turnIndex', 'handNumber', 'handEvents', 'gameId'):
                        self.assertEqual(restored[key], original[key], key)
                    self.assertEqual([p['holeCards'] for p in restored['players']],
                                     [p['holeCards'] for p in original['players']])
                    self.assertEqual([p['chips'] for p in restored['players']],
                                     [p['chips'] for p in original['players']])
                    self.assertEqual((await game_service.last_game('5' * 32))['gameId'], restored['gameId'])
                finally:
                    rooms.rooms.pop(created['code'], None)

        asyncio.run(run_flow())

    def test_host_transfer_and_finish_are_recorded_after_hand(self):
        @contextmanager
        def connect_to_test():
            db = pymysql.connect(unix_socket=SOCKET, user='root', database=self.database,
                                 cursorclass=pymysql.cursors.DictCursor, autocommit=False)
            try:
                yield db
                db.commit()
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()

        with self.db.cursor() as cursor:
            for user_id, email in [('3' * 32, 'host@example.test'), ('4' * 32, 'guest@example.test')]:
                cursor.execute('INSERT INTO river_auth_users (id,email,nickname,password_hash) VALUES (%s,%s,%s,%s)',
                               (user_id, email, 'player', 'hash'))

        async def run_flow():
            with patch.object(history, 'connect', connect_to_test), \
                 patch.dict(os.environ, {'RIVER_HISTORY_ENABLED': '1'}), \
                 patch.object(game_service, 'schedule'), patch.object(game_service, 'schedule_chat'):
                host = await game_service.create_room('host', False, '3' * 32)
                try:
                    guest = await game_service.join_room(host['code'], 'guest', '4' * 32)
                    room = rooms.rooms[host['code']]
                    await game_service.take_action(host['code'], host['id'], 'start', None, 0, user_id='3' * 32)
                    await game_service.leave_room(host['code'], host['id'], '3' * 32)
                    with connect_to_test() as db, db.cursor() as cursor:
                        cursor.execute('SELECT status,host_id,closing_reason FROM river_games WHERE game_id=%s',
                                       (room['gameId'],))
                        row = cursor.fetchone()
                        self.assertEqual((row['status'], row['host_id'], row['closing_reason']),
                                         ('playing', '4' * 32, None))
                    await game_service.auto_disconnected_turn(room, room['version'], host['id'], 0)
                    await game_service.take_action(host['code'], guest['id'], 'fold', None, 1, user_id='4' * 32)
                    self.assertEqual(room['phase'], 'showdown')
                    host_history_id = room['players'][0]['historyId']
                    settled_chips = room['players'][0]['chips']
                    game_service.remove_departed(room)
                    self.assertEqual((await game_service.last_game('3' * 32))['gameId'], room['gameId'])
                    returned = await game_service.resume_game('3' * 32, room['gameId'])
                    self.assertEqual(next(p for p in room['players'] if p['id'] == returned['id'])['chips'], settled_chips)
                    await game_service.leave_room(host['code'], returned['id'], '3' * 32)
                    await game_service.leave_room(host['code'], guest['id'], '4' * 32)
                    with connect_to_test() as db, db.cursor() as cursor:
                        cursor.execute('SELECT status,host_id,ended_at FROM river_games WHERE game_id=%s',
                                       (room['gameId'],))
                        row = cursor.fetchone()
                        self.assertEqual((row['status'], row['host_id']), ('finished', '4' * 32))
                        self.assertIsNotNone(row['ended_at'])
                        cursor.execute('SELECT left_at FROM river_game_participants WHERE participant_id=%s',
                                       (host_history_id,))
                        self.assertIsNotNone(cursor.fetchone()['left_at'])
                finally:
                    rooms.rooms.pop(host['code'], None)

        asyncio.run(run_flow())


if __name__ == '__main__':
    unittest.main()
