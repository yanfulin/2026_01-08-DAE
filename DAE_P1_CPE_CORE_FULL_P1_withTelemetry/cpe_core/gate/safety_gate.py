
from typing import Dict, Any, List, Tuple

HIGH_RISK_ACTIONS = {
    "OTA_UPDATE": ("WIFI_INCIDENT_GUARD_BLOCK", ["GUIDED_RELOCATION", "COOLDOWN_10MIN"]),
    "AGGRESSIVE_WIFI_TUNE": ("WIFI_INCIDENT_GUARD_BLOCK", ["SAFE_PROFILE", "COOLDOWN_5MIN"]),
    "CHANNEL_HOP_LOOP": ("WIFI_INCIDENT_GUARD_BLOCK", ["COOLDOWN_10MIN"]),
}

def gate(intent_type: str, domain_verdict: str, triggered_events: List[Dict[str, Any]]) -> Tuple[str, str, List[str]]:
    has_wifi_osc = any(e.get("event_type") == "WIFI_OSCILLATION" for e in (triggered_events or []))
    if intent_type in HIGH_RISK_ACTIONS and (domain_verdict in ["WLAN","COUPLED"] or has_wifi_osc):
        reason, alts = HIGH_RISK_ACTIONS[intent_type]
        return "DENY", reason, alts
    has_access_instab = any(e.get("event_type") == "ACCESS_INSTABILITY" for e in (triggered_events or []))
    if has_access_instab and intent_type in ["AGGRESSIVE_WIFI_TUNE","OTA_UPDATE"]:
        return "DEGRADE", "ACCESS_UNSTABLE_ENV", ["FALLBACK_SUB6", "GUIDED_RELOCATION"]
    return "PERMIT", "SAFE", []
