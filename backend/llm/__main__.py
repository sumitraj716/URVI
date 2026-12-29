"""Opt-in live connectivity check with a fixed, non-sensitive prompt."""

import asyncio
import sys

from backend.llm import ChatRequest, Message, ProviderError, get_provider


async def check() -> int:
    try:
        provider = get_provider()
        reply = await provider.chat(ChatRequest(
            messages=(Message(role="user", content="Reply with just the word Hello."),),
            max_tokens=64, temperature=0,
        ))
    except ProviderError as error:
        print(f"LLM check failed ({error.code}). See README for setup.", file=sys.stderr)
        return 1
    print(f"{reply.provider} returned assistant text ({reply.finish_reason}).")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(check()))
