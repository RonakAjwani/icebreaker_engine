import asyncio
import tavily
from src.config import TAVILY_API_KEY
from src.utils.rate_limiter import rate_limiter
from src.utils.snippet_utils import truncate_snippet_text
from src.models.state import Snippet
from src.utils.retry import RetryableError

import re as _re
from datetime import date as _date

_CURRENT_YEAR = _date.today().year
_CURRENT_YEAR_STR = str(_CURRENT_YEAR)
_PREV_YEAR_STR = str(_CURRENT_YEAR - 1)


def _extract_date_from_url(url: str) -> str:
    """Try to infer a publication year from common URL patterns like /2025/06/ or /2025-06-."""
    match = _re.search(r'/(20\d{2})[/\-](\d{2})', url)
    if match:
        return f"{match.group(1)}-{match.group(2)}-01"
    match = _re.search(r'[/\-_](20\d{2})[/\-_]', url)
    if match:
        return f"{match.group(1)}-01-01"
    return "undated"


class TavilySearchClient:
    def __init__(self):
        self.client = tavily.TavilyClient(api_key=TAVILY_API_KEY)

    async def search(self, query: str, max_results: int = 5, days: int = 365) -> list[dict]:
        """Search Tavily. days limits results to content published in the last N days."""
        if rate_limiter.is_tavily_exhausted():
            return []

        try:
            def sync_search():
                try:
                    return self.client.search(
                        query=query,
                        max_results=max_results,
                        days=days,
                    )
                except Exception as e:
                    if "429" in str(e):
                        raise RetryableError()
                    raise e

            response = await asyncio.wait_for(asyncio.to_thread(sync_search), timeout=15.0)

            credits_used = response.get("usage", {}).get("credits", 1)
            await rate_limiter.record_tavily_usage(credits_used)

            return response.get("results", [])

        except RetryableError:
            raise
        except Exception:
            return []

    def parse_results_to_snippets(self, results: list[dict], source_label: str, source_url_override: str = None) -> list[Snippet]:
        snippets = []
        for res in results:
            content = res.get("content") or res.get("snippet", "")
            if not content:
                continue

            url = source_url_override or res.get("url", "")
            date_hint = res.get("published_date") or _extract_date_from_url(url)

            snippets.append({
                "snippet_id": "",
                "source": source_label,
                "source_url": url,
                "snippet_text": truncate_snippet_text(content),
                "date_hint": date_hint,
            })
        return snippets

tavily_client = TavilySearchClient()
