import asyncio
import secrets
from backend.domain.game import GameError, create_room, player


class Rooms:
    def __init__(self):
        self.rooms = {}
        self.lock = asyncio.Lock()
        self.tasks = set()

    def create(self, name, ai=False):
        if len(self.rooms) >= 9000:
            raise GameError('방을 더 만들 수 없습니다.')
        while True:
            code = str(secrets.randbelow(9000) + 1000)
            if code not in self.rooms:
                break
        room = create_room(name, code, ai)
        self.rooms[code] = room
        return room

    def join(self, code, name):
        room = self.rooms.get(code)
        if room is None:
            raise GameError('방 코드를 찾을 수 없습니다.')
        if len(room['players']) >= 9:
            raise GameError('방이 가득 찼습니다. (최대 9명)')
        if room.get('closingReason'):
            raise GameError('종료 중인 방에는 참가할 수 없습니다.')
        p = player(name)
        if room['phase'] != 'lobby':
            p.update(folded=True, waitingNextHand=True)
        room['players'].append(p)
        return room, p

    def launch(self, coroutine):
        task = asyncio.create_task(coroutine)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)


rooms = Rooms()
