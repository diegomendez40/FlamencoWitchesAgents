import asyncio
import io
import unittest
from contextlib import redirect_stdout

from src.agent.agent import AutonomousAgent, message_handler, stop_all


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

    async def test_drain_including_last_producer_message(self):
        left, right = AutonomousAgent("left"), AutonomousAgent("right")
        received = []
        ready = asyncio.Event()

        async def receive(message):
            received.append(message)

        async def produce(agent):
            ready.set()
            try:
                await asyncio.Event().wait()
            finally:
                await agent.outbox.put("last")

        left.outbox = right.inbox
        right.register_handler(receive)
        await left.outbox.put("first")
        await left.register_behaviour(0.001, produce)
        await asyncio.wait_for(ready.wait(), 1)
        await asyncio.wait_for(stop_all(left, right), 1)
        self.assertEqual(received, ["first", "last"])
