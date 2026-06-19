from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from src.models.state import ProspectState
from src.pipeline.nodes.load_prospect import load_prospect
from src.pipeline.nodes.enrich_from_csv import enrich_from_csv
from src.pipeline.nodes.research_parallel import research_parallel
from src.pipeline.nodes.research_aggregator import research_aggregator
from src.pipeline.nodes.profile_synthesis import profile_synthesis
from src.pipeline.nodes.generate_icebreakers import generate_icebreakers
from src.pipeline.nodes.evaluate_and_select import evaluate_and_select
from src.pipeline.nodes.fallback_or_accept import fallback_or_accept
from src.pipeline.nodes.write_output import write_output


def route_after_fallback(state: ProspectState) -> str:
    if not state.get("is_acceptable", False) and state.get("retry_count", 0) == 1:
        return "generate_icebreakers"
    return "write_output"


def build_graph():
    builder = StateGraph(ProspectState)

    builder.add_node("load_prospect", load_prospect)
    builder.add_node("enrich_from_csv", enrich_from_csv)
    builder.add_node("research_parallel", research_parallel)
    builder.add_node("research_aggregator", research_aggregator)
    builder.add_node("profile_synthesis", profile_synthesis)
    builder.add_node("generate_icebreakers", generate_icebreakers)
    builder.add_node("evaluate_and_select", evaluate_and_select)
    builder.add_node("fallback_or_accept", fallback_or_accept)
    builder.add_node("write_output", write_output)

    builder.add_edge(START, "load_prospect")
    builder.add_edge("load_prospect", "enrich_from_csv")
    builder.add_edge("enrich_from_csv", "research_parallel")
    builder.add_edge("research_parallel", "research_aggregator")
    builder.add_edge("research_aggregator", "profile_synthesis")
    builder.add_edge("profile_synthesis", "generate_icebreakers")
    builder.add_edge("generate_icebreakers", "evaluate_and_select")
    builder.add_edge("evaluate_and_select", "fallback_or_accept")

    builder.add_conditional_edges(
        "fallback_or_accept",
        route_after_fallback,
        {
            "generate_icebreakers": "generate_icebreakers",
            "write_output": "write_output",
        },
    )

    builder.add_edge("write_output", END)

    checkpointer = MemorySaver()
    return builder.compile(checkpointer=checkpointer)


GRAPH = build_graph()
