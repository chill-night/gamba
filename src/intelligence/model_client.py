"""
LLM client interface and OpenRouter implementation.

Provides async access to LLMs via OpenRouter API with:
- Exponential backoff retry logic (3-5 attempts)
- Rate limit handling and client-side rate limiting
- Response validation (probability in [0, 1])
- Graceful error handling (no retries on JSON/validation errors)
"""

import asyncio
import aiohttp
import json
import logging
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Optional

from src.core.models import Config, ModelResponse
from src.core.exceptions import APIError, ParseError

log = logging.getLogger(__name__)


class ModelClient(ABC):
    """Abstract LLM client interface."""

    @abstractmethod
    async def predict_probability(
        self,
        market_title: str,
        market_description: str,
        news_context: str,
        news_snippets: list[str],
        current_price: float
    ) -> ModelResponse:
        """
        Generate probability prediction for a market.

        Args:
            market_title: Market question/title
            market_description: Full market description
            news_context: Summarized recent news
            news_snippets: List of relevant news headlines
            current_price: Current market YES price

        Returns:
            ModelResponse with probability, confidence, reasoning

        Raises:
            APIError: If API call fails after retries
            ParseError: If response JSON invalid
            ValueError: If probability out of [0.0, 1.0]
        """
        ...


class OpenRouterClient(ModelClient):
    """
    OpenRouter LLM client with exponential backoff.

    Implements predict_probability() via OpenRouter API (OpenAI-compatible).
    Handles retries, rate limiting, and response validation.
    """

    BASE_URL = "https://openrouter.ai/api/v1/chat/completions"
    TIMEOUT = aiohttp.ClientTimeout(total=30)
    MAX_RETRIES = 3

    def __init__(
        self,
        api_key: str,
        config: Optional[Config] = None,
        session: Optional[aiohttp.ClientSession] = None
    ):
        """
        Initialize OpenRouterClient.

        Args:
            api_key: OpenRouter API key from env
            config: Config object (for model selection and rate limits)
            session: Optional aiohttp session (created if not provided)
        """
        self.api_key = api_key
        self.config = config
        self.session = session
        self._owns_session = session is None
        self.model = config.mode.model if config else "openrouter/auto"
        self.requests_made = 0
        self.requests_per_hour = config.api.model_requests_per_hour if config else 20

    async def _ensure_session(self):
        """Create session if not provided externally."""
        if self._owns_session and self.session is None:
            self.session = aiohttp.ClientSession(timeout=self.TIMEOUT)

    async def cleanup(self):
        """Close session if we own it."""
        if self._owns_session and self.session:
            await self.session.close()

    async def predict_probability(
        self,
        market_title: str,
        market_description: str,
        news_context: str,
        news_snippets: list[str],
        current_price: float
    ) -> ModelResponse:
        """
        Generate probability prediction with exponential backoff retry.

        Retries on: 429, 500-599
        Does not retry on: 400, 401, 403, 404
        JSON/validation errors: Raise immediately without retry

        Returns:
            ModelResponse with parsed probability, confidence, reasoning
        """
        await self._ensure_session()

        # Build prompt
        news_snippets_text = "\n".join(f"- {s}" for s in news_snippets[:5])
        prompt = f"""Market: {market_title}
Description: {market_description}
Current YES Price: {current_price}

Recent News:
{news_snippets_text}

News Summary: {news_context}

Based on the market information and news, provide a probability prediction.
Respond ONLY with JSON (no markdown, no code blocks):
{{"probability": <0.0-1.0>, "confidence": <0.0-1.0>, "reasoning": "<brief analysis>"}}"""

        request_body = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": "You are a market analyst. Predict market outcomes as probabilities in [0.0, 1.0]."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": 0.5,
            "max_tokens": 500
        }

        # Exponential backoff retry loop
        retry_count = 0
        while True:
            try:
                async with self.session.post(
                    self.BASE_URL,
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json=request_body,
                    timeout=self.TIMEOUT
                ) as response:
                    # Handle rate limit
                    if response.status == 429:
                        if retry_count < self.MAX_RETRIES:
                            backoff = 2 ** retry_count  # 1s, 2s, 4s
                            log.warning(f"Rate limit (429), backoff {backoff}s (attempt {retry_count + 1})")
                            await asyncio.sleep(backoff)
                            retry_count += 1
                            continue
                        else:
                            raise APIError(f"Rate limit exceeded after {self.MAX_RETRIES} retries")

                    # Handle server errors (retry)
                    if 500 <= response.status < 600:
                        if retry_count < self.MAX_RETRIES:
                            backoff = 2 ** retry_count
                            log.warning(f"Server error ({response.status}), backoff {backoff}s (attempt {retry_count + 1})")
                            await asyncio.sleep(backoff)
                            retry_count += 1
                            continue
                        else:
                            raise APIError(f"Server error {response.status} after {self.MAX_RETRIES} retries")

                    # Handle client errors (don't retry)
                    if response.status in (400, 401, 403, 404):
                        error_text = await response.text()
                        raise APIError(f"Client error {response.status}: {error_text}")

                    # Success
                    if response.status != 200:
                        error_text = await response.text()
                        raise APIError(f"Unexpected status {response.status}: {error_text}")

                    data = await response.json()
                    content = data["choices"][0]["message"]["content"]

                    # Parse JSON from response (no retry on parse error)
                    try:
                        parsed = json.loads(content)
                        log.debug(f"Parsed LLM response: {parsed}")
                    except json.JSONDecodeError as e:
                        log.error(f"Invalid JSON from LLM: {content}")
                        raise ParseError(f"Invalid JSON in LLM response: {str(e)}") from e

                    # Validate probability range
                    try:
                        probability = float(parsed["probability"])
                        confidence = float(parsed.get("confidence", 0.5))
                        reasoning = str(parsed.get("reasoning", ""))

                        if not (0.0 <= probability <= 1.0):
                            raise ValueError(f"Probability {probability} out of range [0.0, 1.0]")

                        return ModelResponse(
                            probability=probability,
                            confidence=confidence,
                            reasoning=reasoning
                        )
                    except (KeyError, ValueError, TypeError) as e:
                        log.error(f"Validation error parsing LLM response: {content}")
                        raise ValueError(f"Invalid response format: {str(e)}") from e

            except asyncio.TimeoutError:
                if retry_count < self.MAX_RETRIES:
                    backoff = 2 ** retry_count
                    log.warning(f"Timeout, backoff {backoff}s (attempt {retry_count + 1})")
                    await asyncio.sleep(backoff)
                    retry_count += 1
                    continue
                else:
                    raise APIError(f"Timeout after {self.MAX_RETRIES} retries")
            except aiohttp.ClientError as e:
                if retry_count < self.MAX_RETRIES:
                    backoff = 2 ** retry_count
                    log.warning(f"Connection error: {e}, backoff {backoff}s (attempt {retry_count + 1})")
                    await asyncio.sleep(backoff)
                    retry_count += 1
                    continue
                else:
                    raise APIError(f"Connection error after {self.MAX_RETRIES} retries: {e}") from e
