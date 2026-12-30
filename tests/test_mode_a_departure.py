import asyncio
import time
import unittest
from unittest.mock import patch

from backend.domain.game import GameError
from backend.infra.rooms import rooms
from backend.services import game


class ModeADepartureTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.settings = patch.dict('os.environ', {'RIVER_HISTORY_ENABLED': ''})
        self.settings.start()
        self.codes = []

    async def asyncTearDown(self):
        for task in list(rooms.tasks):
            task.cancel()
        await asyncio.gather(*list(rooms.tasks), return_exceptions=True)
        for code in self.codes:
            rooms.rooms.pop(code, None)
        self.settings.stop()

    async def create(self, ai=False):
        host = await game.create_room('host', ai, 'host')
        self.codes.append(host['code'])
        return host, rooms.rooms[host['code']]

    async def test_voluntary_leave_rejoin_preserves_balance_including_zero(self):
        host, room = await self.create()
        guest = await game.join_room(host['code'], 'guest', 'guest')
        for balance in (730, 0, 1450):
            participant = next(p for p in room['players'] if p['id'] == guest['id'])
            participant['chips'] = balance
            await game.leave_room(host['code'], guest['id'], 'guest')
            self.assertIn(host['code'], rooms.rooms)
            self.assertEqual(room['departedPlayers']['guest']['chips'], balance)
            guest = await game.join_room(host['code'], 'guest', 'guest')
            self.assertEqual(next(p for p in room['players'] if p['id'] == guest['id'])['chips'], balance)
            self.assertNotIn('guest', room['departedPlayers'])

    async def test_different_rooms_do_not_share_departed_balances(self):
        first, first_room = await self.create()
        second, second_room = await self.create()
        a = await game.join_room(first['code'], 'guest', 'guest')
        b = await game.join_room(second['code'], 'guest', 'guest')
        next(p for p in first_room['players'] if p['id'] == a['id'])['chips'] = 750
        next(p for p in second_room['players'] if p['id'] == b['id'])['chips'] = 300
        await game.leave_room(first['code'], a['id'], 'guest')
        await game.leave_room(second['code'], b['id'], 'guest')
        b = await game.join_room(second['code'], 'guest', 'guest')
        a = await game.join_room(first['code'], 'guest', 'guest')
        self.assertEqual(next(p for p in first_room['players'] if p['id'] == a['id'])['chips'], 750)
        self.assertEqual(next(p for p in second_room['players'] if p['id'] == b['id'])['chips'], 300)

    async def test_rejoin_while_hand_is_settling_keeps_seat_and_new_host(self):
        host, room = await self.create()
        guest = await game.join_room(host['code'], 'guest', 'guest')
        with patch.object(game, 'schedule'), patch.object(game, 'schedule_chat'):
            await game.take_action(host['code'], host['id'], 'start', None, 0, user_id='host')
            chips = room['players'][0]['chips']
            await game.leave_room(host['code'], host['id'], 'host')
            self.assertEqual(room['hostId'], guest['id'])
            returned = await game.join_room(host['code'], 'host', 'host')
        self.assertEqual(returned['id'], host['id'])
        self.assertFalse(room['players'][0].get('leaving'))
        self.assertEqual(room['players'][0]['chips'], chips)
        self.assertEqual(room['hostId'], guest['id'])

    async def test_disconnect_threshold_and_rejoin(self):
        host, room = await self.create()
        guest = await game.join_room(host['code'], 'guest', 'guest')
        participant = next(p for p in room['players'] if p['id'] == guest['id'])
        participant['chips'] = 670
        participant['lastSeen'] = time.time() - game.DISCONNECT_SECONDS + 5
        with patch.object(game, 'DISCONNECT_CHECK_SECONDS', .01):
            monitor = asyncio.create_task(game.monitor_connections())
            try:
                await asyncio.sleep(.03)
                self.assertIn(participant, room['players'])
                participant['lastSeen'] = time.time() - game.DISCONNECT_SECONDS - 1
                for _ in range(50):
                    if participant not in room['players']:
                        break
                    await asyncio.sleep(.01)
                self.assertNotIn(participant, room['players'])
                self.assertEqual(room['departedPlayers']['guest']['chips'], 670)
            finally:
                monitor.cancel()
                await asyncio.gather(monitor, return_exceptions=True)
        returned = await game.join_room(None, 'guest', 'guest', invitation_game_id=room['gameId'])
        self.assertEqual(next(p for p in room['players'] if p['id'] == returned['id'])['chips'], 670)

    async def test_multiple_simultaneous_timeouts_are_counted_together(self):
        host, room = await self.create()
        await game.join_room(host['code'], 'guest', 'guest')
        for participant in room['players']:
            participant['lastSeen'] = time.time() - game.DISCONNECT_SECONDS - 1
        with patch.object(game, 'DISCONNECT_CHECK_SECONDS', .01):
            monitor = asyncio.create_task(game.monitor_connections())
            try:
                for _ in range(50):
                    if host['code'] not in rooms.rooms:
                        break
                    await asyncio.sleep(.01)
                self.assertNotIn(host['code'], rooms.rooms)
            finally:
                monitor.cancel()
                await asyncio.gather(monitor, return_exceptions=True)

    async def test_last_human_leaving_closes_even_if_ai_remains(self):
        host, room = await self.create(ai=True)
        await game.leave_room(host['code'], host['id'], 'host')
        self.assertNotIn(host['code'], rooms.rooms)
        with self.assertRaises(GameError):
            await game.join_room(None, 'host', 'host', invitation_game_id=room['gameId'])

    async def test_last_human_departure_finishes_active_hand_before_close(self):
        host, room = await self.create(ai=True)
        with patch.object(game, 'schedule'), patch.object(game, 'schedule_chat'):
            await game.take_action(host['code'], host['id'], 'start', None, 0, user_id='host')
            await game.leave_room(host['code'], host['id'], 'host')
            self.assertIn(host['code'], rooms.rooms)
            self.assertTrue(room['closingReason'])
            await game.auto_disconnected_turn(room, room['version'], host['id'], 0)
            ai = next(p for p in room['players'] if p['ai'])
            game.game.act(room, ai['id'], 'fold')
            self.assertEqual(room['phase'], 'showdown')
            self.assertIsNotNone(room['result'])
        with patch.object(game, 'NEXT_HAND_SECONDS', .01):
            game.schedule(room)
            for _ in range(50):
                if host['code'] not in rooms.rooms:
                    break
                await asyncio.sleep(.01)
        self.assertNotIn(host['code'], rooms.rooms)

    async def test_concurrent_rejoin_does_not_duplicate_seat_or_chips(self):
        host, room = await self.create()
        guest = await game.join_room(host['code'], 'guest', 'guest')
        next(p for p in room['players'] if p['id'] == guest['id'])['chips'] = 425
        await game.leave_room(host['code'], guest['id'], 'guest')
        first, second = await asyncio.gather(
            game.join_room(host['code'], 'guest', 'guest'),
            game.join_room(None, 'guest', 'guest', invitation_game_id=room['gameId']),
        )
        self.assertEqual(first['id'], second['id'])
        matches = [p for p in room['players'] if p.get('userId') == 'guest']
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]['chips'], 425)


if __name__ == '__main__':
    unittest.main()
