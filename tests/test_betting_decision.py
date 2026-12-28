import unittest

from backend.agents.betting.context import betting_context
from backend.agents.betting.decision import parse_decision
from backend.agents.betting.prompt import build_prompt
from backend.domain import game


class BettingDecisionTests(unittest.TestCase):
    def test_context_does_not_reveal_opponent_cards_or_deck(self):
        room = game.create_room('사람', '1234', ai=True)
        game.start_hand(room)
        human, ai = room['players']
        human['holeCards'] = [{'secret': 'opponent-card'}]
        room['deck'] = [{'secret': 'deck-card'}]
        context, _ = betting_context(room, ai)
        prompt = str(build_prompt(context))
        self.assertEqual(context['own_cards'], ai['holeCards'])
        self.assertNotIn('opponent-card', prompt)
        self.assertNotIn('deck-card', prompt)
        self.assertNotIn('holeCards', str(context['players']))

    def test_response_and_fallback_for_allowed_actions(self):
        self.assertEqual(parse_decision('답변: {"action":"call","amount":null}', ['fold', 'call'], 10), ('call', None, False))
        self.assertEqual(parse_decision('{"action":"raise"}', ['fold', 'call'], 10), ('fold', None, True))
        self.assertEqual(parse_decision('{"action":"call"}', ['fold', 'check'], 0), ('check', None, True))


if __name__ == '__main__':
    unittest.main()
