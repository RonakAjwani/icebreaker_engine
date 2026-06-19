import asyncio
from datetime import date
from src.models.state import ProspectState
from src.services.tavily import tavily_client

_YEAR = date.today().year
_YEARS = f"{_YEAR - 1} OR {_YEAR}"


async def agent_person_websearch(state: ProspectState) -> dict:
    first = state["first_name"]
    last = state["last_name"]
    company = state["company"]
    title = state.get("title", "")

    try:
        async def _search():
            # Person + company co-mention — recent 12 months
            query_1 = f'"{first} {last}" "{company}"'
            # Person-authored content — interviews, posts, articles
            query_2 = f'"{first} {last}" interview OR podcast OR article OR post OR wrote OR published OR announced'
            # Person + title + year — catches dated profiles, event appearances
            query_3 = f'"{first} {last}" {title} {_YEARS}'

            results_1 = await tavily_client.search(query_1, max_results=3, days=365)
            results_2 = await tavily_client.search(query_2, max_results=3, days=365)
            results_3 = await tavily_client.search(query_3, max_results=2, days=365)

            combined = results_1 + results_2 + results_3
            filtered = [r for r in combined if "linkedin.com" not in r.get("url", "")]

            seen_urls = set()
            deduped = []
            for r in filtered:
                url = r.get("url", "")
                if url not in seen_urls:
                    seen_urls.add(url)
                    deduped.append(r)

            return tavily_client.parse_results_to_snippets(deduped, source_label="person_websearch")

        snippets = await asyncio.wait_for(_search(), timeout=25)
        return {"research_snippets": snippets}
    except Exception:
        return {"research_snippets": [], "error_log": ["agent_person_websearch_error"]}
