
from typing import Dict, Any, Tuple

def _safe_float(val: Any, default: float) -> float:
    if val is None: return default
    try:
        return float(val)
    except (ValueError, TypeError):
        return default

def decouple(access: Dict[str, Any], wlan: Dict[str, Any]) -> Tuple[str, str]:
    rsrp = _safe_float(access.get("rsrp_dbm"), -90.0)
    sinr = _safe_float(access.get("sinr_db"), 10.0)
    rlf = _safe_float(access.get("rlf_rate"), 0.0)

    retry = _safe_float(wlan.get("retry_pct"), 10.0)
    steering = _safe_float(wlan.get("steering_rate"), 0.0)

    access_bad = (rsrp < -105) or (sinr < 3) or (rlf > 0.05)
    wlan_bad = (retry > 25.0) or (steering > 5.0)

    if access_bad and not wlan_bad:
        return "ACCESS", "ACCESS_LINK_UNSTABLE"
    if wlan_bad and not access_bad:
        return "WLAN", "WLAN_INTERFERENCE_OR_OSC"
    if access_bad and wlan_bad:
        return "COUPLED", "CROSS_DOMAIN_COUPLING"
    return "UNKNOWN", "INSUFFICIENT_SIGNAL"
