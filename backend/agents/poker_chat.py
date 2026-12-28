"""Prepare an intentionally imprecise view of private cards for table talk."""

import secrets

from backend.domain.cards import score_hand


def hand_strength(hole_cards, board):
    """Return a broad playing signal without returning private card identities."""
    if len(hole_cards) != 2:
        return '알 수 없음'
    if len(board) >= 3:
        category = score_hand(hole_cards + board)[0]
        return '강한 편' if category >= 2 else '중간' if category == 1 else '약한 편'

    values = sorted((card['value'] for card in hole_cards), reverse=True)
    if values[0] == values[1] or (values[0] >= 13 and values[1] >= 10):
        return '강한 편'
    return '중간' if values[0] >= 10 else '약한 편'


def chat_context(room, ai, recipient, message, event, public_context):
    context = dict(public_context)
    context.pop('own_cards', None)
    context['private_hand_strength'] = hand_strength(ai['holeCards'], room['board'])
    context['conversation_target'] = {'nickname': recipient['name'], 'message': message}
    context['conversation_event'] = event
    # This is a suggested approach, not a claim about what cards anyone holds.
    context['talk_style'] = secrets.choice(('블러프', '상대 반응 살피기', '여유 있는 자신감'))
    return context
