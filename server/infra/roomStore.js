import { randomBytes, randomInt } from 'node:crypto';
import { advanceShowdown } from '../domain/showdown.js';
import { createRoom, startHand } from '../domain/room.js';

const createPlayerId = () => randomBytes(12).toString('hex');
const createRoomCode = () => String(randomInt(1000, 10000));

export class RoomStore {
  #rooms = new Map();

  create(name) {
    let code;
    do code = createRoomCode(); while (this.#rooms.has(code));
    const id = createPlayerId();
    const room = createRoom(name, id, code);
    this.#rooms.set(code, room);
    return { room, playerId: id };
  }

  join(code, name) {
    const room = this.get(code);
    if (!room) throw new Error('방 코드를 찾을 수 없습니다.');
    if (room.players.length >= 6) throw new Error('방이 가득 찼습니다. (최대 6명)');
    if (room.phase !== 'lobby') throw new Error('진행 중인 게임에는 참가할 수 없습니다.');
    const playerId = createPlayerId();
    room.players.push({ id: playerId, name, chips: 1000, holeCards: [], folded: false, allIn: false, streetBet: 0, handContribution: 0 });
    return { room, playerId };
  }

  scheduleProgress(room) {
    if (room.phase === 'revealing') {
      const reveal = room.reveal;
      if (reveal.scheduled) return;
      reveal.scheduled = true;
      setTimeout(() => {
        if (room.reveal !== reveal) return;
        reveal.scheduled = false;
        advanceShowdown(room);
        this.scheduleProgress(room);
      }, reveal.delay).unref();
      return;
    }
    if (room.phase !== 'showdown' || room.nextHandAt || room.players.filter(p => p.chips > 0).length < 2) return;
    const handNumber = room.handNumber;
    const delay = 6000;
    room.nextHandAt = Date.now() + delay;
    setTimeout(() => {
      if (room.phase !== 'showdown' || room.handNumber !== handNumber) return;
      startHand(room);
      this.scheduleProgress(room);
    }, delay).unref();
  }

  get(code) {
    return this.#rooms.get(String(code ?? ''));
  }
}
