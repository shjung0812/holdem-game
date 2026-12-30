import unittest

from backend.domain import game


class HandEventTests(unittest.TestCase):
    def test_fold_events_survive_later_actions_without_revealing_hidden_cards(self):
        room = game.create_room('first', '1234')
        room['players'].extend([game.player('second'), game.player('third')])
        game.start_hand(room)
        actor = room['players'][room['turnIndex']]
        game.act(room, actor['id'], 'fold')
        observer = next(p for p in room['players'] if p['id'] != actor['id'])
        before = game.view(room, observer['id'])
        self.assertEqual(len(before['foldEvents']), 1)
        event = before['foldEvents'][0]
        self.assertNotEqual(event['playerId'], actor['id'])
        self.assertEqual(set(event), {'id', 'playerId', 'occurredAt'})
        self.assertEqual(game.view(room, actor['id'])['foldEvents'][0]['playerId'], actor['id'])
        self.assertTrue(all(p['holeCards'] == [] for p in before['players'] if p['id'] != observer['id']))
        next_actor = room['players'][room['turnIndex']]
        game.act(room, next_actor['id'], 'call')
        self.assertEqual(game.view(room, observer['id'])['foldEvents'], before['foldEvents'])
        game.start_hand(room)
        self.assertEqual(game.view(room, observer['id'])['foldEvents'], [])

    def test_public_pot_payments_preserve_each_contribution_and_recover_missing_history(self):
        room = game.create_room('first', '1234')
        room['players'].append(game.player('second'))
        game.start_hand(room)
        first = room['players'][0]
        self.assertEqual(game.view(room, first['id'])['potPayments'], [10, 20])
        game.act(room, first['id'], 'raise', 80)
        game.act(room, room['players'][1]['id'], 'call')
        state = game.view(room, first['id'])
        self.assertEqual(state['potPayments'], [10, 20, 70, 60])
        self.assertEqual(sum(state['potPayments']), state['pot'])
        room['handEvents'] = []
        self.assertEqual(game.view(room, first['id'])['potPayments'], [state['pot']])

    def test_public_last_action_has_actual_paid_chips_and_stable_event_id(self):
        room = game.create_room('first', '1234')
        room['players'].append(game.player('second'))
        game.start_hand(room)
        first, second = room['players']
        game.act(room, first['id'], 'raise', 80)
        own = game.view(room, first['id'])['lastAction']
        other = game.view(room, second['id'])['lastAction']
        self.assertEqual(own['chipsAdded'], 70)
        self.assertEqual(own['eventId'], other['eventId'])
        self.assertNotEqual(own['playerId'], other['playerId'])
        self.assertEqual(game.view(room, first['id'])['lastAction']['eventId'], own['eventId'])
        game.act(room, second['id'], 'call')
        called = game.view(room, first['id'])['lastAction']
        self.assertEqual(called['chipsAdded'], 60)
        self.assertGreater(called['eventId'], own['eventId'])
        actor = room['players'][room['turnIndex']]
        game.act(room, actor['id'], 'check')
        checked = game.view(room, first['id'])['lastAction']
        self.assertEqual(checked['chipsAdded'], 0)
        self.assertGreater(checked['eventId'], called['eventId'])

    def test_views_expose_positions_of_hand_participants_only(self):
        room = game.create_room('first', '1234')
        room['players'].extend(game.player(f'p{i}') for i in range(1, 6))
        lobby = game.view(room, room['players'][0]['id'])
        self.assertTrue(all(not player['positionNames'] for player in lobby['players']))
        game.start_hand(room)
        by_id = {p['id']: p['position_names'] for p in room['handStartingPlayers']}
        for requester in room['players']:
            view = game.view(room, requester['id'])
            for player, public in zip(room['players'], view['players']):
                self.assertEqual(public['positionNames'], by_id[player['id']])
                if player is not requester:
                    self.assertNotEqual(public['id'], player['id'])
        self.assertEqual(sum('HJ' in positions for positions in by_id.values()), 1)
        first = room['players'][room['turnIndex']]
        game.act(room, first['id'], 'fold')
        self.assertEqual(game.view(room, first['id'])['players'][room['players'].index(first)]['positionNames'], by_id[first['id']])
        waiting = game.player('waiting')
        waiting.update(folded=True, waitingNextHand=True)
        room['players'].append(waiting)
        self.assertEqual(game.view(room, waiting['id'])['players'][-1]['positionNames'], [])

    def test_positions_follow_dealer_on_next_hand(self):
        room = game.create_room('first', '1234')
        room['players'].append(game.player('second'))
        game.start_hand(room)
        first = game.view(room, room['players'][0]['id'])['players']
        self.assertEqual([p['positionNames'] for p in first], [['BTN', 'SB'], ['BB']])
        game.act(room, room['players'][room['turnIndex']]['id'], 'fold')
        game.start_hand(room)
        second = game.view(room, room['players'][0]['id'])['players']
        self.assertEqual([p['positionNames'] for p in second], [['BB'], ['BTN', 'SB']])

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
