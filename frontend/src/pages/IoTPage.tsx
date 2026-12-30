import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Download,
  KeyRound,
  Plus,
  Power,
  RefreshCw,
  SlidersHorizontal,
  Wifi,
  WifiOff,
} from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceArea,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Badge, LoadingSpinner, Modal, SectionHeader } from "../components/ui";
import { apiRequest, buildUnitQuery, downloadFile, fmtDateTime, fmtNum } from "../lib/api";
import { ProductionUnit, ROLE_CAN_ACK_ALERTS, ROLE_CAN_MANAGE_IOT, User } from "../types";

export function IoTPage({
  unitId,
  user,
  units,
  notify,
}: {
  unitId: number | null;
  user: User;
  units: ProductionUnit[];
  notify: (msg: string, type?: "success" | "error") => void;
}) {
  const [subTab, setSubTab] = useState<"live" | "thresholds" | "alerts" | "devices">("live");
  const [sensors, setSensors] = useState<any[]>([]);
  const [selectedSensorId, setSelectedSensorId] = useState<number | null>(null);
  const [rangeKey, setRangeKey] = useState<"1h" | "24h" | "7d" | "30d" | "custom">("24h");
  const [customStart, setCustomStart] = useState("");
  const [customEnd, setCustomEnd] = useState("");
  const [readingsData, setReadingsData] = useState<any>(null);
  const [thresholds, setThresholds] = useState<any[]>([]);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const [newDeviceOpen, setNewDeviceOpen] = useState(false);
  const [createdKey, setCreatedKey] = useState<{ uid: string; key: string } | null>(null);
  const [deviceForm, setDeviceForm] = useState({
    device_uid: "",
    name: "",
    unit_id: units[0]?.id || 1,
    has_co2: false,
    has_substrate_probe: true,
    location_label: "Growing Room A",
  });

  const [editThreshold, setEditThreshold] = useState<any>(null);
  const [simSensorId, setSimSensorId] = useState<number | null>(null);
  const [simBusy, setSimBusy] = useState(false);

  const canManage = ROLE_CAN_MANAGE_IOT.has(user.role);
  const canAck = ROLE_CAN_ACK_ALERTS.has(user.role);

  async function loadAll() {
    setLoading(true);
    try {
      const q = buildUnitQuery(unitId);
      const [sRes, tRes, aRes] = await Promise.all([
        apiRequest<any[]>(`/api/v1/sensors${q}`),
        apiRequest<any[]>(`/api/v1/thresholds${q}`),
        apiRequest<any[]>(`/api/v1/alerts${q}`),
      ]);
      setSensors(sRes);
      setThresholds(tRes);
      setAlerts(aRes);
      if (sRes.length > 0 && !simSensorId) setSimSensorId(sRes[0].id);
      if (selectedSensorId && !sRes.some((s) => s.id === selectedSensorId)) {
        setSelectedSensorId(null);
      }
    } catch (e: any) {
      notify(e.message, "error");
    } finally {
      setLoading(false);
    }
  }

  async function loadReadings() {
    const params = new URLSearchParams();
    params.set("range", rangeKey);
    if (unitId) params.set("unit_id", String(unitId));
    if (selectedSensorId) params.set("sensor_id", String(selectedSensorId));
    if (rangeKey === "custom" && customStart) params.set("start", new Date(customStart).toISOString());
    if (rangeKey === "custom" && customEnd) params.set("end", new Date(customEnd).toISOString());
    try {
      const res = await apiRequest(`/api/v1/readings?${params.toString()}`);
      setReadingsData(res);
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  useEffect(() => {
    loadAll();
  }, [unitId]);

  useEffect(() => {
    if (rangeKey !== "custom" || customStart) loadReadings();
  }, [unitId, selectedSensorId, rangeKey, customStart, customEnd]);

  const fruitingThresh = thresholds.find(
    (t) => t.strain_name === "Pleurotus ostreatus" && t.production_stage === "fruiting"
  );

  async function handleSimulate(opts: { anomaly?: boolean; offlineCount?: number }) {
    if (!simSensorId) return;
    setSimBusy(true);
    try {
      const res = await apiRequest("/api/v1/sensors/simulate", {
        method: "POST",
        body: JSON.stringify({
          sensor_id: simSensorId,
          trigger_anomaly: Boolean(opts.anomaly),
          offline_buffer_count: opts.offlineCount || 0,
        }),
      });
      notify(
        `Ingested ${res.ingested_count} reading(s) from ${res.device_uid}` +
          (res.alerts_triggered ? ` · ${res.alerts_triggered} alert(s) triggered` : "")
      );
      await Promise.all([loadAll(), loadReadings()]);
    } catch (e: any) {
      notify(e.message, "error");
    } finally {
      setSimBusy(false);
    }
  }

  async function handleCreateDevice(e: React.FormEvent) {
    e.preventDefault();
    try {
      const res = await apiRequest("/api/v1/sensors", {
        method: "POST",
        body: JSON.stringify({ ...deviceForm, unit_id: Number(deviceForm.unit_id) }),
      });
      setCreatedKey({ uid: res.device_uid, key: res.api_key });
      setNewDeviceOpen(false);
      setDeviceForm({ device_uid: "", name: "", unit_id: units[0]?.id || 1, has_co2: false, has_substrate_probe: true, location_label: "Growing Room A" });
      notify(`Registered ${res.device_uid}. Copy the API key shown!`);
      loadAll();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  async function toggleDevice(s: any) {
    try {
      await apiRequest(`/api/v1/sensors/${s.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !s.is_active }),
      });
      notify(`${s.device_uid} ${s.is_active ? "deactivated" : "reactivated"}.`);
      loadAll();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  async function rotateKey(s: any) {
    try {
      const res = await apiRequest(`/api/v1/sensors/${s.id}/rotate-key`, { method: "POST" });
      setCreatedKey({ uid: res.device_uid, key: res.api_key });
      notify(`API key rotated for ${res.device_uid}.`);
      loadAll();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  async function saveThreshold(e: React.FormEvent) {
    e.preventDefault();
    if (!editThreshold) return;
    try {
      await apiRequest(`/api/v1/thresholds/${editThreshold.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          temp_min: Number(editThreshold.temp_min),
          temp_max: Number(editThreshold.temp_max),
          humidity_min: Number(editThreshold.humidity_min),
          humidity_max: Number(editThreshold.humidity_max),
          co2_max: editThreshold.co2_max ? Number(editThreshold.co2_max) : null,
          recommended_action: editThreshold.recommended_action,
        }),
      });
      setEditThreshold(null);
      notify("Stage threshold updated and audited.");
      loadAll();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  async function alertAction(id: number, action: "acknowledge" | "resolve") {
    try {
      await apiRequest(`/api/v1/alerts/${id}/${action}`, {
        method: "POST",
        body: JSON.stringify({ note: `${action === "resolve" ? "Resolved" : "Acknowledged"} via web dashboard by ${user.full_name}` }),
      });
      notify(`Alert ${action}d.`);
      loadAll();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  const chartData = (readingsData?.readings || []).map((r: any) => ({
    ...r,
    label: new Date(r.recorded_at).toLocaleString("en-GB", {
      month: rangeKey === "1h" || rangeKey === "24h" ? undefined : "short",
      day: rangeKey === "1h" || rangeKey === "24h" ? undefined : "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    }),
  }));

  if (loading && sensors.length === 0) return <LoadingSpinner label="Loading IoT sensors and readings..." />;

  return (
    <div className="space-y-5">
      <SectionHeader
        title="IoT Environmental Monitoring"
        subtitle="ESP32 live telemetry, historical graphs, stage-specific thresholds, advisory alerts, and offline sync."
        actions={
          <div className="flex items-center gap-2">
            <button onClick={() => { loadAll(); loadReadings(); }} className="btn-secondary text-xs">
              <RefreshCw className="w-3.5 h-3.5" /> Refresh
            </button>
            <button
              onClick={() => downloadFile(`/api/v1/readings/export.csv?range=${rangeKey}${unitId ? `&unit_id=${unitId}` : ""}${selectedSensorId ? `&sensor_id=${selectedSensorId}` : ""}`, `sensor_readings_${rangeKey}.csv`)}
              className="btn-secondary text-xs"
            >
              <Download className="w-3.5 h-3.5" /> Export CSV
            </button>
          </div>
        }
      />

      {/* Sub-navigation */}
      <div className="flex flex-wrap gap-1.5 border-b border-stone-border pb-2.5">
        {[
          ["live", "Live & Historical Charts"],
          ["thresholds", "Stage Thresholds"],
          ["alerts", `Alerts Log (${alerts.filter((a) => a.status === "open").length} open)`],
          ["devices", "ESP32 Devices & Offline Sync"],
        ].map(([k, label]) => (
          <button
            key={k}
            onClick={() => setSubTab(k as any)}
            className={`px-3.5 py-1.5 rounded-xl text-xs font-medium transition ${
              subTab === k
                ? "bg-forest-700 text-white"
                : "bg-white border border-stone-border text-[#4A5550] hover:bg-[#F3F1EA]"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {subTab === "live" && (
        <div className="space-y-5">
          {/* Sensor cards */}
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
            {sensors.map((s) => (
              <div
                key={s.id}
                onClick={() => setSelectedSensorId(selectedSensorId === s.id ? null : s.id)}
                className={`card p-4 cursor-pointer transition ${
                  selectedSensorId === s.id ? "ring-2 ring-forest-600 border-forest-600" : "hover:border-[#CFCAC0]"
                }`}
              >
                <div className="flex items-start justify-between gap-2 mb-3">
                  <div>
                    <div className="flex items-center gap-2">
                      {s.is_online ? (
                        <Wifi className="w-4 h-4 text-forest-600" />
                      ) : (
                        <WifiOff className="w-4 h-4 text-amber-600" />
                      )}
                      <span className="text-sm font-semibold text-[#1C2421]">{s.name}</span>
                    </div>
                    <div className="text-[11px] text-[#6E7A74] mt-0.5 font-mono">
                      {s.device_uid} · {s.unit_name}
                    </div>
                  </div>
                  <Badge variant={!s.is_active ? "neutral" : s.is_online ? "forest" : "amber"}>
                    {!s.is_active ? "Inactive" : s.is_online ? "Online" : "Offline"}
                  </Badge>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-center">
                  <div className="rounded-xl bg-coffee-50/70 py-2">
                    <div className="text-[10px] text-coffee-700">Temp</div>
                    <div className="font-bold text-sm tabular-nums">{s.latest?.temperature_c != null ? `${fmtNum(s.latest.temperature_c)}°C` : "—"}</div>
                  </div>
                  <div className="rounded-xl bg-sky-50 py-2">
                    <div className="text-[10px] text-sky-700">RH</div>
                    <div className="font-bold text-sm tabular-nums">{s.latest?.humidity_pct != null ? `${fmtNum(s.latest.humidity_pct)}%` : "—"}</div>
                  </div>
                  <div className="rounded-xl bg-[#F4F2EC] py-2">
                    <div className="text-[10px] text-[#5C6661]">Sub. T</div>
                    <div className="font-bold text-sm tabular-nums">{s.latest?.substrate_temp_c != null ? `${fmtNum(s.latest.substrate_temp_c)}°C` : "N/A"}</div>
                  </div>
                  <div className="rounded-xl bg-forest-50/70 py-2">
                    <div className="text-[10px] text-forest-700">CO₂</div>
                    <div className="font-bold text-sm tabular-nums">{s.latest?.co2_ppm != null ? `${fmtNum(s.latest.co2_ppm, 0)}` : "Opt."}</div>
                  </div>
                </div>
                <div className="mt-2.5 flex items-center justify-between text-[10px] text-[#6E7A74]">
                  <span>Last seen: {s.minutes_since_seen != null ? `${s.minutes_since_seen}m ago` : "Never"}</span>
                  <span>{s.offline_synced_readings > 0 ? `${s.offline_synced_readings} offline-synced` : `${s.total_readings} readings`}</span>
                </div>
              </div>
            ))}
          </div>

          {/* Range selector & historical charts */}
          <div className="card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-display font-semibold">
                  Historical Readings {selectedSensorId ? `· ${sensors.find((s) => s.id === selectedSensorId)?.name}` : "· All Visible Sensors"}
                </h3>
                <p className="text-xs text-[#6E7A74]">
                  {readingsData?.count || 0} points · {readingsData?.summary?.offline_synced_count || 0} recovered from offline microSD buffer · {readingsData?.summary?.invalid_flagged_count || 0} flagged abnormal
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                {(["1h", "24h", "7d", "30d", "custom"] as const).map((r) => (
                  <button
                    key={r}
                    onClick={() => setRangeKey(r)}
                    className={`px-3 py-1 rounded-lg text-xs font-medium transition ${
                      rangeKey === r ? "bg-coffee-600 text-white" : "bg-[#F3F1EA] text-[#4A5550] hover:bg-[#E7E3D8]"
                    }`}
                  >
                    {r === "1h" ? "Last hour" : r === "24h" ? "24 hours" : r === "7d" ? "7 days" : r === "30d" ? "30 days" : "Custom"}
                  </button>
                ))}
              </div>
            </div>

            {rangeKey === "custom" && (
              <div className="flex flex-wrap gap-3 items-end bg-[#FAF9F5] p-3 rounded-xl border border-stone-border">
                <div>
                  <label className="label-text">Start Date/Time</label>
                  <input type="datetime-local" className="input-field py-1.5 text-xs" value={customStart} onChange={(e) => setCustomStart(e.target.value)} />
                </div>
                <div>
                  <label className="label-text">End Date/Time</label>
                  <input type="datetime-local" className="input-field py-1.5 text-xs" value={customEnd} onChange={(e) => setCustomEnd(e.target.value)} />
                </div>
                <button onClick={loadReadings} className="btn-primary text-xs py-1.5">Apply</button>
              </div>
            )}

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="rounded-xl bg-[#FAF9F5] border border-stone-border p-2.5">
                <div className="text-[#6E7A74]">Temp (Avg / Min–Max)</div>
                <div className="font-semibold tabular-nums mt-0.5">
                  {fmtNum(readingsData?.summary?.avg_temp_c)}°C ({fmtNum(readingsData?.summary?.min_temp_c)}–{fmtNum(readingsData?.summary?.max_temp_c)})
                </div>
              </div>
              <div className="rounded-xl bg-[#FAF9F5] border border-stone-border p-2.5">
                <div className="text-[#6E7A74]">RH (Avg / Min–Max)</div>
                <div className="font-semibold tabular-nums mt-0.5">
                  {fmtNum(readingsData?.summary?.avg_humidity_pct)}% ({fmtNum(readingsData?.summary?.min_humidity_pct)}–{fmtNum(readingsData?.summary?.max_humidity_pct)})
                </div>
              </div>
              <div className="rounded-xl bg-[#FAF9F5] border border-stone-border p-2.5">
                <div className="text-[#6E7A74]">Fruiting RH Band (Ref)</div>
                <div className="font-semibold tabular-nums mt-0.5 text-forest-700">
                  {fruitingThresh ? `${fruitingThresh.humidity_min}–${fruitingThresh.humidity_max}%` : "80–92%"}
                </div>
              </div>
              <div className="rounded-xl bg-[#FAF9F5] border border-stone-border p-2.5">
                <div className="text-[#6E7A74]">Fruiting Temp Band (Ref)</div>
                <div className="font-semibold tabular-nums mt-0.5 text-coffee-700">
                  {fruitingThresh ? `${fruitingThresh.temp_min}–${fruitingThresh.temp_max}°C` : "18–24°C"}
                </div>
              </div>
            </div>

            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#ECE9E0" />
                  <XAxis dataKey="label" tick={{ fontSize: 10, fill: "#5C6661" }} minTickGap={25} />
                  <YAxis yAxisId="t" domain={[12, 34]} tick={{ fontSize: 11, fill: "#8B5A2B" }} unit="°C" />
                  <YAxis yAxisId="h" orientation="right" domain={[50, 100]} tick={{ fontSize: 11, fill: "#2563EB" }} unit="%" />
                  {fruitingThresh && (
                    <ReferenceArea
                      yAxisId="h"
                      y1={fruitingThresh.humidity_min}
                      y2={fruitingThresh.humidity_max}
                      fill="#D7E8DE"
                      fillOpacity={0.3}
                    />
                  )}
                  <Tooltip contentStyle={{ borderRadius: 12, borderColor: "#E5E2D9", fontSize: 11 }} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Line yAxisId="t" type="monotone" dataKey="temperature_c" name="Room Temp (°C)" stroke="#8B5A2B" dot={false} strokeWidth={2} />
                  <Line yAxisId="t" type="monotone" dataKey="substrate_temp_c" name="Substrate Temp (°C)" stroke="#1F4E3D" dot={false} strokeDasharray="4 3" strokeWidth={1.8} />
                  <Line yAxisId="h" type="monotone" dataKey="humidity_pct" name="Humidity (%)" stroke="#2563EB" dot={false} strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {subTab === "thresholds" && (
        <div className="card overflow-hidden">
          <div className="px-5 py-4 border-b border-stone-border flex items-center justify-between">
            <div>
              <h3 className="text-sm font-display font-semibold flex items-center gap-2">
                <SlidersHorizontal className="w-4 h-4 text-forest-700" /> Stage-Specific Environmental Thresholds
              </h3>
              <p className="text-xs text-[#6E7A74] mt-0.5">
                Incubation, pinning, and fruiting require distinct temperature, RH, and CO₂ ranges per mushroom strain.
                System provides advisory alerts only (no automatic actuator control).
              </p>
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-[#FAF9F5] text-[#4A5550] uppercase tracking-wider text-[10px]">
                <tr>
                  <th className="px-4 py-3">Strain</th>
                  <th className="px-4 py-3">Stage</th>
                  <th className="px-4 py-3">Scope</th>
                  <th className="px-4 py-3">Temp (°C)</th>
                  <th className="px-4 py-3">RH (%)</th>
                  <th className="px-4 py-3">Max CO₂</th>
                  <th className="px-4 py-3">Recommended Advisory Action</th>
                  {canManage && <th className="px-4 py-3 text-right">Edit</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-border">
                {thresholds.map((t) => (
                  <tr key={t.id} className="hover:bg-[#FAF9F5]">
                    <td className="px-4 py-3 font-medium italic">{t.strain_name}</td>
                    <td className="px-4 py-3"><Badge variant="forest">{t.production_stage}</Badge></td>
                    <td className="px-4 py-3 text-[#5C6661]">{t.unit_name}</td>
                    <td className="px-4 py-3 tabular-nums font-medium">{t.temp_min}–{t.temp_max}°C</td>
                    <td className="px-4 py-3 tabular-nums font-medium text-sky-700">{t.humidity_min}–{t.humidity_max}%</td>
                    <td className="px-4 py-3 tabular-nums">{t.co2_max ? `≤ ${t.co2_max} ppm` : "—"}</td>
                    <td className="px-4 py-3 text-[#4A5550] max-w-xs">{t.recommended_action}</td>
                    {canManage && (
                      <td className="px-4 py-3 text-right">
                        <button onClick={() => setEditThreshold({ ...t })} className="btn-secondary text-[11px] py-1 px-2.5">
                          Configure
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {subTab === "alerts" && (
        <div className="card overflow-hidden">
          <div className="px-5 py-4 border-b border-stone-border">
            <h3 className="text-sm font-display font-semibold">Timestamped Advisory Alerts History</h3>
            <p className="text-xs text-[#6E7A74]">Out-of-range temperature, humidity, CO₂, abnormal readings, and offline device events.</p>
          </div>
          <div className="divide-y divide-stone-border">
            {alerts.length === 0 ? (
              <p className="p-8 text-center text-xs text-[#6E7A74]">No alerts recorded.</p>
            ) : (
              alerts.map((a) => (
                <div key={a.id} className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="space-y-1 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant={a.severity === "critical" ? "red" : "amber"}>{a.severity}</Badge>
                      <Badge variant={a.status === "open" ? "red" : a.status === "acknowledged" ? "blue" : "forest"}>
                        {a.status}
                      </Badge>
                      <span className="text-xs font-semibold">{a.unit_name}</span>
                      {a.sensor_name && <span className="text-xs text-[#6E7A74]">· {a.sensor_name}</span>}
                      <span className="text-[11px] text-[#6E7A74]">{fmtDateTime(a.created_at)}</span>
                    </div>
                    <p className="text-xs text-[#1C2421]">{a.message}</p>
                    <p className="text-[11px] text-forest-700">Protocol action: {a.recommended_action}</p>
                  </div>
                  {canAck && a.status !== "resolved" && (
                    <div className="flex items-center gap-2 shrink-0">
                      {a.status === "open" && (
                        <button onClick={() => alertAction(a.id, "acknowledge")} className="btn-secondary text-[11px] py-1 px-2.5">
                          Acknowledge
                        </button>
                      )}
                      <button onClick={() => alertAction(a.id, "resolve")} className="btn-primary text-[11px] py-1 px-2.5">
                        <CheckCircle2 className="w-3.5 h-3.5" /> Resolve
                      </button>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {subTab === "devices" && (
        <div className="space-y-5">
          {canManage && (
            <div className="card p-5 bg-forest-50/50 border-forest-200/80">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div>
                  <h3 className="text-sm font-display font-semibold text-forest-900 flex items-center gap-2">
                    <Cpu className="w-4 h-4" /> Live Demonstration: IoT Telemetry &amp; Offline microSD Sync
                  </h3>
                  <p className="text-xs text-forest-800/80 mt-0.5 max-w-2xl">
                    Simulate an ESP32 sending a live reading, triggering a stage-threshold anomaly alert, or flushing a
                    buffered batch of 6 offline readings saved to microSD during a Wi-Fi outage.
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <select
                    className="input-field py-1.5 text-xs w-52"
                    value={simSensorId || ""}
                    onChange={(e) => setSimSensorId(Number(e.target.value))}
                  >
                    {sensors.map((s) => (
                      <option key={s.id} value={s.id}>{s.device_uid} ({s.name})</option>
                    ))}
                  </select>
                  <button disabled={simBusy} onClick={() => handleSimulate({})} className="btn-primary text-xs py-1.5">
                    Send Normal Reading
                  </button>
                  <button disabled={simBusy} onClick={() => handleSimulate({ anomaly: true })} className="btn-coffee text-xs py-1.5">
                    <AlertTriangle className="w-3.5 h-3.5" /> Trigger Alert
                  </button>
                  <button disabled={simBusy} onClick={() => handleSimulate({ offlineCount: 6 })} className="btn-secondary text-xs py-1.5">
                    Simulate Offline Sync (6)
                  </button>
                </div>
              </div>
            </div>
          )}

          <div className="card overflow-hidden">
            <div className="px-5 py-4 border-b border-stone-border flex items-center justify-between">
              <div>
                <h3 className="text-sm font-display font-semibold">Registered ESP32 Sensor Fleet</h3>
                <p className="text-xs text-[#6E7A74]">POST /api/v1/ingest or /api/v1/ingest/batch with header X-Device-Key</p>
              </div>
              {canManage && (
                <button onClick={() => setNewDeviceOpen(true)} className="btn-primary text-xs">
                  <Plus className="w-3.5 h-3.5" /> Register ESP32 Device
                </button>
              )}
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-[#FAF9F5] text-[#4A5550] uppercase tracking-wider text-[10px]">
                  <tr>
                    <th className="px-4 py-3">Device UID</th>
                    <th className="px-4 py-3">Unit / Location</th>
                    <th className="px-4 py-3">Hardware Stack</th>
                    <th className="px-4 py-3">Key Prefix</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Offline Synced</th>
                    {canManage && <th className="px-4 py-3 text-right">Actions</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-stone-border">
                  {sensors.map((s) => (
                    <tr key={s.id} className="hover:bg-[#FAF9F5]">
                      <td className="px-4 py-3 font-mono font-semibold">{s.device_uid}</td>
                      <td className="px-4 py-3">
                        <div className="font-medium">{s.name}</div>
                        <div className="text-[11px] text-[#6E7A74]">{s.unit_name}</div>
                      </td>
                      <td className="px-4 py-3 text-[#4A5550]">{s.hardware_model}</td>
                      <td className="px-4 py-3 font-mono text-[#6E7A74]">{s.api_key_prefix}…</td>
                      <td className="px-4 py-3">
                        <Badge variant={!s.is_active ? "neutral" : s.is_online ? "forest" : "amber"}>
                          {!s.is_active ? "Deactivated" : s.is_online ? "Online" : "Offline"}
                        </Badge>
                      </td>
                      <td className="px-4 py-3 tabular-nums">{s.offline_synced_readings}</td>
                      {canManage && (
                        <td className="px-4 py-3 text-right space-x-1.5 whitespace-nowrap">
                          <button onClick={() => rotateKey(s)} className="btn-secondary text-[11px] py-1 px-2">
                            <KeyRound className="w-3 h-3" /> Rotate Key
                          </button>
                          <button onClick={() => toggleDevice(s)} className="btn-secondary text-[11px] py-1 px-2">
                            <Power className="w-3 h-3" /> {s.is_active ? "Deactivate" : "Activate"}
                          </button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* New Device Modal */}
      <Modal open={newDeviceOpen} onClose={() => setNewDeviceOpen(false)} title="Register New ESP32 Sensor Node">
        <form onSubmit={handleCreateDevice} className="space-y-3.5">
          <div>
            <label className="label-text">Device UID</label>
            <input className="input-field font-mono" placeholder="e.g. ESP32-DORE-02" required value={deviceForm.device_uid} onChange={(e) => setDeviceForm({ ...deviceForm, device_uid: e.target.value })} />
          </div>
          <div>
            <label className="label-text">Display Name</label>
            <input className="input-field" placeholder="e.g. Dore Bafano – Incubation Room" required value={deviceForm.name} onChange={(e) => setDeviceForm({ ...deviceForm, name: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label-text">Production Unit</label>
              <select className="input-field" value={deviceForm.unit_id} onChange={(e) => setDeviceForm({ ...deviceForm, unit_id: Number(e.target.value) })}>
                {units.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}
              </select>
            </div>
            <div>
              <label className="label-text">Room / Placement</label>
              <input className="input-field" value={deviceForm.location_label} onChange={(e) => setDeviceForm({ ...deviceForm, location_label: e.target.value })} />
            </div>
          </div>
          <div className="flex items-center gap-5 pt-1 text-xs">
            <label className="flex items-center gap-2"><input type="checkbox" checked={deviceForm.has_substrate_probe} onChange={(e) => setDeviceForm({ ...deviceForm, has_substrate_probe: e.target.checked })} /> DS18B20 Substrate Probe</label>
            <label className="flex items-center gap-2"><input type="checkbox" checked={deviceForm.has_co2} onChange={(e) => setDeviceForm({ ...deviceForm, has_co2: e.target.checked })} /> Optional CO₂ Sensor</label>
          </div>
          <div className="flex justify-end gap-2 pt-3">
            <button type="button" onClick={() => setNewDeviceOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Register Device</button>
          </div>
        </form>
      </Modal>

      {/* One-time API Key Reveal */}
      <Modal open={!!createdKey} onClose={() => setCreatedKey(null)} title="Device API Key (Shown Once)">
        <div className="space-y-3 text-sm">
          <p className="text-xs text-[#5C6661]">Copy this key into <code>iot/esp32_firmware/config.h</code> for <strong>{createdKey?.uid}</strong>. Only a SHA-256 hash is stored in the database.</p>
          <div className="rounded-xl bg-[#1C2421] text-forest-100 p-3 font-mono text-xs break-all select-all">
            {createdKey?.key}
          </div>
          <div className="flex justify-end">
            <button onClick={() => setCreatedKey(null)} className="btn-primary">Done</button>
          </div>
        </div>
      </Modal>

      {/* Edit Threshold Modal */}
      <Modal open={!!editThreshold} onClose={() => setEditThreshold(null)} title={`Configure Threshold: ${editThreshold?.production_stage}`}>
        {editThreshold && (
          <form onSubmit={saveThreshold} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div><label className="label-text">Min Temp (°C)</label><input type="number" step="0.5" className="input-field" value={editThreshold.temp_min} onChange={(e) => setEditThreshold({ ...editThreshold, temp_min: e.target.value })} /></div>
              <div><label className="label-text">Max Temp (°C)</label><input type="number" step="0.5" className="input-field" value={editThreshold.temp_max} onChange={(e) => setEditThreshold({ ...editThreshold, temp_max: e.target.value })} /></div>
              <div><label className="label-text">Min RH (%)</label><input type="number" step="1" className="input-field" value={editThreshold.humidity_min} onChange={(e) => setEditThreshold({ ...editThreshold, humidity_min: e.target.value })} /></div>
              <div><label className="label-text">Max RH (%)</label><input type="number" step="1" className="input-field" value={editThreshold.humidity_max} onChange={(e) => setEditThreshold({ ...editThreshold, humidity_max: e.target.value })} /></div>
              <div className="col-span-2"><label className="label-text">Max CO₂ (ppm, optional)</label><input type="number" className="input-field" value={editThreshold.co2_max || ""} onChange={(e) => setEditThreshold({ ...editThreshold, co2_max: e.target.value })} /></div>
            </div>
            <div>
              <label className="label-text">Recommended Protocol Action</label>
              <textarea rows={3} className="input-field" value={editThreshold.recommended_action} onChange={(e) => setEditThreshold({ ...editThreshold, recommended_action: e.target.value })} />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setEditThreshold(null)} className="btn-secondary">Cancel</button>
              <button type="submit" className="btn-primary">Save Threshold</button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}

