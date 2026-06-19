import asyncio
from src.models.state import ProspectState
from src.pipeline.nodes.agent_company_website import agent_company_website
from src.pipeline.nodes.agent_company_news import agent_company_news
from src.pipeline.nodes.agent_person_websearch import agent_person_websearch
from src.pipeline.nodes.agent_linkedin import agent_linkedin


async def research_parallel(state: ProspectState) -> dict:
    results = await asyncio.gather(
        agent_company_website(state),
        agent_company_news(state),
        agent_person_websearch(state),
        agent_linkedin(state),
        return_exceptions=True,
    )

    all_snippets = []
    all_errors = []

    for r in results:
        if isinstance(r, dict):
            all_snippets.extend(r.get("research_snippets", []))
            all_errors.extend(r.get("error_log", []))

    result = {"research_snippets": all_snippets}
    if all_errors:
        result["error_log"] = all_errors
    return result
