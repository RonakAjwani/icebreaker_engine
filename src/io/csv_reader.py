import pandas as pd
from src.models.state import ProspectState

REQUIRED_COLUMNS = ["First Name", "Last Name", "Company", "Website"]

def read_prospects_csv(filepath: str) -> list[dict]:
    df = pd.read_csv(filepath, dtype=str, keep_default_na=False)
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")
    return df.to_dict(orient="records")

def row_to_initial_state(row: dict, row_index: int) -> ProspectState:
    return {
        "row_index": row_index,
        "first_name": row.get("First Name", ""),
        "last_name": row.get("Last Name", ""),
        "title": row.get("Title", ""),
        "company": row.get("Company", ""),
        "website": row.get("Website", ""),
        "linkedin_url": row.get("LinkedIn URL", ""),
        "industry": row.get("Industry", ""),
        "technologies": row.get("Technologies", ""),
        "keywords": row.get("Keywords", ""),
        "primary_intent_topic": row.get("Primary Intent Topic", ""),
        "primary_intent_score": row.get("Primary Intent Score", ""),
        "email": row.get("Email", ""),
        "seniority": row.get("Seniority", ""),
        "tech_stack_parsed": [],
        "keywords_themes": [],
        "research_snippets": [],
        "final_research_snippets": [],
        "research_quality": "none",
        "research_sources_used": "",
        "primary_signal": "",
        "secondary_signals": [],
        "risk_flags": [],
        "candidates": [],
        "all_variants": [],
        "selected_icebreaker": "",
        "selected_source_url": "",
        "selected_cited_snippet": "",
        "is_acceptable": False,
        "quality_score_specificity": 0,
        "quality_score_grounding": 0,
        "quality_score_recency": 0,
        "quality_score_relevance": 0,
        "quality_score_overall": 0.0,
        "evaluation_reasoning": "",
        "confidence_level": "",
        "needs_manual_review": False,
        "manual_review_reason": "",
        "retry_count": 0,
        "error_log": [],
        "processing_status": "pending",
    }
