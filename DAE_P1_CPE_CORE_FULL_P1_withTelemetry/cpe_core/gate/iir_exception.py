
from typing import Dict, Any, Tuple

def check_iir(intent_type: str, source: str, security_ctx: Dict[str, Any]) -> Tuple[bool, str]:
    integrity = (security_ctx or {}).get("integrity", "OK")
    auth_level = (security_ctx or {}).get("auth_level", "TRUSTED")
    if integrity != "OK":
        return True, "SECURITY_INTEGRITY_VIOLATION"
    if auth_level == "UNTRUSTED":
        return True, "SECURITY_UNTRUSTED_SOURCE"
    if intent_type in ["FIRMWARE_FLASH", "FACTORY_RESET_LOOP"]:
        return True, "SECURITY_INTEGRITY_VIOLATION"
    return False, ""
