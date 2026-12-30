import asyncio
import unittest
from unittest.mock import patch

from backend.domain import game as domain
from backend.infra.rooms import rooms
from backend.services import game


class InvitationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.settings = patch.dict('os.environ', {'RIVER_HISTORY_ENABLED': ''})
        self.settings.start()
        self.codes = []

    async def asyncTearDown(self):
        for code in self.codes:
            rooms.rooms.pop(code, None)
        self.settings.stop()

    async def create_room(self):
        host = await game.create_room('host', False, 'host')
        self.codes.append(host['code'])
        return host, rooms.rooms[host['code']]

    async def test_invitation_joins_target_and_uses_authenticated_user(self):
        host, room = await self.create_room()
        self.assertEqual(domain.view(room, host['id'])['gameId'], room['gameId'])
        guest = await game.join_room(None, 'guest', 'guest-id', invitation_game_id=room['gameId'])
        self.assertEqual(guest['code'], host['code'])
        self.assertEqual(room['players'][1]['userId'], 'guest-id')

    async def test_old_invitation_cannot_enter_reused_room_code(self):
        host, old_room = await self.create_room()
        old_game_id = old_room['gameId']
        new_room = domain.create_room('new host', host['code'])
        rooms.rooms[host['code']] = new_room
        self.assertNotEqual(new_room['gameId'], old_game_id)
        with self.assertRaises(domain.GameError):
            await game.join_room(None, 'guest', 'guest-id', invitation_game_id=old_game_id)
        self.assertEqual(len(new_room['players']), 1)

    async def test_closing_and_full_rooms_reject_new_invitees(self):
        host, room = await self.create_room()
        room['closingReason'] = 'host_request'
        with self.assertRaises(domain.GameError):
            await game.join_room(None, 'guest', 'guest-id', invitation_game_id=room['gameId'])
        with self.assertRaises(domain.GameError):
            await game.join_room(host['code'], 'guest', 'guest-id')
        room.pop('closingReason')
        room['phase'] = 'lobby'
        for index in range(8):
            await game.join_room(host['code'], f'p{index}', f'user{index}')
        with self.assertRaises(domain.GameError):
            await game.join_room(None, 'guest', 'guest-id', invitation_game_id=room['gameId'])

    async def test_mid_hand_invitee_waits_until_next_hand(self):
        host, room = await self.create_room()
        await game.join_room(host['code'], 'other', 'other-id')
        domain.start_hand(room)
        before_turn = room['players'][room['turnIndex']]['id']
        before_pot = room['pot']
        guest = await game.join_room(None, 'guest', 'guest-id', invitation_game_id=room['gameId'])
        p = next(p for p in room['players'] if p['id'] == guest['id'])
        self.assertTrue(p['waitingNextHand'])
        self.assertTrue(p['folded'])
        self.assertEqual(p['holeCards'], [])
        self.assertEqual(p['chips'], 1000)
        self.assertEqual(room['players'][room['turnIndex']]['id'], before_turn)
        self.assertEqual(room['pot'], before_pot)
        domain.act(room, before_turn, 'fold')
        self.assertEqual(room['phase'], 'showdown')
        self.assertEqual(p['chips'], 1000)
        self.assertFalse(next(r for r in room['result']['players'] if r['id'] == guest['id'])['played'])
        domain.start_hand(room)
        self.assertFalse(p.get('waitingNextHand', False))
        self.assertEqual(len(p['holeCards']), 2)

    async def test_join_after_settlement_has_no_result_for_new_player(self):
        host, room = await self.create_room()
        await game.join_room(host['code'], 'other', 'other-id')
        domain.start_hand(room)
        domain.act(room, room['players'][room['turnIndex']]['id'], 'fold')
        guest = await game.join_room(host['code'], 'guest', 'guest-id')
        view = domain.view(room, guest['id'])
        self.assertTrue(next(p for p in view['players'] if p['id'] == guest['id'])['waitingNextHand'])
        self.assertFalse(any(p['id'] == guest['id'] for p in view['result']['players']))

    async def test_showdown_join_rechecks_auto_start(self):
        host, room = await self.create_room()
        await game.join_room(host['code'], 'other', 'other-id')
        domain.start_hand(room)
        domain.act(room, room['players'][room['turnIndex']]['id'], 'fold')
        with patch.object(game, 'schedule') as schedule:
            await game.join_room(host['code'], 'guest', 'guest-id')
        schedule.assert_called_once_with(room)

    async def test_sorted_seats_preserve_turn_with_history_enabled(self):
        host, room = await self.create_room()
        other = await game.join_room(host['code'], 'other', 'other-id')
        room['players'][0]['seatNo'] = 1
        room['players'][1]['seatNo'] = 3
        domain.start_hand(room)
        room['turnIndex'] = 1
        with patch.object(game, 'history_enabled', return_value=True), patch.object(game.history, 'record_a_entry'):
            guest = await game.join_room(host['code'], 'guest', 'guest-id')
        self.assertEqual(room['players'][1]['id'], guest['id'])
        self.assertEqual(room['players'][room['turnIndex']]['id'], other['id'])

    async def test_join_at_each_hand_phase_preserves_settlement(self):
        for phase in ('preflop', 'flop', 'turn', 'river', 'revealing'):
            with self.subTest(phase=phase):
                host, room = await self.create_room()
                await game.join_room(host['code'], 'other', 'other-' + phase)
                domain.start_hand(room)
                while room['phase'] != phase:
                    actor = room['players'][room['turnIndex']]
                    owed = room['currentBet'] - actor['streetBet']
                    domain.act(room, actor['id'], 'call' if owed else 'check')
                total_before = sum(p['chips'] for p in room['players']) + room['pot']
                guest = await game.join_room(host['code'], 'guest', 'guest-' + phase)
                while room['phase'] != 'showdown':
                    if room['phase'] == 'revealing':
                        domain.reveal_step(room)
                    else:
                        actor = room['players'][room['turnIndex']]
                        owed = room['currentBet'] - actor['streetBet']
                        domain.act(room, actor['id'], 'call' if owed else 'check')
                newcomer = next(p for p in room['players'] if p['id'] == guest['id'])
                result = next(p for p in room['result']['players'] if p['id'] == guest['id'])
                self.assertEqual(newcomer['chips'], 1000)
                self.assertEqual((result['played'], result['payout'], result['refund']), (False, 0, 0))
                self.assertEqual(sum(p['chips'] for p in room['players']), total_before + 1000)
                domain.start_hand(room)
                self.assertEqual(len(newcomer['holeCards']), 2)

    async def test_simultaneous_join_for_last_seat(self):
        host, room = await self.create_room()
        for index in range(7):
            await game.join_room(host['code'], f'p{index}', f'user{index}')
        domain.start_hand(room)
        results = await asyncio.gather(
            game.join_room(host['code'], 'first', 'first'),
            game.join_room(None, 'second', 'second', invitation_game_id=room['gameId']),
            return_exceptions=True,
        )
        self.assertEqual(sum(isinstance(result, dict) for result in results), 1)
        self.assertEqual(sum(isinstance(result, domain.GameError) for result in results), 1)
        self.assertEqual(len(room['players']), 9)


if __name__ == '__main__':
    unittest.main()
