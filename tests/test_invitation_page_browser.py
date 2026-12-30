"""Exercise the built invitation page in a browser with isolated API responses."""
import functools
import http.server
import json
import shutil
import subprocess
import threading
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / 'dist'
CHROME = shutil.which('google-chrome') or shutil.which('chromium')

DRIVER = r'''
<script>
const scenario = new URLSearchParams(location.search).get('scenario');
const fakeUser = {id:'user', nickname:'player'};
let joins = 0;
let resumes = 0;
let lastCalls = 0;
let stateCalls = 0;
let acted = false;
let creationPayload = null;
let probabilityAttempts = 0;
let probabilityNetworkCalls = 0;
let failedWorkerOnce = false;
let staleDelivery = null;
let dealStarted = Date.now()/1000;
if (scenario === 'sponsor_missing' || scenario === 'sponsor_square') {
  const observer = new MutationObserver(() => {
    const logo = document.querySelector('.sponsor-mark img');
    if (logo) {
      observer.disconnect();
      logo.src = scenario === 'sponsor_missing' ? '/missing-sponsor-logo.png'
        : 'data:image/svg+xml,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200"><rect width="200" height="200" fill="blue"/></svg>');
    }
  });
  observer.observe(document.documentElement, {childList:true, subtree:true});
}
if (scenario === 'guide_off') {
  const NativeWorker = window.Worker;
  window.Worker = class extends NativeWorker {
    constructor(...args) { super(...args); probabilityAttempts++; }
  };
}
if (scenario === 'guide_retry') {
  const NativeWorker = window.Worker;
  window.Worker = class extends NativeWorker {
    constructor(...args) { super(...args); this.stopped = false; probabilityAttempts++; }
    postMessage(value) {
      if (!failedWorkerOnce) setTimeout(() => {
        if (!this.stopped && !failedWorkerOnce) { failedWorkerOnce = true; this.onerror?.(new Event('error')); }
      }, 0);
      else super.postMessage(value);
    }
    terminate() { this.stopped = true; super.terminate(); }
  };
}
if (scenario === 'guide_stale') {
  const NativeWorker = window.Worker;
  window.Worker = class extends NativeWorker {
    postMessage(value) {
      if (value.board.length === 3) {
        // Simulate a result already queued when the old worker is terminated.
        staleDelivery = () => this.onmessage?.({data:{result:{counts:[1,0,0,0,0,0,0,0,0],
          categories:[{key:'high_card',name:'하이 카드',count:1}],total:1,estimated:false,current:0}}});
      } else super.postMessage(value);
    }
  };
}
let checkingLast = false;
let lobbyDuringCheck = false;
if (scenario === 'timeout_return') sessionStorage.setItem('river-room', JSON.stringify({owner:'user',session:{id:'player-id',code:'1234',name:'player'}}));
setInterval(() => { if (checkingLast && document.querySelector('.entry')) lobbyDuringCheck = true; }, 10);
window.fetch = async (url, options) => {
  const path = new URL(url, location.href).pathname;
  let result = {}, status = 200;
  if (path === '/api/auth/me') {
    if (scenario === 'login') { status = 401; result = {error:'로그인이 필요합니다.'}; }
    else result = {user: fakeUser};
  }
  else if (path === '/api/auth/login') result = {user: fakeUser};
  else if (path === '/api/action') { acted = true; result = {ok:true}; }
  else if (path === '/api/hand-probabilities') {
    probabilityNetworkCalls++;
    status = 500; result = {error:'화면은 확률 API를 호출하면 안 됩니다.'};
  }
  else if (path === '/api/create') { creationPayload = JSON.parse(options.body); result = {id:'player-id',code:'1234'}; }
  else if (path === '/api/games/resume') {
    resumes++;
    if (scenario === 'resume_failure') { status = 400; result = {error:'복귀할 수 없습니다.'}; }
    else result = {id:'player-id', code:'1234'};
  }
  else if (path === '/api/games/join-invitation') {
    joins++;
    if (scenario === 'failure') { status = 400; result = {error:'참가할 수 없습니다.'}; }
    else result = {id:'player-id', code:'1234'};
  } else if (path === '/api/state') result = {
    code:'1234', gameId:'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', phase:'lobby', handNumber:0,
    board:[], pot:0, currentBet:0, minimumRaise:20, turnPlayerId:null,
    players:[{id:'player-id',name:'player',chips:1000,streetBet:0,folded:false,allIn:false,
      isDealer:true,isHost:true,isAI:false,rankLabel:'',won:false,holeCards:[]}],
    result:null,nextHandSeconds:null,message:'',smallBlind:10,bigBlind:20,chat:[],
    aiThinking:false,autoStart:false,turnVersion:null,turnReadyAt:null,burnedCardCount:0,serverTime:Date.now()/1000
  };
  else if (path === '/api/games/last') {
    lastCalls++;
    if (scenario === 'resume_slow') {
      checkingLast = true;
      await new Promise(resolve => setTimeout(resolve, 500));
      checkingLast = false;
    }
    result = (scenario.startsWith('resume_') || (scenario === 'timeout_return' && lastCalls > 1))
      ? {enabled:true,game:{gameId:'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',code:'1234'}}
      : {enabled:false,game:null};
  }
  if (path === '/api/state' && scenario === 'timeout_return' && ++stateCalls === 1) {
    status = 404; result = {error:'방을 찾을 수 없습니다.'};
  }
  if (path === '/api/state' && scenario.startsWith('create_')) result.showHandProbabilities = creationPayload?.showHandProbabilities;
  if (path === '/api/state' && scenario.startsWith('sponsor_')) {
    const count = ['sponsor_missing', 'sponsor_square'].includes(scenario) ? 0 : Number(scenario.slice('sponsor_'.length));
    result.phase = ({0:'preflop',3:'flop',4:'turn',5:'river'})[count];
    result.handNumber = 1;
    result.board = [{rank:'Q',suit:'♠'}, {rank:'J',suit:'♠'}, {rank:'2',suit:'♦'}, {rank:'10',suit:'♠'}, {rank:'4',suit:'♣'}].slice(0, count);
    result.players[0].holeCards = [{rank:'A',suit:'♠'}, {rank:'K',suit:'♠'}];
    result.players.push({id:'opponent-id',name:'opponent',chips:980,streetBet:20,folded:false,allIn:false,
      isDealer:false,isHost:false,isAI:false,rankLabel:'',won:false,holeCards:[],positionNames:['BB']});
  }
  if (path === '/api/state' && scenario.startsWith('deal_')) {
    result.phase = 'preflop'; result.handNumber = 1;
    result.dealStartedAt = dealStarted - (scenario === 'deal_elapsed' ? 20 : scenario === 'deal_resumed' ? .4 : 0);
    result.dealEndsAt = result.dealStartedAt + (scenario === 'deal_multi' ? 4.896 : 3.6);
    result.turnReadyAt = result.dealEndsAt;
    result.players[0].holeCards = [{rank:'A',suit:'♠'}, {rank:'K',suit:'♠'}];
    result.players.push({id:'opponent-id',name:'opponent',chips:980,streetBet:20,folded:false,allIn:false,
      isDealer:false,isHost:false,isAI:false,rankLabel:'',won:false,holeCards:[],positionNames:['BB']});
    if (scenario === 'deal_multi') result.players.push({id:'third-id',name:'third',chips:990,streetBet:10,folded:false,allIn:false,
      isDealer:false,isHost:false,isAI:false,rankLabel:'',won:false,holeCards:[],positionNames:['BB']});
  }
  if (path === '/api/state' && (scenario.startsWith('board_') || scenario === 'station_live')) {
    result.phase = ['board_flop', 'board_reduced', 'board_elapsed', 'station_live'].includes(scenario) ? 'flop' : 'turn';
    result.handNumber = 1;
    result.board = [{rank:'Q',suit:'♠'}, {rank:'J',suit:'♠'}, {rank:'2',suit:'♦'}];
    if (result.phase === 'turn') result.board.push({rank:'10',suit:'♠'});
    result.burnedCardCount = result.phase === 'flop' ? 1 : 2;
    result.boardDealStartedAt = dealStarted - (scenario === 'board_elapsed' ? 10 : 0);
    result.boardDealEndsAt = result.boardDealStartedAt + (result.phase === 'flop' ? 2.2 : 1.55);
    result.turnPlayerId = 'player-id';
    result.turnReadyAt = result.boardDealEndsAt;
    result.players[0].holeCards = [{rank:'A',suit:'♠'}, {rank:'K',suit:'♠'}];
  }
  if (path === '/api/state' && scenario.startsWith('station_') && scenario !== 'station_live') {
    result.pot = 51; result.potPayments = [10,10,25,6];
    result.phase = scenario === 'station_empty' ? 'preflop' : 'showdown';
    result.handNumber = 1;
    result.players[0].holeCards = [{rank:'A',suit:'♠'}, {rank:'K',suit:'♠'}];
    if (scenario === 'station_complete' || scenario.startsWith('station_layout_')) {
      result.board = [{rank:'Q',suit:'♠'}, {rank:'J',suit:'♠'}, {rank:'2',suit:'♦'}, {rank:'10',suit:'♠'}, {rank:'4',suit:'♣'}];
      result.boardDealStartedAt = dealStarted - 10;
      result.boardDealEndsAt = result.boardDealStartedAt + 1.55;
      result.burnedCardCount = 3;
      if (scenario.startsWith('station_layout_')) {
        const count = Number(scenario.slice('station_layout_'.length));
        for (let i = 1; i < count; i++) result.players.push({id:'p'+i,name:'player '+i,chips:1000,streetBet:0,folded:false,allIn:false,
          isDealer:false,isHost:false,isAI:false,rankLabel:'',won:false,holeCards:[],positionNames:i === 1 ? ['BTN','SB'] : []});
      }
    }
  }
  if (path === '/api/state' && ['guide_on', 'guide_off', 'guide_retry', 'guide_stale'].includes(scenario)) {
    result.showHandProbabilities = scenario !== 'guide_off';
    result.phase = acted ? 'turn' : 'flop';
    result.handNumber = 1;
    result.board = [{rank:'Q',suit:'♠'}, {rank:'J',suit:'♠'}, {rank:'2',suit:'♦'}];
    if (acted) result.board.push({rank:'10',suit:'♠'});
    result.players[0].holeCards = [{rank:'A',suit:'♠'}, {rank:'K',suit:'♠'}];
    result.players[0].streetBet = 0;
    result.currentBet = 20;
    result.turnPlayerId = 'player-id';
    result.turnVersion = 1;
  }
  if (path === '/api/state' && scenario.startsWith('fold_')) {
    result.phase = 'preflop'; result.handNumber = 1;
    result.players[0].holeCards = [{rank:'A',suit:'♠'}, {rank:'K',suit:'♠'}];
    result.players[0].positionNames = ['BTN'];
    result.players.push({id:'opponent-id',name:'opponent',chips:980,streetBet:20,folded:false,allIn:false,
      isDealer:false,isHost:false,isAI:false,rankLabel:'',won:false,holeCards:[],positionNames:['BB']});
    result.players.push({id:'third-id',name:'third',chips:980,streetBet:20,folded:false,allIn:false,
      isDealer:false,isHost:false,isAI:false,rankLabel:'',won:false,holeCards:[],positionNames:['SB']});
    result.foldEvents = [];
    if (acted || scenario === 'fold_existing') {
      const id = scenario === 'fold_own' ? 'player-id' : 'opponent-id';
      result.players.find(p => p.id === id).folded = true;
      result.foldEvents.push({id:3,playerId:id,occurredAt:scenario === 'fold_stale' ? dealStarted - 20 : dealStarted});
      if (scenario === 'fold_batch') {
        result.players[2].folded = true;
        result.foldEvents.push({id:4,playerId:'third-id',occurredAt:dealStarted});
      }
    }
  }
  if (path === '/api/state' && ['positions', 'bet_motion', 'opponent_motion', 'check_motion', 'old_motion', 'reduced_motion', 'opponent_check', 'opponent_raise'].includes(scenario)) {
    result.phase = 'preflop';
    result.handNumber = 1;
    result.players[0].positionNames = ['BTN', 'SB'];
    result.players.push({id:'opponent-id',name:'opponent',chips:980,streetBet:20,folded:false,allIn:false,
      isDealer:false,isHost:false,isAI:false,rankLabel:'',won:false,holeCards:[],positionNames:['BB']});
    result.players.push({id:'waiting-id',name:'waiting',chips:1000,streetBet:0,folded:true,allIn:false,
      isDealer:false,isHost:false,isAI:false,rankLabel:'',won:false,holeCards:[],positionNames:[],waitingNextHand:true});
    if (scenario !== 'positions') {
      result.currentBet = 20;
      result.players[0].streetBet = scenario === 'check_motion' ? 20 : 10;
      result.turnPlayerId = acted ? 'opponent-id' : 'player-id';
      result.turnVersion = acted ? 2 : 1;
      if (acted || scenario === 'old_motion') result.lastAction = {
        playerId:scenario.startsWith('opponent_') ? 'opponent-id' : 'player-id', name:'player', action:scenario === 'opponent_check' || scenario === 'check_motion' ? '체크' : scenario === 'opponent_raise' ? '레이즈 40' : '콜 10',
        chipsAdded:scenario === 'opponent_check' || scenario === 'check_motion' ? 0 : 10, eventId:2
      };
    }
  }
  return new Response(JSON.stringify(result), {status,headers:{'Content-Type':'application/json'}});
};
const waitFor = async fn => {
  for (let n = 0; n < 100; n++) { if (fn()) return; await new Promise(r => setTimeout(r, 25)); }
  throw new Error('화면이 나타나지 않았습니다');
};
const button = label => [...document.querySelectorAll('button')].find(b => b.textContent.trim() === label);
window.addEventListener('load', async () => {
  const output = document.createElement('pre'); output.id = 'browser-test-result';
  try {
    if (scenario.startsWith('create_')) {
      await waitFor(() => document.querySelector('.entry-card'));
      const checkbox = document.querySelector('.probability-setting input');
      const initial = checkbox.checked;
      if (scenario === 'create_on') checkbox.click();
      document.querySelector('.create-human').click();
      await waitFor(() => document.querySelector('[aria-label="홀덤 테이블"]'));
      button('족보 안내').click();
      await waitFor(() => document.querySelector('.hand-guide'));
      output.textContent = JSON.stringify({initial, sent:creationPayload.showHandProbabilities, column:document.querySelector('.hand-guide-label').textContent.includes('최종 족보 확률')});
      document.body.append(output);
      return;
    }
    if (scenario === 'login') {
      await waitFor(() => document.querySelector('.auth-card'));
      const setValue = (input, value) => {
        Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(input, value);
        input.dispatchEvent(new Event('input', {bubbles:true}));
      };
      setValue(document.querySelector('input[type="email"]'), 'player@example.test');
      setValue(document.querySelector('input[type="password"]'), 'password');
      document.querySelector('.auth-card').requestSubmit();
    }
    if (scenario.startsWith('resume_') || scenario === 'timeout_return') {
      await waitFor(() => document.querySelector('#resume-page-title'));
      const onlyResume = !document.querySelector('.entry') && document.body.textContent.includes('방 코드 1234');
      const beforeResume = resumes;
      if (scenario === 'resume_decline' || scenario === 'resume_slow') {
        button('나중에').click();
        await waitFor(() => document.querySelector('.entry'));
        output.textContent = JSON.stringify({onlyResume,beforeResume,resumes,lobby:true,lobbyDuringCheck});
      } else {
        button('다시 참가').click();
        if (scenario === 'resume_failure') {
          await waitFor(() => document.querySelector('[role="alert"]'));
          const error = document.querySelector('[role="alert"]').textContent;
          const remained = !!document.querySelector('#resume-page-title') && !document.querySelector('.entry');
          button('나중에').click();
          await waitFor(() => document.querySelector('.entry'));
          output.textContent = JSON.stringify({onlyResume,beforeResume,resumes,error,remained,lobby:true,staleError:document.body.textContent.includes(error)});
        } else {
          await waitFor(() => document.querySelector('[aria-label="홀덤 테이블"]'));
          output.textContent = JSON.stringify({onlyResume,beforeResume,resumes,table:true});
        }
      }
      document.body.append(output);
      return;
    }
    await waitFor(() => document.querySelector('#invitation-page-title'));
    const onlyInvitation = !button('새 테이블 만들기') && !document.querySelector('.entry');
    const beforeJoin = joins;
    if (scenario === 'invalid') {
      const invalid = document.body.textContent.includes('올바르지 않은 초대 링크');
      button('돌아가기').click();
      await waitFor(() => document.querySelector('.entry'));
      output.textContent = JSON.stringify({onlyInvitation,invalid,beforeJoin,joins,lobby:true,inviteRemoved:!location.search.includes('invite=')});
    } else if (scenario === 'decline') {
      button('참가하지 않기').click();
      await waitFor(() => document.querySelector('.entry'));
      output.textContent = JSON.stringify({onlyInvitation,beforeJoin,joins,lobby:true,inviteRemoved:!location.search.includes('invite=')});
    } else {
      button('참가하기').click();
      if (scenario === 'failure') {
        await waitFor(() => document.querySelector('[role="alert"]'));
        const error = document.querySelector('[role="alert"]').textContent;
        const remained = !!document.querySelector('#invitation-page-title') && !document.querySelector('.entry');
        button('참가하지 않기').click();
        await waitFor(() => document.querySelector('.entry'));
        output.textContent = JSON.stringify({onlyInvitation,beforeJoin,joins,error,remained,lobby:true,staleError:document.body.textContent.includes(error)});
      } else {
        await waitFor(() => document.querySelector('[aria-label="홀덤 테이블"]'));
        if (scenario.startsWith('sponsor_')) {
          if (scenario === 'sponsor_missing') await waitFor(() => document.querySelector('.sponsor-name'));
          else await waitFor(() => document.querySelector('.sponsor-mark img')?.naturalWidth > 0);
          const mark = document.querySelector('.sponsor-mark');
          const box = mark.getBoundingClientRect();
          const intersects = other => box.left < other.right && box.right > other.left && box.top < other.bottom && box.bottom > other.top;
          const board = document.querySelector('.board');
          const placeholders = [...board.querySelectorAll('.empty-card')];
          const slotsReserved = board.querySelectorAll('.card').length === 5;
          const placeholdersHidden = placeholders.every(el => getComputedStyle(el).visibility === 'hidden');
          const boardClear = !intersects(board.getBoundingClientRect());
          const potClear = !intersects(document.querySelector('.pot-label').getBoundingClientRect());
          const seatsClear = [...document.querySelectorAll('.felt .seat')].every(el => !intersects(el.getBoundingClientRect()));
          const source = mark.querySelector('img');
          const logoBox = source?.getBoundingClientRect();
          const proportional = !source || Math.abs(logoBox.width / logoBox.height - source.naturalWidth / source.naturalHeight) < .03;
          const accessibleName = mark.getAttribute('aria-label') || '';
          const fallback = mark.querySelector('.sponsor-name')?.textContent || '';
          const transparent = getComputedStyle(mark).backgroundColor === 'rgba(0, 0, 0, 0)';
          const noTestLabel = !mark.textContent.includes('테스트 스폰서');
          output.textContent = JSON.stringify({onlyInvitation,beforeJoin,joins,table:true,
            name:accessibleName.includes(': '),logo:!!source && source.naturalWidth > 0,
            fallback:!!fallback, fallbackMatches:!fallback || accessibleName.endsWith(`: ${fallback}`),
            placeholders:placeholders.length, slotsReserved,placeholdersHidden,boardClear,potClear,seatsClear,proportional,transparent,noTestLabel});
        } else if (scenario.startsWith('station_')) {
          if (scenario.startsWith('station_layout_')) {
            await waitFor(() => document.querySelector('.sponsor-mark img')?.naturalWidth > 0);
            const station = document.querySelector('.dealer-station').getBoundingClientRect();
            const felt = document.querySelector('.felt').getBoundingClientRect();
            const overlaps = other => station.left < other.right && station.right > other.left && station.top < other.bottom && station.bottom > other.top;
            const dealerCards = [...document.querySelectorAll('.dealer-station .station-card')].map(el => el.getBoundingClientRect());
            const intersects = (a,b) => a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
            const playerOverlap = [...document.querySelectorAll('.felt .seat')].some(seat =>
              [...seat.querySelectorAll('.seat-cards .card, .seat-stack')].some(el => dealerCards.some(card => intersects(card, el.getBoundingClientRect()))));
            const boardOverlap = overlaps(document.querySelector('.board').getBoundingClientRect());
            const note = document.querySelector('.center-note').getBoundingClientRect();
            const boardRect = document.querySelector('.board').getBoundingClientRect();
            const cueClear = !(note.left < boardRect.right && note.right > boardRect.left && note.top < boardRect.bottom && note.bottom > boardRect.top);
            const deck = document.querySelector('[data-dealer-deck]').getBoundingClientRect();
            const pile = document.querySelector('[data-burn-pile]').getBoundingClientRect();
            const chipPile = document.querySelector('[data-pot-pile]').getBoundingClientRect();
            const potCounts = Object.fromEntries([...document.querySelectorAll('[data-pot-pile] .chip-stack')].map(el => [el.dataset.denom, Number(el.dataset.count)]));
            const itemsInside = deck.left >= station.left && deck.right <= station.right && pile.right <= boardRect.left && chipPile.left >= boardRect.right && potCounts['10'] === 2 && potCounts['25'] === 1 && potCounts['5'] === 1 && potCounts['1'] === 1;
            const leftEdge = station.left >= felt.left && station.right <= felt.left + felt.width * .35;
            const potLabel = document.querySelector('.pot-label').getBoundingClientRect();
            const chipBank = document.querySelector('[data-pot-pile] .chip-bank').getBoundingClientRect();
            const potAboveChips = potLabel.bottom <= chipBank.top && potLabel.left >= boardRect.right;
            const identities = [...document.querySelectorAll('[data-player-info]')];
            const identitiesOutside = identities.every(el => { const r = el.getBoundingClientRect(); return r.bottom <= felt.top || r.top >= felt.bottom; });
            const seats = [...document.querySelectorAll('.felt .seat')];
            const cardsInside = seats.every(seat => [...seat.querySelectorAll('.seat-cards .card')].every(card => {
              const r = card.getBoundingClientRect(); return r.left >= felt.left && r.right <= felt.right && r.top >= felt.top && r.bottom <= felt.bottom;
            }));
            const chipsBeside = seats.every(seat => {
              const cards = seat.querySelector('.seat-cards').getBoundingClientRect();
              const chips = seat.querySelector('.seat-stack').getBoundingClientRect();
              return !!seat.querySelector('.seat-stack .chip-bank') && chips.left >= cards.right;
            });
            const transparent = el => { const s = getComputedStyle(el); return s.backgroundImage === 'none' && s.backgroundColor === 'rgba(0, 0, 0, 0)' && parseFloat(s.borderWidth) === 0; };
            const panelFree = seats.every(transparent) && transparent(document.querySelector('.dealer-station'));
            const dealerHasNoText = !document.querySelector('.dealer-station').textContent.trim();
            const myHandKept = !!document.querySelector('.player-hand .pocket-cards .card');
            const brand = document.querySelector('.sponsor-mark').getBoundingClientRect();
            const brandClear = ![...document.querySelectorAll('.felt .seat, .dealer-station .station-card, .board, .pot-label')]
              .some(el => intersects(brand, el.getBoundingClientRect()));
            output.textContent = JSON.stringify({onlyInvitation,beforeJoin,joins,table:true,playerOverlap,boardOverlap,itemsInside,leftEdge,potAboveChips,cueClear,
              identitiesOutside,cardsInside,chipsBeside,panelFree,dealerHasNoText,myHandKept,brandClear});
            document.body.append(output);
            return;
          }
          if (scenario === 'station_live') {
            await waitFor(() => document.querySelector('.board-deal .burn-card'));
            const before = document.querySelectorAll('[data-burn-pile] .burn-pile-card').length;
            await waitFor(() => document.querySelectorAll('[data-burn-pile] .burn-pile-card').length === 1);
            await waitFor(() => !document.querySelector('.board-deal .burn-card'));
            output.textContent = JSON.stringify({onlyInvitation,beforeJoin,joins,table:true, before,
              deck:!!document.querySelector('[data-dealer-deck] .station-card'),
              burned:document.querySelectorAll('[data-burn-pile] .burn-pile-card').length});
            document.body.append(output);
            return;
          }
          output.textContent = JSON.stringify({onlyInvitation,beforeJoin,joins,table:true,
            deck:!!document.querySelector('[data-dealer-deck] .station-card'),
            burned:document.querySelectorAll('[data-burn-pile] .burn-pile-card').length,
            labelled:!!document.querySelector('[data-burn-pile]')?.getAttribute('aria-label')});
        } else if (scenario.startsWith('board_')) {
          const skipped = ['board_elapsed', 'board_reduced'].includes(scenario);
          if (!skipped) await waitFor(() => document.querySelector('.board-deal .burn-card'));
          if (scenario === 'board_resize') window.dispatchEvent(new Event('resize'));
          const burn = document.querySelector('.board-deal .burn-card');
          const cards = [...document.querySelectorAll('.board-deal .board-flight')];
          let aligned = true;
          if (scenario === 'board_origin' && burn) {
            const frames = burn.getAnimations().map(a => a.effect.getKeyframes()).find(f => f[0]?.transform);
            const coordinate = value => value?.match(/^translate\(([-\d.]+)px,\s*([-\d.]+)px\)/)?.slice(1).map(Number);
            const start = coordinate(frames?.[0]?.transform), end = coordinate(frames?.at(-1)?.transform);
            const layer = document.querySelector('.board-deal').getBoundingClientRect();
            const deck = document.querySelector('[data-dealer-deck]').getBoundingClientRect();
            const pile = document.querySelector('[data-burn-pile]').getBoundingClientRect();
            aligned = !!start && !!end && Math.abs(start[0] - (deck.left + deck.width / 2 - layer.left)) < 1
              && Math.abs(start[1] - (deck.top + deck.height / 2 - layer.top)) < 1
              && Math.abs(end[0] - (pile.left + pile.width / 2 - layer.left)) < 1
              && Math.abs(end[1] - (pile.top + pile.height / 2 - layer.top)) < 1;
          }
          output.textContent = JSON.stringify({onlyInvitation,beforeJoin,joins,table:true,
            burn:!!burn, indices:cards.map(card => card.dataset.boardIndex),
            hand:!!document.querySelector('.board-deal .dealer-hand'), animated:!!burn?.getAnimations().length, aligned});
        } else if (scenario.startsWith('deal_')) {
          const skipped = ['deal_elapsed', 'deal_reduced'].includes(scenario);
          if (!skipped) await waitFor(() => document.querySelector('.dealer-hand'));
          if (scenario === 'deal_resize') window.dispatchEvent(new Event('resize'));
          const hand = document.querySelector('.dealer-hand');
          const cards = [...document.querySelectorAll('.pitch-back[data-deal-index]')];
          const secondAnimation = cards[1]?.getAnimations()[0];
          let aligned = true;
          if (scenario === 'deal_origin' && cards.length) {
            const frames = cards[0].getAnimations().map(a => a.effect.getKeyframes()).find(f => f[0]?.transform);
            const start = frames?.[0]?.transform?.match(/^translate\(([-\d.]+)px,\s*([-\d.]+)px\)/)?.slice(1).map(Number);
            const layer = document.querySelector('.opening-deal').getBoundingClientRect();
            const deck = document.querySelector('[data-dealer-deck]').getBoundingClientRect();
            aligned = !!start && Math.abs(start[0] - (deck.left + deck.width / 2 - layer.left)) < 1
              && Math.abs(start[1] - (deck.top + deck.height / 2 - layer.top)) < 1;
          }
          output.textContent = JSON.stringify({onlyInvitation,beforeJoin,joins,table:true,
            hand:!!hand, order:cards.map(card => card.dataset.dealSeat),
            handAnimated:!!hand?.getAnimations().length, aligned,
            resumed:scenario !== 'deal_resumed' || secondAnimation?.effect.getTiming().delay < 350});
        } else if (['guide_on', 'guide_off', 'guide_retry', 'guide_stale'].includes(scenario)) {
          const navBoxes = [...document.querySelector('.topbar').children].map(element => element.getBoundingClientRect());
          const navReadable = navBoxes.every((box, i) => box.left >= 0 && box.right <= window.innerWidth && (!i || navBoxes[i-1].right <= box.left));
          button('족보 안내').click();
          await waitFor(() => document.querySelectorAll('.hand-guide-rank').length === 9);
          const hasProbabilityColumn = document.querySelector('.hand-guide-label').textContent.includes('최종 족보 확률');
          const list = document.querySelector('.hand-guide').textContent;
          let updated = false;
          let retried = false;
          let staleIgnored = false;
          if (scenario === 'guide_retry') {
            await waitFor(() => document.querySelector('.hand-guide-retry'));
            document.querySelector('.hand-guide-retry').click();
            await waitFor(() => document.querySelector('.hand-guide-rank strong')?.textContent.includes('%'));
            retried = failedWorkerOnce && probabilityAttempts >= 2;
          }
          if (scenario === 'guide_on') {
            await waitFor(() => document.querySelector('.hand-guide-rank strong')?.textContent.includes('%'));
            const callButton = [...document.querySelectorAll('.action-btn')].find(b => b.textContent.trim().startsWith('콜'));
            callButton.click();
            await waitFor(() => acted && document.querySelector('.hand-guide-context').textContent.includes('현재 내 족보 · 스트레이트 플러시'));
            updated = true;
          }
          if (scenario === 'guide_stale') {
            await waitFor(() => staleDelivery);
            const callButton = [...document.querySelectorAll('.action-btn')].find(b => b.textContent.trim().startsWith('콜'));
            callButton.click();
            await waitFor(() => acted && document.querySelector('.hand-guide-context').textContent.includes('현재 내 족보 · 스트레이트 플러시'));
            updated = true;
            staleDelivery();
            await new Promise(resolve => setTimeout(resolve, 25));
            staleIgnored = document.querySelector('.hand-guide-context').textContent.includes('현재 내 족보 · 스트레이트 플러시');
          }
          document.querySelector('.hand-guide-close').click();
          await waitFor(() => !document.querySelector('.hand-guide'));
          output.textContent = JSON.stringify({onlyInvitation,beforeJoin,joins,table:true,navReadable,hasProbabilityColumn,hasRanking:list.includes('스트레이트 플러시'),updated,retried,staleIgnored,disabledNoWorker:scenario!=='guide_off'||probabilityAttempts===0,noProbabilityRequests:probabilityNetworkCalls===0,closed:!document.querySelector('.hand-guide')});
        } else if (scenario.startsWith('fold_')) {
          await waitFor(() => document.querySelector('[data-deal-seat="opponent-id"] .seat-cards .card') || scenario === 'fold_existing');
          if (scenario !== 'fold_existing') acted = true;
          const skipped = ['fold_existing','fold_reduced','fold_stale'].includes(scenario);
          if (skipped) await waitFor(() => document.querySelectorAll('[data-burn-pile] .burn-pile-card').length === 2);
          else await waitFor(() => document.querySelectorAll('.fold-flight-card').length >= 2);
          const cards = [...document.querySelectorAll('.fold-flight-card')];
          const before = document.querySelectorAll('[data-burn-pile] .burn-pile-card').length;
          let motion = true, hidden = true, aligned = true;
          if (cards.length) {
            const frames = cards[0].getAnimations()[0].effect.getKeyframes();
            motion = frames.length === 3 && frames[0].transform !== frames[2].transform && frames[2].transform.includes('rotate(');
            hidden = cards.every(card => card.classList.contains('pitch-back') && !card.textContent && getComputedStyle(card).visibility === 'visible');
            const end = frames.at(-1).transform.match(/^translate\(([-\d.]+)px,\s*([-\d.]+)px\)/)?.slice(1).map(Number);
            const layer = document.querySelector('.fold-flight-layer').getBoundingClientRect();
            const pile = document.querySelector('[data-burn-pile]').getBoundingClientRect();
            aligned = !!end && Math.abs(end[0] - (pile.left + pile.width / 2 - layer.left) + 3) < 1 && Math.abs(end[1] - (pile.top + pile.height / 2 - layer.top)) < 1;
          }
          if (scenario === 'fold_resize') window.dispatchEvent(new Event('resize'));
          await waitFor(() => document.querySelectorAll('.fold-flight-card').length === 0 && document.querySelectorAll('[data-burn-pile] .burn-pile-card').length === (scenario === 'fold_batch' ? 4 : 2));
          const after = document.querySelectorAll('[data-burn-pile] .burn-pile-card').length;
          const seat = document.querySelector(`[data-deal-seat="${scenario === 'fold_own' ? 'player-id' : 'opponent-id'}"]`);
          const source = seat.querySelector('.folded-cards');
          const sourceHidden = !!source && getComputedStyle(source).visibility === 'hidden';
          output.textContent = JSON.stringify({onlyInvitation,beforeJoin,joins,table:true,flights:cards.length,before,after,motion,hidden,sourceHidden,aligned});
        } else if (scenario === 'opponent_check' || scenario === 'opponent_raise') {
          document.querySelector('.action-btn:not([disabled])').click();
          await waitFor(() => document.querySelector('[data-player-info="opponent-id"] .opponent-action'));
          const badge = document.querySelector('[data-player-info="opponent-id"] .opponent-action');
          const style = getComputedStyle(badge);
          const text = badge.textContent;
          const visible = badge.getBoundingClientRect().width > 0 && style.visibility === 'visible' && style.display !== 'none';
          output.textContent = JSON.stringify({onlyInvitation,beforeJoin,joins,table:true,text,visible});
        } else if (['bet_motion', 'opponent_motion', 'check_motion', 'old_motion', 'reduced_motion'].includes(scenario)) {
          if (scenario !== 'old_motion') {
            const actionButton = [...document.querySelectorAll('.action-btn')].find(b => b.textContent.trim().startsWith(scenario === 'check_motion' ? '체크' : '콜'));
            actionButton.click();
            await waitFor(() => acted && document.querySelector('.game-status')?.textContent.includes(scenario === 'check_motion' ? '체크' : '콜 10'));
          }
          if (scenario === 'bet_motion' || scenario === 'opponent_motion') await waitFor(() => document.querySelector('.bet-flight-chip'));
          else await new Promise(resolve => setTimeout(resolve, 200));
          const chips = document.querySelectorAll('.bet-flight-chip').length;
          if (chips) {
            const chip = document.querySelector('.bet-flight-chip');
            const animation = chip.getAnimations()[0];
            if (!animation) throw new Error('칩 애니메이션을 찾을 수 없습니다');
            animation.pause();
            animation.currentTime = 50;
            const before = chip.getBoundingClientRect();
            animation.currentTime = 500;
            const after = chip.getBoundingClientRect();
            const moved = Math.abs(after.x - before.x) + Math.abs(after.y - before.y) > 1;
            output.textContent = JSON.stringify({onlyInvitation,beforeJoin,joins,table:true,chips,moved});
          } else output.textContent = JSON.stringify({onlyInvitation,beforeJoin,joins,table:true,chips});
        } else if (scenario === 'positions') {
          const own = document.querySelector('.player-hand .position-badges')?.textContent;
          const opponent = document.querySelector('[data-player-info="opponent-id"] .position-badges')?.textContent;
          const waiting = !!document.querySelector('[data-player-info="waiting-id"] .position-badges');
          output.textContent = JSON.stringify({onlyInvitation,beforeJoin,joins,table:true,own,opponent,waiting});
        } else output.textContent = JSON.stringify({onlyInvitation,beforeJoin,joins,table:true,inviteRemoved:!location.search.includes('invite=')});
      }
    }
  } catch (error) { output.textContent = JSON.stringify({error:error.message}); }
  document.body.append(output);
});
</script>
'''


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.split('?', 1)[0] == '/':
            html = (DIST / 'index.html').read_text(encoding='utf-8').replace('</head>', DRIVER + '</head>')
            data = html.encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            super().do_GET()

    def log_message(self, *args):
        pass


@unittest.skipUnless(CHROME and (DIST / 'index.html').exists(), 'Chrome 또는 빌드 결과가 없습니다. npm run build를 먼저 실행하세요.')
class InvitationPageBrowserTests(unittest.TestCase):
    def test_invitation_confirmation_and_navigation(self):
        handler = functools.partial(Handler, directory=str(DIST))
        with http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                cases = [(scenario, '1000,700') for scenario in ('accept', 'decline', 'failure', 'invalid', 'login')]
                cases += [(scenario, '390,844') for scenario in ('accept', 'decline')]
                cases += [(scenario, '1000,700') for scenario in ('resume_accept', 'resume_decline', 'resume_failure', 'resume_slow')]
                cases += [(scenario, '390,844') for scenario in ('resume_accept', 'resume_decline')]
                cases += [('positions', '1000,700'), ('positions', '390,844')]
                cases += [(scenario, size) for scenario in ('opponent_check', 'opponent_raise') for size in ('1000,700', '390,844')]
                cases += [(scenario, size) for scenario in ('deal_heads', 'deal_multi', 'deal_elapsed', 'deal_reduced', 'deal_resumed', 'deal_resize', 'deal_origin') for size in ('1000,700', '390,844')]
                cases += [(scenario, size) for scenario in ('board_flop', 'board_turn', 'board_elapsed', 'board_reduced', 'board_resize', 'board_origin') for size in ('1000,700', '390,844')]
                cases += [(scenario, size) for scenario in ('station_empty', 'station_complete', 'station_live') for size in ('1000,700', '390,844')]
                cases += [(scenario, size) for scenario in ('station_layout_2', 'station_layout_3', 'station_layout_9') for size in ('1000,700', '390,844')]
                cases += [(scenario, size) for scenario in ('sponsor_0', 'sponsor_3', 'sponsor_4', 'sponsor_5', 'sponsor_missing', 'sponsor_square') for size in ('1000,700', '390,844')]
                cases += [(scenario, size) for scenario in ('fold_opponent', 'fold_own', 'fold_batch', 'fold_existing', 'fold_reduced', 'fold_resize', 'fold_stale') for size in ('1000,700', '390,844')]
                cases += [(scenario, '1000,700') for scenario in ('bet_motion', 'opponent_motion', 'check_motion', 'old_motion', 'reduced_motion')]
                cases += [('bet_motion', '390,844'), ('timeout_return', '1000,700')]
                cases += [(scenario, size) for scenario in ('guide_on', 'guide_off') for size in ('1000,700', '390,844')]
                cases += [('guide_retry', '390,844')]
                cases += [('guide_stale', '390,844')]
                cases += [(scenario, '390,844') for scenario in ('create_on', 'create_off')]
                for scenario, window_size in cases:
                    with self.subTest(scenario=scenario, window_size=window_size):
                        invitation = 'bad' if scenario == 'invalid' else 'a' * 32
                        query = f'scenario={scenario}' if scenario.startswith(('resume_', 'create_')) or scenario == 'timeout_return' else f'invite={invitation}&scenario={scenario}'
                        url = f'http://127.0.0.1:{server.server_port}/?{query}'
                        command = [CHROME, '--headless', '--no-sandbox', '--disable-gpu',
                                   '--disable-dev-shm-usage', '--window-size=' + window_size, '--virtual-time-budget=6000']
                        if scenario in ('reduced_motion', 'deal_reduced', 'board_reduced', 'fold_reduced'):
                            command.append('--force-prefers-reduced-motion')
                        result = subprocess.run(command + ['--dump-dom', url], capture_output=True, text=True, timeout=25, check=True)
                        content = result.stdout.split('<pre id="browser-test-result">', 1)
                        self.assertEqual(len(content), 2, '초대 흐름의 결과를 읽지 못했습니다')
                        actual = json.loads(content[1].split('</pre>', 1)[0])
                        expected = {'onlyInvitation': True, 'beforeJoin': 0}
                        if scenario.startswith('create_'):
                            expected = {'initial':False, 'sent':scenario == 'create_on', 'column':scenario == 'create_on'}
                        elif scenario.startswith('resume_') or scenario == 'timeout_return':
                            expected = {'onlyResume': True, 'beforeResume': 0}
                            if scenario in ('resume_accept', 'timeout_return'):
                                expected.update(resumes=1, table=True)
                            elif scenario == 'resume_failure':
                                expected.update(resumes=1, error='복귀할 수 없습니다.', remained=True, lobby=True, staleError=False)
                            else:
                                expected.update(resumes=0, lobby=True, lobbyDuringCheck=False)
                        elif scenario.startswith('sponsor_'):
                            missing = scenario == 'sponsor_missing'
                            expected.update(joins=1, table=True, name=True, logo=not missing,
                                            fallback=missing, fallbackMatches=True,
                                            placeholders=5 if missing or scenario == 'sponsor_square' else 5 - int(scenario.split('_')[1]),
                                            slotsReserved=True, placeholdersHidden=True, boardClear=True, potClear=True, seatsClear=True, proportional=True,
                                            transparent=True, noTestLabel=True)
                        elif scenario.startswith('station_'):
                            if scenario.startswith('station_layout_'):
                                expected.update(joins=1, table=True, playerOverlap=False, boardOverlap=False, itemsInside=True, leftEdge=True, potAboveChips=True, cueClear=True,
                                                identitiesOutside=True, cardsInside=True, chipsBeside=True, panelFree=True, dealerHasNoText=True, myHandKept=True, brandClear=True)
                            elif scenario == 'station_live':
                                expected.update(joins=1, table=True, before=0, deck=True, burned=1)
                            else:
                                expected.update(joins=1, table=True, deck=True, burned=3 if scenario == 'station_complete' else 0, labelled=True)
                        elif scenario.startswith('board_'):
                            skipped = scenario in ('board_elapsed', 'board_reduced', 'board_resize')
                            indices = [] if skipped else (['0','1','2'] if scenario == 'board_flop' else ['3'])
                            expected.update(joins=1, table=True, burn=not skipped, indices=indices, hand=not skipped, animated=not skipped, aligned=True)
                        elif scenario.startswith('deal_'):
                            skipped = scenario in ('deal_elapsed', 'deal_reduced', 'deal_resize')
                            order = [] if skipped else (['opponent-id', 'third-id', 'player-id'] if scenario == 'deal_multi' else ['opponent-id', 'player-id']) * 2
                            expected.update(joins=1, table=True, hand=not skipped, order=order, handAnimated=not skipped, aligned=True, resumed=True)
                        elif scenario in ('guide_on', 'guide_off', 'guide_retry', 'guide_stale'):
                            expected.update(joins=1, table=True, navReadable=True, hasProbabilityColumn=scenario != 'guide_off', hasRanking=True, updated=scenario in ('guide_on','guide_stale'), retried=scenario == 'guide_retry', staleIgnored=scenario == 'guide_stale', disabledNoWorker=True, noProbabilityRequests=True, closed=True)
                        elif scenario.startswith('fold_'):
                            skipped = scenario in ('fold_existing', 'fold_reduced', 'fold_stale')
                            expected.update(joins=1, table=True, flights=0 if skipped else 4 if scenario == 'fold_batch' else 2,
                                            before=2 if skipped else 0, after=4 if scenario == 'fold_batch' else 2,
                                            motion=True, hidden=True, sourceHidden=True, aligned=True)
                        elif scenario in ('bet_motion', 'opponent_motion', 'check_motion', 'old_motion', 'reduced_motion'):
                            expected.update(joins=1, table=True, chips=1 if scenario in ('bet_motion', 'opponent_motion') else 0)
                            if scenario in ('bet_motion', 'opponent_motion'):
                                expected['moved'] = True
                        elif scenario in ('opponent_check', 'opponent_raise'):
                            expected.update(joins=1, table=True, text='체크' if scenario == 'opponent_check' else '레이즈 40', visible=True)
                        elif scenario == 'positions':
                            expected.update(joins=1, table=True, own='BTNSB', opponent='BB', waiting=False)
                        elif scenario in ('accept', 'login'):
                            expected.update(joins=1, table=True, inviteRemoved=True)
                        elif scenario == 'failure':
                            expected.update(joins=1, error='참가할 수 없습니다.', remained=True, lobby=True, staleError=False)
                        elif scenario == 'invalid':
                            expected.update(invalid=True, joins=0, lobby=True, inviteRemoved=True)
                        else:
                            expected.update(joins=0, lobby=True, inviteRemoved=True)
                        self.assertEqual(actual, expected)
            finally:
                server.shutdown()
                thread.join(timeout=5)


if __name__ == '__main__':
    unittest.main()
