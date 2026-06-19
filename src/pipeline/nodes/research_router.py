from langgraph.types import Send
from src.models.state import ProspectState


def research_router(state: ProspectState) -> list[Send]:
    return [
        Send("agent_company_website", dict(state)),
        Send("agent_company_news", dict(state)),
        Send("agent_person_websearch", dict(state)),
        Send("agent_linkedin", dict(state)),
    ]
