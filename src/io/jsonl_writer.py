import json
import os
from src.models.state import ProspectState

class JsonlWriter:
    def __init__(self, filepath: str):
        self.filepath = filepath
        directory = os.path.dirname(filepath)
        if directory:
            os.makedirs(directory, exist_ok=True)

    def write(self, state: ProspectState) -> None:
        serialized = {}
        for k, v in state.items():
            if isinstance(v, list):
                serialized[k] = [dict(item) if isinstance(item, dict) else item for item in v]
            elif isinstance(v, dict):
                serialized[k] = dict(v)
            else:
                serialized[k] = v
        
        with open(self.filepath, "a", encoding="utf-8") as f:
            f.write(json.dumps(serialized, ensure_ascii=False) + "\n")

    def read_completed_row_indices(self) -> set[int]:
        if not os.path.exists(self.filepath):
            return set()
        
        completed = set()
        with open(self.filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    status = data.get("processing_status")
                    if status in ("complete", "partial"):
                        idx = data.get("row_index")
                        if idx is not None:
                            completed.add(int(idx))
                except (json.JSONDecodeError, ValueError):
                    continue
        return completed
