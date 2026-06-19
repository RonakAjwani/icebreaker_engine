import operator
from typing import Annotated, TypedDict

class Snippet(TypedDict):
    snippet_id: str
    source: str
    source_url: str
    snippet_text: str
    date_hint: str

class IcebreakerCandidate(TypedDict):
    text: str
    cited_snippet_ids: list[str]
    angle_used: str

class ProspectState(TypedDict):
    row_index: int
    first_name: str
    last_name: str
    title: str
    company: str
    website: str
    linkedin_url: str
    industry: str
    technologies: str
    keywords: str
    primary_intent_topic: str
    primary_intent_score: str
    email: str
    seniority: str
    tech_stack_parsed: list[str]
    keywords_themes: list[str]
    research_snippets: Annotated[list[Snippet], operator.add]
    final_research_snippets: list[Snippet]
    research_quality: str
    research_sources_used: str
    primary_signal: str
    secondary_signals: list[str]
    risk_flags: list[str]
    candidates: list[IcebreakerCandidate]
    all_variants: list[str]
    selected_icebreaker: str
    selected_source_url: str
    selected_cited_snippet: str
    is_acceptable: bool
    quality_score_specificity: int
    quality_score_grounding: int
    quality_score_recency: int
    quality_score_relevance: int
    quality_score_overall: float
    evaluation_reasoning: str
    confidence_level: str
    needs_manual_review: bool
    manual_review_reason: str
    retry_count: int
    retry_reason: str
    error_log: Annotated[list[str], operator.add]
    processing_status: str
