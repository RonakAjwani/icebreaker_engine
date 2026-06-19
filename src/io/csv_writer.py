import os
import pandas as pd
from src.models.state import ProspectState

OUTPUT_COLUMNS = [
    "row_index", "first_name", "last_name", "title", "company", "website", "linkedin_url",
    "industry", "seniority", "email",
    "icebreaker", "icebreaker_variant_2", "icebreaker_variant_3",
    "source_url", "cited_snippet", "primary_signal",
    "quality_score_overall", "quality_score_specificity", "quality_score_grounding",
    "quality_score_recency", "quality_score_relevance", "evaluation_reasoning",
    "research_quality", "research_sources_used", "tech_stack_detected", "keywords_themes",
    "confidence_level", "needs_manual_review", "manual_review_reason",
    "retry_count", "processing_status", "error_log"
]

def state_to_output_row(state: ProspectState) -> dict:
    all_vars = state.get("all_variants") or []
    icebreaker = state.get("selected_icebreaker") or (all_vars[0] if len(all_vars) > 0 else "")
    icebreaker_v2 = all_vars[1] if len(all_vars) > 1 else ""
    icebreaker_v3 = all_vars[2] if len(all_vars) > 2 else ""
    
    tech_stack_detected = ", ".join(state.get("tech_stack_parsed") or [])
    keywords_themes = ", ".join(state.get("keywords_themes") or [])
    error_log = "|".join(state.get("error_log") or [])
    needs_manual_review = "TRUE" if state.get("needs_manual_review") else "FALSE"
    
    return {
        "row_index": state.get("row_index"),
        "first_name": state.get("first_name", ""),
        "last_name": state.get("last_name", ""),
        "title": state.get("title", ""),
        "company": state.get("company", ""),
        "website": state.get("website", ""),
        "linkedin_url": state.get("linkedin_url", ""),
        "industry": state.get("industry", ""),
        "seniority": state.get("seniority", ""),
        "email": state.get("email", ""),
        "icebreaker": icebreaker,
        "icebreaker_variant_2": icebreaker_v2,
        "icebreaker_variant_3": icebreaker_v3,
        "source_url": state.get("selected_source_url", ""),
        "cited_snippet": state.get("selected_cited_snippet", ""),
        "primary_signal": state.get("primary_signal", ""),
        "quality_score_overall": state.get("quality_score_overall", 0.0),
        "quality_score_specificity": state.get("quality_score_specificity", 0),
        "quality_score_grounding": state.get("quality_score_grounding", 0),
        "quality_score_recency": state.get("quality_score_recency", 0),
        "quality_score_relevance": state.get("quality_score_relevance", 0),
        "evaluation_reasoning": state.get("evaluation_reasoning", ""),
        "research_quality": state.get("research_quality", ""),
        "research_sources_used": state.get("research_sources_used", ""),
        "tech_stack_detected": tech_stack_detected,
        "keywords_themes": keywords_themes,
        "confidence_level": state.get("confidence_level", ""),
        "needs_manual_review": needs_manual_review,
        "manual_review_reason": state.get("manual_review_reason", ""),
        "retry_count": state.get("retry_count", 0),
        "processing_status": state.get("processing_status", ""),
        "error_log": error_log
    }

def write_output_csv(states: list[ProspectState], filepath: str) -> None:
    directory = os.path.dirname(filepath)
    if directory:
        os.makedirs(directory, exist_ok=True)
    rows = [state_to_output_row(s) for s in states]
    df = pd.DataFrame(rows)
    df.to_csv(filepath, index=False, columns=OUTPUT_COLUMNS)
