
import sys
import os
import psutil
import re
import subprocess
import time

# Mock env if needed
os.environ["DAE_SAMPLE_INTERVAL_SEC"] = "1"

# Copy helper functions
def _run(cmd):
    try:
        out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, text=True, timeout=10)
        return out
    except Exception as e:
        print(f"Run error {cmd}: {e}")
        return ""

def _detect_iface():
    print("Detecting iface...")
    stats = psutil.net_if_stats()
    print(f"Net if stats keys: {list(stats.keys())}")
    for name in stats.keys():
        low = name.lower()
        if "wlan" in low or "wi-fi" in low or "wifi" in low or "wl" == low[:2]:
            return name
    names = list(stats.keys())
    return names[0] if names else None

def _wifi_metrics_windows(iface):
    print(f"Metrics Windows for {iface}")
    out = _run(["netsh", "wlan", "show", "interfaces"])
    # print(f"Netsh out: {out[:100]}...") # truncate
    m = re.search(r"Signal\s*:\s*(\d+)%", out)
    print(f"Signal match: {m}")
    m = re.search(r"Receive rate \(Mbps\)\s*:\s*([0-9\.]+)", out)
    print(f"Rate match: {m}")

def test():
    try:
        iface = _detect_iface()
        print(f"Iface: {iface}")
        if iface:
            _wifi_metrics_windows(iface)
        
        # Test ping
        print("Testing ping...")
        out = _run(["ping", "-n", "1", "1.1.1.1"])
        print(f"Ping out len: {len(out)}")
        re.findall(r"time[=<]\s*(\d+)ms", out)
        print("Ping regex done")

    except Exception:
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test()
