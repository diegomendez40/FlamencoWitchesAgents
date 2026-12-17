# Author: diegomendez40 [Diego Méndez Romero - diegomendez40@gmail.com]
# Date: 16.06.24
# Description: This script creates 2 agents that send each other randomly generated messages and filter them.

import asyncio
from agent.agent import AutonomousAgent, message_handler, random_message_generator

async def main():
    # Create two agents
    agent1 = AutonomousAgent("Agent1")
    agent2 = AutonomousAgent("Agent2")

    # Link agent1's outbox to agent2's inbox and vice versa
    agent1.outbox = agent2.inbox
    agent2.outbox = agent1.inbox

    # Register handler and behaviour
    agent1.register_handler(message_handler)
    agent2.register_handler(message_handler)

    await agent1.register_behaviour(2, random_message_generator)
    await agent2.register_behaviour(2, random_message_generator)

    agent1.start()
    agent2.start()
    try:
        await asyncio.sleep(30)
    finally:
        await agent1.stop()
        await agent2.stop()


if __name__ == "__main__":
    asyncio.run(main())
