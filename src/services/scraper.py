import httpx
from bs4 import BeautifulSoup
from src.models.state import Snippet
from src.utils.snippet_utils import truncate_snippet_text

class WebScraper:
    def __init__(self):
        self.client = httpx.AsyncClient(headers={"User-Agent": "Mozilla/5.0 (compatible; IcebreakerBot/1.0)"})

    async def fetch_company_website(self, url: str) -> list[Snippet]:
        if not url:
            return []
        
        if not url.startswith("http://") and not url.startswith("https://"):
            url = "https://" + url

        try:
            response = await self.client.get(url, timeout=httpx.Timeout(10.0, connect=5.0))
            response.raise_for_status()
            content = response.content[:51200]
            soup = BeautifulSoup(content, "lxml")
            
            extracted_strings = []
            
            if soup.title and soup.title.string:
                extracted_strings.append(soup.title.string.strip())
                
            meta_desc = soup.find("meta", attrs={"name": "description"})
            if meta_desc and meta_desc.get("content"):
                extracted_strings.append(meta_desc["content"].strip())
                
            h1 = soup.find("h1")
            if h1:
                extracted_strings.append(h1.get_text(separator=" ", strip=True))
                
            for h2 in soup.find_all("h2", limit=3):
                extracted_strings.append(h2.get_text(separator=" ", strip=True))
                
            p_count = 0
            for p in soup.find_all("p"):
                text = p.get_text(separator=" ", strip=True)
                if len(text) > 50:
                    extracted_strings.append(text)
                    p_count += 1
                    if p_count >= 5:
                        break
                        
            for elem in soup.find_all(class_=lambda c: c and ("blog" in c.lower() or "about" in c.lower())):
                extracted_strings.append(elem.get_text(separator=" ", strip=True))
                
            seen = set()
            snippets = []
            for text in extracted_strings:
                if len(text) >= 30 and text not in seen:
                    seen.add(text)
                    snippets.append({
                        "snippet_id": "",
                        "source": "company_website",
                        "source_url": url,
                        "snippet_text": truncate_snippet_text(text),
                        "date_hint": "undated"
                    })
                    
            return snippets
            
        except (httpx.HTTPStatusError, httpx.TimeoutException, httpx.RequestError):
            return []

    async def close(self) -> None:
        await self.client.aclose()

web_scraper = WebScraper()
