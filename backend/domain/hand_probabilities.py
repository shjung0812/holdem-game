"""Reusable final hand-category distribution using only the caller's known cards.

This module does not access a room, player, deck order, UI, or model. Callers are
responsible for selecting cards they are allowed to know.
"""
from itertools import combinations

from backend.domain.cards import NAMES, RANKS, SUITS

CATEGORY_KEYS = ('high_card', 'one_pair', 'two_pair', 'three_of_a_kind', 'straight',
                 'flush', 'full_house', 'four_of_a_kind', 'straight_flush')
_VALUES = {rank: index + 2 for index, rank in enumerate(RANKS)}
_SUITS = {suit: index for index, suit in enumerate(SUITS)}
_DECK = tuple((value, suit) for suit in range(4) for value in range(2, 15))


def _normalize(cards):
    result = []
    for card in cards:
        if (not isinstance(card, dict) or not isinstance(card.get('rank'), str)
                or not isinstance(card.get('suit'), str)
                or card['rank'] not in _VALUES or card['suit'] not in _SUITS):
            raise ValueError('유효하지 않은 카드입니다.')
        result.append((_VALUES[card['rank']], _SUITS[card['suit']]))
    return tuple(result)


def _straight(mask):
    if mask & (1 << 14):
        mask |= 1 << 1
    return any(mask & (31 << (high - 4)) == 31 << (high - 4) for high in range(14, 4, -1))


def _category(cards):
    """Return the best category for five to seven normalized cards."""
    counts, suits, suit_masks = [0] * 15, [0] * 4, [0] * 4
    mask = 0
    for value, suit in cards:
        counts[value] += 1
        suits[suit] += 1
        suit_masks[suit] |= 1 << value
        mask |= 1 << value
    flush = next((i for i, count in enumerate(suits) if count >= 5), None)
    if flush is not None and _straight(suit_masks[flush]):
        return 8
    if 4 in counts:
        return 7
    triples = sum(count >= 3 for count in counts)
    pairs = sum(count == 2 for count in counts)
    if triples and (pairs or triples > 1):
        return 6
    if flush is not None:
        return 5
    if _straight(mask):
        return 4
    if triples:
        return 3
    if pairs >= 2:
        return 2
    return 1 if pairs else 0


def calculate_hand_probabilities(
    hole_cards: list[dict] | tuple[dict, ...],
    board: list[dict] | tuple[dict, ...],
) -> dict:
    """Calculate final best-category distribution from two private and 0/3/4/5 public cards.

    Every possible remaining public-board combination is enumerated exactly.
    Probabilities describe the final category, not a win probability or an opponent range.
    """
    if not isinstance(hole_cards, (list, tuple)) or len(hole_cards) != 2:
        raise ValueError('개인 카드 두 장이 필요합니다.')
    if not isinstance(board, (list, tuple)) or len(board) not in (0, 3, 4, 5):
        raise ValueError('공용 카드는 0, 3, 4, 5장이어야 합니다.')
    known = _normalize(hole_cards) + _normalize(board)
    if len(set(known)) != len(known):
        raise ValueError('같은 카드를 중복할 수 없습니다.')
    known_set = set(known)
    remaining = tuple(card for card in _DECK if card not in known_set)
    missing = 5 - len(board)
    counts = [0] * len(CATEGORY_KEYS)
    boards = combinations(remaining, missing)
    total = 0
    for future in boards:
        counts[_category(known + tuple(future))] += 1
        total += 1
    return {
        'counts': counts, 'total': total, 'estimated': False,
        'current': _category(known) if len(known) >= 5 else None,
        'categories': [{'key': key, 'name': name, 'count': count, 'probability': count / total}
                       for key, name, count in zip(CATEGORY_KEYS, NAMES, counts)],
    }
