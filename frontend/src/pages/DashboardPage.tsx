import { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Banknote,
  Building2,
  Droplets,
  Leaf,
  Package,
  Recycle,
  RefreshCw,
  Scale,
  Sprout,
  Thermometer,
  TrendingUp,
  Wifi,
  Wind,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Badge, LoadingSpinner, SectionHeader, StatCard } from "../components/ui";
import { apiRequest, buildUnitQuery, fmtDateTime, fmtETB, fmtNum } from "../lib/api";

const WASTE_COLORS = ["#1F4E3D", "#8B5A2B", "#40916C", "#B47B44", "#5C8374", "#C9A27A"];

export function DashboardPage({
  unitId,
  onNavigate,
}: {
  unitId: number | null;
  onNavigate: (tab: string) => void;
}) {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest(`/api/v1/dashboard${buildUnitQuery(unitId)}`);
      setData(res);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [unitId]);

  if (loading && !data) return <LoadingSpinner label="Loading live dashboard metrics..." />;
  if (error) {
    return (
      <div className="card p-6 text-sm text-red-700 bg-red-50 border-red-200">
        Failed to load dashboard: {error}
      </div>
    );
  }
  if (!data) return null;

  const { overview, environmental, production, circular_economy, enterprise, alerts, reminders } = data;

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Overview Dashboard"
        subtitle="Real-time metrics computed directly from database records across production units."
        actions={
          <>
            <button onClick={load} className="btn-secondary text-xs">
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
              Refresh
            </button>
            <button onClick={() => onNavigate("iot")} className="btn-primary text-xs">
              <Activity className="w-3.5 h-3.5" />
              Live IoT Monitor
            </button>
          </>
        }
      />

      {/* Top quick strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <StatCard
          label="Production Units"
          value={overview.total_production_units}
          subtext={`${overview.active_production_units} active · Demo + Community`}
          icon={<Building2 className="w-4 h-4" />}
          tone="forest"
        />
        <StatCard
          label="Active Sensors"
          value={`${overview.online_sensors}/${overview.active_sensors}`}
          subtext={overview.offline_sensors > 0 ? `${overview.offline_sensors} offline (buffering)` : "All active nodes online"}
          icon={<Wifi className="w-4 h-4" />}
          tone={overview.offline_sensors > 0 ? "amber" : "forest"}
        />
        <StatCard
          label="Open Environmental Alerts"
          value={overview.open_alerts}
          subtext="Stage-specific threshold warnings"
          icon={<AlertTriangle className="w-4 h-4" />}
          tone={overview.open_alerts > 0 ? "amber" : "forest"}
        />
        <StatCard
          label="Active Production Batches"
          value={overview.active_production_batches}
          subtext={`${production.completed_batches} completed cycle(s)`}
          icon={<Sprout className="w-4 h-4" />}
          tone="coffee"
        />
      </div>

      {/* Group 1: Environmental Monitoring */}
      <div>
        <div className="flex items-center justify-between mb-2.5">
          <h2 className="text-sm font-display font-semibold text-[#1C2421] flex items-center gap-2">
            <Thermometer className="w-4 h-4 text-forest-700" /> Environmental Monitoring
          </h2>
          <Badge variant={environmental.sensor_status === "Online" ? "forest" : "amber"}>
            {environmental.sensor_status}
          </Badge>
        </div>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <StatCard
            label="Current Temperature"
            value={environmental.current_temperature_c != null ? `${fmtNum(environmental.current_temperature_c)} °C` : "—"}
            subtext="Latest valid sensor mean"
            icon={<Thermometer className="w-4 h-4" />}
            tone="coffee"
          />
          <StatCard
            label="Relative Humidity"
            value={environmental.current_humidity_pct != null ? `${fmtNum(environmental.current_humidity_pct)}%` : "—"}
            subtext="Production room air RH"
            icon={<Droplets className="w-4 h-4" />}
            tone="blue"
          />
          <StatCard
            label="CO₂ Concentration"
            value={environmental.current_co2_ppm != null ? `${fmtNum(environmental.current_co2_ppm, 0)} ppm` : "Optional"}
            subtext="Shown where CO₂ sensor installed"
            icon={<Wind className="w-4 h-4" />}
            tone="default"
          />
          <StatCard
            label="Substrate Core Temp"
            value={environmental.current_substrate_temp_c != null ? `${fmtNum(environmental.current_substrate_temp_c)} °C` : "—"}
            subtext="Waterproof DS18B20 probe"
            icon={<Activity className="w-4 h-4" />}
            tone="forest"
          />
        </div>
      </div>

      {/* Group 2: Production + Circular + Enterprise */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <div className="card p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-display font-semibold flex items-center gap-2">
              <Package className="w-4 h-4 text-forest-700" /> Production Monitoring
            </h2>
            <button onClick={() => onNavigate("production")} className="text-xs font-medium text-forest-700 hover:underline">View →</button>
          </div>
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div className="rounded-xl bg-[#F8F6F1] p-3">
              <div className="text-[11px] text-[#5C6661]">Substrate Prepared</div>
              <div className="font-display font-bold text-lg tabular-nums">{fmtNum(production.total_substrate_prepared_kg, 0)} kg</div>
            </div>
            <div className="rounded-xl bg-[#F8F6F1] p-3">
              <div className="text-[11px] text-[#5C6661]">Mushrooms Harvested</div>
              <div className="font-display font-bold text-lg tabular-nums">{fmtNum(production.total_mushrooms_harvested_kg)} kg</div>
            </div>
            <div className="rounded-xl bg-[#F8F6F1] p-3">
              <div className="text-[11px] text-[#5C6661]">Contamination Rate</div>
              <div className="font-display font-bold text-lg tabular-nums">{fmtNum(production.contamination_rate_pct)}%</div>
            </div>
            <div className="rounded-xl bg-[#F8F6F1] p-3">
              <div className="text-[11px] text-[#5C6661]">Avg Yield / Batch</div>
              <div className="font-display font-bold text-lg tabular-nums">{fmtNum(production.average_yield_kg)} kg</div>
            </div>
          </div>
          <div className="flex items-center justify-between gap-2 text-xs text-[#5C6661] pt-1 border-t border-stone-border">
            <span className="whitespace-nowrap">Harvested BE: <strong className="text-forest-700">{fmtNum(production.biological_efficiency_pct)}%</strong></span>
            <span className="whitespace-nowrap">Losses: <strong>{fmtNum(production.total_production_losses_kg)} kg</strong></span>
          </div>
        </div>

        <div className="card p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-display font-semibold flex items-center gap-2">
              <Recycle className="w-4 h-4 text-coffee-600" /> Circular Economy Indicators
            </h2>
            <button onClick={() => onNavigate("waste")} className="text-xs font-medium text-coffee-700 hover:underline">View →</button>
          </div>
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div className="rounded-xl bg-coffee-50/70 p-3">
              <div className="text-[11px] text-coffee-700">Coffee Waste Utilized</div>
              <div className="font-display font-bold text-lg tabular-nums text-[#1C2421]">{fmtNum(circular_economy.coffee_waste_utilized_kg, 0)} kg</div>
            </div>
            <div className="rounded-xl bg-[#F8F6F1] p-3">
              <div className="text-[11px] text-[#5C6661]">Other Agri Residues</div>
              <div className="font-display font-bold text-lg tabular-nums">{fmtNum(circular_economy.other_residues_utilized_kg, 0)} kg</div>
            </div>
            <div className="rounded-xl bg-forest-50/70 p-3">
              <div className="text-[11px] text-forest-700">Spent Substrate Reused</div>
              <div className="font-display font-bold text-lg tabular-nums text-[#1C2421]">{fmtNum(circular_economy.spent_substrate_reused_kg, 0)} kg</div>
            </div>
            <div className="rounded-xl bg-[#F8F6F1] p-3">
              <div className="text-[11px] text-[#5C6661]">Est. Waste Diverted</div>
              <div className="font-display font-bold text-lg tabular-nums">{fmtNum(circular_economy.estimated_waste_diverted_kg, 0)} kg</div>
            </div>
          </div>
          <div className="text-[11px] text-[#6E7A74] pt-1 border-t border-stone-border flex items-center gap-1.5">
            <Leaf className="w-3.5 h-3.5 text-forest-600 shrink-0" />
            <span>
              {circular_economy.has_verified_baseline
                ? "Verified baseline evidence attached."
                : "Pending formal baseline field verification for GEF reporting."}
            </span>
          </div>
        </div>

        <div className="card p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-display font-semibold flex items-center gap-2">
              <Banknote className="w-4 h-4 text-forest-700" /> Enterprise Performance
            </h2>
            <button onClick={() => onNavigate("finance")} className="text-xs font-medium text-forest-700 hover:underline">View →</button>
          </div>
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div className="rounded-xl bg-forest-50/70 p-3">
              <div className="text-[11px] text-forest-700">Total Sales</div>
              <div className="font-display font-bold text-base tabular-nums">{fmtETB(enterprise.total_sales_etb)}</div>
            </div>
            <div className="rounded-xl bg-[#F8F6F1] p-3">
              <div className="text-[11px] text-[#5C6661]">Production Cost</div>
              <div className="font-display font-bold text-base tabular-nums">{fmtETB(enterprise.production_cost_etb)}</div>
            </div>
            <div className="rounded-xl bg-[#F8F6F1] p-3">
              <div className="text-[11px] text-[#5C6661]">Net Operating Surplus</div>
              <div className={`font-display font-bold text-base tabular-nums ${enterprise.net_revenue_etb >= 0 ? "text-forest-700" : "text-red-700"}`}>
                {fmtETB(enterprise.net_revenue_etb)}
              </div>
            </div>
            <div className="rounded-xl bg-[#F8F6F1] p-3">
              <div className="text-[11px] text-[#5C6661]">Operating Margin</div>
              <div className="font-display font-bold text-lg tabular-nums">{fmtNum(enterprise.operating_margin_pct)}%</div>
            </div>
          </div>
          <div className="text-[11px] text-[#6E7A74] pt-1 border-t border-stone-border flex items-center gap-1.5">
            <TrendingUp className="w-3.5 h-3.5 text-forest-600 shrink-0" />
            <span>Computed from logged sales and fixed/variable expense ledgers (ETB).</span>
          </div>
        </div>
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="card p-5">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-sm font-display font-semibold">24-Hour Temperature &amp; Humidity Trend</h3>
              <p className="text-xs text-[#6E7A74]">Hourly averages across active rooms in selected scope</p>
            </div>
            <Scale className="w-4 h-4 text-[#6E7A74]" />
          </div>
          <div className="h-60">
            {environmental.trend_24h.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={environmental.trend_24h}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#ECE9E0" />
                  <XAxis dataKey="time" tick={{ fontSize: 11, fill: "#5C6661" }} />
                  <YAxis yAxisId="t" domain={[10, 35]} tick={{ fontSize: 11, fill: "#8B5A2B" }} unit="°C" />
                  <YAxis yAxisId="h" orientation="right" domain={[40, 100]} tick={{ fontSize: 11, fill: "#2563EB" }} unit="%" />
                  <Tooltip contentStyle={{ borderRadius: 12, borderColor: "#E5E2D9", fontSize: 12 }} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Area yAxisId="h" type="monotone" dataKey="humidity_pct" name="Humidity (%)" stroke="#2563EB" fill="#DBEAFE" fillOpacity={0.45} strokeWidth={2} />
                  <Area yAxisId="t" type="monotone" dataKey="temperature_c" name="Temp (°C)" stroke="#8B5A2B" fill="#F2E4D2" fillOpacity={0.5} strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-xs text-[#6E7A74]">No sensor readings in the last 24 hours.</div>
            )}
          </div>
        </div>

        <div className="card p-5">
          <div className="mb-3">
            <h3 className="text-sm font-display font-semibold">Biological Efficiency by Substrate Formulation</h3>
            <p className="text-xs text-[#6E7A74]">BE (%) = Fresh yield ÷ dry substrate weight × 100</p>
          </div>
          <div className="h-60">
            {data.yield_by_formulation.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.yield_by_formulation}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#ECE9E0" />
                  <XAxis dataKey="formulation_code" tick={{ fontSize: 11, fill: "#5C6661" }} />
                  <YAxis tick={{ fontSize: 11, fill: "#5C6661" }} unit="%" />
                  <Tooltip contentStyle={{ borderRadius: 12, borderColor: "#E5E2D9", fontSize: 12 }} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="biological_efficiency_pct" name="Biological Efficiency (%)" fill="#1F4E3D" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="contamination_pct" name="Contamination (%)" fill="#B47B44" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-xs text-[#6E7A74]">No formulation batches yet.</div>
            )}
          </div>
        </div>
      </div>

      {/* Bottom row: Alerts, Waste pie, Cashflow, Reminders */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="card p-5 lg:col-span-2">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-display font-semibold">Active Environmental &amp; Device Alerts</h3>
            <button onClick={() => onNavigate("iot")} className="text-xs font-medium text-forest-700 hover:underline">
              Manage alerts →
            </button>
          </div>
          {alerts.length === 0 ? (
            <p className="text-xs text-[#6E7A74] py-6 text-center">No open environmental alerts — all readings within stage thresholds.</p>
          ) : (
            <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
              {alerts.map((a: any) => (
                <div key={a.id} className="rounded-xl border border-stone-border bg-[#FAF9F5] p-3 flex items-start gap-3">
                  <AlertTriangle className={`w-4 h-4 mt-0.5 shrink-0 ${a.severity === "critical" ? "text-red-600" : "text-amber-600"}`} />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2 mb-0.5">
                      <Badge variant={a.severity === "critical" ? "red" : "amber"}>{a.severity}</Badge>
                      <span className="text-xs font-semibold text-[#1C2421] truncate">{a.unit_name}</span>
                      {a.production_stage && <Badge variant="neutral">{a.production_stage}</Badge>}
                      <span className="text-[11px] text-[#6E7A74] ml-auto">{fmtDateTime(a.created_at)}</span>
                    </div>
                    <p className="text-xs text-[#3C4742] leading-snug">{a.message}</p>
                    <p className="text-[11px] text-forest-700 mt-1">Action: {a.recommended_action}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card p-5">
          <h3 className="text-sm font-display font-semibold mb-1">Waste Feedstock Mix (kg)</h3>
          <p className="text-xs text-[#6E7A74] mb-2">Coffee-processing &amp; agricultural residues</p>
          <div className="h-52">
            {data.waste_by_type.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={data.waste_by_type}
                    dataKey="quantity_kg"
                    nameKey="waste_type"
                    innerRadius={42}
                    outerRadius={72}
                    paddingAngle={2}
                  >
                    {data.waste_by_type.map((_: any, i: number) => (
                      <Cell key={i} fill={WASTE_COLORS[i % WASTE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(val: any, name: any) => [`${val} kg`, String(name).replace(/_/g, " ")]} />
                  <Legend formatter={(v) => String(v).replace(/_/g, " ")} wrapperStyle={{ fontSize: 10 }} />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-xs text-[#6E7A74]">No waste collected yet.</div>
            )}
          </div>
          {reminders.length > 0 && (
            <div className="mt-3 pt-3 border-t border-stone-border space-y-1.5">
              <div className="text-[11px] font-semibold uppercase tracking-wide text-[#5C6661]">Activity Reminders</div>
              {reminders.slice(0, 3).map((r: any, idx: number) => (
                <div key={idx} className="text-[11px] text-[#3C4742] flex items-start gap-1.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-coffee-500 mt-1.5 shrink-0" />
                  <span><strong>{r.batch_code}:</strong> {r.message}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

