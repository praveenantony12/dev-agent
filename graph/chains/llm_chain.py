"""
graph/chains/llm_chain.py — Reusable LLM call wrapper with rate-limit handling.

USAGE:
  from graph.chains.llm_chain import call_llm

  text = call_llm(
      system="You are a concise assistant.",
      user="What is the capital of France?",
  )

RATE LIMIT HANDLING:
  Groq free tier is 100K tokens/day. When the limit is hit the API returns
  a 429 with a "try again in Xs" message. call_llm parses the wait time
  and sleeps automatically, then retries — up to MAX_RATE_LIMIT_RETRIES times.
  This means the agent pauses and continues rather than crashing.
"""

import re
import time

from groq import Groq

from graph.consts import GROQ_API_KEY, MAX_TOKENS, MODEL_NAME, TEMPERATURE, VERBOSE

_client = Groq(api_key=GROQ_API_KEY)

# How many times to retry after a 429 before giving up
MAX_RATE_LIMIT_RETRIES = 3


def call_llm(
    system: str,
    user: str,
    temperature: float = TEMPERATURE,
    max_tokens: int = MAX_TOKENS,
    model: str | None = None,
) -> str:
    """
    Single chat-completion call. Returns the response as a plain string.

    Automatically retries on 429 rate-limit errors, waiting the time
    specified in the error message before each retry.

    Raises:
        RuntimeError: GROQ_API_KEY is not set.
        Exception:    Re-raised after MAX_RATE_LIMIT_RETRIES exhausted.
    """
    if not GROQ_API_KEY:
        raise RuntimeError(
            "GROQ_API_KEY is not set.\n" "Add it to .env:  GROQ_API_KEY=your_key_here"
        )

    if VERBOSE:
        preview = user[:80] + "..." if len(user) > 80 else user
        model_used = model or MODEL_NAME
        print(f"      🤖 [LLM] {model_used} ← '{preview}'")

    for attempt in range(MAX_RATE_LIMIT_RETRIES + 1):
        try:
            completion = _client.chat.completions.create(
                model=model or MODEL_NAME,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            content = completion.choices[0].message.content
            return content.strip() if content is not None else ""

        except Exception as exc:
            error_str = str(exc)

            # Check if this is a rate-limit error
            if "429" in error_str or "rate_limit_exceeded" in error_str:
                wait_seconds = _parse_wait_time(error_str)

                if attempt >= MAX_RATE_LIMIT_RETRIES:
                    raise RuntimeError(
                        f"Rate limit hit and max retries ({MAX_RATE_LIMIT_RETRIES}) "
                        f"exhausted. Try again later or switch to a different model.\n"
                        f"Tip: set MODEL_NAME=llama-3.1-8b-instant in .env to use "
                        f"a model with a separate token quota."
                    ) from exc

                print(
                    f"\n   ⏳ Rate limit hit. "
                    f"Waiting {wait_seconds:.0f}s before retry "
                    f"({attempt + 1}/{MAX_RATE_LIMIT_RETRIES})..."
                )
                time.sleep(wait_seconds)
                continue

            # Not a rate-limit error — re-raise immediately
            raise


def _parse_wait_time(error_message: str) -> float:
    """
    Extract the suggested wait time from a Groq 429 error message.

    Error messages look like:
      "...Please try again in 28m14.303999999s..."
      "...Please try again in 45.2s..."
    """
    # Try "XmYs" format first (minutes and seconds)
    match = re.search(r"(\d+)m([\d.]+)s", error_message)
    if match:
        minutes = int(match.group(1))
        seconds = float(match.group(2))
        return minutes * 60 + seconds + 2  # +2s buffer

    # Try plain seconds format
    match = re.search(r"([\d.]+)s", error_message)
    if match:
        return float(match.group(1)) + 2

    # Default: wait 60 seconds if we can't parse the time
    return 60.0
