import secrets
from collections import Counter
from itertools import combinations

RANKS = '2 3 4 5 6 7 8 9 10 J Q K A'.split()
SUITS = '♠♥♦♣'
NAMES = ['하이 카드', '원 페어', '투 페어', '트리플', '스트레이트', '플러시', '풀 하우스', '포카드', '스트레이트 플러시']


def new_deck():
    deck = [{'rank': rank, 'suit': suit, 'value': index + 2} for suit in SUITS for index, rank in enumerate(RANKS)]
    secrets.SystemRandom().shuffle(deck)
    return deck


def score_five(cards):
    values = sorted((card['value'] for card in cards), reverse=True)
    groups = sorted(Counter(values).items(), key=lambda x: (x[1], x[0]), reverse=True)
    unique = sorted(set(values), reverse=True)
    if 14 in unique:
        unique.append(1)
    straight = next((unique[i] for i in range(len(unique)-4) if unique[i] - unique[i+4] == 4), 0)
    flush = len({card['suit'] for card in cards}) == 1
    if straight and flush:
        return (8, straight)
    if groups[0][1] == 4:
        return (7, groups[0][0], groups[1][0])
    if groups[0][1] == 3 and groups[1][1] == 2:
        return (6, groups[0][0], groups[1][0])
    if flush:
        return (5, *values)
    if straight:
        return (4, straight)
    if groups[0][1] == 3:
        return (3, groups[0][0], *sorted((v for v, _ in groups[1:]), reverse=True))
    pairs = sorted((v for v, n in groups if n == 2), reverse=True)
    kickers = sorted((v for v, n in groups if n == 1), reverse=True)
    if len(pairs) == 2:
        return (2, *pairs, *kickers)
    if pairs:
        return (1, pairs[0], *kickers)
    return (0, *values)


def score_hand(cards):
    return max(score_five(five) for five in combinations(cards, 5))
