import asyncio
import time
import unittest
from unittest.mock import patch

from backend.domain.game import GameError
from backend.infra.rooms import rooms
from backend.services import game


class RoomLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.created_codes = []
        self.settings = patch.dict('os.environ', {'RIVER_HISTORY_ENABLED': ''})
        self.settings.start()

    async def asyncTearDown(self):
        for task in list(rooms.tasks):
            task.cancel()
        await asyncio.gather(*list(rooms.tasks), return_exceptions=True)
        for code in self.created_codes:
            rooms.rooms.pop(code, None)
        self.settings.stop()

    async def room(self):
        host = await game.create_room('host', False, 'host')
        self.created_codes.append(host['code'])
        return host

    async def test_host_departure_transfers_to_remaining_player(self):
        host = await self.room()
        guest = await game.join_room(host['code'], 'guest', 'guest')
        third = await game.join_room(host['code'], 'third', 'third')
        await game.leave_room(host['code'], host['id'], 'host')
        room = rooms.rooms[host['code']]
        self.assertEqual(room['hostId'], guest['id'])
        self.assertIsNone(room.get('closingReason'))
        self.assertEqual([p['id'] for p in room['players']], [guest['id'], third['id']])

    async def test_host_leaves_mid_hand_with_three_humans(self):
        host = await self.room()
        guest = await game.join_room(host['code'], 'guest', 'guest')
        third = await game.join_room(host['code'], 'third', 'third')
        with patch.object(game, 'DEAL_SECONDS', 0), patch.object(game, 'TURN_TRANSITION_SECONDS', 0), \
             patch.object(game, 'schedule_chat'):
            await game.take_action(host['code'], host['id'], 'start', None, 0, user_id='host')
            room = rooms.rooms[host['code']]
            await game.leave_room(host['code'], host['id'], 'host')
            self.assertEqual(room['hostId'], guest['id'])
            self.assertFalse(room.get('closingReason'))
            self.assertTrue(room['players'][0]['leaving'])
            view = await game.get_state(host['code'], guest['id'], 'guest')
            self.assertTrue(next(p for p in view['players'] if p['id'] == guest['id'])['isHost'])
            with self.assertRaises(GameError):
                await game.set_auto_start(host['code'], third['id'], True, 'third')
            await game.set_auto_start(host['code'], guest['id'], True, 'guest')
            await game.set_auto_start(host['code'], guest['id'], False, 'guest')
            for _ in range(40):
                if len(room['handEvents']) > 2:
                    break
                await asyncio.sleep(.01)
            self.assertEqual(room['handEvents'][2]['payload']['decision_source'], 'disconnect_auto')
            for participant, user in ((guest, 'guest'), (third, 'third')):
                await game.take_action(host['code'], participant['id'], 'fold', None, 1, user_id=user)
            self.assertEqual(room['phase'], 'showdown')
            self.assertEqual([p['id'] for p in room['players']], [guest['id'], third['id']])
            with self.assertRaises(GameError):
                await game.take_action(host['code'], third['id'], 'start', None, 1, user_id='third')
            await game.take_action(host['code'], guest['id'], 'start', None, 1, user_id='guest')
            self.assertEqual(room['handNumber'], 2)

    async def test_disconnected_host_is_replaced_at_threshold(self):
        host = await self.room()
        guest = await game.join_room(host['code'], 'guest', 'guest')
        await game.join_room(host['code'], 'third', 'third')
        room = rooms.rooms[host['code']]
        old_host = room['players'][0]
        room['players'][0]['lastSeen'] = time.time() - game.DISCONNECT_SECONDS - 1
        with patch.object(game, 'DISCONNECT_CHECK_SECONDS', .01):
            monitor = asyncio.create_task(game.monitor_connections())
            try:
                for _ in range(40):
                    if old_host.get('leaving'):
                        break
                    await asyncio.sleep(.01)
                self.assertTrue(old_host['leaving'])
                self.assertEqual(room['hostId'], guest['id'])
                self.assertNotIn(old_host, room['players'])
                self.assertEqual(room['departedPlayers']['host']['chips'], 1000)
            finally:
                monitor.cancel()
                await asyncio.gather(monitor, return_exceptions=True)

    async def test_successor_prefers_connected_human_over_ai_or_disconnected_human(self):
        host = await game.create_room('host', True, 'host')
        self.created_codes.append(host['code'])
        guest = await game.join_room(host['code'], 'guest', 'guest')
        third = await game.join_room(host['code'], 'third', 'third')
        room = rooms.rooms[host['code']]
        room['players'][2]['disconnected'] = True
        await game.leave_room(host['code'], host['id'], 'host')
        self.assertEqual(room['hostId'], third['id'])
        self.assertTrue(next(p for p in room['players'] if p['id'] == guest['id'])['disconnected'])

    async def test_one_human_left_keeps_room_until_last_person_leaves(self):
        host = await self.room()
        guest = await game.join_room(host['code'], 'guest', 'guest')
        with patch.object(game, 'DEAL_SECONDS', 0), patch.object(game, 'TURN_TRANSITION_SECONDS', 0), \
             patch.object(game, 'NEXT_HAND_SECONDS', 0.05), patch.object(game, 'schedule_chat'):
            await game.take_action(host['code'], host['id'], 'start', None, 0, user_id='host')
            room = rooms.rooms[host['code']]
            await game.leave_room(host['code'], host['id'], 'host')
            self.assertEqual(room['hostId'], guest['id'])
            self.assertFalse(room.get('closingReason'))
            self.assertIn(host['code'], rooms.rooms)
            await asyncio.sleep(.02)
            self.assertEqual(room['handEvents'][2]['payload']['decision_source'], 'disconnect_auto')
            await game.take_action(host['code'], guest['id'], 'fold', None, 1, user_id='guest')
            self.assertEqual(room['phase'], 'showdown')
            self.assertIn(host['code'], rooms.rooms)
            self.assertEqual(room['departedPlayers']['host']['chips'], room['result']['players'][0]['payout'] + 980)
            settled_chips = room['departedPlayers']['host']['chips']
            returned = await game.join_room(host['code'], 'host', 'host')
            self.assertEqual(next(p for p in room['players'] if p['id'] == returned['id'])['chips'], settled_chips)
            await game.leave_room(host['code'], returned['id'], 'host')
            await game.leave_room(host['code'], guest['id'], 'guest')
            self.assertNotIn(host['code'], rooms.rooms)

    async def test_closing_in_lobby_is_immediate_and_host_only(self):
        host = await self.room()
        guest = await game.join_room(host['code'], 'guest', 'guest')
        with self.assertRaises(GameError):
            await game.close_room(host['code'], guest['id'], 'guest')
        await game.close_room(host['code'], host['id'], 'host')
        self.assertNotIn(host['code'], rooms.rooms)

    async def test_nine_seats_and_tenth_rejected(self):
        host = await self.room()
        for index in range(1, 9):
            await game.join_room(host['code'], f'player{index}', f'user{index}')
        with self.assertRaises(GameError):
            await game.join_room(host['code'], 'tenth', 'tenth')
        room = rooms.rooms[host['code']]
        with patch.object(game, 'schedule'), patch.object(game, 'schedule_chat'):
            await game.take_action(host['code'], host['id'], 'start', None, 0, user_id='host')
        self.assertEqual(len(room['handStartingPlayers']), 9)
        positions = [p['position_names'] for p in room['handStartingPlayers']]
        self.assertEqual(sum('BTN' in p for p in positions), 1)
        self.assertEqual(sum('SB' in p for p in positions), 1)
        self.assertEqual(sum('BB' in p for p in positions), 1)

    async def test_disconnect_threshold_triggers_call(self):
        host = await self.room()
        await game.join_room(host['code'], 'guest', 'guest')
        room = rooms.rooms[host['code']]
        with patch.object(game, 'DEAL_SECONDS', 0), patch.object(game, 'TURN_TRANSITION_SECONDS', 0), \
             patch.object(game, 'DISCONNECT_CHECK_SECONDS', .01), patch.object(game, 'schedule_chat'):
            await game.take_action(host['code'], host['id'], 'start', None, 0, user_id='host')
            room['players'][0]['lastSeen'] = time.time() - game.DISCONNECT_SECONDS - 1
            monitor = asyncio.create_task(game.monitor_connections())
            try:
                for _ in range(40):
                    if len(room['handEvents']) > 2:
                        break
                    await asyncio.sleep(.01)
                self.assertTrue(room['players'][0]['disconnected'])
                event = room['handEvents'][2]
                self.assertEqual(event['payload']['action'], 'call')
                self.assertEqual(event['payload']['decision_source'], 'disconnect_auto')
                self.assertEqual(event['payload']['chips_added'], 10)
            finally:
                monitor.cancel()
                await asyncio.gather(monitor, return_exceptions=True)

    async def test_disconnected_player_is_not_dealt_a_new_hand(self):
        host = await self.room()
        await game.join_room(host['code'], 'guest', 'guest')
        await game.join_room(host['code'], 'third', 'third')
        room = rooms.rooms[host['code']]
        room['players'][1]['disconnected'] = True
        with patch.object(game, 'schedule'), patch.object(game, 'schedule_chat'):
            await game.take_action(host['code'], host['id'], 'start', None, 0, user_id='host')
        self.assertFalse(room['players'][1]['holeCards'])
        self.assertEqual(len(room['handStartingPlayers']), 2)


if __name__ == '__main__':
    unittest.main()
