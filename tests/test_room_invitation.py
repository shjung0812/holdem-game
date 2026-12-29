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

    async def test_closing_full_and_started_rooms_reject_new_invitees(self):
        host, room = await self.create_room()
        room['closingReason'] = 'host_request'
        with self.assertRaises(domain.GameError):
            await game.join_room(None, 'guest', 'guest-id', invitation_game_id=room['gameId'])
        room.pop('closingReason')
        room['phase'] = 'preflop'
        with self.assertRaises(domain.GameError):
            await game.join_room(None, 'guest', 'guest-id', invitation_game_id=room['gameId'])
        room['phase'] = 'lobby'
        for index in range(8):
            await game.join_room(host['code'], f'p{index}', f'user{index}')
        with self.assertRaises(domain.GameError):
            await game.join_room(None, 'guest', 'guest-id', invitation_game_id=room['gameId'])


if __name__ == '__main__':
    unittest.main()
