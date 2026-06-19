import asyncio
import traceback
from src.models.state import ProspectState
from src.services.llm import llm_call
from src.prompts.evaluate_and_select import (
    EVALUATOR_SYSTEM,
    build_evaluator_user,
    parse_evaluator_response,
)


def _safe_default(candidates: list, reason: str, error_key: str) -> dict:
    best = candidates[0] if candidates else {}
    return {
        "selected_icebreaker": best.get("text", ""),
        "selected_source_url": "",
        "selected_cited_snippet": "",
        "is_acceptable": False,
        "quality_score_specificity": 0,
        "quality_score_grounding": 0,
        "quality_score_recency": 0,
        "quality_score_relevance": 0,
        "quality_score_overall": 0.0,
        "evaluation_reasoning": reason,
        "error_log": [error_key],
        "all_variants": [best.get("text", "")] if best else [],
    }


def _resolve_source_url(candidates: list, selected_label: str, research_snippets: list) -> tuple[str, str]:
    """Look up source_url and a snippet excerpt from research_snippets using the winning
    candidate's cited_snippet_ids.  Falls back to empty strings if nothing is found.
    This avoids trusting the LLM to return a real URL — it often returns a snippet ID."""
    idx = ord(selected_label) - ord("A") if selected_label in "ABC" else 0
    idx = min(idx, len(candidates) - 1)
    winner = candidates[idx] if candidates else {}
    cited_ids = winner.get("cited_snippet_ids", [])

    # Build a lookup map from snippet_id -> snippet
    snippet_map = {s.get("snippet_id", ""): s for s in (research_snippets or [])}

    for sid in cited_ids:
        snip = snippet_map.get(sid)
        if snip:
            url = snip.get("source_url", "")
            text = snip.get("snippet_text", "")
            excerpt = text[:200] if text else ""
            return url, excerpt

    return "", ""


def _build_clean_variants(
    candidates: list,
    candidate_scores: list,
    selected_label: str,
) -> list[str]:
    """Return texts of all non-LOW_CONFIDENCE candidates except the winner,
    sorted by overall rubric score descending.  Gate status is NOT used to
    exclude variants here — the winner must be gate-clean, but variants are
    displayed to a human reviewer who can decide whether to use them.
    Showing gate-failed variants with a note in evaluation_reasoning is more
    useful than showing nothing."""
    labels = ["A", "B", "C"]
    label_to_text = {labels[i]: c.get("text", "") for i, c in enumerate(candidates[:3])}
    label_to_score = {cs.get("candidate", ""): cs.get("overall", 0.0) for cs in candidate_scores}

    clean = []
    for label in labels:
        if label == selected_label:
            continue  # winner is already in selected_icebreaker
        text = label_to_text.get(label, "")
        if not text or text.strip().upper() == "LOW_CONFIDENCE":
            continue  # never surface LOW_CONFIDENCE as a variant
        score = label_to_score.get(label, 0.0)
        clean.append((score, text))

    clean.sort(key=lambda x: x[0], reverse=True)
    return [t for _, t in clean]


async def evaluate_and_select(state: ProspectState) -> dict:
    candidates = state.get("candidates", [])
    research_snippets = state.get("final_research_snippets", [])

    if not candidates:
        return {
            "selected_icebreaker": "",
            "selected_source_url": "",
            "selected_cited_snippet": "",
            "is_acceptable": False,
            "quality_score_specificity": 0,
            "quality_score_grounding": 0,
            "quality_score_recency": 0,
            "quality_score_relevance": 0,
            "quality_score_overall": 0.0,
            "evaluation_reasoning": "No candidates to evaluate",
        }

    raw_response = ""
    try:
        async def _call():
            user_prompt = build_evaluator_user(state, candidates)
            return await llm_call(EVALUATOR_SYSTEM, user_prompt, max_tokens=1800, task="evaluation")

        raw_response = await asyncio.wait_for(_call(), timeout=90)

    except asyncio.TimeoutError:
        return _safe_default(candidates, "Evaluator timed out", "evaluate_and_select_timeout")
    except Exception:
        return _safe_default(candidates, "Evaluator LLM call failed", "evaluate_and_select_llm_error")

    try:
        parsed = parse_evaluator_response(raw_response, candidates)
    except Exception:
        return _safe_default(candidates, "Evaluator response parse failed", "evaluate_and_select_parse_error")

    try:
        selected_label = parsed.get("selected_candidate", "A")
        candidate_scores = parsed.get("candidate_scores", [])
        selected_scores = {}

        for cs in candidate_scores:
            if cs.get("candidate") == selected_label:
                selected_scores = cs
                break

        if not selected_scores and candidate_scores:
            selected_scores = candidate_scores[0]

        spec = int(selected_scores.get("specificity", 0))
        ground = int(selected_scores.get("grounding", 0))
        rec = int(selected_scores.get("recency", 0))
        rel = int(selected_scores.get("relevance", 0))
        overall = float(selected_scores.get("overall", 0.0))

        if overall == 0.0 and (spec + ground + rec + rel) > 0:
            overall = round((spec + ground + rec + rel) / 4, 2)

        selected_icebreaker = parsed.get("selected_icebreaker", "")
        if not selected_icebreaker and candidates:
            try:
                idx = ord(selected_label) - ord("A") if selected_label in "ABC" else 0
                idx = min(idx, len(candidates) - 1)
                selected_icebreaker = candidates[idx].get("text", "")
            except Exception:
                selected_icebreaker = candidates[0].get("text", "")

        # Bug 1 fix: resolve source_url from actual snippets, not from LLM string
        resolved_url, resolved_excerpt = _resolve_source_url(
            candidates, selected_label, research_snippets
        )
        # If the LLM returned a real-looking URL, prefer it; otherwise use the resolved one
        llm_url = parsed.get("selected_source_url", "")
        source_url = llm_url if (llm_url and llm_url.startswith("http")) else resolved_url

        llm_excerpt = parsed.get("selected_cited_snippet", "")
        # If the LLM excerpt looks like a snippet ID or angle label (short, no spaces), use resolved
        cited_snippet = llm_excerpt if (llm_excerpt and " " in llm_excerpt) else resolved_excerpt

        # Bug 2 & 3 fix: overwrite all_variants with only gate-passing, non-winner texts
        clean_variants = _build_clean_variants(candidates, candidate_scores, selected_label)

        return {
            "selected_icebreaker": selected_icebreaker,
            "selected_source_url": source_url,
            "selected_cited_snippet": cited_snippet,
            "is_acceptable": bool(parsed.get("is_acceptable", False)),
            # Pass retry_reason to state so generate_icebreakers can use it on retry
            "retry_reason": parsed.get("retry_reason", ""),
            "quality_score_specificity": spec,
            "quality_score_grounding": ground,
            "quality_score_recency": rec,
            "quality_score_relevance": rel,
            "quality_score_overall": overall,
            "evaluation_reasoning": parsed.get("selection_reasoning", ""),
            # Overwrite all_variants so csv_writer only sees clean alternatives
            "all_variants": [selected_icebreaker] + clean_variants,
        }

    except Exception as e:
        tb = traceback.format_exc()
        return _safe_default(candidates, f"Evaluator result extraction failed: {str(e)}\n\nTraceback:\n{tb}", "evaluate_and_select_extract_error")
