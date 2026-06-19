import asyncio
from datetime import date
from src.models.state import ProspectState
from src.services.tavily import tavily_client

_YEAR = date.today().year
_YEARS = f"{_YEAR - 1} OR {_YEAR}"


async def agent_company_news(state: ProspectState) -> dict:
    company = state["company"]
    first = state["first_name"]
    last = state["last_name"]
    try:
        async def _search():
            # Primary: company events from the last 12 months
            query_1 = f'"{company}" announcement OR launch OR funding OR partnership OR expansion OR acquisition {_YEARS}'
            # Secondary: person named in news
            query_2 = f'"{first} {last}" OR "{company}" news OR press release OR blog {_YEAR}'

            results_1 = await tavily_client.search(query_1, max_results=4, days=365)
            results_2 = await tavily_client.search(query_2, max_results=3, days=365)

            snippets_1 = tavily_client.parse_results_to_snippets(results_1, source_label="company_news")
            snippets_2 = tavily_client.parse_results_to_snippets(results_2, source_label="company_news")

            return snippets_1 + snippets_2

        snippets = await asyncio.wait_for(_search(), timeout=20)
        return {"research_snippets": snippets}
    except Exception:
        return {"research_snippets": [], "error_log": ["agent_company_news_error"]}
