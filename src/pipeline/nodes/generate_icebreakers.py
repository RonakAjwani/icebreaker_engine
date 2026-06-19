import asyncio
import json
from src.models.state import ProspectState
from src.services.llm import llm_call
from src.utils.snippet_utils import get_top_snippets_for_retry
from src.utils.json_utils import extract_json
from src.prompts.generate_icebreakers import (
    GENERATION_SYSTEM,
    GENERATION_RETRY_SYSTEM,
    build_generation_user,
    build_generation_retry_user,
)


async def generate_icebreakers(state: ProspectState) -> dict:
    try:
        async def _generate():
            if state["retry_count"] == 0:
                system = GENERATION_SYSTEM
                user_prompt = build_generation_user(state)
            else:
                system = GENERATION_RETRY_SYSTEM
                target_snippets = get_top_snippets_for_retry(state["final_research_snippets"])
                retry_reason = state.get("retry_reason", "")
                user_prompt = build_generation_retry_user(state, target_snippets, retry_reason)

            raw = await llm_call(system, user_prompt, max_tokens=600, task="generation")
            parsed = extract_json(raw)
            candidates = parsed.get("candidates", [])
            all_variants = [c["text"] for c in candidates]
            return {"candidates": candidates, "all_variants": all_variants}

        return await asyncio.wait_for(_generate(), timeout=60)
    except Exception:
        return {
            "candidates": [],
            "all_variants": [],
            "error_log": ["generate_icebreakers_failed"],
        }
