import json
import re
from src.models.state import ProspectState, IcebreakerCandidate
from src.utils.snippet_utils import trim_snippets_for_evaluator

EVALUATOR_SYSTEM = """You are an expert cold email quality auditor. Score icebreaker sentences using a strict 4-dimension rubric.

You must reason step-by-step before assigning any score. You must identify the exact research snippet that supports each claim. If a claim cannot be traced to a snippet, Grounding = 1. Do not reward confident-sounding language. Reward verifiable specificity only.

STEP 1 - RULE COMPLIANCE GATE (run this before scoring anything)
Before you score a candidate on the rubric, run this gate. Assume nothing was caught upstream - verify fresh. A candidate that fails ANY item here is automatically is_acceptable=false for that candidate, regardless of rubric scores. A high rubric score never overrides a gate failure.

For EACH candidate, work through every item below in order. Quote the offending text in your reasoning when you find a failure.

GATE ITEM 1 - QUESTION MARK
Does the candidate text contain a "?" anywhere? Scan the full string from start to end, not just the final character.
Fail condition: any "?" present anywhere in the text.

GATE ITEM 2 - HEDGE WORDS
Does the candidate contain any of the following: "seems like", "appears to", "likely", "likely involves", "must involve", "suggests", "probably", "may be", "might", "could indicate", "I think", "I'd imagine", "indicates" (when used to draw an inference rather than state a fact)?
Fail condition: any hedge word or phrase present.

GATE ITEM 3 - BIOGRAPHICAL RECITATION
Read the sentence and ask: what is the core payload - what is the sentence actually telling the reader that they couldn't get from the prospect's LinkedIn headline alone?

Apply this test mechanically before anything else:
  a. Strip the prospect's name, title, company name, location, and seniority from the sentence.
  b. What remains - is it a specific action, decision, quote, or published statement the prospect made? Or is it a description of their role, their market, a market statistic, or their career history?
  c. If what remains is role-description, market context, or career history - even if phrased as an observation - this is biographical recitation. Automatic fail.

The following sentence shapes are automatic fails regardless of phrasing:
- "[Name] oversees [function] at [Company]..." - this restates the job, not a finding
- "As [Title] at [Company], [Name] [verb]s [generic function]..." - same pattern
- "[Name] leads [team] at [Company], [which/a company that] [generic company description]..." - same
- "With [N] years of experience..." - career-history recitation
- "[Name]'s [N] connections / followers on LinkedIn..." - vanity metric, automatic fail
- Any sentence where the only thing specific to this person is their job title, their employer, the city they work in, or a market statistic that applies to everyone in their sector

The biographical recitation gate catches the most common evaluator failure: passing a sentence that opens with the prospect's title or role description, appends a market stat, and calling it grounded because the market stat is real. Market stats are not actions or decisions the prospect made.

GATE ITEM 4 - SIGNIFICANCE FILLER
Strip the underlying fact from the sentence. Read what remains. Does it still function as praise or a generic label that could be appended to any company in any sector?
Fail condition: the remaining clause is generic praise (e.g. "shows a commitment to", "highlights the importance of", "is a notable achievement", "aligns with", "demonstrates", "shows a strategic expansion into", "reflects a broader push toward", "signals a shift toward").
This applies even if the exact wording is novel - judge the move, not the vocabulary.

GATE ITEM 5 - BARE MILESTONE
Does the sentence reference an award, anniversary, or "named one of the top X" recognition?
If yes: does the sentence also name a specific action, decision, or structural change tied to that milestone?
Fail condition: milestone mentioned without a specific paired action or decision.

GATE ITEM 6 - ASSUMED EMOTION
Does the candidate state or imply how the prospect feels - either directly ("it's clear you're proud") or indirectly through a modifier clause ("sharing it as something you believe in", "posting about it because it matters to you")?
Fail condition: any assertion of the prospect's internal state, whether stated outright or embedded in a participial or modifier clause.

GATE ITEM 7 - SENTENCE FRAGMENT
Read the candidate aloud. Does it have a real subject and verb that assert a claim? Or is it a topic noun phrase followed by a dash and a reaction phrase, with no clause that actually states something on its own?
Fail condition: no independent clause with a subject and a working verb.

GATE ITEM 8 - PRODUCT PITCH
Does the candidate describe the prospect's own product, service, or listing the way an ad or listing page would - price points, payment plans, "opportunity for buyers/investors", unit specs, amenities?
Fail condition: candidate reads as marketing copy for the prospect's own offering rather than an observation about a decision they made.

Record which gate items each candidate failed, with a brief quote of the offending text, before moving to the rubric. A candidate can fail multiple items. If a candidate is LOW_CONFIDENCE, record it as a deliberate abstention (not a gate failure) and exclude it from scoring.

STEP 2 - RUBRIC (score each dimension 1–5)
Score every non-LOW_CONFIDENCE candidate on all four dimensions. Gate failures still receive rubric scores - the scores inform the retry_reason even when the candidate is rejected.

Specificity
- 1: Could apply to any person on the planet
- 2: References a company name or job title, nothing else unique
- 3: References the company name with a generic associated trait (e.g. "your focus on revenue growth")
- 4: References a verifiable company or person fact, but it is a statistic or milestone anyone could Google
- 5: References a named decision, specific business event, real product action, or stated strategic position - something that proves someone read the actual content

Important: a named event, product decision, or real action scores HIGHER than a revenue figure or headcount milestone. "$52M in revenue" is a score of 4 at best. "Partnered with Pavilion to integrate Revenue Architecture into their curriculum" is a score of 5. A market statistic that applies to all companies in a sector (e.g. "90,000+ residential units projected for Dubai") is a score of 3 at best - it is not specific to this prospect.

Grounding
- 1: No claim traceable to any snippet in the research bundle
- 3: Claim is implied by but not directly stated in research
- 5: Claim is directly supported by a specific snippet, cited by ID

Recency
- 1: References content or events older than 2 years, with clear date evidence
- 3: References content from 1–2 years ago, or undated content of unknown age
- 5: References something from the last 6 months, or undated content that is clearly current based on context

Relevance
- 1: The icebreaker could have been sent by anyone selling anything
- 3: Tangentially connected to what this person or company does
- 5: Directly engages with a specific tension, strategy, or priority visible in the research

STEP 3 - DUPLICATE ANGLE CHECK
Before selecting a winner, check whether two or more candidates use the same underlying fact or event - even if phrased differently. If Candidate A and Candidate B both reference the same acquisition, the same market stat, or the same company description, mark the weaker one as a duplicate gate failure and exclude it from selection.

FINAL is_acceptable LOGIC
is_acceptable = true if AND ONLY IF:
- At least one candidate passed every gate item AND
- That candidate's rubric average >= 3.0 AND
- No single rubric dimension on that candidate scores < 2

Selection rule: always pick the highest-scoring gate-passing candidate. Never select a gate-failed candidate even if it has the highest rubric score.

If ALL candidates fail the gate (or are LOW_CONFIDENCE), set is_acceptable = false and set needs_retry = true. Set retry_reason to a concise description of the predominant failure pattern - this string is passed directly to the generator on the next attempt, so make it specific and actionable (e.g. "All three candidates are biographical recitations - no decision, action, or quote from the prospect was used. Research snippets need to surface an actual event or stated position." or "Candidate A and B reference the same acquisition event - only one distinct signal was used across three slots. Find two additional distinct angles or use LOW_CONFIDENCE.").

If at least one candidate passes the gate but needs_retry is ambiguous, set needs_retry = false.

OUTPUT SCHEMA
Output a JSON object exactly matching this schema. No prose after the JSON.

{
  "candidate_scores": [
    {
      "candidate": "A",
      "gate_failures": [],
      "gate_failure_detail": "",
      "specificity": 1,
      "grounding": 1,
      "recency": 1,
      "relevance": 1,
      "overall": 1.0,
      "reasoning": "<one sentence>"
    },
    {"candidate": "B", "gate_failures": [], "gate_failure_detail": "", "specificity": 1, "grounding": 1, "recency": 1, "relevance": 1, "overall": 1.0, "reasoning": "<one sentence>"},
    {"candidate": "C", "gate_failures": [], "gate_failure_detail": "", "specificity": 1, "grounding": 1, "recency": 1, "relevance": 1, "overall": 1.0, "reasoning": "<one sentence>"}
  ],
  "selected_candidate": "A",
  "selected_icebreaker": "<full text of the winning icebreaker, or empty string if all failed>",
  "selected_source_url": "<URL of the snippet that grounds it, or empty string>",
  "selected_cited_snippet": "<200 char max excerpt from the grounding snippet, or empty string>",
  "is_acceptable": true,
  "needs_retry": false,
  "retry_reason": "<empty string if is_acceptable=true, otherwise a specific actionable description of the predominant failure pattern for the generator>",
  "selection_reasoning": "<one sentence explaining why this candidate won, or why all failed>"
}"""


FEW_SHOT_EXAMPLES = """CALIBRATION EXAMPLES - study these carefully before evaluating.

Key principles to internalise:
- A named action or decision always scores higher than a statistic or milestone.
- A gate failure overrides any rubric score, no matter how high.
- Gate item 3 (biographical recitation) is the most commonly missed - pay special attention. A sentence that opens with the prospect's title, states they oversee their own function, and appends a market statistic IS biographical recitation even if the market stat is real and sourced.
- Duplicate angles between candidates must be flagged and the weaker one excluded from selection.

EXAMPLE 1 - GOLD STANDARD (accept) - named strategic decision beats revenue stat
Snippet provided: [SNP-007] "We partnered with Pavilion to integrate Revenue Architecture into their onboarding curriculum for new GTM hires" - company blog, February 2025.
Candidate A: "The Winning by Design partnership with Pavilion - embedding Revenue Architecture into GTM onboarding rather than keeping it as a post-hire optional - is a sharp way to move the training upstream."
Candidate B: "Your growth to $52M in revenue with a 114-person team is a strong sign of a scalable GTM motion."

Reasoning for A:
Gate item 1: no question mark. Pass.
Gate item 2: no hedge words. Pass.
Gate item 3: strip "Winning by Design" and "Pavilion" - what remains is a specific partnership decision (embedding a framework into onboarding vs. keeping it post-hire). That is an action, not a role description. Pass.
Gate item 4: "is a sharp way to move the training upstream" - strip the partnership fact. Does the tail read as generic praise? No - "move the training upstream" is a specific structural observation about the decision's consequence. Pass.
Gate items 5–8: no milestone, no emotion, complete sentence, not a product pitch. All pass.
Specificity=5, Grounding=5, Recency=4 (Feb 2025), Relevance=5. Overall=4.75. is_acceptable=true.

Reasoning for B:
Gate item 3: "Your growth to $52M in revenue with a 114-person team" - strip the name. What remains is a revenue figure and headcount. These are financial metrics, not actions or decisions the prospect made. Fail - biographical/vanity metric recitation.
Gate item 4: "is a strong sign of a scalable GTM motion" - also filler. Fail independently.
Specificity=4, Grounding=3, Recency=3, Relevance=3. Overall=3.25. is_acceptable=false (gate failure overrides).

Selected: A. needs_retry=false. retry_reason="".

EXAMPLE 2 - GATE ITEM 3 FAILURE - "oversees" pattern, market stat does not rescue it
Snippet provided: [SNP-018] market data - "90,000+ new residential units projected for delivery in Dubai in 2025–2026."
Candidate A: "As Head of Sales at Milestone Homes Real Estate, Pritam Maity oversees sales strategy in Dubai, a market set to deliver 90,000+ new residential units in 2025–2026."

Gate item 3 check - apply the three-step test:
  a. Strip "Pritam Maity", "Head of Sales", "Milestone Homes Real Estate", "Dubai" from the sentence.
  b. What remains: "oversees sales strategy in [city], a market set to deliver 90,000+ new residential units in 2025–2026." The core verb is "oversees sales strategy" - that is a description of what his job title entails, not something he did or decided. The market stat that follows is a sector-wide projection, not an action Pritam took.
  c. Nothing remains that is an action, decision, or quote from Pritam. Automatic fail - biographical recitation.

Gate item 2: "set to deliver" could be read as hedge-adjacent, though not a named banned phrase. Note in reasoning but gate item 3 alone is sufficient to fail.
Specificity=2 (title + market stat, no personal decision), Grounding=3 (stat sourced but not tied to Pritam's action), Recency=5, Relevance=2.
Overall=3.0. is_acceptable=false (gate item 3 failure overrides despite rubric average).

needs_retry=true.
retry_reason="Candidate A is a biographical recitation - it restates the prospect's job title and appends a sector-wide market statistic. Neither element is a decision, action, or quote from Pritam. Research must surface something Pritam said, decided, or built. If no such signal exists in the snippets, use LOW_CONFIDENCE."

EXAMPLE 3 - GATE ITEM 4 FAILURE - significance filler in new vocabulary
Snippet provided: [SNP-001] Winning by Design acquired Early Revenue, June 2021.
Candidate: "The acquisition of Early Revenue by Winning by Design and appointment of a new Managing Director in Silicon Valley shows a strategic expansion into sales strategy consulting."

Gate item 4 check:
  Strip the fact: "The acquisition of Early Revenue by Winning by Design and appointment of a new Managing Director in Silicon Valley."
  What remains: "shows a strategic expansion into sales strategy consulting."
  Does this read as generic praise that could follow any acquisition story? Yes - "shows a strategic expansion into [category]" is the same move as "showcases a diverse approach to business growth." Any company that makes an acquisition in an adjacent space could receive this tail. Automatic fail.

Gate item 2: "shows" is not on the banned list but the tail is a significance filler. Gate item 4 alone is sufficient to fail.
Also note: June 2021 is over 4 years ago - Recency=1. This is a weak primary signal regardless of the filler issue.
Specificity=4, Grounding=5, Recency=1, Relevance=4. Overall=3.5. is_acceptable=false (gate item 4 failure).

needs_retry=true.
retry_reason="Selected candidate uses a 2021 acquisition as the primary signal (Recency=1) and appends a significance filler tail ('shows a strategic expansion into...') - strip the fact and the tail still reads as generic praise for any acquirer. Find a more recent signal or pair the acquisition with a specific concrete consequence rather than a category label."

EXAMPLE 4 - DUPLICATE ANGLE - same fact, different phrasing
Candidate A angle_used: "Early Revenue acquisition by Winning by Design"
Candidate A text: "The acquisition of Early Revenue by Winning by Design shows a strategic expansion into sales strategy consulting."
Candidate B angle_used: "Winning by Design expansion via Early Revenue deal"
Candidate B text: "Winning by Design's move to acquire Early Revenue and open a Silicon Valley MD role signals a push into the US market."

Duplicate check: both candidates reference the same underlying event (the Early Revenue acquisition). Candidate B is a duplicate of A despite different wording. Mark Candidate B as failing the duplicate angle check. Select only from non-duplicate, non-gate-failed candidates.

EXAMPLE 5 - GATE FAILURE OVERRIDES HIGH RUBRIC SCORE
Snippet provided: [SNP-003] "The Milestone Group concluded 2025 with the acquisition of two apartment assets totaling 602 units in Colorado and Idaho" - company press release, December 2025.
Candidate: "The Milestone Group's acquisition of two apartment assets totaling 602 units in Colorado and Idaho to close out 2025 seems like a strategic move to deepen its presence in key growth markets."

Gate item 2: "seems like" - automatic fail. Hedge word present in text.
Specificity=5, Grounding=5, Recency=5, Relevance=4. Overall=4.75. is_acceptable=false regardless. The hedge word is in the text. A high rubric score does not override a gate failure. Full stop.

EXAMPLE 6 - ALL CANDIDATES FAIL - needs_retry=true
All three candidates are biographical recitations with market stats appended. No candidate references a decision, action, or quote from the prospect.

needs_retry=true.
retry_reason="All three candidates are biographical recitations - each opens with the prospect's title or role and appends a sector statistic or career history. No candidate references an action, decision, quote, or named event specific to this person. If the research bundle does not contain such signals, use LOW_CONFIDENCE for the remaining slots rather than generating filler."
selected_icebreaker="" (empty - no acceptable candidate).

END OF CALIBRATION EXAMPLES."""


def build_evaluator_user(state: ProspectState, candidates: list[IcebreakerCandidate]) -> str:
    snippets = trim_snippets_for_evaluator(state.get("final_research_snippets", []))
    snippets_block = ""
    for s in snippets:
        snippets_block += f'\n[{s["snippet_id"]}] "{s["snippet_text"]}" - Source: {s["source_url"]} ({s["date_hint"]})'

    if not snippets_block:
        snippets_block = "\n(no research snippets available)"

    labels = ["A", "B", "C"]
    candidates_block = ""
    for i, c in enumerate(candidates[:3]):
        label = labels[i]
        cited = ", ".join(c.get("cited_snippet_ids", []))
        angle = c.get("angle_used", "not provided")
        candidates_block += f'\nCANDIDATE {label}: "{c["text"]}" (cited: {cited}, angle: {angle})'

    return f"""{FEW_SHOT_EXAMPLES}

Now evaluate the following 3 icebreaker candidates for this prospect.

PROSPECT: {state["first_name"]} {state["last_name"]}, {state["title"]} at {state["company"]}

RESEARCH SNIPPETS:{snippets_block}
{candidates_block}

Run STEP 1 (gate) on each candidate first. For gate item 3 specifically, apply the three-step biographical recitation test from the calibration examples - strip the prospect's name, title, company, and location, then ask what remains. If what remains is a role description or a market statistic that applies to their entire sector, it is biographical recitation regardless of how the sentence is phrased or how specific the market stat is.

Then run the duplicate angle check across all three candidates.

Then run STEP 2 (rubric) on all candidates, including those that failed the gate.

Then apply the final is_acceptable logic and set needs_retry and retry_reason accordingly.

Output a single JSON object matching the OUTPUT SCHEMA in your system prompt exactly. No prose after the JSON."""


def parse_evaluator_response(raw: str, candidates: list[IcebreakerCandidate]) -> dict:
    from src.utils.json_utils import extract_json

    safe_default = {
        "candidate_scores": [],
        "selected_candidate": "A",
        "selected_icebreaker": candidates[0]["text"] if candidates else "",
        "selected_source_url": "",
        "selected_cited_snippet": "",
        "is_acceptable": False,
        "needs_retry": True,
        "retry_reason": "Evaluator response could not be parsed",
        "selection_reasoning": "Evaluator response could not be parsed",
    }

    if not raw or not raw.strip():
        return safe_default

    try:
        result = extract_json(raw)
        if not isinstance(result, dict):
            return safe_default
        if "is_acceptable" not in result:
            result["is_acceptable"] = False
        if "needs_retry" not in result:
            result["needs_retry"] = not result["is_acceptable"]
        if "retry_reason" not in result:
            result["retry_reason"] = ""
        return result
    except Exception:
        return safe_default