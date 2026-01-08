
import os, yaml
from typing import Any, Dict

DEFAULT_POLICY_PATH = os.path.join(os.path.dirname(__file__), "..", "policy", "policy_stub.yaml")

def load_policy(path: str | None = None) -> Dict[str, Any]:
    p = path or DEFAULT_POLICY_PATH
    with open(p, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)
