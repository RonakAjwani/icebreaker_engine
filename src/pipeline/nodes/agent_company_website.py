import asyncio
from src.models.state import ProspectState
from src.services.scraper import web_scraper


async def agent_company_website(state: ProspectState) -> dict:
    try:
        snippets = await asyncio.wait_for(
            web_scraper.fetch_company_website(state["website"]),
            timeout=15
        )
        return {"research_snippets": snippets}
    except asyncio.TimeoutError:
        return {"research_snippets": [], "error_log": ["agent_company_website_timeout"]}
    except Exception:
        return {"research_snippets": [], "error_log": ["agent_company_website_error"]}
