import unittest

from backend.domain import game


class BettingPresetEngineTests(unittest.TestCase):
    def setup_room(self):
        room = game.create_room('first', '1234')
        room['players'].append(game.player('second'))
        game.start_hand(room)
        return room

    def test_raise_amount_is_the_round_total_not_the_amount_added(self):
        room = self.setup_room()
        room['pot'] = 100
        first = room['players'][0]
        before = first['chips']
        # A 25-chip raise over the current 20-chip bet targets 45.
        game.act(room, first['id'], 'raise', 45)
        self.assertEqual(first['streetBet'], 45)
        self.assertEqual(before - first['chips'], 35)
        event = room['handEvents'][-1]['payload']
        self.assertEqual((event['pot_before'], event['chips_added'], event['street_total_after']), (100, 35, 45))

    def test_short_raise_is_allowed_only_when_it_is_all_in(self):
        room = self.setup_room()
        first = room['players'][0]
        first['chips'] = 20
        game.act(room, first['id'], 'raise', 30)
        self.assertEqual(first['streetBet'], 30)
        self.assertTrue(first['allIn'])

        room = self.setup_room()
        with self.assertRaises(game.GameError):
            game.act(room, room['players'][0]['id'], 'raise', 30)


if __name__ == '__main__':
    unittest.main()
