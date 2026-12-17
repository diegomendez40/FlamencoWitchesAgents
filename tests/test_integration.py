import asyncio
import io
import unittest
from contextlib import redirect_stdout

from src.agent.agent import AutonomousAgent, message_handler


class AgentIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_greeting_filter(self):
        agent = AutonomousAgent("listener")
        agent.register_handler(message_handler)
        task = asyncio.create_task(agent.consume_messages())
        try:
            with redirect_stdout(io.StringIO()) as output:
                for message in ("hello sun", "flamenco spain", "hello flamenco"):
                    await agent.inbox.put(message)
                await asyncio.wait_for(agent.inbox.join(), 1)
            self.assertEqual(output.getvalue().splitlines(), [
                "Handler received message: hello sun",
                "Handler received message: hello flamenco",
            ])
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def test_bidirectional_delivery(self):
        left, right = AutonomousAgent("left"), AutonomousAgent("right")
        left.outbox, right.outbox = right.inbox, left.inbox
        received = {left: asyncio.Queue(), right: asyncio.Queue()}
        tasks = []
        for agent, mailbox in received.items():
            agent.register_handler(mailbox.put)
            tasks.append(asyncio.create_task(agent.consume_messages()))
        try:
            await left.outbox.put("east")
            await right.outbox.put("west")
            self.assertEqual(await asyncio.wait_for(received[right].get(), 1), "east")
            self.assertEqual(await asyncio.wait_for(received[left].get(), 1), "west")
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    async def test_failed_handler_releases_queue(self):
        agent = AutonomousAgent("listener")

        async def fail(message):
            raise ValueError(message)

        agent.register_handler(fail)
        task = asyncio.create_task(agent.consume_messages())
        try:
            await agent.inbox.put("broken")
            await asyncio.wait_for(agent.inbox.join(), 1)
            await asyncio.wait_for(agent.stop(), 1)
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
