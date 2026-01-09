
import React, { useEffect, useState } from 'react';
import { Text, View, Button, ScrollView } from 'react-native';

// IMPORTANT: replace with your PC IP when testing on phone
const BASE_URL = "http://172.18.121.190:8000";

export default function App() {
  const [tele, setTele] = useState(null);
  const [log, setLog] = useState("");

  const fetchTelemetry = async () => {
    try {
      const r = await fetch(BASE_URL + "/telemetry/latest");
      const j = await r.json();
      setTele(j);
    } catch (e) {
      console.error("Fetch telemetry error:", e);
    }
  };

  useEffect(() => {
    fetchTelemetry();
    const t = setInterval(fetchTelemetry, 2000);
    return () => clearInterval(t);
  }, []);

  const call = async (path, body) => {
    const res = await fetch(BASE_URL + path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {})
    });
    const json = await res.json();
    setLog(JSON.stringify(json, null, 2));
    return json;
  };

  const snapFromTele = () => {
    if (!tele) return null;
    return {
      access: tele.access || {},
      wlan: tele.wlan || {},
      sla: tele.sla || {},
      power: tele.power || {},
      traffic: tele.traffic || {}
    };
  };

  return (
    <ScrollView style={{ padding: 24 }}>
      <Text style={{ fontSize: 22, fontWeight: "bold" }}>DAE P1 – Live Telemetry Demo App</Text>

      <View style={{ marginTop: 12, padding: 12, borderWidth: 1, borderRadius: 8 }}>
        <Text style={{ fontWeight: "bold" }}>Live Counters (from PC)</Text>
        <Text>iface: {tele?.iface || "-"}</Text>
        <Text>RSSI(dBm): {tele?.wlan?.rssi_dbm ?? "-"}</Text>
        <Text>TxRate(Mbps): {tele?.wlan?.tx_rate_mbps ?? "-"}</Text>
        <Text>RxRate(Mbps): {tele?.wlan?.rx_rate_mbps ?? "-"}</Text>
        <Text>RTT p95(ms): {tele?.sla?.latency_ms_p95 ?? "-"}</Text>
        <Text>Jitter p95(ms): {tele?.sla?.jitter_ms_p95 ?? "-"}</Text>
        <Text>Loss(%): {tele?.sla?.loss_pct_p95 ?? "-"}</Text>
        <Text>Traffic Tx/Rx(Mbps): {tele?.traffic?.tx_mbps?.toFixed?.(1) ?? "-"} / {tele?.traffic?.rx_mbps?.toFixed?.(1) ?? "-"}</Text>
      </View>

      <View style={{ height: 10 }} />

      <Button title="OBH (use latest telemetry) – Aggressive Wi-Fi Tune" onPress={() =>
        call("/obh/request", {
          issue_tag: "WFH_SLOW",
          action_hint: "AGGRESSIVE_WIFI_TUNE",
          snapshot: null
        })
      } />

      <View style={{ height: 10 }} />

      <Button title="Decoupling (use latest telemetry)" onPress={() =>
        call("/monitor/decoupling", snapFromTele() || {})
      } />

      <View style={{ height: 10 }} />

      <Button title="Guardrail Check (use latest telemetry)" onPress={() => {
        const sla = tele?.sla || { latency_ms_p95: 0, jitter_ms_p95: 0, loss_pct_p95: 0 };
        return call("/monitor/guardrail", { sla });
      }} />

      <View style={{ height: 10 }} />

      <Button title="ESG Tag (use latest telemetry)" onPress={() =>
        call("/monitor/esg", snapFromTele() || {})
      } />

      <View style={{ height: 10 }} />

      <Button title="BAI Counters" onPress={() =>
        fetch(BASE_URL + "/bai/counters").then(r => r.json()).then(j => setLog(JSON.stringify(j, null, 2)))
      } />

      <Text style={{ marginTop: 16, fontFamily: "monospace" }}>{log}</Text>
    </ScrollView>
  );
}
