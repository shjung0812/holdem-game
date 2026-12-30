import asyncio
import time
import unittest
from unittest.mock import patch

from backend.domain import game as domain
from backend.infra.rooms import rooms
from backend.services import game


def numbered_deck():
    return [{'rank':str(i), 'suit':'♠', 'value':i} for i in range(52)]


class DealingOrderTests(unittest.TestCase):
    def room(self, count):
        room = domain.create_room('p0', '1234')
        room['players'].extend(domain.player(f'p{i}') for i in range(1, count))
        return room

    def start(self, room):
        with patch.object(domain, 'new_deck', side_effect=numbered_deck):
            domain.start_hand(room)
        return [[card['value'] for card in player['holeCards']] for player in room['players']]

    def test_heads_up_big_blind_first_and_button_last(self):
        room = self.room(2)
        self.assertEqual(self.start(room), [[50,48], [51,49]])
        self.assertEqual([p['position_names'] for p in room['handStartingPlayers']], [['BTN','SB'], ['BB']])
        host_view = domain.view(room, room['players'][0]['id'])
        self.assertEqual(host_view['players'][1]['holeCards'], [])

    def test_three_people_small_blind_first_one_card_each(self):
        room = self.room(3)
        self.assertEqual(self.start(room), [[49,46], [51,48], [50,47]])
        self.assertEqual([p['position_names'] for p in room['handStartingPlayers']], [['BTN'], ['SB'], ['BB']])

    def test_ineligible_seats_are_skipped_in_both_circuits(self):
        room = self.room(6)
        room['players'][1]['chips'] = 0
        room['players'][3]['disconnected'] = True
        self.assertEqual(self.start(room), [[48,44], [], [51,47], [], [50,46], [49,45]])

    def test_nine_people_and_transition_to_heads_up(self):
        room = self.room(9)
        actual = self.start(room)
        self.assertEqual(actual[0], [43,34])
        self.assertEqual(actual[1], [51,42])
        self.assertEqual(actual[8], [44,35])
        self.assertEqual(len({value for hand in actual for value in hand}), 18)
        room = self.room(3)
        room['handNumber'] = 1
        room['players'][0]['chips'] = 0
        self.assertEqual(self.start(room), [[], [50,48], [51,49]])
        self.assertEqual(room['dealerIndex'], 1)

    def test_burn_and_board_order_in_regular_play(self):
        room = self.room(2)
        self.start(room)
        for expected_burns, expected_board in [([47], [46,45,44]), ([47,43], [46,45,44,42]), ([47,43,41], [46,45,44,42,40])]:
            domain.advance(room)
            self.assertEqual([c['value'] for c in room['burnCards']], expected_burns)
            self.assertEqual([c['value'] for c in room['board']], expected_board)
        view = domain.view(room, room['players'][0]['id'])
        self.assertNotIn('burnCards', view)
        self.assertEqual(view['burnedCardCount'], 3)

    def test_burn_and_board_order_after_all_in(self):
        room = self.room(2)
        for player in room['players']:
            player['chips'] = 1
        self.start(room)
        while room['reveal']['pending']:
            domain.reveal_step(room)
        for expected in ([47], [47,43], [47,43,41]):
            domain.reveal_step(room)
            self.assertEqual([c['value'] for c in room['burnCards']], expected)
        self.assertEqual([c['value'] for c in room['board']], [46,45,44,42,40])


class DealTimingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.settings = patch.dict('os.environ', {'RIVER_HISTORY_ENABLED': ''})
        self.settings.start()
        self.host = await game.create_room('host', False, 'host')
        self.room = rooms.rooms[self.host['code']]

    async def asyncTearDown(self):
        for task in list(rooms.tasks):
            task.cancel()
        await asyncio.gather(*list(rooms.tasks), return_exceptions=True)
        rooms.rooms.pop(self.host['code'], None)
        self.settings.stop()

    async def test_nine_seats_wait_for_dealing_before_first_action(self):
        for i in range(1, 9):
            await game.join_room(self.host['code'], f'p{i}', f'u{i}')
        with patch.object(game, 'DEAL_SECONDS', .05), patch.object(game, 'schedule_chat'):
            await game.take_action(self.host['code'], self.host['id'], 'start', None, 0, user_id='host')
            room = self.room
            self.assertAlmostEqual(room['dealEndsAt'] - room['dealStartedAt'], .05 * (1 + .36 * 7), places=5)
            self.assertGreaterEqual(room['turnReadyAt'], room['dealEndsAt'])
            view = await game.get_state(self.host['code'], self.host['id'], 'host')
            self.assertEqual(view['dealEndsAt'], room['dealEndsAt'])
            actor = room['players'][room['turnIndex']]
            with self.assertRaises(domain.GameError):
                await game.take_action(self.host['code'], actor['id'], 'call', None, 1, user_id=actor['userId'])
            await asyncio.sleep(max(0, room['turnReadyAt'] - time.time()) + .02)
            await game.take_action(self.host['code'], actor['id'], 'call', None, 1, user_id=actor['userId'])

    async def test_restored_first_turn_respects_existing_deal_end(self):
        await game.join_room(self.host['code'], 'guest', 'guest')
        domain.start_hand(self.room)
        self.room['dealEndsAt'] = time.time() + 1
        self.room['turnVersion'] = None
        game.schedule(self.room)
        self.assertGreaterEqual(self.room['turnReadyAt'], self.room['dealEndsAt'])

    async def test_immediate_all_in_reveal_waits_for_deal(self):
        await game.join_room(self.host['code'], 'guest', 'guest')
        for player in self.room['players']:
            player['chips'] = 1
        domain.start_hand(self.room)
        self.assertEqual(self.room['phase'], 'revealing')
        self.room['dealEndsAt'] = time.time() + .10
        reveal = self.room['reveal']
        reveal['delay'] = 0
        with patch.object(game, 'persist_hand'), patch.object(game, 'schedule'), patch.object(domain, 'reveal_step') as step:
            task = asyncio.create_task(game.continue_reveal(self.room, reveal))
            await asyncio.sleep(.03)
            step.assert_not_called()
            await asyncio.wait_for(task, 1)
            step.assert_called_once_with(self.room)

    async def test_next_action_waits_for_board_deal(self):
        await game.join_room(self.host['code'], 'guest', 'guest')
        domain.start_hand(self.room)
        domain.advance(self.room)
        self.room['turnVersion'] = None
        game.schedule(self.room)
        self.assertGreaterEqual(self.room['turnReadyAt'], self.room['boardDealEndsAt'])

    async def test_all_in_next_reveal_waits_for_board_deal(self):
        await game.join_room(self.host['code'], 'guest', 'guest')
        for player in self.room['players']:
            player['chips'] = 1
        domain.start_hand(self.room)
        reveal = self.room['reveal']
        reveal['delay'] = 0
        self.room['boardDealEndsAt'] = time.time() + .1
        with patch.object(game, 'persist_hand'), patch.object(game, 'schedule'), patch.object(domain, 'reveal_step') as step:
            task = asyncio.create_task(game.continue_reveal(self.room, reveal))
            await asyncio.sleep(.03)
            step.assert_not_called()
            await asyncio.wait_for(task, 1)
            step.assert_called_once_with(self.room)


if __name__ == '__main__':
    unittest.main()
