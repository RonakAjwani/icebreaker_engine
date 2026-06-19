import asyncio
import json
from src.models.state import ProspectState
from src.services.llm import llm_call
from src.prompts.profile_synthesis import PROFILE_SYNTHESIS_SYSTEM, build_profile_synthesis_user
from src.utils.json_utils import extract_json


async def profile_synthesis(state: ProspectState) -> dict:
    if state["research_quality"] == "none":
        return {
            "primary_signal": "no research data available",
            "secondary_signals": [],
            "risk_flags": ["no_research_data"],
        }

    try:
        async def _synthesize():
            user_prompt = build_profile_synthesis_user(state)
            raw = await llm_call(PROFILE_SYNTHESIS_SYSTEM, user_prompt, max_tokens=400, task="profiling")
            parsed = extract_json(raw)
            return {
                "primary_signal": parsed.get("primary_signal", ""),
                "secondary_signals": parsed.get("secondary_signals", []),
                "risk_flags": parsed.get("risk_flags", []),
            }

        return await asyncio.wait_for(_synthesize(), timeout=45)
    except json.JSONDecodeError:
        return {
            "primary_signal": "synthesis_failed",
            "secondary_signals": [],
            "risk_flags": [],
            "error_log": ["profile_synthesis_parse_error"],
        }
    except asyncio.TimeoutError:
        return {
            "primary_signal": "synthesis_failed",
            "secondary_signals": [],
            "risk_flags": [],
            "error_log": ["profile_synthesis_timeout"],
        }
    except Exception:
        return {
            "primary_signal": "synthesis_failed",
            "secondary_signals": [],
            "risk_flags": [],
            "error_log": ["profile_synthesis_error"],
        }
