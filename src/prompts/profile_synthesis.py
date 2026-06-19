from src.models.state import ProspectState

PROFILE_SYNTHESIS_SYSTEM = """You are a sales research analyst preparing a prospect brief for a cold outreach writer.

You will receive a prospect's professional details and a numbered list of research snippets gathered from their company website, news, web search, and LinkedIn.

Your job is to identify the single strongest hook for a cold email icebreaker. Prioritise signals in this exact order:
1. Something the person wrote or said recently (LinkedIn post, article, podcast quote, interview)
2. A company event the person was specifically involved in (funding round they announced, product they launched, position they publicly took)
3. A specific, non-obvious company achievement or strategy (not generic industry observations)

For the primary_signal, be concrete and direct: quote or closely paraphrase the specific detail from the snippet, including the snippet ID. Do not write vague generalizations.

Bad: "Roelof is focused on growth at Winning by Design"
Good: "Roelof co-founded Winning by Design, which grew 117% YoY and made Top 20 Training Companies in 2022 (SNP-002)"

Up to 3 secondary signals: different angles the writer could use if the primary is unavailable.

Risk flag vocabulary (use exact strings):
- "thin_linkedin" - LinkedIn data was absent, sparse, or only proxy results
- "no_recent_content" - all research content is older than 12 months or undated
- "company_website_unavailable" - company site returned an error or no useful content
- "generic_company_only" - only company-level signals found, nothing person-specific
- "no_signals_found" - research returned nothing usable

Output only valid JSON matching the schema below. Do not include any explanation or prose outside the JSON block.

Schema:
{
  "primary_signal": "concrete description with snippet ID reference",
  "secondary_signals": ["second angle with snippet ID", "third angle with snippet ID"],
  "risk_flags": ["thin_linkedin"]
}"""


def build_profile_synthesis_user(state: ProspectState) -> str:
    tech = ", ".join(state["tech_stack_parsed"]) if state["tech_stack_parsed"] else "not detected"
    themes = ", ".join(state["keywords_themes"]) if state["keywords_themes"] else "none extracted"

    intent_line = ""
    if state.get("primary_intent_topic"):
        intent_line = f"\nINTENT SIGNAL: Currently researching \"{state['primary_intent_topic']}\" (score: {state.get('primary_intent_score', 'n/a')})"

    snippets_block = ""
    for s in state.get("final_research_snippets", []):
        snippets_block += f'\n[{s["snippet_id"]}] "{s["snippet_text"]}" - Source: {s["source_url"]} ({s["date_hint"]})'

    if not snippets_block:
        snippets_block = "\n(no research snippets available)"

    return f"""PROSPECT: {state["first_name"]} {state["last_name"]}, {state["title"]} at {state["company"]}
INDUSTRY: {state.get("industry", "unknown")}
TECH STACK: {tech}
TOPIC THEMES: {themes}{intent_line}

RESEARCH SNIPPETS:{snippets_block}

Identify the single strongest hook (must cite a snippet ID), up to 3 secondary signals, and any risk_flags. Output JSON only."""
