"""Construct the game information that the AI is allowed to use."""


def player_context(room, ai):
    # Explicitly select fields: never serialize another player's cards or the deck.
    return {'phase': room['phase'], 'own_cards': ai['holeCards'], 'board': room['board'], 'pot': room['pot'],
        'current_bet': room['currentBet'], 'minimum_raise': room['minimumRaise'],
        'players': [{'name': p['name'], 'chips': p['chips'], 'street_bet': p['streetBet'], 'folded': p['folded'], 'all_in': p['allIn']} for p in room['players']],
        'actions': room['history'][-30:], 'chat': room['messages'][-10:]}


def betting_context(room, ai):
    context = player_context(room, ai)
    owed = room['currentBet'] - ai['streetBet']
    context['legal_actions'] = ['fold', 'call' if owed > 0 else 'check']
    if ai['chips'] > owed:
        context['legal_actions'].append('raise')
    context['raise_to_min'] = min(room['currentBet'] + room['minimumRaise'], ai['streetBet'] + ai['chips'])
    context['raise_to_max'] = ai['streetBet'] + ai['chips']
    return context, owed
