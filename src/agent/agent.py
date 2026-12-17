# Author: diegomendez40 [Diego Méndez Romero - diegomendez40@gmail.com]
# Date: 16.06.24
# Description: This script defines an AutonomousAgent class which can register handlers,
#              behaviors, and process messages asynchronously.

import asyncio
import logging
import math
import random
from dataclasses import dataclass


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Message:
    payload: object
    key: str = "default"


class AutonomousAgent:
    def __init__(self, name, outbox=None, sent_messages=None, *, seed=None):
        """
        Initialize an AutonomousAgent.
        
        :param name: Name of the agent
        :param outbox: Optional outbox queue for sending messages e.g. to other agents
        :param sent_messages: List to store sent messages, primarily for testing
        """
        self.name = name
        self.rng = random.Random(seed)
        self.inbox = asyncio.Queue()
        self.outbox = outbox
        self.handlers = {}
        self.running = True
        self.tasks = []
        self._consumer = None
        self._shutdown = None
        self.sent_messages = sent_messages  # For testing purposes only, not used in production

    def register_handler(self, handler, handler_key="default"):
        """
        Register a message handler.
        
        :param handler: Coroutine function to handle incoming messages
        :param handler_key: Optional key to register multiple handlers
        :raises ValueError: If handler is not a coroutine function
        """
        if not asyncio.iscoroutinefunction(handler):
            raise ValueError("Handler must be a coroutine function")
        self.handlers[handler_key] = handler

    async def register_behaviour(self, interval, behaviour):
        """
        Register a behavior to be run at a specified interval.
        
        :param interval: Time interval between behavior executions
        :param behaviour: Coroutine function to be executed at each interval
        """
        if not self.running or self._shutdown is not None:
            raise RuntimeError("Cannot schedule work during shutdown")
        if not isinstance(interval, (int, float)) or not math.isfinite(interval) or interval <= 0:
            raise ValueError("Interval must be finite and positive")
        if not asyncio.iscoroutinefunction(behaviour):
            raise ValueError("Behaviour must be a coroutine function")

        async def run_behaviour():
            while self.running:
                await asyncio.sleep(interval)
                try:
                    await behaviour(self)
                except Exception:
                    logger.exception("%s: periodic behaviour failed", self.name)
        
        task = asyncio.create_task(run_behaviour())
        self.tasks.append(task)

    def start(self):
        """Start one consumer for the lifetime of this agent."""
        if not self.running:
            raise RuntimeError("Cannot restart a stopped agent")
        if self._consumer is None:
            self._consumer = asyncio.create_task(self.consume_messages())
        return self._consumer

    async def consume_messages(self):
        """
        Consume and process messages from the inbox queue.
        """
        while self.running:
            message = await self.inbox.get()
            try:
                if not isinstance(message, Message):
                    message = Message(message)
                handler = self.handlers.get(message.key)
                if handler is not None:
                    await handler(message.payload)
            except Exception:
                logger.exception("%s: message handler failed", self.name)
            finally:
                self.inbox.task_done()

    async def _stop_producers(self):
        for task in self.tasks:
            task.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)

    async def stop(self):
        """Drain accepted messages, including those queued before start."""
        if self._shutdown is None:
            self._shutdown = asyncio.create_task(self._close())
        await asyncio.shield(self._shutdown)

    async def _close(self):
        await self._stop_producers()
        if not self.inbox.empty():
            self.start()
        await self.inbox.join()
        self.running = False
        if self._consumer is not None:
            self._consumer.cancel()
            await asyncio.gather(self._consumer, return_exceptions=True)


async def stop_all(*agents):
    """Quiesce all linked producers before closing any consumer."""
    await asyncio.gather(*(agent._stop_producers() for agent in agents))
    await asyncio.gather(*(agent.stop() for agent in agents))


async def message_handler(message):
    """
    Example message handler.
    
    :param message: Message to be handled
    """
    if "hello" in message:
        print(f"Handler received message: {message}")

async def random_message_generator(agent):
    """
    Generate random messages and put them in the agent's outbox.
    
    :param agent: Instance of AutonomousAgent
    """
    words = ["hello", "sun", "witches", "spain", "moon", "flamenco", "sky", "ocean", "universe", "human"]
    message = f"{agent.rng.choice(words)} {agent.rng.choice(words)}"
    try:
        if agent.outbox is not None:
            await agent.outbox.put(message)
        # For testing purposes only
        if agent.sent_messages is not None:
            agent.sent_messages.append(message)
    except Exception:
        logger.exception("%s: message delivery failed", agent.name)
