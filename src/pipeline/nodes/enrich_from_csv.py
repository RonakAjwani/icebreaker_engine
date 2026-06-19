import json
from src.models.state import ProspectState
from src.services.llm import llm_call
from src.prompts.keyword_filter import KEYWORD_FILTER_SYSTEM, build_keyword_filter_user
from src.utils.json_utils import extract_json


async def enrich_from_csv(state: ProspectState) -> dict:
    raw_tech = state["technologies"]
    seen = set()
    tech_stack_parsed = []
    for item in raw_tech.split(","):
        cleaned = item.strip()
        if cleaned and len(cleaned) >= 3 and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            tech_stack_parsed.append(cleaned)

    keywords_raw = state["keywords"]
    keywords_themes = []
    error_log = []

    if keywords_raw and len(keywords_raw) >= 50:
        try:
            response = await llm_call(
                KEYWORD_FILTER_SYSTEM,
                build_keyword_filter_user(keywords_raw),
                max_tokens=100,
                task="enrichment"
            )
            parsed = extract_json(response)
            keywords_themes = parsed if isinstance(parsed, list) else []
        except Exception:
            keywords_themes = []
            error_log.append("keyword_filter_failed")

    result = {"tech_stack_parsed": tech_stack_parsed, "keywords_themes": keywords_themes}
    if error_log:
        result["error_log"] = error_log
    return result
