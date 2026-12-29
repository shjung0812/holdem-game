import unittest

from backend.domain import game


class HandEventTests(unittest.TestCase):
    def test_fold_records_blinds_action_and_award_in_order(self):
        room = game.create_room('first', '1234')
        room['players'].append(game.player('second'))
        game.start_hand(room)
        first, second = room['players']
        self.assertEqual(room['handStartingPlayers'][0]['position_names'], ['BTN', 'SB'])
        self.assertEqual(room['handStartingPlayers'][1]['position_names'], ['BB'])
        self.assertEqual([event['payload']['chips_added'] for event in room['handEvents']], [10, 20])
        game.act(room, first['id'], 'raise', 100)
        game.act(room, second['id'], 'fold')
        events = room['handEvents']
        self.assertEqual([event['sequence_no'] for event in events], list(range(1, len(events) + 1)))
        self.assertEqual(events[2]['payload']['pot_before'], 30)
        self.assertEqual(events[2]['payload']['chips_added'], 90)
        self.assertEqual(events[3]['payload']['decision_source'], 'participant')
        self.assertEqual([event['payload'] for event in events[4:]],
                         [{'pot_no': 0, 'amount': 40}, {'pot_no': 1, 'amount': 80}])
        self.assertNotIn('holeCards', str(events))

    def test_short_blind_and_reveal_order(self):
        room = game.create_room('first', '1234')
        room['players'].append(game.player('second'))
        room['players'][0]['chips'] = 5
        game.start_hand(room)
        while room['phase'] == 'revealing':
            game.reveal_step(room)
        events = room['handEvents']
        self.assertEqual(events[0]['payload']['chips_added'], 5)
        self.assertTrue(events[0]['payload']['is_all_in'])
        revealed = [event for event in events if event['event_type'] == 'board_reveal']
        self.assertEqual([len(event['payload']['cards']) for event in revealed], [3, 4, 5])
        self.assertTrue(all('value' not in card for event in revealed for card in event['payload']['cards']))
        self.assertIn(15, [event['payload']['amount'] for event in events if event['event_type'] == 'refund'])
        self.assertEqual(
            sum(e['payload']['chips_added'] for e in events if e['event_type'] == 'action'),
            sum(e['payload']['amount'] for e in events if e['event_type'] in ('refund', 'pot_award')),
        )

    def test_fallback_source_is_recorded(self):
        room = game.create_room('first', '1234', ai=True)
        room['dealerIndex'] = 1
        game.start_hand(room)
        game.act(room, room['players'][1]['id'], 'fold', decision_source='ai_fallback')
        self.assertEqual(room['handEvents'][2]['payload']['decision_source'], 'ai_fallback')

    def test_positions_skip_empty_stacks_and_first_dealer_has_chips(self):
        room = game.create_room('first', '1234')
        room['players'].extend(game.player(f'p{i}') for i in range(1, 6))
        room['players'][0]['chips'] = 0
        game.start_hand(room)
        by_id = {p['id']: p['position_names'] for p in room['handStartingPlayers']}
        self.assertNotIn(room['players'][0]['id'], by_id)
        self.assertIn('BTN', by_id[room['players'][1]['id']])
        self.assertEqual(sum('SB' in positions for positions in by_id.values()), 1)
        self.assertEqual(sum('BB' in positions for positions in by_id.values()), 1)
        self.assertEqual(sum('UTG' in positions for positions in by_id.values()), 1)
        self.assertEqual(sum('CO' in positions for positions in by_id.values()), 1)


if __name__ == '__main__':
    unittest.main()
