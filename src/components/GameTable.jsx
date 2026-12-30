import { useCallback, useEffect, useRef, useState } from 'react';
import AutoStartToggle from './AutoStartToggle.jsx';
import TableChat from './TableChat.jsx';
import PotAward from './PotAward.jsx';
import BetChipFlight from './BetChipFlight.jsx';
import { useFoldCards } from '../animations/fold/useFoldCards.js';
import OpeningDeal from './OpeningDeal.jsx';
import BoardDeal from './BoardDeal.jsx';
import DealerStation, { BurnPile } from './DealerStation.jsx';
import SponsorMark from './SponsorMark.jsx';
import { tableSponsor } from '../config/tableSponsor.js';
import dealerHandUrl from '../assets/dealer-hand-poses.png';
import HandResult from './HandResult.jsx';
import ActionPanel from './ActionPanel.jsx';
import ChipBank from './ChipBank.jsx';
import ChipLegend from './ChipLegend.jsx';
import PlayerHand from './PlayerHand.jsx';
import PlayerSeat from './PlayerSeat.jsx';
import PlayingCard from './PlayingCard.jsx';
import InviteDialog from './InviteDialog.jsx';
import HandGuide from './HandGuide.jsx';
import { copyText } from '../copyText.js';
import './crowded-table.css';

// Walk clockwise from the local seat, keeping heads-up players opposite.
const opponentPlaces = [[], [3], [2, 4], [1, 3, 5], [1, 2, 4, 5], [1, 2, 3, 4, 5]];

export default function GameTable({ session, snapshot, notice, reconnecting, onAction, onMessage, onInviteAI, onAutoStart, onLeave, onClose, onDismissNotice }) {
  const [copied, setCopied] = useState(false);
  const [previousTurn, setPreviousTurn] = useState(null);
  const [inviting, setInviting] = useState(false);
  const [inviteOpen, setInviteOpen] = useState(false);
  const [guideOpen, setGuideOpen] = useState(false);
  const guideButton = useRef(null);
  const closeGuide = useCallback(() => {
    setGuideOpen(false);
    guideButton.current?.focus();
  }, []);
  const [actionCue, setActionCue] = useState(null);
  const [, updateClock] = useState(0);
  const me = snapshot.players.find(player => player.id === session.id);
  const myIndex = snapshot.players.indexOf(me);
  const opponents = [...snapshot.players.slice(myIndex + 1), ...snapshot.players.slice(0, myIndex)];
  const crowded = opponents.length > 5;
  const places = crowded ? opponents.map((_, index) => `dense-${index}`) : opponentPlaces[opponents.length];
  const canStart = me.isHost && !snapshot.closingReason && snapshot.phase === 'lobby' && snapshot.players.length >= 2;
  const canInviteAI = me.isHost && snapshot.phase === 'lobby'
    && snapshot.players.length < 9 && !snapshot.players.some(player => player.isAI);
  const currentPlayer = snapshot.players.find(player => player.id === snapshot.turnPlayerId);
  const turnChanged = snapshot.turnPlayerId !== previousTurn;

  const foldEvents = snapshot.foldEvents ?? [];
  const { overlay: foldOverlay, pendingCount } = useFoldCards(snapshot.handNumber, foldEvents, snapshot.serverTime);
  const serverNow = snapshot.serverTime + (Date.now() - snapshot.receivedAt) / 1000;
  const waitingForTurn = Boolean(snapshot.turnPlayerId && snapshot.turnReadyAt && serverNow < snapshot.turnReadyAt);
  const turnActive = Boolean(!reconnecting && snapshot.turnPlayerId && (!snapshot.turnReadyAt || serverNow >= snapshot.turnReadyAt));

  useEffect(() => {
    if (!snapshot.turnPlayerId && snapshot.phase !== 'revealing') return undefined;
    const timer = window.setInterval(() => updateClock(value => value + 1), 100);
    return () => window.clearInterval(timer);
  }, [snapshot.turnPlayerId, snapshot.phase]);
  useEffect(() => { const hand = new Image(); hand.src = dealerHandUrl; }, []);
  useEffect(() => setPreviousTurn(snapshot.turnPlayerId), [snapshot.turnPlayerId]);
  useEffect(() => {
    const action = snapshot.lastAction;
    if (!action || action.playerId === session.id) {
      setActionCue(null);
      return undefined;
    }
    setActionCue({ playerId: action.playerId, text: action.action });
    const timer = window.setTimeout(() => setActionCue(null), 3000);
    return () => window.clearTimeout(timer);
  }, [session.id, snapshot.handNumber, snapshot.lastAction?.eventId, snapshot.lastAction?.playerId, snapshot.lastAction?.action]);
  useEffect(() => {
    if (!copied) return undefined;
    const timer = window.setTimeout(() => setCopied(false), 1800);
    return () => window.clearTimeout(timer);
  }, [copied]);

  async function copyCode() {
    if (await copyText(session.code)) {
      setCopied(true);
    } else {
      onDismissNotice(`방 코드: ${session.code}`);
    }
  }

  async function inviteAI() {
    if (inviting) return;
    setInviting(true);
    try {
      await onInviteAI();
    } finally {
      setInviting(false);
    }
  }

  return (
    <section className="game salon">
      <header className="topbar">
        <a className="brand small" href="/" onClick={event => { event.preventDefault(); onLeave(); }}>
          <span className="brand-mark">R</span><span>RIVER<span className="brand-dot">.</span></span>
        </a>
        <div className="room-meta">
          <span className="live-dot" /><span>PRIVATE TABLE</span><b>{session.code}</b>
          <button aria-label="방 코드 복사" onClick={copyCode}>▢</button>
        </div>
        <button ref={guideButton} className="leave" type="button" aria-expanded={guideOpen} aria-controls="hand-guide" onClick={() => setGuideOpen(value => !value)}>족보 안내</button>
        {snapshot.gameId && !snapshot.closingReason && <button className="leave" onClick={() => setInviteOpen(true)}>친구 초대</button>}
        {me.isHost && !snapshot.closingReason && <button className="leave" onClick={onClose}>방 종료</button>}
        <button className="leave" onClick={onLeave}>나가기 <span>↗</span></button>
      </header>
      {reconnecting && <div role="status">서버에 다시 연결하고 있습니다. 최신 게임 상태를 확인하는 중입니다.</div>}
      {snapshot.closingReason && <div role="status">현재 핸드 정산 후 방이 종료됩니다.</div>}
      {guideOpen && <HandGuide snapshot={snapshot} player={me} onClose={closeGuide} />}
      {inviteOpen && <InviteDialog gameId={snapshot.gameId} onClose={() => setInviteOpen(false)} />}

      <div className="game-content">
      <ChipLegend />
      <div className={`game-main${snapshot.result ? ' has-result' : ''}`}>
      <div className="table-wrap">
        <div className="table-shadow" />
        <section className={`felt${crowded ? ' crowded' : ''}`} aria-label="홀덤 테이블">
          <DealerStation boardLength={snapshot.board.length} burnedCardCount={snapshot.burnedCardCount} serverNow={serverNow} boardDealStartedAt={snapshot.boardDealStartedAt} />
          <div className="table-center">
          <SponsorMark sponsor={tableSponsor} />
          <div className="board-area">
          <BurnPile boardLength={snapshot.board.length} burnedCardCount={snapshot.burnedCardCount} serverNow={serverNow} boardDealStartedAt={snapshot.boardDealStartedAt} foldedCardCount={Math.max(0, foldEvents.length * 2 - pendingCount * 2)} />
          <div className="board">
            {Array.from({ length: 5 }, (_, index) => (
              <PlayingCard card={snapshot.board[index]} className="is-new" key={snapshot.board[index] ? `${snapshot.handNumber}-${snapshot.board[index].rank}${snapshot.board[index].suit}` : `empty-${index}`} />
            ))}
          </div>
          <div className="pot-pile" data-pot-pile>
            <div className="pot-label">팟 <strong>{snapshot.pot.toLocaleString('ko-KR')}</strong></div>
            <ChipBank amount={snapshot.pot} payments={snapshot.potPayments} kind="pot-chips" />
          </div>
          </div>
          </div>
          <div className="seats">
            {opponents.map((player, index) => (
              <PlayerSeat
                index={places[index]}
                isTurn={player.id === snapshot.turnPlayerId}
                key={player.id}
                phase={snapshot.phase}
                player={player}
                actionCue={actionCue?.playerId === player.id ? actionCue.text : null}
                foldedWithCards={foldEvents.some(event => event.playerId === player.id)}
                turnChanged={turnChanged && player.id === snapshot.turnPlayerId}
              />
            ))}
          </div>
          <div className={`center-note ${snapshot.phase === 'revealing' ? 'showdown-cue' : ''}`}>
            {snapshot.phase === 'lobby'
              ? snapshot.players.length < 2 ? '친구에게 방 코드를 보내세요' : '호스트가 게임을 시작할 수 있어요'
              : snapshot.phase === 'revealing' ? snapshot.message
              : currentPlayer ? waitingForTurn ? '다음 차례 준비 중…' : `${currentPlayer.id === me.id ? '내' : `${currentPlayer.name}님` }의 차례${snapshot.aiThinking ? ' · 판단 중…' : ''}` : snapshot.result?.foldWin ? '폴드로 종료' : '쇼다운'}
          </div>
        </section>
        {snapshot.result && <PotAward key={snapshot.handNumber} results={snapshot.result.players} />}
        <BetChipFlight action={snapshot.lastAction} handNumber={snapshot.handNumber} />
        <div className="fold-flight-layer" ref={foldOverlay} aria-hidden="true" />
        {(snapshot.phase === 'preflop' || (snapshot.phase === 'revealing' && serverNow < snapshot.dealEndsAt)) && (
          <OpeningDeal key={snapshot.handNumber} players={snapshot.players} dealStartedAt={snapshot.dealStartedAt}
            dealEndsAt={snapshot.dealEndsAt} serverTime={snapshot.serverTime} receivedAt={snapshot.receivedAt} />
        )}
        {snapshot.board.length > 0 && snapshot.boardDealStartedAt != null && (
          <BoardDeal key={`${snapshot.handNumber}-${snapshot.boardDealStartedAt}`} count={snapshot.board.length}
            startedAt={snapshot.boardDealStartedAt} endsAt={snapshot.boardDealEndsAt}
            serverTime={snapshot.serverTime} receivedAt={snapshot.receivedAt} />
        )}
        <div className={`hand-controls ${snapshot.phase !== 'lobby' && !snapshot.result ? 'has-game-controls' : ''}`}>
          <PlayerHand player={me} handNumber={snapshot.handNumber} isTurn={snapshot.turnPlayerId === me.id} />
          {snapshot.phase !== 'lobby' && !snapshot.result && <div className="hand-action-slot">
            <ActionPanel enabled={turnActive} onAction={(action, extra) => onAction(action, { ...extra, handNumber: snapshot.handNumber, turnVersion: snapshot.turnVersion })} player={me} snapshot={snapshot} />
          </div>}
        </div>
      </div>

      {snapshot.result ? (
        <HandResult key={snapshot.handNumber} snapshot={snapshot} me={me}
          onAutoStart={onAutoStart} onNext={() => onAction('start', { handNumber: snapshot.handNumber })} />
      ) : <section className="bottom-panel">
        <div className="status-line">
          <div className="game-status" role="status">
            {snapshot.lastAction ? <p><strong>최근 행동</strong> {snapshot.lastAction.playerId === me.id ? '나' : `${snapshot.lastAction.name}님`} · {snapshot.lastAction.action}</p> : <p>{snapshot.message}</p>}
          </div>
          <AutoStartToggle enabled={snapshot.autoStart} isHost={me.isHost} onChange={onAutoStart} />
          <div className="hand-info">
            {snapshot.handNumber
              ? `HAND ${String(snapshot.handNumber).padStart(2, '0')} · ${snapshot.phase.toUpperCase()} · BLINDS ${snapshot.smallBlind}/${snapshot.bigBlind}`
              : 'LOBBY · 2–9 PLAYERS'}
          </div>
        </div>
        {(canInviteAI || canStart) && <div className="control-row">
          {canInviteAI && (
            <button className="secondary invite-ai" type="button" onClick={inviteAI} disabled={inviting}>
              {inviting ? '초대 중…' : '✦ Upstage AI 초대'}
            </button>
          )}
          {canStart && (
            <button className="primary start" onClick={() => onAction('start')}>
              게임 시작 <span>↗</span>
            </button>
          )}
        </div>}
      </section>}
      </div>
      <TableChat messages={snapshot.chat || []} onSend={onMessage} />
      </div>
      {notice && <button className="toast show" onClick={onDismissNotice} role="status">{notice}{copied ? ' · 복사됨' : ''}</button>}
      {!notice && copied && <div className="toast show" role="status">방 코드를 복사했어요.</div>}
    </section>
  );
}
