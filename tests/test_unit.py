# Author: diegomendez40 [Diego Méndez Romero - diegomendez40@gmail.com]
# Date: 16.06.24
# Description: Unit tests for AutonomousAgents.

import asyncio
import random
import unittest
from unittest.mock import AsyncMock, patch
from src.agent.agent import AutonomousAgent, random_message_generator

class TestAutonomousAgent(unittest.TestCase):
    def setUp(self):
        self.agent = AutonomousAgent("Test Agent")

    def test_init(self):
        self.assertEqual(self.agent.name, "Test Agent")
        self.assertIsInstance(self.agent.inbox, asyncio.Queue)
        self.assertEqual(self.agent.handlers, {})
        self.assertTrue(self.agent.running)
        self.assertEqual(self.agent.tasks, [])

    def test_register_handler(self):
        async def test_handler(message):
            pass

        self.agent.register_handler(test_handler)
        self.assertEqual(self.agent.handlers["default"], test_handler)

        with self.assertRaises(ValueError):
            self.agent.register_handler(lambda x: x)

class LifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.agent = AutonomousAgent("test")

    async def test_register_behaviour(self):
        ticks = asyncio.Queue()

        async def tick(agent):
            await ticks.put(agent.name)

        await self.agent.register_behaviour(0.001, tick)
        try:
            for _ in range(2):
                self.assertEqual(await asyncio.wait_for(ticks.get(), 1), "test")
        finally:
            await self.agent.stop()
        self.assertTrue(all(task.done() for task in self.agent.tasks))

    async def test_single_consumer(self):
        consumer = self.agent.start()
        self.assertIs(consumer, self.agent.start())
        await self.agent.stop()
        self.assertTrue(consumer.done())
        with self.assertRaises(RuntimeError):
            self.agent.start()

    async def test_concurrent_stop(self):
        self.agent.start()
        await asyncio.wait_for(asyncio.gather(self.agent.stop(), self.agent.stop()), 1)
        await asyncio.wait_for(self.agent.stop(), 1)
        self.assertFalse(self.agent.running)
        self.assertTrue(self.agent._consumer.done())

    async def test_reject_invalid_work(self):
        for value in (0, -1, float("inf"), float("nan"), None):
            with self.assertRaises(ValueError):
                await self.agent.register_behaviour(value, random_message_generator)
        with self.assertRaises(ValueError):
            await self.agent.register_behaviour(1, print)
        self.assertEqual(self.agent.tasks, [])
        await self.agent.stop()
        with self.assertRaises(RuntimeError):
            await self.agent.register_behaviour(1, random_message_generator)

    async def test_stop(self):
        task = asyncio.create_task(asyncio.sleep(10))
        self.agent.tasks.append(task)
        await self.agent.stop()
        self.assertFalse(self.agent.running)
        self.assertTrue(task.cancelled())


class GeneratorTests(unittest.IsolatedAsyncioTestCase):
    async def test_sent_messages_only_include_successful_deliveries(self):
        agent = AutonomousAgent("sender", outbox=asyncio.Queue(), sent_messages=[])
        await random_message_generator(agent)
        self.assertEqual(agent.sent_messages, [agent.outbox.get_nowait()])
        with patch.object(agent.outbox, "put", new_callable=AsyncMock) as send:
            send.side_effect = RuntimeError("offline")
            with self.assertLogs("src.agent.agent", level="ERROR") as errors:
                await random_message_generator(agent)
            self.assertIn("sender", errors.output[0])
        self.assertEqual(len(agent.sent_messages), 1)

    async def test_reproducible_local_streams(self):
        state = random.getstate()
        agents = [AutonomousAgent("agent", sent_messages=[], seed=i) for i in (2, 3, 2)]
        for _ in range(5):
            for agent in agents:
                await random_message_generator(agent)
        self.assertEqual(agents[0].sent_messages, agents[2].sent_messages)
        self.assertNotEqual(agents[0].sent_messages, agents[1].sent_messages)
        self.assertEqual(random.getstate(), state)
