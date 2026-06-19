import asyncio
from src.models.state import ProspectState
from src.services.llm import llm_call
from src.prompts.generate_icebreakers import COMPANY_FALLBACK_SYSTEM, build_company_fallback_user


async def fallback_or_accept(state: ProspectState) -> dict:
    if state["is_acceptable"]:
        score = state["quality_score_overall"]
        if score >= 4.0:
            confidence = "high"
        elif score >= 3.0:
            confidence = "medium"
        else:
            confidence = "low"

        return {
            "confidence_level": confidence,
            "needs_manual_review": False,
            "processing_status": "complete",
        }

    reasoning = state.get("evaluation_reasoning", "")
    evaluator_crashed = reasoning in (
        "Evaluator timed out",
        "Evaluator failed",
        "Evaluator response could not be parsed",
        "",
    ) or state.get("quality_score_overall", 0.0) == 0.0

    if evaluator_crashed and state.get("selected_icebreaker"):
        return {
            "confidence_level": "medium",
            "needs_manual_review": True,
            "manual_review_reason": "Evaluator could not score candidates; best candidate preserved",
            "processing_status": "partial",
        }

    if state["retry_count"] == 0:
        return {"retry_count": 1}

    if state["research_quality"] in ("thin", "none"):
        return {
            "needs_manual_review": True,
            "manual_review_reason": "Research too thin to generate a grounded icebreaker",
            "confidence_level": "low",
            "processing_status": "partial",
        }

    try:
        fallback_text = await asyncio.wait_for(
            llm_call(
                COMPANY_FALLBACK_SYSTEM,
                build_company_fallback_user(state),
                max_tokens=200,
                task="enrichment",
            ),
            timeout=30,
        )
    except Exception:
        fallback_text = "MANUAL_REVIEW_REQUIRED"

    if fallback_text == "MANUAL_REVIEW_REQUIRED":
        selected = state.get("selected_icebreaker", "")
    else:
        selected = fallback_text

    return {
        "selected_icebreaker": selected,
        "confidence_level": "low",
        "needs_manual_review": True,
        "manual_review_reason": "Icebreaker failed quality threshold after retry; company-level fallback used",
        "processing_status": "partial",
    }
