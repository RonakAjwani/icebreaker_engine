import groq
from src.config import GROQ_API_KEY, GROQ_MODEL_GENERATION, GROQ_MODEL_EVALUATION
from src.utils.rate_limiter import rate_limiter
from src.utils.retry import build_retry_decorator, RetryableError


class GroqExhausted(Exception):
    pass


class AllLLMsExhausted(Exception):
    pass


class GroqLLMClient:
    def __init__(self):
        self.client = groq.AsyncGroq(api_key=GROQ_API_KEY)

    @build_retry_decorator(max_attempts=3)
    async def call(self, system_prompt: str, user_prompt: str, model: str, max_tokens: int = 800) -> str:
        semaphore = rate_limiter.groq_eval_semaphore if model == GROQ_MODEL_EVALUATION else rate_limiter.groq_gen_semaphore

        async with semaphore:
            try:
                response = await self.client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    max_tokens=max_tokens
                )
                return response.choices[0].message.content
            except groq.RateLimitError as e:
                raise RetryableError() from e
            except Exception as e:
                raise GroqExhausted() from e

    async def call_with_fallback(
        self,
        system_prompt: str,
        user_prompt: str,
        primary_model: str,
        fallback_model: str | None,
        max_tokens: int,
    ) -> str:
        """Try primary_model; if it raises GroqExhausted or RetryableError (daily limit),
        transparently retry on fallback_model before giving up."""
        try:
            return await self.call(system_prompt, user_prompt, model=primary_model, max_tokens=max_tokens)
        except (GroqExhausted, RetryableError):
            if fallback_model and fallback_model != primary_model:
                try:
                    return await self.call(system_prompt, user_prompt, model=fallback_model, max_tokens=max_tokens)
                except (GroqExhausted, RetryableError) as e:
                    raise AllLLMsExhausted() from e
            raise AllLLMsExhausted()


groq_client = GroqLLMClient()


async def llm_call(system_prompt: str, user_prompt: str, max_tokens: int, task: str) -> str:
    if task in ("evaluation", "enrichment"):
        primary_model = GROQ_MODEL_EVALUATION
        fallback_model = GROQ_MODEL_GENERATION
    else:
        primary_model = GROQ_MODEL_GENERATION
        fallback_model = None

    return await groq_client.call_with_fallback(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        primary_model=primary_model,
        fallback_model=fallback_model,
        max_tokens=max_tokens,
    )
