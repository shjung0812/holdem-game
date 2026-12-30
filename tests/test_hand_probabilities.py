import random
import json
import shutil
import subprocess
import unittest
from itertools import combinations
from pathlib import Path

from backend.domain.cards import NAMES, RANKS, SUITS, score_hand
from backend.domain.hand_probabilities import CATEGORY_KEYS, _category, _normalize, calculate_hand_probabilities
from backend.domain import game
from backend.agents.betting.context import player_context


def cards(text):
    return [{'rank': card[:-1], 'suit': card[-1]} for card in text.split()]


class HandProbabilitiesTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'Node.js가 없어 화면과 서버의 족보 계약 비교를 건너뜁니다.')
    def test_ui_category_keys_and_names_match_server_contract(self):
        root = Path(__file__).resolve().parents[1]
        script = "import {HAND_RANKS} from './src/handRanks.js'; console.log(JSON.stringify(HAND_RANKS.map(({key,name})=>[key,name])));"
        completed = subprocess.run(['node', '--input-type=module', '-e', script], cwd=root,
                                   check=True, capture_output=True, text=True, timeout=10)
        self.assertEqual(json.loads(completed.stdout), [list(pair) for pair in zip(CATEGORY_KEYS, NAMES)])

    def test_categories_match_game_engine_for_known_and_random_hands(self):
        deck = [{'rank': rank, 'suit': suit, 'value': index + 2}
                for suit in SUITS for index, rank in enumerate(RANKS)]
        rng = random.Random(147)
        for size in (5, 6, 7):
            for _ in range(400):
                hand = rng.sample(deck, size)
                self.assertEqual(_category(_normalize(hand)), score_hand(hand)[0], hand)
        wheel = cards('A♠ 2♥ 3♦ 4♣ 5♠ 9♥ J♣')
        self.assertEqual(_category(_normalize(wheel)), 4)
        self.assertEqual(_category(_normalize(cards('K♠ K♥ K♦ 8♣ 8♠ 8♥ 2♣'))), 6)

    def test_flop_exact_distribution_matches_independent_engine_enumeration(self):
        hole, board = cards('A♠ K♠'), cards('Q♠ J♠ 2♦')
        actual = calculate_hand_probabilities(hole, board)
        known = {(card['rank'], card['suit']) for card in hole + board}
        deck = [{'rank': rank, 'suit': suit, 'value': index + 2}
                for suit in SUITS for index, rank in enumerate(RANKS) if (rank, suit) not in known]
        to_scored = lambda card: {**card, 'value': RANKS.index(card['rank']) + 2}
        known_cards = list(map(to_scored, hole + board))
        expected = [0] * 9
        for future in combinations(deck, 2):
            expected[score_hand(known_cards + list(future))[0]] += 1
        self.assertEqual(actual['counts'], expected)
        self.assertEqual((actual['total'], actual['estimated']), (1081, False))
        self.assertEqual([c['key'] for c in actual['categories']], [
            'high_card', 'one_pair', 'two_pair', 'three_of_a_kind', 'straight',
            'flush', 'full_house', 'four_of_a_kind', 'straight_flush',
        ])
        self.assertAlmostEqual(sum(c['probability'] for c in actual['categories']), 1)
        self.assertTrue(all(c['probability'] == c['count'] / actual['total'] for c in actual['categories']))

    def test_turn_and_river_and_royal_flush(self):
        hole = cards('A♠ K♠')
        turn = calculate_hand_probabilities(hole, cards('Q♠ J♠ 2♦ 10♠'))
        self.assertEqual((turn['total'], turn['current'], turn['counts'][8]), (46, 8, 46))
        river = calculate_hand_probabilities(hole, cards('Q♠ J♠ 2♦ 10♠ 3♣'))
        self.assertEqual((river['total'], river['current'], river['counts'][8]), (1, 8, 1))

    def test_four_flush_draw_matches_combination_formula(self):
        result = calculate_hand_probabilities(cards('A♥ K♥'), cards('Q♥ 2♥ 7♠'))
        # 1 - C(38,2)/C(47,2): 378 boards make a flush or straight flush.
        self.assertEqual(result['total'], 1081)
        self.assertEqual(result['counts'][5] + result['counts'][8], 378)

    @unittest.skipUnless(shutil.which('node'), 'Node.js가 없어 브라우저 계산기 비교를 건너뜁니다.')
    def test_browser_and_python_match_on_varied_flops_turns_and_rivers(self):
        rng = random.Random(830)
        deck = [{'rank': rank, 'suit': suit} for suit in SUITS for rank in RANKS]
        cases = []
        for board_size in (3, 4, 5):
            for _ in range(8):
                chosen = rng.sample(deck, board_size + 2)
                cases.append({'holeCards': chosen[:2], 'board': chosen[2:]})
        expected = [calculate_hand_probabilities(case['holeCards'], case['board']) for case in cases]
        script = "import {calculateProbabilities} from './src/handProbabilities.js'; process.stdin.setEncoding('utf8'); let s=''; for await(const c of process.stdin)s+=c; console.log(JSON.stringify(JSON.parse(s).map(x=>calculateProbabilities(x.holeCards,x.board))));"
        completed = subprocess.run(['node', '--input-type=module', '-e', script],
                                   input=json.dumps(cases, ensure_ascii=False), text=True, capture_output=True,
                                   cwd=Path(__file__).resolve().parents[1], check=True, timeout=30)
        self.assertEqual(json.loads(completed.stdout), expected)

    def test_exact_preflop_and_browser_agree_without_mutating_input(self):
        hole, board = cards('A♠ K♠'), []
        first = calculate_hand_probabilities(hole, board)
        self.assertEqual((first['total'], first['estimated'], first['current']), (2118760, False, None))
        self.assertEqual(first['counts'], [386130, 916776, 469092, 92004, 65508, 138296, 47124, 2668, 1162])
        self.assertEqual(sum(first['counts']), 2118760)
        self.assertEqual(hole, cards('A♠ K♠'))
        self.assertEqual(board, [])
        if shutil.which('node'):
            root = Path(__file__).resolve().parents[1]
            script = "import {calculateProbabilities} from './src/handProbabilities.js'; console.log(JSON.stringify(calculateProbabilities(JSON.parse(process.argv[1]), [])));"
            result = subprocess.run(['node', '--input-type=module', '-e', script, json.dumps(hole, ensure_ascii=False)],
                                    cwd=root, capture_output=True, text=True, check=True, timeout=30)
            self.assertEqual(json.loads(result.stdout), first)

    def test_rejects_invalid_or_duplicate_cards(self):
        for hole, board in ((cards('A♠ A♠'), []), (cards('A♠ K♠'), cards('A♠ 2♦ 3♣')),
                            (cards('A♠'), []), (cards('A♠ K♠'), cards('2♦')),
                            ([{'rank': '1', 'suit': '♠'}, {'rank': 'K', 'suit': '♠'}], [])):
            with self.subTest(hole=hole, board=board), self.assertRaises(ValueError):
                calculate_hand_probabilities(hole, board)

    def test_ai_context_can_reuse_calculator_without_hidden_opponent_cards(self):
        room = game.create_room('human', '1234', ai=True)
        game.start_hand(room)
        ai = room['players'][1]
        room['board'] = room['deck'][:3]
        first = player_context(room, ai)
        result = calculate_hand_probabilities(first['own_cards'], first['board'])
        room['players'][0]['holeCards'] = [{'rank':'secret', 'suit':'secret'}]
        room['deck'] = [{'rank':'secret-deck', 'suit':'secret'}]
        second = player_context(room, ai)
        repeated = calculate_hand_probabilities(second['own_cards'], second['board'])
        self.assertEqual(result, repeated)
        self.assertNotIn('secret', str(second))


if __name__ == '__main__':
    unittest.main()
