
import os, time, platform, subprocess, re, threading
from dataclasses import dataclass, asdict
from typing import Dict, Any, List, Optional

import psutil

def _run(cmd: List[str]) -> str:
    try:
        # TIMEOUT INCREASED to 10s because ping -n 5 takes ~5s
        # Get raw bytes to handle encoding manually
        # check_output raises CalledProcessError if return code != 0
        out_bytes = b""
        try:
            out_bytes = subprocess.check_output(cmd, stderr=subprocess.STDOUT, timeout=10)
        except subprocess.CalledProcessError as e:
            # Command failed (e.g. ping 100% loss), but we might still have output
            out_bytes = e.output
        
        if not out_bytes:
            return ""

        # Try UTF-8 first (seems common on this system for netsh even if locale is cp950)
        try:
            return out_bytes.decode('utf-8')
        except UnicodeDecodeError:
            pass
            
        # Try CP950 (Traditional Chinese)
        try:
            return out_bytes.decode('cp950')
        except UnicodeDecodeError:
            pass
            
        # Fallback to system default (mbcs on Windows) or ignore errors
        if os.name == 'nt':
            return out_bytes.decode('mbcs', errors='ignore')
        else:
            return out_bytes.decode('utf-8', errors='ignore')

    except Exception:
        return ""


def _detect_iface() -> Optional[str]:
    # Best-effort: choose first wireless-like interface
    stats = psutil.net_if_stats()
    for name in stats.keys():
        if not isinstance(name, str): continue
        low = name.lower()
        if "wlan" in low or "wi-fi" in low or "wifi" in low or "wl" == low[:2]:
            return name
    # fallback first interface
    names = list(stats.keys())
    return names[0] if names else None

def _wifi_metrics_linux(iface: str) -> Dict[str, Any]:
    out = _run(["/sbin/iw", "dev", iface, "link"]) or _run(["iw", "dev", iface, "link"])
    rssi = None
    txrate = None
    # signal: -55 dBm
    m = re.search(r"signal:\s*(-?\d+)\s*dBm", out)
    if m: rssi = int(m.group(1))
    m = re.search(r"tx bitrate:\s*([0-9\.]+)\s*MBit/s", out)
    if m: txrate = float(m.group(1))
    return {"rssi_dbm": rssi, "tx_rate_mbps": txrate}


def _wifi_metrics_windows() -> Dict[str, Any]:
    # Force localized encoding if possible, but netsh usually follows system locale
    out = _run(["netsh", "wlan", "show", "interfaces"])
    rssi = None
    rx_rate = None
    tx_rate = None

    # Log the output for debugging (optional, can be removed)
    # print(f"DEBUG: netsh output:\n{out}")

    # 1. Rssi
    # Native: "Rssi : -58"
    m = re.search(r"Rssi\s*[:：]\s*(-?\d+)", out, re.IGNORECASE)
    if m:
        rssi = int(m.group(1))
    else:
        # Fallback to Signal %
        # Match "Signal : 80%" or "訊號 : 80%"
        m = re.search(r"(?:Signal|訊號)\s*[:：]\s*(\d+)%", out)
        if m:
            pct = int(m.group(1))
            rssi = int((pct/2) - 100)

    # 2. Rx Rate
    # Match "Receive rate (Mbps) : 100" or "接收速率 (Mbps) : 100"
    m = re.search(r"(?:Receive rate|接收速率).*?[:：]\s*([0-9\.]+)", out)
    if m: rx_rate = float(m.group(1))

    # 3. Tx Rate
    # Match "Transmit rate (Mbps) : 100" or "傳輸速率 (Mbps) : 100"
    m = re.search(r"(?:Transmit rate|傳輸速率).*?[:：]\s*([0-9\.]+)", out)
    if m: tx_rate = float(m.group(1))

    return {"rssi_dbm": rssi, "rx_rate_mbps": rx_rate, "tx_rate_mbps": tx_rate}

def _wifi_metrics_macos() -> Dict[str, Any]:
    out = _run(["/System/Library/PrivateFrameworks/Apple80211.framework/Versions/Current/Resources/airport", "-I"])
    rssi = None
    rate = None
    m = re.search(r"agrCtlRSSI:\s*(-?\d+)", out)
    if m: rssi = int(m.group(1))
    m = re.search(r"lastTxRate:\s*(\d+)", out)
    if m: rate = float(m.group(1))
    return {"rssi_dbm": rssi, "tx_rate_mbps": rate}

def _ping_stats(target: str, count: int = 5) -> Dict[str, Any]:
    sys = platform.system().lower()
    if "windows" in sys:
        out = _run(["ping", "-n", str(count), target])
        # Support "time=..." and Chinese "時間=..."
        times = [float(x) for x in re.findall(r"(?:time|時間)[=<]\s*(\d+)ms", out)]
    else:
        out = _run(["ping", "-c", str(count), "-i", "0.2", target])
        times = [float(x) for x in re.findall(r"time=([0-9\.]+)\s*ms", out)]

    if not times:
        # If output was empty, then maybe command failed to run
        if not out:
             return {"latency_ms_p50": None, "latency_ms_p95": None, "jitter_ms_p95": None, "loss_pct_p95": None}
        # Output exists but no times -> 100% loss
        return {"latency_ms_p50": None, "latency_ms_p95": None, "jitter_ms_p95": None, "loss_pct_p95": 100.0}

    times_sorted = sorted(times)
    p50 = times_sorted[int(0.5*(len(times_sorted)-1))]
    p95 = times_sorted[int(0.95*(len(times_sorted)-1))]
    # jitter as p95 of abs diffs
    diffs = [abs(times[i]-times[i-1]) for i in range(1,len(times))] or [0.0]
    diffs_sorted = sorted(diffs)
    j95 = diffs_sorted[int(0.95*(len(diffs_sorted)-1))]
    # loss estimation from count vs responses
    # If we received more than count (duplicates?), clamp to 0 loss
    loss = max(0.0, 100.0*(count-len(times))/count)
    return {"latency_ms_p50": p50, "latency_ms_p95": p95, "jitter_ms_p95": j95, "loss_pct_p95": loss}

class TelemetrySampler:
    def __init__(self):
        self.iface = os.environ.get("DAE_WIFI_IFACE") or _detect_iface()
        self.target = os.environ.get("DAE_PING_TARGET","1.1.1.1")
        self.interval = float(os.environ.get("DAE_SAMPLE_INTERVAL_SEC","2"))
        self.history_sec = int(os.environ.get("DAE_HISTORY_SEC","300"))
        self._lock = threading.Lock()
        self._latest = {}
        self._history: list[dict] = []
        self._stop = False
        self._t = threading.Thread(target=self._loop, daemon=True)

    def start(self):
        self._t.start()

    def stop(self):
        self._stop = True

    def latest(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self._latest)

    def history(self, sec: int) -> list[dict]:
        cutoff = time.time() - sec
        with self._lock:
            return [h for h in self._history if h.get("ts",0) >= cutoff]

    def _loop(self):
        sys = platform.system().lower()
        while not self._stop:
            print("DEBUG: Loop start")
            try:
                ts = time.time()
                # wifi metrics
                wlan = {}
                if self.iface:
                    if "linux" in sys:
                        wlan = _wifi_metrics_linux(self.iface)
                    elif "windows" in sys:
                        wlan = _wifi_metrics_windows()
                    elif "darwin" in sys:
                        wlan = _wifi_metrics_macos()
                # net io (traffic Mbps)
                tx_mbps = rx_mbps = None
                try:
                    io1 = psutil.net_io_counters(pernic=True).get(self.iface) if self.iface else None
                    time.sleep(0.2)
                    io2 = psutil.net_io_counters(pernic=True).get(self.iface) if self.iface else None
                    if io1 and io2:
                        dt = 0.2
                        tx_mbps = (io2.bytes_sent-io1.bytes_sent)*8/1e6/dt
                        rx_mbps = (io2.bytes_recv-io1.bytes_recv)*8/1e6/dt
                except Exception:
                    pass
                # ping SLA
                sla = _ping_stats(self.target, count=5)
                # cpu as proxy for power
                cpu = psutil.cpu_percent(interval=None)
                print(f"DEBUG: Snapshot created ts={ts}")
                snap = {
                    "ts": ts,
                    "iface": self.iface,
                    "access": {"rsrp_dbm": None, "sinr_db": None, "rlf_rate": None},  # placeholder unless modem is attached
                    "wlan": {"retry_pct": None, "steering_rate": None, **wlan},
                    "sla": sla,
                    "traffic": {"tx_mbps": tx_mbps, "rx_mbps": rx_mbps},
                    "power": {"cpu_util_pct": cpu, "radio_duty_pct": None},
                }
                with self._lock:
                    self._latest = snap
                    self._history.append(snap)
                    # trim history
                    cutoff = ts - self.history_sec
                    self._history = [h for h in self._history if h["ts"] >= cutoff]
                time.sleep(self.interval)
            except Exception as e:
                import traceback
                traceback.print_exc()
                print(f"Sampler Loop Error: {e}")
                time.sleep(5)
