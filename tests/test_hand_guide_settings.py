import unittest
from unittest.mock import patch

from pydantic import ValidationError
from backend.api.game import Create
from backend.infra.rooms import rooms
from backend.services import game


class HandGuideSettingsTests(unittest.IsolatedAsyncioTestCase):
    async def test_setting_is_default_off_and_shared_with_invited_players(self):
        with patch.dict('os.environ', {'RIVER_HISTORY_ENABLED': ''}):
            created = await game.create_room('host', False, 'host')
            enabled = await game.create_room('host', False, 'other-host', show_hand_probabilities=True)
            try:
                self.assertFalse((await game.get_state(created['code'], created['id'], 'host'))['showHandProbabilities'])
                guest = await game.join_room(None, 'guest', 'guest', invitation_game_id=rooms.rooms[enabled['code']]['gameId'])
                for player, user in ((enabled, 'other-host'), (guest, 'guest')):
                    state = await game.get_state(enabled['code'], player['id'], user)
                    self.assertTrue(state['showHandProbabilities'])
                # Existing snapshots without the field stay compatible and default off.
                rooms.rooms[enabled['code']].pop('showHandProbabilities')
                self.assertFalse((await game.get_state(enabled['code'], guest['id'], 'guest'))['showHandProbabilities'])
            finally:
                rooms.rooms.pop(created['code'], None)
                rooms.rooms.pop(enabled['code'], None)

    def test_create_api_requires_an_actual_boolean(self):
        self.assertFalse(Create(name='player').showHandProbabilities)
        self.assertTrue(Create(name='player', showHandProbabilities=True).showHandProbabilities)
        with self.assertRaises(ValidationError):
            Create(name='player', showHandProbabilities='true')


if __name__ == '__main__':
    unittest.main()
