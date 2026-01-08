
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import Any, Dict, List
import time, uuid, os

from .utils.policy import load_policy
from .evidence.store import EvidenceStore
from .bai.deny_counter import DenyCounter

from .schemas.models import IntentRequest, OBHRequest, LocatorStart, LocatorAnchor, VerifyRequest, GuardrailRequest, TelemetrySnapshot
from .gate.iir_exception import check_iir
from .gate.safety_gate import gate as safety_gate
from .monitor.decoupling import decouple
from .monitor.guardrail import guardrail as guardrail_eval
from .monitor.energy import energy_tag
from .verifier.installation import verify as install_verify
from .locator.session import LocatorSession
from .telemetry.sampler import TelemetrySampler

app = FastAPI(title="DAE P1 CPE Core Simulator (Full P1 + Telemetry)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATA_DIR = os.environ.get("DAE_DATA_DIR", os.path.join(os.path.dirname(__file__), "..", "data"))
DB_PATH = os.path.join(DATA_DIR, "dae_p1.db")
store = EvidenceStore(DB_PATH)
locator = LocatorSession()
sampler = TelemetrySampler()

@app.on_event("startup")
def _startup():
    print("DEBUG: Startup called")
    sampler.start()

def _policy(policy_path: str | None):
    return load_policy(policy_path)

def _make_evidence(kind: str, payload: Dict[str, Any]) -> str:
    ref = f"evi-{uuid.uuid4()}"
    store.put_evidence(ref, kind, payload)
    return ref

@app.get("/health")
def health():
    return {"status": "ok", "time": time.time()}

@app.get("/telemetry/latest")
def telemetry_latest():
    return sampler.latest()

@app.get("/telemetry/history")
def telemetry_history(sec: int = 60):
    return {"sec": sec, "items": sampler.history(sec)}

@app.post("/locator/session/start")
def locator_start(req: LocatorStart):
    out = locator.start(user_tag=req.user_tag)
    evidence_ref = _make_evidence("LOCATOR_SESSION_START", out)
    return {**out, "evidence_ref": evidence_ref}

@app.post("/locator/session/anchor")
def locator_anchor(req: LocatorAnchor):
    try:
        out = locator.anchor(req.locator_session_id, req.location_tag, req.score, req.note)
    except KeyError:
        raise HTTPException(status_code=404, detail="unknown locator_session_id")
    evidence_ref = _make_evidence("LOCATOR_ANCHOR", {**out, "note": req.note})
    return {**out, "evidence_ref": evidence_ref}

@app.post("/verify/installation")
def verify_installation(req: VerifyRequest):
    verdict, reasons = install_verify(req.snapshot.model_dump())
    payload = {"delivery_verdict": verdict, "reason_codes": reasons, "snapshot": req.snapshot.model_dump()}
    evidence_ref = _make_evidence("INSTALLATION_VERIFIER", payload)
    return {"delivery_verdict": verdict, "reason_codes": reasons, "evidence_ref": evidence_ref}

@app.post("/monitor/guardrail")
def monitor_guardrail(req: GuardrailRequest, policy_path: str | None = None):
    pol = _policy(policy_path)
    violated, details = guardrail_eval(req.sla, pol.get("guardrail_policy", {}))
    payload = {"guardrail_violated": violated, "details": details, "sla": req.sla, "policy_id": pol.get("policy_id")}
    evidence_ref = _make_evidence("SLA_GUARDRAIL", payload)
    return {"guardrail_violated": violated, "details": details, "policy_id": pol.get("policy_id"), "evidence_ref": evidence_ref}

@app.post("/monitor/decoupling")
def monitor_decoupling(snapshot: Dict[str, Any]):
    access = snapshot.get("access", {})
    wlan = snapshot.get("wlan", {})
    domain, reason = decouple(access, wlan)
    payload = {"domain_verdict": domain, "domain_reason": reason, "access": access, "wlan": wlan}
    evidence_ref = _make_evidence("DECOUPLING", payload)
    return {"domain_verdict": domain, "domain_reason": reason, "evidence_ref": evidence_ref}

@app.post("/monitor/esg")
def monitor_esg(snapshot: Dict[str, Any]):
    power = snapshot.get("power", {})
    traffic = snapshot.get("traffic", {})
    tag = energy_tag(power, traffic)
    payload = {"esg": tag}
    evidence_ref = _make_evidence("ESG_ENABLER", payload)
    return {**tag, "evidence_ref": evidence_ref}

def _snapshot_or_latest(req_snap: TelemetrySnapshot | None) -> TelemetrySnapshot:
    if req_snap is not None:
        return req_snap
    latest = sampler.latest() or {}
    # Map sampler to TelemetrySnapshot
    return TelemetrySnapshot(
        access=latest.get("access", {}) or {},
        wlan=latest.get("wlan", {}) or {},
        sla=latest.get("sla", {}) or {},
        power=latest.get("power", {}) or {},
        traffic=latest.get("traffic", {}) or {},
    )

@app.post("/intent/ingest")
def ingest_intent(req: IntentRequest):
    pol = _policy(req.policy_path)
    bai = DenyCounter(store, pol.get("bai_policy", {}))

    # (1) IIR exception check
    is_iir, iir_reason = check_iir(req.intent_type, req.source, req.security_ctx)
    if is_iir:
        attempt_id = str(uuid.uuid4())
        payload = {
            "attempt_id": attempt_id,
            "intent_type": req.intent_type,
            "source": req.source,
            "rejection_type": "IMMEDIATE_EXCEPTION",
            "exception_reason": iir_reason,
            "handled_by": "PLATFORM_IIR",
            "policy_id": None,
        }
        evidence_ref = _make_evidence("IIR_EXCEPTION", payload)
        store.record_attempt({
            "attempt_id": attempt_id,
            "intent_type": req.intent_type,
            "source": req.source,
            "verdict": "REJECTED",
            "reason_code": iir_reason,
            "policy_id": None,
            "evidence_ref": evidence_ref,
        })
        bai_out = bai.record(scope="IIR", bucket_id="security_exception_10m", deny_reason=iir_reason, attempt_id=attempt_id, evidence_ref=evidence_ref)
        return {**payload, "evidence_ref": evidence_ref, "bai": bai_out}

    snap = _snapshot_or_latest(req.snapshot)

    domain = "UNKNOWN"
    domain_reason = "N/A"
    domain, domain_reason = decouple(snap.access, snap.wlan)

    triggered_events: List[Dict[str, Any]] = []
    if snap.access.get("rlf_rate", 0.0) and snap.access.get("rlf_rate", 0.0) > 0.05:
        triggered_events.append({"event_type": "ACCESS_INSTABILITY"})
    if snap.wlan.get("retry_pct", 0.0) and snap.wlan.get("retry_pct", 0.0) > 25.0:
        triggered_events.append({"event_type": "WIFI_OSCILLATION"})
    # also use SLA risk as event
    if snap.sla.get("latency_ms_p95", 0) and snap.sla.get("latency_ms_p95", 0) > pol.get("guardrail_policy", {}).get("latency_ms_p95", 80):
        triggered_events.append({"event_type": "SLA_RISK"})

    verdict, reason_code, alternatives = safety_gate(req.intent_type, domain, triggered_events)

    attempt_id = str(uuid.uuid4())
    payload = {
        "attempt_id": attempt_id,
        "intent_type": req.intent_type,
        "source": req.source,
        "policy_id": pol.get("policy_id"),
        "domain_verdict": domain,
        "domain_reason": domain_reason,
        "triggered_events": triggered_events,
        "gate_verdict": verdict,
        "reason_code": reason_code,
        "alternatives": alternatives,
        "snapshot_used": snap.model_dump(),
    }
    evidence_ref = _make_evidence("INTENT_ADMISSION", payload)
    store.record_attempt({
        "attempt_id": attempt_id,
        "intent_type": req.intent_type,
        "source": req.source,
        "verdict": verdict,
        "reason_code": reason_code,
        "policy_id": pol.get("policy_id"),
        "evidence_ref": evidence_ref,
    })

    if verdict in ["DENY", "DEGRADE"]:
        bai_out = bai.record(scope="OBH", bucket_id="obh_safety_10m", deny_reason=reason_code, attempt_id=attempt_id, evidence_ref=evidence_ref)
    else:
        bai_out = {"counts": bai.snapshot().get("by_scope", {}).get("OBH", {}), "alerts": []}

    return {**payload, "evidence_ref": evidence_ref, "bai": bai_out}

@app.post("/obh/request")
def obh(req: OBHRequest, policy_path: str | None = None):
    ir = IntentRequest(
        intent_type=req.action_hint,
        source=req.source,
        reason=req.issue_tag,
        security_ctx=req.security_ctx,
        snapshot=req.snapshot,  # optional; if None, core uses latest telemetry
        policy_path=policy_path,
    )
    out = ingest_intent(ir)
    out["obh_card"] = {
        "title": "One-Button Helper Result",
        "user_message": "Action permitted" if out.get("gate_verdict") == "PERMIT" else "Action blocked for safety",
        "next_best": out.get("alternatives", [])
    }
    return out

@app.get("/bai/counters")
def bai_counters(policy_path: str | None = None):
    pol = _policy(policy_path)
    bai = DenyCounter(store, pol.get("bai_policy", {}))
    return {"policy_id": pol.get("policy_id"), "counters": bai.snapshot()}
