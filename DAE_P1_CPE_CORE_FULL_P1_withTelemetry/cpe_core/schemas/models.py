
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any

class TelemetrySnapshot(BaseModel):
    access: Dict[str, Any] = Field(default_factory=dict)
    wlan: Dict[str, Any] = Field(default_factory=dict)
    sla: Dict[str, Any] = Field(default_factory=dict)
    power: Dict[str, Any] = Field(default_factory=dict)
    traffic: Dict[str, Any] = Field(default_factory=dict)

class IntentRequest(BaseModel):
    intent_type: str
    source: str = "APP"
    reason: str = ""
    security_ctx: Dict[str, Any] = Field(default_factory=dict)
    snapshot: Optional[TelemetrySnapshot] = None
    policy_path: Optional[str] = None

class OBHRequest(BaseModel):
    issue_tag: str = "GENERIC"
    action_hint: str = "AGGRESSIVE_WIFI_TUNE"
    source: str = "APP"
    security_ctx: Dict[str, Any] = Field(default_factory=dict)
    snapshot: Optional[TelemetrySnapshot] = None

class LocatorStart(BaseModel):
    user_tag: Optional[str] = None

class LocatorAnchor(BaseModel):
    locator_session_id: str
    location_tag: str
    score: float
    note: str = ""

class VerifyRequest(BaseModel):
    snapshot: TelemetrySnapshot

class GuardrailRequest(BaseModel):
    sla: Dict[str, Any]
