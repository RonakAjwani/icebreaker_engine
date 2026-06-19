from src.models.state import Snippet
from src.config import SNIPPET_MAX_CHARS, CITED_SNIPPET_MAX_CHARS

def deduplicate_by_url(snippets: list[Snippet]) -> list[Snippet]:
    seen = set()
    result = []
    for s in snippets:
        if s["source_url"] not in seen:
            seen.add(s["source_url"])
            result.append(s)
    return result

def assign_snippet_ids(snippets: list[Snippet]) -> list[Snippet]:
    for i, s in enumerate(snippets):
        s["snippet_id"] = f"SNP-{i+1:03d}"
    return snippets

def assess_research_quality(snippets: list[Snippet]) -> str:
    count = len(snippets)
    sources = set(s["source"] for s in snippets)

    real_sources = sources - {"linkedin_proxy"}
    has_linkedin = "linkedin" in sources
    unique_real = len(real_sources)

    person_specific = any(
        s["source"] in ("linkedin", "person_websearch") for s in snippets
    )

    if count >= 5 and unique_real >= 2 and person_specific:
        return "rich"
    if count >= 3 or (unique_real >= 1 and has_linkedin):
        return "moderate"
    if count == 1 or count == 2:
        return "thin"
    return "none"


def list_sources_used(snippets: list[Snippet]) -> str:
    seen = set()
    sources = []
    for s in snippets:
        if s["source"] not in seen:
            seen.add(s["source"])
            sources.append(s["source"])
    return ",".join(sources)

def trim_snippets_for_evaluator(snippets: list[Snippet], max_count: int = 8) -> list[Snippet]:
    if len(snippets) <= max_count:
        return snippets

    def sort_key(s):
        d = s["date_hint"]
        if d and d != "undated":
            # Negate the date string so that lexicographic sort gives newest first
            return (0, tuple(-ord(c) for c in d[:10].ljust(10)))
        return (1, ())  # undated goes after all dated

    sorted_snippets = sorted(snippets, key=sort_key)
    return sorted_snippets[:max_count]

def get_top_snippets_for_retry(snippets: list[Snippet], n: int = 3) -> list[Snippet]:
    source_priority = {
        "linkedin": 1,
        "company_news": 2,
        "person_websearch": 3,
        "company_website": 4,
        "linkedin_proxy": 5,
    }

    def sort_key(s):
        sp = source_priority.get(s["source"], 99)
        d = s["date_hint"]
        # Within each source tier, prefer more recent snippets
        recency_score = d if (d and d != "undated") else "0000-00-00"
        # Negate recency so newer = smaller sort value within the same priority group
        return (sp, tuple(-ord(c) for c in recency_score[:10].ljust(10)))

    sorted_snippets = sorted(snippets, key=sort_key)
    return sorted_snippets[:n]

def truncate_snippet_text(text: str, max_chars: int = SNIPPET_MAX_CHARS) -> str:
    if len(text) > max_chars:
        return text[:max_chars] + "…"
    return text

def truncate_cited_snippet(text: str) -> str:
    return truncate_snippet_text(text, max_chars=CITED_SNIPPET_MAX_CHARS)
