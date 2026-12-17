# FlamencoWitchesAgents

Two local Python agents exchange short messages over asyncio queues. Each prints greetings containing `hello`. Everything runs in one process with Python 3.12 and the standard library. Kafka and ZooKeeper are possible future integrations.

## Try it

```sh
python3.12 src/main.py --interval 0.05 --duration 0.23 --seed 2
```

Example output from the first exchange

```text
Handler received message: hello sun
```

The timing options use seconds. By default the demo runs for 30 seconds with a two-second interval. With a seed, each agent draws from its own stream using the supplied value and its successor. Scheduling can change the number and order of lines printed.

## Message flow

1. Each agent's outbox points to its peer's inbox. A periodic coroutine writes a pair of words after each interval.
2. `start()` creates a single consumer. Plain values use the default handler. For keyed dispatch, register a coroutine with `agent.register_handler(callback, "event")` and put `Message(payload, "event")` into its inbox. Unknown keys are acknowledged and ignored.
3. Handlers receive the payload. Exceptions are logged with the agent name. Failed messages are acknowledged without a retry.
4. `await stop_all(left, right)` stops both periodic producers, drains the queues and closes the consumers. External senders must finish before shutdown and handlers must return for draining to complete. Use `await agent.stop()` for an independent agent.

Run `python3.12 -X dev -m unittest discover -s tests` to check routing, shutdown, error handling and repeatable streams. The [integration tests](tests/test_integration.py) also show how to route messages and drain queued work.
