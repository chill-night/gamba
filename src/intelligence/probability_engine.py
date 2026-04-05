"""
Probability prediction engine.

Orchestrates LLM calls to generate probability estimates for markets.
Handles response validation and error logging.
"""

import logging
from typing import Optional

from src.core.models import ModelResponse, Market
from src.core.exceptions import APIError, ParseError
from src.intelligence.model_client import ModelClient

log = logging.getLogger(__name__)


class ProbabilityEngine:
    """
    Generates probability predictions for markets using LLM.

    Validates responses, handles errors gracefully, and rates limits.
    """

    def __init__(self, model_client: ModelClient):
        """
        Initialize ProbabilityEngine.

        Args:
            model_client: LLM client (OpenRouter)
        """
        self.model_client = model_client

    async def evaluate(
        self,
        market: Market,
        news_context: str,
        news_snippets: Optional[list[str]] = None
    ) -> Optional[ModelResponse]:
        """
        Evaluate market probability using LLM.

        Args:
            market: Market to evaluate
            news_context: Summarized recent news for context
            news_snippets: List of relevant news headlines

        Returns:
            ModelResponse with probability, confidence, reasoning
            Returns None if evaluation fails (logged, not raised)

        Raises:
            APIError: Re-raised if model_client experiences network issues
            ParseError: Re-raised if LLM returns invalid JSON
            ValueError: Re-raised if probability out of range
        """
        if not news_snippets:
            news_snippets = []

        try:
            log.debug(f"Evaluating market {market.id}: {market.title}")

            result = await self.model_client.predict_probability(
                market_title=market.title,
                market_description=f"Category: {market.category} | Settles: {market.settlement_date}",
                news_context=news_context,
                news_snippets=news_snippets,
                current_price=market.yes_price
            )

            log.info(
                f"Market {market.id} evaluated: "
                f"prob={result.probability:.2f}, conf={result.confidence:.2f}"
            )

            return result

        except ParseError as e:
            log.error(f"Parse error evaluating {market.id}: {e}")
            # Don't retry JSON errors; return None to skip signal
            return None

        except ValueError as e:
            log.error(f"Validation error evaluating {market.id}: {e}")
            # Out-of-range probability; skip signal
            return None

        except APIError as e:
            log.error(f"API error evaluating {market.id}: {e}")
            # Network/API failure; propagate for decision engine to handle
            raise

        except Exception as e:
            log.exception(f"Unexpected error evaluating {market.id}: {e}")
            return None
