import asyncio
from src.models.state import ProspectState
from src.services.apify import apify_client, ApifyExhausted


async def agent_linkedin(state: ProspectState) -> dict:
    try:
        async def _fetch():
            try:
                snippets = await apify_client.fetch_linkedin_profile(state["linkedin_url"])
                return {"research_snippets": snippets}
            except ApifyExhausted:
                snippets = await apify_client.fetch_via_proxy_fallback(
                    state["first_name"], state["last_name"], state["company"]
                )
                return {"research_snippets": snippets, "error_log": ["linkedin_apify_fallback"]}

        return await asyncio.wait_for(_fetch(), timeout=50)
    except asyncio.TimeoutError:
        return {"research_snippets": [], "error_log": ["agent_linkedin_timeout"]}
