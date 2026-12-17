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
