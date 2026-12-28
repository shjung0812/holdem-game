import asyncio
import unittest
from unittest.mock import patch

from backend.agents.upstage import UpstageError
from backend.domain import game as domain
from backend.infra.rooms import rooms
from backend.services import game


class AiTurnTimingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.room = domain.create_room('플레이어', '9876', ai=True)
        # The AI is the dealer and acts first in heads-up preflop.
        self.room['dealerIndex'] = 1
        rooms.rooms['9876'] = self.room

    async def asyncTearDown(self):
        for task in list(rooms.tasks):
            task.cancel()
        await asyncio.gather(*list(rooms.tasks), return_exceptions=True)
        rooms.rooms.pop('9876', None)

    async def assert_ai_waits_before_folding(self):
        ai = self.room['players'][1]
        self.assertTrue(self.room['aiThinking'])
        await asyncio.sleep(.08)  # Still dealing.
        self.assertFalse(ai['folded'])
        await asyncio.sleep(.14)  # Dealt, but still thinking.
        self.assertFalse(ai['folded'])
        for _ in range(100):
            if ai['folded']:
                break
            await asyncio.sleep(.01)
        self.assertTrue(ai['folded'])

    async def test_manual_start_waits_for_deal_and_fast_model(self):
        with patch.object(game, 'DEAL_SECONDS', .15), \
             patch.object(game.random, 'uniform', return_value=.20), \
             patch.object(game, 'schedule_chat'), \
             patch.object(game, 'chat', return_value='{"action":"fold"}'):
            await game.take_action('9876', self.room['hostId'], 'start', None, 0)
            await self.assert_ai_waits_before_folding()

    async def test_automatic_start_and_model_failure_also_wait(self):
        self.room.update(phase='showdown', autoStart=True, nextTimerId=1)
        with patch.object(game, 'NEXT_HAND_SECONDS', 0), \
             patch.object(game, 'DEAL_SECONDS', .15), \
             patch.object(game.random, 'uniform', return_value=.20), \
             patch.object(game, 'schedule_chat'), \
             patch.object(game, 'chat', side_effect=UpstageError('unavailable')):
            await game.next_hand(self.room, 0, 1)
            self.room['autoStart'] = False
            await self.assert_ai_waits_before_folding()
            self.assertIn('AI 응답 오류', self.room['lastAction']['action'])


if __name__ == '__main__':
    unittest.main()
