import secrets
import hashlib
import time
from .cards import new_deck, score_hand, NAMES


class GameError(Exception):
    pass


def player(name, *, ai=False):
    return dict(id=secrets.token_hex(12), name=name, ai=ai, chips=1000, holeCards=[], folded=False, allIn=False, streetBet=0, handContribution=0)


def create_room(name, code, ai=False):
    host = player(name)
    return dict(code=code, gameId=secrets.token_hex(16), hostId=host['id'], players=[host, *([player('Upstage AI', ai=True)] if ai else [])], handNumber=0,
        dealerIndex=0, phase='lobby', deck=[], board=[], pot=0, currentBet=0, minimumRaise=20, turnIndex=None,
        actedPlayerIds=[], smallBlind=10, bigBlind=20, message='호스트가 게임을 시작하면 첫 핸드가 시작됩니다.', result=None,
        reveal=None, nextHandAt=None, autoStart=False, nextTimerId=0,
        turnVersion=None, turnReadyAt=None, turnEndsAt=None, lastAction=None,
        version=0, history=[], messages=[], aiThinking=False)


def next_index(room, start, predicate):
    for offset in range(1, len(room['players']) + 1):
        index = (start + offset) % len(room['players'])
        if predicate(room['players'][index]):
            return index
    return None


def active(room):
    return [p for p in room['players'] if not p['folded'] and not p['allIn']]


def live(room):
    return [p for p in room['players'] if not p['folded']]

def record_hand_event(room, event_type, participant, payload):
    """Collect structured facts for the current hand in their actual order."""
    room['handEvents'].append({
        'sequence_no': len(room['handEvents']) + 1,
        'participant_id': participant['id'] if participant else None,
        'event_type': event_type,
        'payload': payload,
        'occurred_at': time.time(),
    })


def public_cards(cards):
    return [{'rank': card['rank'], 'suit': card['suit']} for card in cards]


def record_board(room):
    street = {3: 'flop', 4: 'turn', 5: 'river'}[len(room['board'])]
    record_hand_event(room, 'board_reveal', None,
                      {'street': street, 'cards': public_cards(room['board'])})


def deal_board(room):
    """Burn one hidden card before dealing each street's community cards."""
    room.setdefault('burnCards', []).append(room['deck'].pop())
    count = 3 if not room['board'] else 1
    # Leave a short delivery window so clients can see the burn before the reveal.
    room['boardDealStartedAt'] = time.time() + .35
    room['boardDealEndsAt'] = room['boardDealStartedAt'] + (2.2 if count == 3 else 1.55)
    for _ in range(count):
        room['board'].append(room['deck'].pop())
    record_board(room)


def post_blind(room, p, amount, action):
    before = room['pot']
    paid = pay(room, p, amount)
    record_hand_event(room, 'action', p, {
        'street': 'preflop', 'action': action, 'is_all_in': p['allIn'],
        'pot_before': before, 'chips_added': paid, 'street_total_after': p['streetBet'],
    })


def pay(room, p, amount):
    amount = min(amount, p['chips'])
    p['chips'] -= amount
    p['streetBet'] += amount
    p['handContribution'] += amount
    room['pot'] += amount
    p['allIn'] = p['chips'] == 0
    return amount


def start_hand(room):
    def can_play(p):
        return p['chips'] > 0 and not p.get('disconnected') and not p.get('leaving')

    if sum(can_play(p) for p in room['players']) < 2:
        raise GameError('칩이 있는 플레이어가 2명 이상 필요합니다.')
    if room['handNumber'] or not can_play(room['players'][room['dealerIndex']]):
        room['dealerIndex'] = next_index(room, room['dealerIndex'], can_play)
    room.update(result=None, reveal=None, nextHandAt=None, handNumber=room['handNumber']+1,
        deck=new_deck(), board=[], burnCards=[], boardDealStartedAt=None, boardDealEndsAt=None, pot=0, currentBet=0, minimumRaise=room['bigBlind'], actedPlayerIds=[], history=[], lastAction=None,
        handEvents=[], handStartedAt=time.time())
    for p in room['players']:
        p.pop('waitingNextHand', None)
        p.update(holeCards=[], folded=not can_play(p), allIn=False, streetBet=0, handContribution=0)
    eligible = [p for p in room['players'] if not p['folded']]
    dealer = room['dealerIndex']
    # Deal clockwise from the seat after the button, one card at a time.
    # Heads-up the button is the SB, so the BB receives the first card.
    order = [room['players'][(dealer + offset) % len(room['players'])]
             for offset in range(1, len(room['players']) + 1)
             if not room['players'][(dealer + offset) % len(room['players'])]['folded']]
    for _ in range(2):
        for participant in order:
            participant['holeCards'].append(room['deck'].pop())
    sb = dealer if len(eligible) == 2 else next_index(room, dealer, lambda p: not p['folded'])
    bb = next_index(room, sb, lambda p: not p['folded'])
    room['handStartingPlayers'] = [
        {'id': p['id'], 'starting_chips': p['chips'],
         'position_names': (['BTN'] if i == dealer else []) + (['SB'] if i == sb else []) + (['BB'] if i == bb else [])}
        for i, p in enumerate(room['players']) if not p['folded']
    ]
    early = []
    position = bb
    while True:
        position = next_index(room, position, lambda p: not p['folded'])
        if position == dealer:
            break
        early.append(room['players'][position]['id'])
    if early:
        positions = {p['id']: p['position_names'] for p in room['handStartingPlayers']}
        for index, player_id in enumerate(early):
            names = positions[player_id]
            if index == 0:
                names.append('UTG')
            elif index < len(early) - 2:
                names.append('LJ' if len(early) == 6 and index == 3 else f'UTG+{index}')
            if len(early) >= 2 and index == len(early) - 2:
                names.append('HJ')
            if index == len(early) - 1:
                names.append('CO')
    post_blind(room, room['players'][sb], room['smallBlind'], 'small_blind')
    post_blind(room, room['players'][bb], room['bigBlind'], 'big_blind')
    room['currentBet'] = max(p['streetBet'] for p in room['players'])
    room['turnIndex'] = next_index(room, bb, lambda p: not p['folded'] and not p['allIn'])
    room['phase'] = 'preflop'
    room['message'] = f"핸드 {room['handNumber']} 시작 · 블라인드 {room['smallBlind']}/{room['bigBlind']}"
    room['version'] += 1
    remaining = active(room)
    if not remaining or (len(remaining) == 1 and remaining[0]['streetBet'] >= room['currentBet']):
        advance(room)


def begin_showdown(room):
    players = room['players']
    dealer = room['dealerIndex']
    order = players[dealer+1:] + players[:dealer+1]
    room.update(reveal={'pending': [p['id'] for p in order if not p['folded']], 'shown': [], 'delay': 1.0},
        phase='revealing', turnIndex=None, message='쇼다운 합니다')


def advance(room):
    if len(live(room)) <= 1:
        settle(room)
        return
    streets = ['preflop', 'flop', 'turn', 'river']
    idx = streets.index(room['phase'])
    if idx == 3 or len(active(room)) <= 1:
        begin_showdown(room)
        return
    room['phase'] = streets[idx+1]
    for p in room['players']:
        p['streetBet'] = 0
    room.update(currentBet=0, minimumRaise=room['bigBlind'], actedPlayerIds=[])
    deal_board(room)
    room['turnIndex'] = next_index(room, room['dealerIndex'], lambda p: not p['folded'] and not p['allIn'])
    room['message'] = {'flop': '플롭이 열렸습니다.', 'turn': '턴 카드가 열렸습니다.', 'river': '리버 카드가 열렸습니다.'}[room['phase']]


def act(room, player_id, action, amount=None, *, decision_source='participant'):
    idx = room['turnIndex']
    if idx is None or room['players'][idx]['id'] != player_id:
        raise GameError('현재 차례가 아닙니다.')
    p = room['players'][idx]
    pot_before = room['pot']
    chips_before = p['chips']
    owed = room['currentBet'] - p['streetBet']
    raised = False
    if action == 'fold':
        p['folded'] = True
        label = '폴드'
    elif action == 'check':
        if owed > 0:
            raise GameError('콜 또는 폴드를 선택해 주세요.')
        label = '체크'
    elif action == 'call' or (action == 'allin' and p['chips'] <= owed):
        if owed <= 0:
            raise GameError('체크할 수 있습니다.')
        label = f"콜 {pay(room, p, owed)}"
    elif action in ('raise', 'allin'):
        target = p['streetBet'] + p['chips'] if action == 'allin' else amount
        if isinstance(target, bool) or not isinstance(target, int) or target <= room['currentBet'] or target > p['streetBet'] + p['chips']:
            raise GameError('베팅 금액이 올바르지 않습니다.')
        increase = target - room['currentBet']
        if increase < room['minimumRaise'] and target < p['streetBet'] + p['chips']:
            raise GameError(f"최소 레이즈는 {room['minimumRaise']}칩입니다.")
        pay(room, p, target - p['streetBet'])
        if increase >= room['minimumRaise']:
            room['minimumRaise'] = increase
        room['currentBet'] = target
        label = f"{'올인' if p['allIn'] else '레이즈'} {target}"
        raised = True
    else:
        raise GameError('지원하지 않는 액션입니다.')
    normalized_action = ('call' if action == 'allin' and not raised
                         else 'raise' if action == 'allin' else action)
    record_hand_event(room, 'action', p, {
        'street': room['phase'], 'action': normalized_action,
        'is_all_in': p['allIn'], 'pot_before': pot_before,
        'chips_added': chips_before - p['chips'], 'street_total_after': p['streetBet'],
        'decision_source': decision_source,
    })
    room['history'].append({'phase': room['phase'], 'player': p['name'], 'action': label})
    room['lastAction'] = {'playerId': p['id'], 'name': p['name'], 'action': label,
                          'chipsAdded': chips_before - p['chips'], 'eventId': room['version'] + 1}
    room['message'] = f"{p['name']}님 {label}"
    room['version'] += 1
    if len(live(room)) == 1:
        settle(room)
        return
    if raised:
        room['actedPlayerIds'] = [p['id']]
    elif p['id'] not in room['actedPlayerIds']:
        room['actedPlayerIds'].append(p['id'])
    remaining = active(room)
    complete = all(q['id'] in room['actedPlayerIds'] and q['streetBet'] == room['currentBet'] for q in remaining)
    if complete or (len(remaining) == 1 and remaining[0]['streetBet'] >= room['currentBet']):
        advance(room)
    else:
        room['turnIndex'] = next_index(room, idx, lambda q: not q['folded'] and not q['allIn'])
        if room['turnIndex'] is None:
            advance(room)


def reveal_step(room):
    reveal = room['reveal']
    if reveal['pending']:
        reveal['shown'].append(reveal['pending'].pop(0))
        shown_id = reveal['shown'][-1]
        shown_player = next(p for p in room['players'] if p['id'] == shown_id)
        record_hand_event(room, 'showdown_reveal', shown_player,
                          {'cards': public_cards(shown_player['holeCards'])})
        reveal['delay'] = .15 if reveal['pending'] else (.5 if len(room['board']) == 5 else .7)
        room['message'] = '플레이어 패 공개'
    elif len(room['board']) < 5:
        deal_board(room)
        room['message'] = {3:'플롭 공개', 4:'턴 공개', 5:'리버 공개'}[len(room['board'])]
        reveal['delay'] = .5 if len(room['board']) == 5 else .7
    else:
        room['reveal'] = None
        settle(room)
    room['version'] += 1


def settle(room):
    contenders = live(room)
    fold_win = len(contenders) == 1
    scores = {} if fold_win else {p['id']: score_hand(p['holeCards'] + room['board']) for p in contenders}
    results = [dict(id=p['id'], name=p['name'], payout=0, refund=0, won=False, split=False,
        rank=NAMES[scores[p['id']][0]] if p['id'] in scores else '', played=bool(p['holeCards']), folded=p['folded']) for p in room['players']]
    entries = {entry['id']: entry for entry in results}
    previous = 0
    pot_no = 0
    for level in sorted({p['handContribution'] for p in room['players'] if p['handContribution']}):
        contributors = [p for p in room['players'] if p['handContribution'] >= level]
        pot = (level - previous) * len(contributors)
        previous = level
        if len(contributors) == 1 and not fold_win:
            entries[contributors[0]['id']]['refund'] += pot
            record_hand_event(room, 'refund', contributors[0], {'amount': pot})
            continue
        eligible = contenders if fold_win else [p for p in contributors if not p['folded']]
        winners = eligible if fold_win else [p for p in eligible if scores[p['id']] == max(scores[q['id']] for q in eligible)]
        for i, p in enumerate(winners):
            entry = entries[p['id']]
            payout = pot // len(winners) + (i < pot % len(winners))
            entry['payout'] += payout
            if payout:
                record_hand_event(room, 'pot_award', p, {'pot_no': pot_no, 'amount': payout})
            entry['won'] = True
            entry['split'] |= len(winners) > 1
        pot_no += 1
    for p in room['players']:
        result = entries[p['id']]
        p['chips'] += result['payout'] + result['refund']
        result['net'] = result['payout'] + result['refund'] - p['handContribution']
    room.update(result={'foldWin': fold_win, 'players': results}, phase='showdown', turnIndex=None,
        handEndedAt=time.time(),
        message=' / '.join(f"{r['name']} · {r['rank'] or '폴드 승리'} · {r['payout']:,}칩 획득" for r in results if r['won']))


def view(room, player_id):
    # A player's session ID grants access, so other seats receive stable opaque IDs.
    def public_id(value):
        return value if value == player_id else hashlib.sha256(value.encode()).hexdigest()[:24]

    positions = {entry['id']: entry['position_names'] for entry in room.get('handStartingPlayers', [])}
    players = []
    for i, p in enumerate(room['players']):
        player_result = next((r for r in room['result']['players'] if r['id'] == p['id']), None) if room['result'] else None
        shown = room['reveal'] and p['id'] in room['reveal']['shown']
        visible = p['id'] == player_id or shown or (room['phase'] == 'showdown' and not room['result']['foldWin'] and not p['folded'])
        rank = ''
        if shown and len(room['board']) >= 3:
            rank = NAMES[score_hand(p['holeCards'] + room['board'])[0]]
        if player_result:
            rank = player_result['rank']
        players.append(dict(id=public_id(p['id']), name=p['name'], chips=p['chips'], streetBet=p['streetBet'], folded=p['folded'],
            allIn=p['allIn'], isDealer=i == room['dealerIndex'], isHost=p['id'] == room['hostId'], isAI=p['ai'], rankLabel=rank,
            won=bool(player_result and player_result['won']), waitingNextHand=p.get('waitingNextHand', False),
            positionNames=positions.get(p['id'], []),
            holeCards=p['holeCards'] if visible else []))
    result = dict(room['result'], players=[dict(entry, id=public_id(entry['id'])) for entry in room['result']['players']]) if room['result'] else None
    last_action = room.get('lastAction')
    last_action = dict(last_action, playerId=public_id(last_action['playerId'])) if last_action else None
    payments = [event['payload'].get('chips_added', 0) for event in room.get('handEvents', []) if event['event_type'] == 'action' and event['payload'].get('chips_added', 0) > 0]
    # Older restored games may have no complete event history.
    if sum(payments) != room['pot']:
        payments = [room['pot']] if room['pot'] else []
    fold_events = [dict(id=event['sequence_no'], playerId=public_id(event['participant_id']), occurredAt=event['occurred_at'])
                   for event in room.get('handEvents', []) if event['event_type'] == 'action'
                   and event.get('participant_id') and event['payload'].get('action') == 'fold']
    return dict(code=room['code'], gameId=room['gameId'], phase=room['phase'], handNumber=room['handNumber'], board=room['board'], pot=room['pot'], potPayments=payments, foldEvents=fold_events,
        currentBet=room['currentBet'], minimumRaise=room['minimumRaise'], turnPlayerId=public_id(room['players'][room['turnIndex']]['id']) if room['turnIndex'] is not None else None,
        players=players, result=result, showHandProbabilities=room.get('showHandProbabilities', False), nextHandSeconds=max(0, int(room['nextHandAt']-time.time()+.999)) if room['nextHandAt'] else None,
        message=room['message'], smallBlind=room['smallBlind'], bigBlind=room['bigBlind'], chat=room['messages'][-40:], aiThinking=room['aiThinking'],
        autoStart=room['autoStart'], closingReason=room.get('closingReason'), turnVersion=room['turnVersion'], turnReadyAt=room['turnReadyAt'], turnEndsAt=room['turnEndsAt'], dealStartedAt=room.get('dealStartedAt'), dealEndsAt=room.get('dealEndsAt'), boardDealStartedAt=room.get('boardDealStartedAt'), boardDealEndsAt=room.get('boardDealEndsAt'), burnedCardCount=len(room.get('burnCards', [])), serverTime=time.time(), lastAction=last_action)
