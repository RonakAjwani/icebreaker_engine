from src.models.state import ProspectState


def load_prospect(state: ProspectState) -> dict:
    if not state["first_name"] and not state["company"]:
        return {"processing_status": "failed", "error_log": ["missing_name_and_company"]}

    if not state["website"]:
        return {"error_log": ["missing_website"]}

    return {}
