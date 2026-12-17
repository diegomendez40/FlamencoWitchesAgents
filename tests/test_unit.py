# Author: diegomendez40 [Diego Méndez Romero - diegomendez40@gmail.com]
# Date: 16.06.24
# Description: Unit tests for AutonomousAgents.

import asyncio
import unittest
import io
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


class TestRandomMessageGenerator(unittest.TestCase):
    def setUp(self):
        # Crear un agente con un atributo sent_messages para pruebas
        self.agent = AutonomousAgent("Test Agent", sent_messages=[])
        self.receiver = AutonomousAgent("Receiver")
        self.agent.outbox = self.receiver.inbox

    def test_random_message_generator(self):
        async def run_test():

            # Ejecutar random_message_generator
            await random_message_generator(self.agent)
            
            # Verificar que el mensaje fue colocado en la outbox
            outbox_message = await self.agent.outbox.get()
            self.assertIn(outbox_message, self.agent.sent_messages)
            
            # Verificar que el mensaje se encuentra en sent_messages
            self.assertEqual(len(self.agent.sent_messages), 1)
            
            # Verificar el manejo de la excepción al poner mensajes en la outbox
            with patch('asyncio.Queue.put', new_callable=AsyncMock) as mock_put, \
                patch('sys.stdout', new_callable=io.StringIO) as mock_stdout:
                mock_put.side_effect = Exception("Queue error")
                
                # Reiniciar sent_messages para la nueva prueba
                self.agent.sent_messages = []
                
                await random_message_generator(self.agent)
                
                # Verificar que no se añadió ningún mensaje a sent_messages
                self.assertEqual(len(self.agent.sent_messages), 0)

        asyncio.run(run_test())

if __name__ == '__main__':
    unittest.main()
