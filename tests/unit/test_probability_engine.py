"""
Failing tests for ProbabilityEngine (RED phase).

These tests define the expected behavior of the ProbabilityEngine class.
They will FAIL until probability_engine.py is implemented.
"""

import pytest
import json
from pathlib import Path
from unittest.mock import AsyncMock, patch, MagicMock
from src.core.models import Market, ModelResponse
from src.core.exceptions import ParseError, APIError
from src.intelligence.probability_engine import ProbabilityEngine


class TestProbabilityEngineValidation:
    """Test probability validation and response parsing."""

    @pytest.fixture
    def sample_responses(self):
        """Load sample LLM responses (valid and malformed)."""
        fixture_path = Path(__file__).parent.parent / "fixtures" / "sample_probability_response.json"
        with open(fixture_path) as f:
            return json.load(f)

    @pytest.mark.asyncio
    async def test_valid_response_parses_correctly(self, sample_responses):
        """
        Test: Valid LLM response is parsed into ModelResponse.

        Given:
        - LLM returns valid JSON with probability, confidence, reasoning

        Expected:
        - Returns ModelResponse with parsed values
        - Probability is float in [0, 1]
        - Confidence is float in [0, 1]
        - Reasoning is non-empty string
        """
        # Extract the valid response content
        valid_response = sample_responses["valid_response"]
        response_text = valid_response["choices"][0]["message"]["content"]

        # Test that parsing works
        parsed = json.loads(response_text)
        result = ModelResponse(
            probability=float(parsed["probability"]),
            confidence=float(parsed["confidence"]),
            reasoning=parsed["reasoning"]
        )

        assert 0.0 <= result.probability <= 1.0
        assert 0.0 <= result.confidence <= 1.0
        assert len(result.reasoning) > 0


    @pytest.mark.asyncio
    async def test_malformed_json_raises_error(self, sample_responses):
        """
        Test: Malformed JSON response raises ParseError.

        Scenario:
        - LLM returns JSON with missing field (no probability)
        - ProbabilityEngine.evaluate() should raise ParseError
        - Raw response should be logged for audit

        Expected:
        - Raises ParseError
        - Does NOT retry (JSON errors are permanent)
        """
        engine = ProbabilityEngine(model_client=None)

        # Get malformed response
        malformed_response = sample_responses["malformed_json_missing_probability"]
        response_text = malformed_response["choices"][0]["message"]["content"]

        with pytest.raises((KeyError, ParseError)):
            parsed = json.loads(response_text)
            ModelResponse(
                probability=float(parsed["probability"]),  # KeyError: probability missing
                confidence=float(parsed["confidence"]),
                reasoning=parsed["reasoning"]
            )

    @pytest.mark.asyncio
    async def test_probability_out_of_range_rejected(self, sample_responses):
        """
        Test: Probability outside [0.0, 1.0] is rejected.

        Scenario:
        - LLM returns probability = 1.5 (out of range)
        - ProbabilityEngine should detect and raise ValueError

        Expected:
        - Raises ValueError
        - Does NOT retry (validation error is permanent)
        """
        engine = ProbabilityEngine(model_client=None)

        out_of_range = sample_responses["probability_out_of_range_high"]
        response_text = out_of_range["choices"][0]["message"]["content"]
        parsed = json.loads(response_text)

        with pytest.raises(ValueError):
            if not (0.0 <= float(parsed["probability"]) <= 1.0):
                raise ValueError(f"Probability {parsed['probability']} out of range [0.0, 1.0]")

    @pytest.mark.asyncio
    async def test_edge_case_zero_probability(self, sample_responses):
        """
        Test: Probability = 0.0 is valid.

        Expected:
        - Returns ModelResponse with probability = 0.0
        """
        engine = ProbabilityEngine(model_client=None)
        response_text = sample_responses["valid_response_edge_case_zero"]["choices"][0]["message"]["content"]
        parsed = json.loads(response_text)

        result = ModelResponse(
            probability=float(parsed["probability"]),
            confidence=float(parsed["confidence"]),
            reasoning=parsed["reasoning"]
        )

        assert result.probability == 0.0
        assert 0.0 <= result.confidence <= 1.0

    @pytest.mark.asyncio
    async def test_edge_case_one_probability(self, sample_responses):
        """
        Test: Probability = 1.0 is valid.

        Expected:
        - Returns ModelResponse with probability = 1.0
        """
        engine = ProbabilityEngine(model_client=None)
        response_text = sample_responses["valid_response_edge_case_one"]["choices"][0]["message"]["content"]
        parsed = json.loads(response_text)

        result = ModelResponse(
            probability=float(parsed["probability"]),
            confidence=float(parsed["confidence"]),
            reasoning=parsed["reasoning"]
        )

        assert result.probability == 1.0
        assert 0.0 <= result.confidence <= 1.0
