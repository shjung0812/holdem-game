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
    aiThinking:false,autoStart:false,turnVersion:null,turnReadyAt:null,serverTime:Date.now()/1000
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
  if (path === '/api/state' && ['guide_on', 'guide_off'].includes(scenario)) {
    result.showHandProbabilities = scenario === 'guide_on';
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
  if (path === '/api/state' && ['positions', 'bet_motion', 'opponent_motion', 'check_motion', 'old_motion', 'reduced_motion'].includes(scenario)) {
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
        playerId:scenario === 'opponent_motion' ? 'opponent-id' : 'player-id', name:'player', action:scenario === 'check_motion' ? '체크' : '콜 10',
        chipsAdded:scenario === 'check_motion' ? 0 : 10, eventId:2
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
        if (scenario === 'guide_on' || scenario === 'guide_off') {
          const navBoxes = [...document.querySelector('.topbar').children].map(element => element.getBoundingClientRect());
          const navReadable = navBoxes.every((box, i) => box.left >= 0 && box.right <= window.innerWidth && (!i || navBoxes[i-1].right <= box.left));
          button('족보 안내').click();
          await waitFor(() => document.querySelectorAll('.hand-guide-rank').length === 9);
          const hasProbabilityColumn = document.querySelector('.hand-guide-label').textContent.includes('최종 족보 확률');
          const list = document.querySelector('.hand-guide').textContent;
          let updated = false;
          if (scenario === 'guide_on') {
            await waitFor(() => document.querySelector('.hand-guide-rank strong')?.textContent.includes('%'));
            const callButton = [...document.querySelectorAll('.action-btn')].find(b => b.textContent.trim().startsWith('콜'));
            callButton.click();
            await waitFor(() => acted && document.querySelector('.hand-guide-context').textContent.includes('현재 내 족보 · 스트레이트 플러시'));
            updated = true;
          }
          document.querySelector('.hand-guide-close').click();
          await waitFor(() => !document.querySelector('.hand-guide'));
          output.textContent = JSON.stringify({onlyInvitation,beforeJoin,joins,table:true,navReadable,hasProbabilityColumn,hasRanking:list.includes('스트레이트 플러시'),updated,closed:!document.querySelector('.hand-guide')});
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
          const opponent = document.querySelector('[data-deal-seat="opponent-id"] .position-badges')?.textContent;
          const waiting = !!document.querySelector('[data-deal-seat="waiting-id"] .position-badges');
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
                cases += [(scenario, '1000,700') for scenario in ('bet_motion', 'opponent_motion', 'check_motion', 'old_motion', 'reduced_motion')]
                cases += [('bet_motion', '390,844'), ('timeout_return', '1000,700')]
                cases += [(scenario, size) for scenario in ('guide_on', 'guide_off') for size in ('1000,700', '390,844')]
                cases += [(scenario, '390,844') for scenario in ('create_on', 'create_off')]
                for scenario, window_size in cases:
                    with self.subTest(scenario=scenario, window_size=window_size):
                        invitation = 'bad' if scenario == 'invalid' else 'a' * 32
                        query = f'scenario={scenario}' if scenario.startswith(('resume_', 'create_')) or scenario == 'timeout_return' else f'invite={invitation}&scenario={scenario}'
                        url = f'http://127.0.0.1:{server.server_port}/?{query}'
                        command = [CHROME, '--headless', '--no-sandbox', '--disable-gpu',
                                   '--disable-dev-shm-usage', '--window-size=' + window_size, '--virtual-time-budget=6000']
                        if scenario == 'reduced_motion':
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
                        elif scenario in ('guide_on', 'guide_off'):
                            expected.update(joins=1, table=True, navReadable=True, hasProbabilityColumn=scenario == 'guide_on', hasRanking=True, updated=scenario == 'guide_on', closed=True)
                        elif scenario in ('bet_motion', 'opponent_motion', 'check_motion', 'old_motion', 'reduced_motion'):
                            expected.update(joins=1, table=True, chips=3 if scenario in ('bet_motion', 'opponent_motion') else 0)
                            if scenario in ('bet_motion', 'opponent_motion'):
                                expected['moved'] = True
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
