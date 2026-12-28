import { act, startHand, toPlayerView } from '../domain/room.js';

function sendJson(response, status, payload) {
  response.writeHead(status, {
    'content-type': 'application/json; charset=utf-8',
    'cache-control': 'no-store',
  });
  response.end(JSON.stringify(payload));
}

async function readJson(request) {
  let raw = '';
  for await (const chunk of request) {
    raw += chunk;
    if (raw.length > 16_384) throw new Error('요청이 너무 큽니다.');
  }
  try {
    return JSON.parse(raw || '{}');
  } catch {
    throw new Error('잘못된 요청입니다.');
  }
}

function normalizedName(value) {
  return String(value ?? '').trim().slice(0, 18);
}

export async function handleApi(request, response, url, roomStore) {
  if (!url.pathname.startsWith('/api/')) return false;

  try {
    if (request.method === 'POST' && url.pathname === '/api/create') {
      const { name } = await readJson(request);
      const safeName = normalizedName(name);
      if (!safeName) {
        sendJson(response, 400, { error: '닉네임을 입력해 주세요.' });
        return true;
      }
      const { room, playerId } = roomStore.create(safeName);
      sendJson(response, 200, { id: playerId, code: room.code });
      return true;
    }

    if (request.method === 'POST' && url.pathname === '/api/join') {
      const body = await readJson(request);
      const name = normalizedName(body.name);
      const code = String(body.code ?? '').trim();
      if (!name) {
        sendJson(response, 400, { error: '닉네임을 입력해 주세요.' });
        return true;
      }
      if (!/^\d{4}$/.test(code)) {
        sendJson(response, 400, { error: '방 코드는 숫자 4자리입니다.' });
        return true;
      }
      const { room, playerId } = roomStore.join(code, name);
      sendJson(response, 200, { id: playerId, code: room.code });
      return true;
    }

    if (request.method === 'GET' && url.pathname === '/api/state') {
      const code = url.searchParams.get('code');
      const playerId = url.searchParams.get('id');
      const room = roomStore.get(code);
      if (!room || !room.players.some(player => player.id === playerId)) {
        sendJson(response, 404, { error: '방을 찾을 수 없습니다.' });
        return true;
      }
      sendJson(response, 200, toPlayerView(room, playerId));
      return true;
    }

    if (request.method === 'POST' && url.pathname === '/api/action') {
      const body = await readJson(request);
      const room = roomStore.get(body.code);
      const player = room?.players.find(candidate => candidate.id === body.id);
      if (!room || !player) {
        sendJson(response, 404, { error: '방을 찾을 수 없습니다.' });
        return true;
      }

      if (body.handNumber !== undefined && body.handNumber !== room.handNumber) {
        sendJson(response, 409, { error: '이미 다음 핸드가 시작됐습니다.' });
        return true;
      }
      if (body.action === 'start') {
        const activeChips = room.players.filter(candidate => candidate.chips > 0).length;
        if (room.hostId !== player.id || !['lobby', 'showdown'].includes(room.phase) || activeChips < 2) {
          sendJson(response, 400, { error: '지금은 게임을 시작할 수 없습니다.' });
          return true;
        }
        startHand(room);
      } else {
        act(room, player.id, body.action, Number(body.amount));
      }
      roomStore.scheduleProgress(room);
      sendJson(response, 200, { ok: true });
      return true;
    }

    sendJson(response, 404, { error: '요청을 찾을 수 없습니다.' });
    return true;
  } catch (error) {
    sendJson(response, 400, { error: error.message || '요청을 처리하지 못했습니다.' });
    return true;
  }
}
