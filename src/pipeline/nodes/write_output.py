from src.models.state import ProspectState
from src.io.jsonl_writer import JsonlWriter

jsonl_writer = JsonlWriter("logs/run.jsonl")


def write_output(state: ProspectState) -> dict:
    jsonl_writer.write(state)
    return {}
