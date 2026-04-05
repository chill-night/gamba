# Contract: ModelClient Interface

**Purpose**: Abstract LLM interface (currently OpenRouter, swappable)
**Location**: `src/intelligence/model_client.py`
**Implementation**: OpenRouter API (OpenAI-compatible)

## Interface Specification

```python
from abc import ABC, abstractmethod
from src.core.models import ModelResponse

class ModelClient(ABC):
    """Abstract LLM client."""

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
            APIError: If API call fails (retried with backoff)
            ParseError: If response JSON invalid (raised, not retried)
            ValueError: If probability out of [0.0, 1.0]
        """
        ...
```

## OpenRouter Implementation

**Endpoint**: `https://openrouter.ai/api/v1/chat/completions`
**Auth**: Bearer token from OPENROUTER_API_KEY env var

### Request Format

```json
{
    "model": "openrouter/auto",  // from config, swappable
    "messages": [
        {
            "role": "system",
            "content": "You are a market analyst. Predict market outcomes as probabilities [0.0, 1.0]."
        },
        {
            "role": "user",
            "content": "Market: {title}\nNews: {news_context}\nCurrent price: {price}\nRespond with JSON: {\"probability\": 0.0-1.0, \"confidence\": 0.0-1.0, \"reasoning\": \"...\"}"
        }
    ],
    "temperature": 0.5,
    "max_tokens": 500
}
```

### Response Parsing

```python
async def predict_probability(self, ...) -> ModelResponse:
    try:
        response = await self.session.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json=request_body,
            timeout=aiohttp.ClientTimeout(total=30),
            retry_attempts=3  # exponential backoff
        )

        if response.status == 429:
            # Rate limit: exponential backoff
            await asyncio.sleep(2 ** retry_count)
            # retry

        data = await response.json()
        content = data["choices"][0]["message"]["content"]

        # Parse JSON from response
        import json
        parsed = json.loads(content)

        # Validate
        prob = float(parsed["probability"])
        assert 0.0 <= prob <= 1.0, f"Probability {prob} out of range"

        return ModelResponse(
            probability=prob,
            confidence=float(parsed["confidence"]),
            reasoning=parsed["reasoning"]
        )

    except json.JSONDecodeError as e:
        # NEVER retry JSON errors; log raw response for audit
        raise ParseError(f"Invalid JSON: {content}") from e
    except AssertionError as e:
        # Probability out of range
        raise ValueError(f"Invalid probability: {content}") from e
```

### Backoff Strategy

- **Retry on**: 429 (rate limit), 500-599 (server errors)
- **Don't retry on**: 400, 401, 403 (bad request/auth), 404 (not found)
- **Exponential backoff**: 1s, 2s, 4s, 8s, 16s (max 5 attempts)
- **Parsing failures**: Raise immediately, log raw response, do not retry

### Configuration

```yaml
api:
    model_requests_per_hour: 20  # client-side rate limit
```

### Error Handling Contract

| Error | Behavior |
|-------|----------|
| Network timeout | Exponential backoff, eventually raise APIError |
| 429 (rate limit) | Backoff, retry |
| 500-599 (server error) | Backoff, retry |
| 400 (bad request) | Raise APIError immediately |
| Invalid JSON in response | Raise ParseError, log raw response, do NOT retry |
| Probability out of [0.0, 1.0] | Raise ValueError, treat as bad signal |

### Testing Contract

All implementations must pass:

```python
@pytest.mark.asyncio
async def test_model_client_valid_response():
    """Valid response parsed correctly."""
    client = OpenRouterClient(api_key="test")
    # Mock successful response
    result = await client.predict_probability(...)
    assert 0.0 <= result.probability <= 1.0

@pytest.mark.asyncio
async def test_model_client_invalid_response():
    """Invalid JSON raises ParseError."""
    client = OpenRouterClient(api_key="test")
    # Mock response with malformed JSON
    with pytest.raises(ParseError):
        await client.predict_probability(...)

@pytest.mark.asyncio
async def test_model_client_rate_limit():
    """429 response triggers exponential backoff."""
    client = OpenRouterClient(api_key="test")
    # Mock 429 followed by success
    # Verify backoff timing
```

## Configuration-Driven Model Selection

The model is configured and swappable:

```yaml
mode:
    model: "openrouter/auto"  # or "openrouter/claude-3-opus", "meta-llama/llama-2-70b-chat", etc.
```

Changing this value requires NO code changes. The ModelClient passes the model string directly to OpenRouter, which routes to the appropriate backend.

**Phase 1**: openrouter/auto (cheapest, fast)
**Phase 2**: Upgrade to openrouter/claude-3-opus or paid models based on performance

## Rate Limiting

Client enforces `model_requests_per_hour` (config-driven):

```python
class ModelClient:
    def __init__(self, api_key: str, requests_per_hour: int = 20):
        self.rate_limiter = AsyncLimiter(
            max_rate=requests_per_hour / 3600,  # requests per second
            time_period=3600
        )

    async def predict_probability(self, ...):
        async with self.rate_limiter:
            # Make request
```

If limit reached, request blocks until window opens. This prevents runaway costs.

