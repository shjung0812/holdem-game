"""Persistent game-history operations. The caller manages in-memory room state."""

import secrets
import json
from datetime import datetime, timezone

from backend.infra.auth_repository import connect


class HistoryError(Exception):
    """The requested game history transition is not valid."""

def _write_snapshot(cursor, room):
    state = dict(room)
    state.pop('historyFailed', None)
    cursor.execute('''INSERT INTO river_game_snapshots (game_id,snapshot_version,state,updated_at)
        VALUES (%s,1,%s,UTC_TIMESTAMP(6))
        ON DUPLICATE KEY UPDATE snapshot_version=1,state=VALUES(state),updated_at=VALUES(updated_at)''',
        (room['gameId'], json.dumps(state, ensure_ascii=False)))


def create_a_game(game_id, room_code, user_id, host_participant_id, joined_at, ai_participant_id=None, room=None):
    """Create the game, its initial seats, and the host's last-game pointer atomically."""
    with connect() as db, db.cursor() as cursor:
        cursor.execute('SELECT id,model_provider FROM river_auth_users WHERE id=%s FOR UPDATE', (user_id,))
        user = cursor.fetchone()
        if not user or user['model_provider'] is not None:
            raise HistoryError('사람 계정을 확인할 수 없습니다.')
        cursor.execute('''INSERT INTO river_games
                          (game_id,room_code,mode,status,creator_id,host_id,created_at)
                          VALUES (%s,%s,'A','lobby',%s,%s,%s)''',
                       (game_id, room_code, user_id, user_id, joined_at))
        cursor.execute('''INSERT INTO river_game_participants
                          (participant_id,game_id,user_id,seat_no,joined_at)
                          VALUES (%s,%s,%s,1,%s)''',
                       (host_participant_id, game_id, user_id, joined_at))
        if ai_participant_id:
            ai_id = secrets.token_hex(16)
            cursor.execute('''INSERT INTO river_auth_users (id,model_provider,model_name)
                              VALUES (%s,'upstage','solar-mini4')
                              ON DUPLICATE KEY UPDATE id=id''', (ai_id,))
            cursor.execute("SELECT id FROM river_auth_users WHERE model_provider='upstage' AND model_name='solar-mini4'")
            ai_id = cursor.fetchone()['id']
            cursor.execute('''INSERT INTO river_game_participants
                              (participant_id,game_id,user_id,seat_no,joined_at)
                              VALUES (%s,%s,%s,2,%s)''',
                           (ai_participant_id, game_id, ai_id, joined_at))
        cursor.execute('UPDATE river_auth_users SET last_a_game_id=%s WHERE id=%s', (game_id, user_id))
        if room is not None:
            _write_snapshot(cursor, room)


def add_ai(game_id, participant_id, seat_no, joined_at, room=None):
    """Add an AI model seat to an active lobby."""
    with connect() as db, db.cursor() as cursor:
        cursor.execute('SELECT mode,status,closing_reason FROM river_games WHERE game_id=%s FOR UPDATE', (game_id,))
        game = cursor.fetchone()
        if not game or game['mode'] != 'A' or game['status'] != 'lobby' or game['closing_reason']:
            raise HistoryError('대기 중인 A 게임이 아닙니다.')
        cursor.execute('''INSERT INTO river_auth_users (id,model_provider,model_name)
                          VALUES (%s,'upstage','solar-mini4') ON DUPLICATE KEY UPDATE id=id''',
                       (secrets.token_hex(16),))
        cursor.execute("SELECT id FROM river_auth_users WHERE model_provider='upstage' AND model_name='solar-mini4'")
        ai_id = cursor.fetchone()['id']
        cursor.execute('''INSERT INTO river_game_participants
                          (participant_id,game_id,user_id,seat_no,joined_at)
                          VALUES (%s,%s,%s,%s,%s)''',
                       (participant_id, game_id, ai_id, seat_no, joined_at))
        if room is not None:
            _write_snapshot(cursor, room)


def save_hand_progress(room):
    """Write new hand facts and completion in one transaction.

    Caller serializes room transitions and pauses the room after any failure,
    since an interrupted commit can have an unknown outcome.
    """
    timestamp = lambda value: datetime.fromtimestamp(value, timezone.utc).replace(tzinfo=None)
    game_id, hand_id = room['gameId'], room['historyHandId']
    players = {p['id']: p['historyId'] for p in room['players']}
    events = room['handEvents']
    with connect() as db, db.cursor() as cursor:
        cursor.execute('SELECT status FROM river_games WHERE game_id=%s FOR UPDATE', (game_id,))
        game = cursor.fetchone()
        if not game or game['status'] not in ('lobby', 'playing'):
            raise HistoryError('진행 중인 게임을 확인할 수 없습니다.')
        cursor.execute('UPDATE river_games SET status=%s WHERE game_id=%s', ('playing', game_id))
        cursor.execute('SELECT game_id,hand_no FROM river_hands WHERE hand_id=%s FOR UPDATE', (hand_id,))
        hand = cursor.fetchone()
        if hand is None:
            cursor.execute('''INSERT INTO river_hands
                (hand_id,game_id,hand_no,small_blind,big_blind,started_at)
                VALUES (%s,%s,%s,%s,%s,%s)''',
                (hand_id, game_id, room['handNumber'], room['smallBlind'], room['bigBlind'],
                 timestamp(room['handStartedAt'])))
            for player in room['handStartingPlayers']:
                cursor.execute('''INSERT INTO river_hand_participants
                    (hand_id,participant_id,starting_chips,position_names) VALUES (%s,%s,%s,%s)''',
                    (hand_id, players[player['id']], player['starting_chips'],
                     json.dumps(player['position_names'], ensure_ascii=False)))
        elif hand['game_id'] != game_id or hand['hand_no'] != room['handNumber']:
            raise HistoryError('핸드가 게임과 일치하지 않습니다.')
        cursor.execute('SELECT COALESCE(MAX(sequence_no),0) AS last_sequence FROM river_hand_events WHERE hand_id=%s',
                       (hand_id,))
        last_sequence = cursor.fetchone()['last_sequence']
        if last_sequence > len(events):
            raise HistoryError('저장된 행동 순서가 현재 핸드보다 앞섭니다.')
        for event in events[last_sequence:]:
            if event['sequence_no'] != last_sequence + 1:
                raise HistoryError('행동 기록의 순서가 올바르지 않습니다.')
            actor = players[event['participant_id']] if event['participant_id'] else None
            cursor.execute('''INSERT INTO river_hand_events
                (hand_id,sequence_no,participant_id,event_type,payload,occurred_at)
                VALUES (%s,%s,%s,%s,%s,%s)''',
                (hand_id, event['sequence_no'], actor, event['event_type'],
                 json.dumps(event['payload'], ensure_ascii=False), timestamp(event['occurred_at'])))
            last_sequence += 1
        if room['phase'] == 'showdown':
            reason = 'fold_win' if room['result']['foldWin'] else 'showdown'
            cursor.execute('UPDATE river_hands SET ended_at=%s,end_reason=%s WHERE hand_id=%s',
                           (timestamp(room['handEndedAt']), reason, hand_id))
        _write_snapshot(cursor, room)


def save_snapshot(room):
    with connect() as db, db.cursor() as cursor:
        cursor.execute("SELECT game_id FROM river_games WHERE game_id=%s AND status IN ('lobby','playing') FOR UPDATE",
                       (room['gameId'],))
        if not cursor.fetchone():
            raise HistoryError('진행 중인 게임을 확인할 수 없습니다.')
        _write_snapshot(cursor, room)


def save_room_lifecycle(room, left_participants=(), *, finished=False):
    """Persist host, closing status, departed seats and recovery state together."""
    with connect() as db, db.cursor() as cursor:
        cursor.execute("SELECT game_id FROM river_games WHERE game_id=%s AND status IN ('lobby','playing') FOR UPDATE",
                       (room['gameId'],))
        if not cursor.fetchone():
            raise HistoryError('진행 중인 게임을 확인할 수 없습니다.')
        host = next(p for p in room['players'] if p['id'] == room['hostId'])
        cursor.execute('''UPDATE river_games SET host_id=%s,closing_reason=%s,closing_requested_at=%s,
                          status=%s,ended_at=%s WHERE game_id=%s''',
                       (host['userId'], room.get('closingReason'),
                        datetime.fromtimestamp(room['closingAt'], timezone.utc).replace(tzinfo=None) if room.get('closingAt') else None,
                        'finished' if finished else ('lobby' if room['phase'] == 'lobby' else 'playing'),
                        datetime.now(timezone.utc).replace(tzinfo=None) if finished else None, room['gameId']))
        for participant in left_participants:
            cursor.execute('''UPDATE river_game_participants SET left_at=UTC_TIMESTAMP(6)
                              WHERE game_id=%s AND participant_id=%s AND left_at IS NULL''',
                           (room['gameId'], participant['historyId']))
        _write_snapshot(cursor, room)


def load_active_snapshots():
    with connect() as db, db.cursor() as cursor:
        cursor.execute('''SELECT g.game_id,g.room_code,s.snapshot_version,s.state
            FROM river_games g LEFT JOIN river_game_snapshots s ON s.game_id=g.game_id
            WHERE g.status IN ('lobby','playing')''')
        rows = cursor.fetchall()
        result = []
        for row in rows:
            if row['snapshot_version'] != 1:
                raise HistoryError('지원하지 않는 게임 복구 상태입니다.')
            state = json.loads(row['state']) if isinstance(row['state'], str) else row['state']
            if state.get('gameId') != row['game_id'] or state.get('code') != row['room_code']:
                raise HistoryError('게임 복구 상태가 일치하지 않습니다.')
            result.append(state)
        return result


def record_a_entry(game_id, user_id, participant_id, seat_no, joined_at, room=None):
    """Record an entry and its last-game pointer in one database transaction.

    The caller must separately confirm that the actual room and seat are valid.
    A reconnect keeps its existing participant ID and original join time.
    """
    if not isinstance(seat_no, int) or isinstance(seat_no, bool) or not 1 <= seat_no <= 9:
        raise HistoryError('좌석 번호가 올바르지 않습니다.')
    with connect() as db, db.cursor() as cursor:
        # All entry paths lock the game before the account.
        cursor.execute('SELECT mode,status,closing_reason FROM river_games WHERE game_id=%s FOR UPDATE', (game_id,))
        game = cursor.fetchone()
        if not game or game['mode'] != 'A' or game['status'] not in ('lobby', 'playing'):
            raise HistoryError('참가할 수 있는 A 게임이 아닙니다.')
        cursor.execute('SELECT id,model_provider FROM river_auth_users WHERE id=%s FOR UPDATE', (user_id,))
        user = cursor.fetchone()
        if not user or user['model_provider'] is not None:
            raise HistoryError('사람 계정을 확인할 수 없습니다.')
        cursor.execute('''SELECT participant_id,seat_no FROM river_game_participants
                          WHERE game_id=%s AND user_id=%s AND left_at IS NULL FOR UPDATE''', (game_id, user_id))
        participant = cursor.fetchone()
        if participant:
            if participant['participant_id'] != participant_id or participant['seat_no'] != seat_no:
                raise HistoryError('기존 참가자의 좌석이 일치하지 않습니다.')
        else:
            if game['status'] != 'lobby' or game['closing_reason']:
                raise HistoryError('진행 중인 게임에는 새로 참가할 수 없습니다.')
            cursor.execute('''INSERT INTO river_game_participants
                              (participant_id,game_id,user_id,seat_no,joined_at)
                              VALUES (%s,%s,%s,%s,%s)''',
                           (participant_id, game_id, user_id, seat_no, joined_at))
        cursor.execute('UPDATE river_auth_users SET last_a_game_id=%s WHERE id=%s', (game_id, user_id))
        if room is not None:
            _write_snapshot(cursor, room)
        return participant_id


def last_a_entry(user_id):
    """Return the last recorded A game and its current seat, if any."""
    with connect() as db, db.cursor() as cursor:
        cursor.execute('''SELECT g.game_id,g.room_code,g.status,g.closing_reason,
                                 p.participant_id,p.seat_no
                          FROM river_auth_users u
                          LEFT JOIN river_games g ON g.game_id=u.last_a_game_id AND g.mode='A'
                          LEFT JOIN river_game_participants p
                            ON p.game_id=g.game_id AND p.user_id=u.id AND p.left_at IS NULL
                          WHERE u.id=%s AND u.model_provider IS NULL''', (user_id,))
        row = cursor.fetchone()
        if not row or row['game_id'] is None:
            return None
        return row
