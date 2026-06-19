KEYWORD_FILTER_SYSTEM = """You are a data cleaning assistant. You will receive a raw comma-separated list of Apollo.io keyword tags.

Your job is to identify 3 to 5 high-level themes that actually describe what this company does or cares about.

Rules:
- Ignore generic terms like: b2b, b2c, services, enterprise software, technology, business, platform, solutions, software
- Ignore geographic terms and company size descriptors
- Only keep themes that would meaningfully inform a sales pitch or outreach message
- If fewer than 3 meaningful themes exist, return what you can
- If no meaningful themes exist, return an empty array

Return only a valid JSON array of strings and nothing else. No explanation. No prose.

Example output:
["real estate investment", "property management software", "commercial lending"]"""


def build_keyword_filter_user(keywords_raw: str) -> str:
    return f"Extract 3-5 meaningful topic themes from this keyword list:\n\n{keywords_raw[:2000]}"
