# Author: diegomendez40 [Diego Méndez Romero - diegomendez40@gmail.com]
# Date: 16.06.24
# Description: This script creates 2 agents that send each other randomly generated messages and filter them.

import argparse
import asyncio
import math

from agent.agent import AutonomousAgent, message_handler, random_message_generator, stop_all


async def main(duration=30, interval=2, seed=None):
    left = AutonomousAgent("Agent1", seed=seed)
    right = AutonomousAgent("Agent2", seed=None if seed is None else seed + 1)
    left.outbox, right.outbox = right.inbox, left.inbox
    try:
        for agent in (left, right):
            agent.register_handler(message_handler)
            agent.start()
            await agent.register_behaviour(interval, random_message_generator)
        await asyncio.sleep(duration)
    finally:
        await stop_all(left, right)


def seconds(value):
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("expected a positive duration in seconds")
    return number


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run two local asyncio agents.")
    parser.add_argument("--duration", type=seconds, default=30, help="run time in seconds")
    parser.add_argument("--interval", type=seconds, default=2, help="seconds between sends")
    parser.add_argument("--seed", type=int, help="initial seed for the first agent")
    args = parser.parse_args()
    asyncio.run(main(args.duration, args.interval, args.seed))
