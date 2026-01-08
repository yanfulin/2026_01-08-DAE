
from typing import Dict, Any, Tuple

def guardrail(metrics: Dict[str, Any], policy: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
    lat = metrics.get("latency_ms_p95")
    if lat is None: lat = 40.0

    jit = metrics.get("jitter_ms_p95")
    if jit is None: jit = 10.0

    loss = metrics.get("loss_pct_p95")
    if loss is None: loss = 0.5

    th_lat = policy.get("latency_ms_p95", 80)
    th_jit = policy.get("jitter_ms_p95", 25)
    th_loss = policy.get("loss_pct_p95", 2.0)

    violated = []
    if lat > th_lat: violated.append("LATENCY_P95")
    if jit > th_jit: violated.append("JITTER_P95")
    if loss > th_loss: violated.append("LOSS_P95")

    if violated:
        return True, {"violations": violated, "severity": "HIGH" if len(violated) >= 2 else "MED"}
    return False, {"violations": [], "severity": "OK"}
