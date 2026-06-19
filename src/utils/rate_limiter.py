import asyncio
from src.config import (
    TAVILY_MONTHLY_CREDIT_LIMIT,
    TAVILY_CREDIT_SAFETY_MARGIN,
    APIFY_MONTHLY_BUDGET_USD,
    APIFY_BUDGET_SAFETY_MARGIN
)

class RateLimiter:
    def __init__(self):
        self.groq_eval_semaphore = asyncio.Semaphore(5)
        self.groq_gen_semaphore = asyncio.Semaphore(2)
        self._tavily_credits_used: int = 0
        self._apify_spend_usd: float = 0.0
        self._lock = asyncio.Lock()

    async def record_tavily_usage(self, credits: int) -> None:
        async with self._lock:
            self._tavily_credits_used += credits

    async def record_apify_spend(self, usd: float) -> None:
        async with self._lock:
            self._apify_spend_usd += usd

    def is_tavily_exhausted(self) -> bool:
        return self._tavily_credits_used >= (TAVILY_MONTHLY_CREDIT_LIMIT - TAVILY_CREDIT_SAFETY_MARGIN)

    def is_apify_exhausted(self) -> bool:
        return self._apify_spend_usd >= (APIFY_MONTHLY_BUDGET_USD - APIFY_BUDGET_SAFETY_MARGIN)

    def tavily_credits_remaining(self) -> int:
        return TAVILY_MONTHLY_CREDIT_LIMIT - self._tavily_credits_used

    def apify_budget_remaining(self) -> float:
        return APIFY_MONTHLY_BUDGET_USD - self._apify_spend_usd

rate_limiter = RateLimiter()
