
from typing import Dict, Any, Tuple, List

def verify(snapshot: Dict[str, Any]) -> Tuple[str, List[str]]:
    retry = snapshot.get("wlan", {}).get("retry_pct", 10)
    rtt = snapshot.get("sla", {}).get("latency_ms_p95", 40)
    rlf = snapshot.get("access", {}).get("rlf_rate", 0.01)

    reasons = []
    if retry > 25: reasons.append("WLAN_HIGH_RETRY")
    if rtt > 80: reasons.append("SLA_LATENCY_RISK")
    if rlf > 0.05: reasons.append("ACCESS_RLF_RISK")

    if len(reasons) == 0:
        return "READY", []
    if len(reasons) == 1:
        return "RISKY", reasons
    return "NOT_READY", reasons
