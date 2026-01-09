readme
# DAE P1 CPE Core (PC Simulator) — Full P1 + Real Telemetry Sampler

This build adds a **Telemetry Sampler** that collects real counters from the PC's Wi-Fi interface (best-effort),
and WAN/SLA probes (ping RTT/jitter/loss). The App can poll `/telemetry/latest` to display live status.

## Quick start
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn cpe_core.main:app --reload --host 0.0.0.0 --port 8000
```

Open docs:
- http://localhost:8000/docs
- http://localhost:8000/telemetry/latest

## Configure (optional)
Set environment variables before starting:
- `DAE_WIFI_IFACE` (default: auto-detect; Windows/macOS fallback; Linux recommended)
- `DAE_PING_TARGET` (default: 1.1.1.1)
- `DAE_SAMPLE_INTERVAL_SEC` (default: 2)

## Notes
- Linux gives the richest Wi-Fi counters (iw/iwconfig). Windows/macOS are best-effort.
- Cellular RSRP/SINR is not available on a normal PC unless you add a 5G modem and parse AT/QMI/MBIM.
