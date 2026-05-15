"""
OpenRouter LLM client for the Wallet Copyability Evaluator.

Thin wrapper around the OpenAI-compatible API. All calls enforce JSON-only
output via response_format and run at temperature 0.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any

from openai import OpenAI

from eval_agent.config import (
    OPENROUTER_API_KEY,
    OPENROUTER_BASE_URL,
    LLM_TEMPERATURE,
    LLM_MAX_RETRIES,
    MODEL_COSTS_PER_M,
)

logger = logging.getLogger(__name__)

# Console Colors
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BLUE = "\033[94m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


class LLMError(Exception):
    """Raised when an LLM call fails after all retries."""
    pass


class LLMClient:
    """
    OpenRouter-compatible LLM client.

    Uses the OpenAI Python SDK pointed at OpenRouter's base URL.
    All calls enforce JSON output and temperature 0.
    """

    def __init__(
        self,
        api_key: str = OPENROUTER_API_KEY,
        base_url: str = OPENROUTER_BASE_URL,
    ):
        if not api_key:
            raise ValueError("OPENROUTER_API_KEY is not set. Check your .env file.")

        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.total_usage = {
            "input_tokens": 0,
            "output_tokens": 0,
            "estimated_cost_usd": 0.0,
        }
        logger.info("LLM client initialized (OpenRouter)")

    def call(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float = LLM_TEMPERATURE,
    ) -> tuple[dict[str, Any], dict[str, int]]:
        """
        Make a single LLM call with JSON output enforcement.

        Args:
            model: OpenRouter model ID (e.g. "google/gemini-2.5-pro")
            system_prompt: System-level instructions
            user_prompt: User message with data
            temperature: Sampling temperature (default 0)

        Returns:
            (parsed_json_dict, usage_dict) where usage_dict has
            "input_tokens" and "output_tokens" keys.

        Raises:
            LLMError: After all retries are exhausted.
        """
        last_error = None

        for attempt in range(1, LLM_MAX_RETRIES + 1):
            try:
                logger.info(
                    f"{CYAN}LLM call [{attempt}/{LLM_MAX_RETRIES}] → {model}{RESET}"
                )
                start = time.time()

                response = self.client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=temperature,
                    response_format={"type": "json_object"},
                )

                elapsed = time.time() - start

                # Extract content
                content = response.choices[0].message.content
                if not content:
                    raise LLMError(f"Empty response from {model}")

                # Clean and parse JSON
                content = self._clean_json_response(content)
                try:
                    parsed = json.loads(content)
                except json.JSONDecodeError as e:
                    raise LLMError(
                        f"Invalid JSON from {model}: {e}\nRaw: {content[:500]}"
                    )

                # Extract usage
                usage = {
                    "input_tokens": getattr(response.usage, "prompt_tokens", 0) or 0,
                    "output_tokens": getattr(response.usage, "completion_tokens", 0) or 0,
                }

                # Track cumulative usage
                self.total_usage["input_tokens"] += usage["input_tokens"]
                self.total_usage["output_tokens"] += usage["output_tokens"]

                # Estimate cost
                cost = self._estimate_cost(model, usage)
                self.total_usage["estimated_cost_usd"] += cost

                logger.info(
                    f"{GREEN}LLM response [{model}]: "
                    f"{usage['input_tokens']}in/{usage['output_tokens']}out "
                    f"(${cost:.4f}) in {elapsed:.1f}s{RESET}"
                )

                return parsed, usage

            except (LLMError, Exception) as e:
                last_error = e
                logger.warning(
                    f"{YELLOW}LLM call attempt {attempt} failed: "
                    f"{type(e).__name__}: {e}{RESET}"
                )
                if attempt < LLM_MAX_RETRIES:
                    wait = 2 ** attempt
                    logger.info(f"Retrying in {wait}s...")
                    time.sleep(wait)

        raise LLMError(
            f"All {LLM_MAX_RETRIES} attempts failed for {model}: {last_error}"
        )

    def _clean_json_response(self, content: str) -> str:
        """Strip markdown code blocks from the response if present."""
        content = content.strip()
        lower = content.lower()
        if lower.startswith("```json"):
            # Skip past the fence + optional newline
            idx = content.index("\n") + 1 if "\n" in content[:10] else 7
            content = content[idx:]
        elif lower.startswith("```"):
            idx = content.index("\n") + 1 if "\n" in content[:5] else 3
            content = content[idx:]

        if content.rstrip().endswith("```"):
            content = content.rstrip()[:-3]

        return content.strip()

    def _estimate_cost(self, model: str, usage: dict[str, int]) -> float:
        """Estimate USD cost for a single call based on token counts."""
        costs = MODEL_COSTS_PER_M.get(model, {"input": 1.0, "output": 5.0})
        input_cost = (usage["input_tokens"] / 1_000_000) * costs["input"]
        output_cost = (usage["output_tokens"] / 1_000_000) * costs["output"]
        return input_cost + output_cost

    def get_session_usage(self) -> dict:
        """Return cumulative token usage and cost for this session."""
        return dict(self.total_usage)
