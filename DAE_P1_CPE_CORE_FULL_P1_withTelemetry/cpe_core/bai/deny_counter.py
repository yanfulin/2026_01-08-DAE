
import time
from typing import Any, Dict
from ..evidence.store import EvidenceStore

class DenyCounter:
    def __init__(self, store: EvidenceStore, bai_policy: Dict[str, Any]):
        self.store = store
        self.buckets = bai_policy.get("buckets", [])

    def _count_bucket(self, bucket_id: str, scope: str, window_sec: int) -> int:
        since = time.time() - window_sec
        events = self.store.list_denies_since(since_ts=since, scope=scope)
        return sum(1 for e in events if e["bucket_id"] == bucket_id)

    def record(self, scope: str, bucket_id: str, deny_reason: str, attempt_id: str | None, evidence_ref: str | None) -> Dict[str, Any]:
        self.store.add_deny_event(scope=scope, bucket_id=bucket_id, deny_reason=deny_reason, attempt_id=attempt_id, evidence_ref=evidence_ref)
        out = {"scope": scope, "bucket_id": bucket_id, "deny_reason": deny_reason, "counts": {}, "alerts": []}
        for b in self.buckets:
            if b.get("scope") != scope:
                continue
            bid = b["bucket_id"]
            cnt = self._count_bucket(bid, scope, int(b["window_sec"]))
            out["counts"][bid] = cnt
            if cnt >= int(b["max_denies"]):
                out["alerts"].append({"bucket_id": bid, "count": cnt, "on_exceed": b.get("on_exceed", [])})
        return out

    def snapshot(self) -> Dict[str, Any]:
        snap = {"by_scope": {}}
        for b in self.buckets:
            scope = b["scope"]
            bid = b["bucket_id"]
            cnt = self._count_bucket(bid, scope, int(b["window_sec"]))
            snap.setdefault("by_scope", {}).setdefault(scope, {})[bid] = cnt
        return snap
