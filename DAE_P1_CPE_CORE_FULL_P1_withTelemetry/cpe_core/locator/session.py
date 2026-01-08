
from typing import Dict, Any
import time, uuid

class LocatorSession:
    def __init__(self):
        self.sessions: Dict[str, Dict[str, Any]] = {}

    def start(self, user_tag: str | None = None) -> Dict[str, Any]:
        sid = f"loc-{uuid.uuid4()}"
        self.sessions[sid] = {"started_at": time.time(), "user_tag": user_tag, "anchors": []}
        return {"locator_session_id": sid}

    def anchor(self, sid: str, location_tag: str, score: float, note: str = "") -> Dict[str, Any]:
        if sid not in self.sessions:
            raise KeyError("unknown locator_session_id")
        self.sessions[sid]["anchors"].append({"location_tag": location_tag, "score": score, "note": note, "ts": time.time()})
        best = max(self.sessions[sid]["anchors"], key=lambda x: x["score"])
        return {"locator_session_id": sid, "selected_location_tag": best["location_tag"], "best_score": best["score"]}
