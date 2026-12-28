const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');

const PORT = Number(process.env.PORT || 3000);
const rooms = new Map();
const root = path.join(__dirname, 'public');
const SUITS = ['♠', '♥', '♦', '♣'];
const RANKS = ['2','3','4','5','6','7','8','9','10','J','Q','K','A'];
const uid = () => crypto.randomBytes(12).toString('hex');
const code = () => String(crypto.randomInt(1000, 10000));
const json = (res, status, data) => { res.writeHead(status, { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' }); res.end(JSON.stringify(data)); };
function body(req) { return new Promise((resolve, reject) => { let data=''; req.on('data', c => data += c); req.on('end', () => { try { resolve(JSON.parse(data || '{}')); } catch { reject(new Error('잘못된 요청입니다.')); } }); }); }
const deck = () => { const d=[]; for (const s of SUITS) for (let i=0;i<13;i++) d.push({s, r:RANKS[i], v:i+2}); for(let i=d.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[d[i],d[j]]=[d[j],d[i]];} return d; };
function newRoom(name, id) { return { code: code(), host:id, players:[{id,name, chips:1000, hole:[], folded:false, allIn:false, street:0, total:0}], handNo:0, dealer:0, phase:'lobby', board:[], pot:0, currentBet:0, minRaise:40, turn:null, acted:[], smallBlind:10, bigBlind:20, message:'호스트가 게임을 시작하면 첫 핸드가 시작됩니다.', lastAction:null }; }
const live = room => room.players.filter(p => !p.folded);
const active = room => room.players.filter(p => !p.folded && !p.allIn);
const nextIndex = (room, from, predicate) => { for(let n=1;n<=room.players.length;n++){const i=(from+n)%room.players.length;if(predicate(room.players[i]))return i;} return -1; };
function startHand(room) {
  if (room.players.length < 2) { room.phase='lobby'; room.message='게임을 시작하려면 플레이어가 2명 이상 필요합니다.'; return; }
  if(room.handNo>0) room.dealer=nextIndex(room,room.dealer,p=>p.chips>0);
  room.handNo++; room.deck=deck(); room.board=[]; room.pot=0; room.currentBet=0; room.minRaise=room.bigBlind; room.acted=[];
  room.players.forEach(p=>{p.hole=[];p.folded=p.chips<=0;p.allIn=false;p.street=0;p.total=0;});
  const eligible=room.players.map((p,i)=>p.chips>0?i:-1).filter(i=>i>=0);
  if(eligible.length<2){room.phase='lobby';room.message='게임을 계속하려면 칩이 있는 플레이어가 2명 이상 필요합니다.';return;}
  if(!eligible.includes(room.dealer)) room.dealer=eligible[0];
  const sbI=eligible.length===2?room.dealer:nextIndex(room,room.dealer,p=>p.chips>0);
  const bbI=nextIndex(room,sbI,p=>p.chips>0);
  room.players.forEach(p=>{if(!p.folded)p.hole=[room.deck.pop(),room.deck.pop()];});
  const pay=(i,n)=>{const p=room.players[i],amt=Math.min(n,p.chips);p.chips-=amt;p.street+=amt;p.total+=amt;room.pot+=amt;if(p.chips===0)p.allIn=true;return amt;};
  pay(sbI,room.smallBlind);pay(bbI,room.bigBlind);room.currentBet=Math.max(...room.players.map(p=>p.street));
  room.turn=nextIndex(room,bbI,p=>!p.folded&&!p.allIn);room.phase='preflop';
  room.message=`핸드 ${room.handNo} 시작 · 블라인드 ${room.smallBlind}/${room.bigBlind}`;
  if(room.turn<0) advance(room);
}
function combinations(cards, k) { const out=[]; function go(start, arr){if(arr.length===k){out.push(arr);return;}for(let i=start;i<=cards.length-(k-arr.length);i++)go(i+1,[...arr,cards[i]]);}go(0,[]);return out; }
function score5(cards) {
  const vals=cards.map(c=>c.v).sort((a,b)=>b-a), counts=new Map(); vals.forEach(v=>counts.set(v,(counts.get(v)||0)+1));
  const groups=[...counts].sort((a,b)=>b[1]-a[1]||b[0]-a[0]); const flush=cards.every(c=>c.s===cards[0].s);
  const unique=[...new Set(vals)]; if(unique.includes(14))unique.push(1); let straight=0;for(let i=0;i<=unique.length-5;i++){if(unique[i]-unique[i+4]===4){straight=unique[i];break;}}
  if(flush&&straight)return [8,straight];
  if(groups[0][1]===4)return [7,groups[0][0],groups[1][0]];
  if(groups[0][1]===3&&groups[1][1]===2)return [6,groups[0][0],groups[1][0]];
  if(flush)return [5,...vals]; if(straight)return [4,straight];
  if(groups[0][1]===3)return [3,groups[0][0],...groups.slice(1).map(g=>g[0]).sort((a,b)=>b-a)];
  const pairs=groups.filter(g=>g[1]===2).map(g=>g[0]).sort((a,b)=>b-a); if(pairs.length>=2)return [2,pairs[0],pairs[1],groups.find(g=>g[1]===1)[0]];
  if(pairs.length===1)return [1,pairs[0],...groups.filter(g=>g[1]===1).map(g=>g[0]).sort((a,b)=>b-a)]; return [0,...vals];
}
function handScore(cards){let best=null;for(const c of combinations(cards,5)){const s=score5(c);if(!best||compare(s,best)>0)best=s;}return best;}
function compare(a,b){for(let i=0;i<Math.max(a.length,b.length);i++){const d=(a[i]||0)-(b[i]||0);if(d)return d;}return 0;}
function settle(room) {
  const contenders=live(room); if(contenders.length===1){contenders[0].chips+=room.pot;room.message=`${contenders[0].name}님이 폴드 승리로 ${room.pot}칩을 가져갑니다.`;room.phase='showdown';room.turn=null;return;}
  const scores=new Map(contenders.map(p=>[p.id,handScore([...p.hole,...room.board])]));
  const levels=[...new Set(room.players.map(p=>p.total).filter(n=>n>0))].sort((a,b)=>a-b);let prev=0, notes=[];
  for(const level of levels){const contributors=room.players.filter(p=>p.total>=level);const pot=(level-prev)*contributors.length;prev=level;const eligible=contenders.filter(p=>p.total>=level);let winners=eligible;
    if(eligible.length>1){let best=scores.get(eligible[0].id);for(const p of eligible.slice(1))if(compare(scores.get(p.id),best)>0)best=scores.get(p.id);winners=eligible.filter(p=>compare(scores.get(p.id),best)===0);}
    const share=Math.floor(pot/winners.length);winners.forEach(p=>p.chips+=share);let extra=pot-share*winners.length;for(let j=0;j<extra;j++)winners[j].chips++;
    notes.push(`${winners.map(p=>p.name).join(' / ')} +${pot}칩`);
  }
  room.message=`쇼다운 · ${notes.join(' · ')}`;room.phase='showdown';room.turn=null;
}
function advance(room) {
  if(live(room).length<=1){settle(room);return;}
  const streets=['preflop','flop','turn','river'];const idx=streets.indexOf(room.phase);
  if(idx>=3){settle(room);return;}
  room.phase=streets[idx+1];room.players.forEach(p=>p.street=0);room.currentBet=0;room.acted=[];
  if(room.phase==='flop')room.board.push(room.deck.pop(),room.deck.pop(),room.deck.pop());else room.board.push(room.deck.pop());
  if(active(room).length<=1){while(room.board.length<5)room.board.push(room.deck.pop());settle(room);return;}
  room.turn=nextIndex(room,room.dealer,p=>!p.folded&&!p.allIn);room.message=room.phase==='flop'?'플롭이 열렸습니다.':room.phase==='turn'?'턴 카드가 열렸습니다.':'리버 카드가 열렸습니다.';
}
function finishAction(room, actor, raised=false) {
  room.lastAction=actor.name;
  if(raised) room.acted=[actor.id]; else if(!room.acted.includes(actor.id))room.acted.push(actor.id);
  const players=active(room); const complete=players.every(p=>room.acted.includes(p.id)&&p.street===room.currentBet);
  if(complete){advance(room);return;}
  room.turn=nextIndex(room,room.players.indexOf(actor),p=>!p.folded&&!p.allIn);
  if(room.turn<0)advance(room);
}
function view(room, id) { return {code:room.code,phase:room.phase,handNo:room.handNo,board:room.board,pot:room.pot,currentBet:room.currentBet,minRaise:room.minRaise,turn:room.turn===null?null:room.players[room.turn]?.id,players:room.players.map((p,i)=>({id:p.id,name:p.name,chips:p.chips,bet:p.street,total:p.total,folded:p.folded,allIn:p.allIn,dealer:i===room.dealer,host:p.id===room.host,hole:p.id===id?p.hole:room.phase==='showdown'&&!p.folded?p.hole:[]})),message:room.message,canStart:room.phase==='lobby'&&room.players.length>=2,smallBlind:room.smallBlind,bigBlind:room.bigBlind}; }
async function route(req,res) {
  const url=new URL(req.url,'http://localhost');
  if(req.method==='GET'&&url.pathname==='/'){const f=fs.readFileSync(path.join(root,'index.html'));res.writeHead(200,{'content-type':'text/html; charset=utf-8'});return res.end(f);}
  if(req.method==='GET'&&['/app.js','/style.css'].includes(url.pathname)){const f=fs.readFileSync(path.join(root,url.pathname.slice(1)));res.writeHead(200,{'content-type':url.pathname.endsWith('.js')?'text/javascript; charset=utf-8':'text/css; charset=utf-8'});return res.end(f);}
  if(req.method==='POST'&&url.pathname==='/api/create'){const b=await body(req),name=String(b.name||'').trim().slice(0,18);if(!name)return json(res,400,{error:'닉네임을 입력해 주세요.'});const id=uid();let room;do{room=newRoom(name,id);}while(rooms.has(room.code));rooms.set(room.code,room);return json(res,200,{id,code:room.code});}
  if(req.method==='POST'&&url.pathname==='/api/join'){const b=await body(req),name=String(b.name||'').trim().slice(0,18),room=rooms.get(String(b.code||'').toUpperCase());if(!name)return json(res,400,{error:'닉네임을 입력해 주세요.'});if(!room)return json(res,404,{error:'방 코드를 찾을 수 없습니다.'});if(room.players.length>=6)return json(res,400,{error:'방이 가득 찼습니다. (최대 6명)'});if(room.phase!=='lobby')return json(res,400,{error:'진행 중인 게임에는 참가할 수 없습니다.'});const id=uid();room.players.push({id,name,chips:1000,hole:[],folded:false,allIn:false,street:0,total:0});return json(res,200,{id,code:room.code});}
  if(req.method==='GET'&&url.pathname==='/api/state'){const room=rooms.get(String(url.searchParams.get('code')||'').toUpperCase()),id=url.searchParams.get('id');if(!room||!room.players.some(p=>p.id===id))return json(res,404,{error:'방을 찾을 수 없습니다.'});return json(res,200,view(room,id));}
  if(req.method==='POST'&&url.pathname==='/api/action'){const b=await body(req),room=rooms.get(String(b.code||'').toUpperCase()),p=room?.players.find(x=>x.id===b.id);if(!room||!p)return json(res,404,{error:'방을 찾을 수 없습니다.'});if(b.action==='start'){if(room.host!==p.id||!['lobby','showdown'].includes(room.phase)||room.players.filter(x=>x.chips>0).length<2)return json(res,400,{error:'지금은 게임을 시작할 수 없습니다.'});startHand(room);return json(res,200,{ok:true});}if(room.turn===null||room.players[room.turn]?.id!==p.id||p.folded||p.allIn)return json(res,400,{error:'현재 차례가 아닙니다.'});const owed=room.currentBet-p.street;let raised=false;
    if(b.action==='fold'){p.folded=true;room.message=`${p.name}님 폴드`;}
    else if(b.action==='check'){if(owed>0)return json(res,400,{error:'콜 또는 폴드를 선택해 주세요.'});room.message=`${p.name}님 체크`;}
    else if(b.action==='call'){if(owed<=0)return json(res,400,{error:'체크할 수 있습니다.'});const amt=Math.min(owed,p.chips);p.chips-=amt;p.street+=amt;p.total+=amt;room.pot+=amt;if(!p.chips)p.allIn=true;room.message=`${p.name}님 콜 ${amt}`;}
    else if(b.action==='raise'||b.action==='allin'){let target=b.action==='allin'?p.street+p.chips:Number(b.amount);if(!Number.isFinite(target)||target<=room.currentBet||target>p.street+p.chips)return json(res,400,{error:'베팅 금액이 올바르지 않습니다.'});const raiseBy=target-room.currentBet;if(raiseBy<room.minRaise&&target<p.street+p.chips)return json(res,400,{error:`최소 레이즈는 ${room.minRaise}칩입니다.`});const amt=target-p.street;p.chips-=amt;p.street=target;p.total+=amt;room.pot+=amt;if(!p.chips)p.allIn=true;if(raiseBy>=room.minRaise)room.minRaise=raiseBy;room.currentBet=target;room.message=`${p.name}님 ${p.allIn?'올인':'레이즈'} ${target}`;raised=true;}
    else return json(res,400,{error:'지원하지 않는 액션입니다.'});finishAction(room,p,raised);return json(res,200,{ok:true});}
  json(res,404,{error:'요청을 찾을 수 없습니다.'});
}
http.createServer((req,res)=>route(req,res).catch(e=>json(res,500,{error:e.message||'서버 오류'}))).listen(PORT,()=>console.log(`Holdem server running at http://localhost:${PORT}`));
