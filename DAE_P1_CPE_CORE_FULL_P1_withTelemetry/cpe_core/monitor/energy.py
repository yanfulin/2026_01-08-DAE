
from typing import Dict, Any

def energy_tag(power: Dict[str, Any], traffic: Dict[str, Any]) -> Dict[str, Any]:
    cpu = power.get("cpu_util_pct")
    if cpu is None: cpu = 20

    radio = power.get("radio_duty_pct")
    if radio is None: radio = 30

    tx = traffic.get("tx_mbps")
    if tx is None: tx = 5

    rx = traffic.get("rx_mbps")
    if rx is None: rx = 20

    high = (cpu > 70) or (radio > 70) or (tx+rx > 200)
    mode = "ECO" if not high else "PERF"
    basis = "estimated"
    return {"energy_mode": mode, "basis": basis, "cpu_util_pct": cpu, "radio_duty_pct": radio}
