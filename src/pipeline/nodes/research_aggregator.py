from src.models.state import ProspectState
from src.utils.snippet_utils import (
    deduplicate_by_url,
    assign_snippet_ids,
    assess_research_quality,
    list_sources_used,
)


def research_aggregator(state: ProspectState) -> dict:
    raw_snippets = state["research_snippets"]
    deduplicated = deduplicate_by_url(raw_snippets)
    numbered = assign_snippet_ids(deduplicated)
    quality = assess_research_quality(numbered)
    sources_string = list_sources_used(numbered)

    return {
        "final_research_snippets": numbered,
        "research_quality": quality,
        "research_sources_used": sources_string,
    }
