import asyncio
import threading
import unittest
from unittest.mock import patch

from backend.domain import game as domain
from backend.infra.rooms import rooms
from backend.services import game


class ChatRhythmTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.room = domain.create_room('정석현', '1234', ai=True)
        domain.start_hand(self.room)
        rooms.rooms['1234'] = self.room
        self.player_id = self.room['hostId']

    async def asyncTearDown(self):
        rooms.rooms.pop('1234', None)

    async def wait_for_chat(self):
        for _ in range(200):
            if not self.room.get('chatThinking'):
                return
            await asyncio.sleep(.01)
        self.fail('chat queue did not finish')

    async def test_proactive_waits_for_reply_and_respects_interval(self):
        with patch.object(game, 'chat', return_value='좋은 패인가요?') as model:
            game.schedule_chat(self.room, proactive=True, event='새 핸드 시작')
            await self.wait_for_chat()
            self.assertEqual(self.room['messages'][-1]['text'], '좋은 패인가요?')
            self.room['handNumber'] += 1
            game.schedule_chat(self.room, proactive=True, event='새 핸드 시작')
            self.assertEqual(model.call_count, 1)
            await game.send_message('1234', self.player_id, '글쎄요')
            await self.wait_for_chat()
            self.assertEqual(model.call_count, 2)
            game.schedule_chat(self.room, proactive=True, event='새 공용 카드 공개')
            self.assertEqual(model.call_count, 2)
            self.room['lastProactiveAt'] -= game.PROACTIVE_CHAT_INTERVAL
            game.schedule_chat(self.room, proactive=True, event='새 공용 카드 공개')
            await self.wait_for_chat()
            self.assertEqual(model.call_count, 3)

    async def test_user_message_supersedes_inflight_proactive(self):
        started = threading.Event()
        release = threading.Event()

        def model(messages, **kwargs):
            if not started.is_set():
                started.set()
                release.wait(2)
                return '오래된 선제 발언'
            return '그럴 수도 있죠.'

        with patch.object(game, 'chat', side_effect=model):
            game.schedule_chat(self.room, proactive=True, event='새 핸드 시작')
            self.assertTrue(await asyncio.to_thread(started.wait, 2))
            await game.send_message('1234', self.player_id, '블러핑인가요?')
            release.set()
            await self.wait_for_chat()
        self.assertEqual([message['text'] for message in self.room['messages']],
                         ['블러핑인가요?', '그럴 수도 있죠.'])
        self.assertFalse(self.room.get('proactiveAwaitingReply', False))


if __name__ == '__main__':
    unittest.main()
