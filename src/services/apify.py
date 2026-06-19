import asyncio
from apify_client import ApifyClient
from src.config import APIFY_API_TOKEN, LINKEDIN_ACTOR_ID
from src.utils.rate_limiter import rate_limiter
from src.models.state import Snippet
from src.services.tavily import tavily_client

class ApifyExhausted(Exception):
    pass

class ApifyLinkedInClient:
    def __init__(self):
        self.client = ApifyClient(token=APIFY_API_TOKEN)
        self.actor_id = LINKEDIN_ACTOR_ID

    async def fetch_linkedin_profile(self, linkedin_url: str) -> list[Snippet]:
        if not linkedin_url or rate_limiter.is_apify_exhausted():
            raise ApifyExhausted()

        run_input = {
            "profileUrls": [linkedin_url],
            "proxy": {
                "useApifyProxy": True,
                "apifyProxyGroups": ["RESIDENTIAL"]
            }
        }

        try:
            def sync_call():
                run = self.client.actor(self.actor_id).call(run_input=run_input, timeout_secs=60)
                return run

            run = await asyncio.wait_for(asyncio.to_thread(sync_call), timeout=90.0)

            if not run or not run.get("defaultDatasetId"):
                raise ApifyExhausted()

            compute_units = run.get("usage", {}).get("ACTOR_COMPUTE_UNITS", 0)
            usd = compute_units * 0.0025
            await rate_limiter.record_apify_spend(usd)

            def sync_dataset():
                return list(self.client.dataset(run["defaultDatasetId"]).iterate_items())

            items = await asyncio.to_thread(sync_dataset)

            snippets = []
            if items:
                profile = items[0]

                headline = profile.get("headline", "")
                summary = profile.get("summary", "") or profile.get("about", "")
                full_name = profile.get("fullName", "") or profile.get("name", "")

                if headline or summary:
                    parts = []
                    if full_name:
                        parts.append(full_name)
                    if headline:
                        parts.append(headline)
                    if summary:
                        parts.append(summary)
                    text = " | ".join(p for p in parts if p).strip()
                    if text:
                        snippets.append({
                            "snippet_id": "",
                            "source": "linkedin",
                            "source_url": linkedin_url,
                            "snippet_text": text[:500],
                            "date_hint": "undated"
                        })

                experiences = profile.get("experiences", []) or profile.get("positions", [])
                for exp in experiences[:2]:
                    role = exp.get("title", "") or exp.get("jobTitle", "")
                    org = exp.get("companyName", "") or exp.get("company", "")
                    desc = exp.get("description", "")
                    if role and org:
                        text = f"{role} at {org}"
                        if desc:
                            text += f": {desc[:300]}"
                        snippets.append({
                            "snippet_id": "",
                            "source": "linkedin",
                            "source_url": linkedin_url,
                            "snippet_text": text[:500],
                            "date_hint": "undated"
                        })

                posts = profile.get("posts", []) or profile.get("activities", [])
                for post in posts[:5]:
                    post_text = post.get("text", "") or post.get("description", "")
                    if post_text and len(post_text) >= 30:
                        snippets.append({
                            "snippet_id": "",
                            "source": "linkedin",
                            "source_url": linkedin_url,
                            "snippet_text": post_text[:500],
                            "date_hint": post.get("publishedAt") or post.get("date") or "undated"
                        })

            return snippets

        except asyncio.TimeoutError:
            raise ApifyExhausted()
        except ApifyExhausted:
            raise
        except Exception:
            raise ApifyExhausted()

    async def fetch_via_proxy_fallback(self, first_name: str, last_name: str, company: str) -> list[Snippet]:
        query = f'"{first_name} {last_name}" "{company}" site:linkedin.com'
        results = await tavily_client.search(query, max_results=3, days=365)
        return tavily_client.parse_results_to_snippets(results, source_label="linkedin_proxy")

apify_client = ApifyLinkedInClient()
