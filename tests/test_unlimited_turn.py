import unittest
from unittest.mock import patch

from backend.domain import game as domain
from backend.infra.rooms import rooms
from backend.services import game


class UnlimitedTurnTests(unittest.IsolatedAsyncioTestCase):
    async def test_human_can_act_after_previous_deadline(self):
        room = domain.create_room('플레이어', '2468', ai=True)
        rooms.rooms['2468'] = room
        try:
            with patch.object(game.time, 'time', return_value=1000) as clock, \
                 patch.object(game, 'schedule_chat'), \
                 patch.object(rooms, 'launch', side_effect=lambda coroutine: coroutine.close()) as launch:
                await game.take_action('2468', room['hostId'], 'start', None, 0)
                self.assertEqual(room['players'][room['turnIndex']]['id'], room['hostId'])
                self.assertIsNone(room['turnEndsAt'])
                launch.assert_not_called()
                version = room['turnVersion']
                clock.return_value = 1001
                with self.assertRaises(domain.GameError):
                    await game.take_action('2468', room['hostId'], 'call', None, 1, version)
                clock.return_value = 1300
                view = await game.get_state('2468', room['hostId'])
                self.assertIsNone(view['turnEndsAt'])
                self.assertFalse(room['players'][0]['folded'])
                await game.take_action('2468', room['hostId'], 'call', None, 1, version)
                self.assertTrue(room['lastAction']['action'].startswith('콜'))
        finally:
            rooms.rooms.pop('2468', None)


if __name__ == '__main__':
    unittest.main()
