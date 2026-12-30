import { useEffect, useState } from "react";
import { AlertTriangle, BrainCircuit, Calculator, Lightbulb, Scale, Sprout } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Badge, LoadingSpinner, SectionHeader, StatCard } from "../components/ui";
import { apiRequest, buildUnitQuery, fmtNum } from "../lib/api";

export function YieldAnalyticsPage({ unitId }: { unitId: number | null }) {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [calcFresh, setCalcFresh] = useState("80");
  const [calcDry, setCalcDry] = useState("100");

  useEffect(() => {
    setLoading(true);
    apiRequest(`/api/v1/production/yield-analytics${buildUnitQuery(unitId)}`)
      .then(setData)
      .finally(() => setLoading(false));
  }, [unitId]);

  if (loading || !data) return <LoadingSpinner label="Computing biological efficiency & analytics..." />;

  const fresh = Math.max(0, Number(calcFresh) || 0);
  const dry = Math.max(0.01, Number(calcDry) || 1);
  const liveBe = (fresh / dry) * 100;
  const ml = data.ml_readiness;

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Yield, Biological Efficiency & Decision Support"
        subtitle="Automatic performance analytics computed from harvest, contamination, and substrate batch records."
      />

      {/* Interactive BE Calculator */}
      <div className="card p-5 bg-forest-50/60 border-forest-200/80">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-5">
          <div>
            <h2 className="text-sm font-display font-semibold text-forest-900 flex items-center gap-2">
              <Calculator className="w-4 h-4" /> Interactive Biological Efficiency (BE) Calculator
            </h2>
            <p className="text-xs text-forest-800/80 mt-1">
              Formula: <code>BE (%) = (Fresh mushroom yield (kg) ÷ Dry substrate weight (kg)) × 100</code>
            </p>
          </div>
          <div className="flex flex-wrap items-end gap-3">
            <div>
              <label className="label-text text-forest-900">Fresh yield (kg)</label>
              <input type="number" step="0.5" min="0" className="input-field w-32 bg-white" value={calcFresh} onChange={(e) => setCalcFresh(e.target.value)} />
            </div>
            <div>
              <label className="label-text text-forest-900">Dry substrate (kg)</label>
              <input type="number" step="0.5" min="0.1" className="input-field w-32 bg-white" value={calcDry} onChange={(e) => setCalcDry(e.target.value)} />
            </div>
            <div className="rounded-xl bg-forest-700 text-white px-5 py-2 text-center min-w-[140px]">
              <div className="text-[10px] uppercase tracking-wider text-forest-200">Resulting BE</div>
              <div className="text-2xl font-display font-bold tabular-nums">{fmtNum(liveBe, 1)}%</div>
            </div>
          </div>
        </div>
      </div>

      {/* DB KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <StatCard label="Total Fresh Yield" value={`${fmtNum(data.total_fresh_yield_kg)} kg`} subtext={`${fmtNum(data.yield_per_kg_dry_substrate, 3)} kg / kg dry substrate`} icon={<Sprout className="w-4 h-4" />} tone="forest" />
        <StatCard label="BE (Harvested Batches)" value={`${fmtNum(data.harvested_batches_biological_efficiency_pct)}%`} subtext={`All-batch BE: ${fmtNum(data.overall_biological_efficiency_pct)}%`} icon={<Scale className="w-4 h-4" />} tone="forest" />
        <StatCard label="Contamination & Loss" value={`${fmtNum(data.contamination_pct)}%`} subtext={`${data.total_contaminated_bags} bags · ${fmtNum(data.total_loss_kg)} kg loss (${fmtNum(data.production_loss_pct)}%)`} icon={<AlertTriangle className="w-4 h-4" />} tone="amber" />
        <StatCard label="Avg Cycle Duration" value={data.average_cycle_duration_days != null ? `${data.average_cycle_duration_days} d` : "—"} subtext={`${data.completed_batches} completed / ${data.active_batches} active`} tone="coffee" />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="card p-5">
          <h3 className="text-sm font-display font-semibold mb-3">Yield &amp; BE by Substrate Formulation</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_formulation}>
                <CartesianGrid strokeDasharray="3 3" stroke="#ECE9E0" />
                <XAxis dataKey="formulation_code" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip contentStyle={{ borderRadius: 12, borderColor: "#E5E2D9", fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="biological_efficiency_pct" name="BE (%)" fill="#1F4E3D" radius={[6, 6, 0, 0]} />
                <Bar dataKey="fresh_yield_kg" name="Fresh Yield (kg)" fill="#8B5A2B" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5">
          <h3 className="text-sm font-display font-semibold mb-3">Yield &amp; BE by Production Unit</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_unit}>
                <CartesianGrid strokeDasharray="3 3" stroke="#ECE9E0" />
                <XAxis dataKey="unit_name" tick={{ fontSize: 9 }} interval={0} angle={-12} textAnchor="end" height={50} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip contentStyle={{ borderRadius: 12, borderColor: "#E5E2D9", fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="biological_efficiency_pct" name="BE (%)" fill="#2D6A4F" radius={[6, 6, 0, 0]} />
                <Bar dataKey="fresh_yield_kg" name="Fresh Yield (kg)" fill="#B47B44" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Rule-based advisory */}
      <div className="card p-5 space-y-3">
        <h3 className="text-sm font-display font-semibold flex items-center gap-2">
          <Lightbulb className="w-4 h-4 text-coffee-600" /> Rule-Based Decision Support Advisories
        </h3>
        {data.recommendations.length === 0 ? (
          <p className="text-xs text-[#6E7A74]">No advisory flags generated yet.</p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {data.recommendations.map((rec: any, i: number) => (
              <div key={i} className="rounded-xl border border-stone-border bg-[#FAF9F5] p-3.5">
                <div className="flex items-center gap-2 mb-1">
                  <Badge variant={rec.severity === "warning" ? "amber" : "forest"}>{rec.type}</Badge>
                  <span className="text-xs font-semibold text-[#1C2421]">{rec.title}</span>
                </div>
                <p className="text-xs text-[#4A5550]">{rec.detail}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Per-batch performance table */}
      <div className="card overflow-hidden">
        <div className="px-5 py-3.5 border-b border-stone-border">
          <h3 className="text-sm font-display font-semibold">Batch-Level Performance Breakdown</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-[#FAF9F5] text-[#4A5550] uppercase tracking-wider text-[10px]">
              <tr>
                <th className="px-4 py-3">Batch</th>
                <th className="px-4 py-3">Unit</th>
                <th className="px-4 py-3">Formulation</th>
                <th className="px-4 py-3">Dry Sub.</th>
                <th className="px-4 py-3">Fresh Yield</th>
                <th className="px-4 py-3">Yield / kg Dry</th>
                <th className="px-4 py-3">BE (%)</th>
                <th className="px-4 py-3">Contam %</th>
                <th className="px-4 py-3">Cycle (days)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-border">
              {data.by_batch.map((b: any) => (
                <tr key={b.batch_id} className="hover:bg-[#FAF9F5]">
                  <td className="px-4 py-2.5 font-mono font-semibold">{b.batch_code}</td>
                  <td className="px-4 py-2.5">{b.unit_name}</td>
                  <td className="px-4 py-2.5">{b.formulation_code || "—"}</td>
                  <td className="px-4 py-2.5 tabular-nums">{fmtNum(b.substrate_dry_kg, 0)} kg</td>
                  <td className="px-4 py-2.5 tabular-nums font-medium">{fmtNum(b.fresh_yield_kg)} kg</td>
                  <td className="px-4 py-2.5 tabular-nums">{fmtNum(b.yield_per_dry_kg, 3)}</td>
                  <td className="px-4 py-2.5 tabular-nums font-bold text-forest-700">{fmtNum(b.biological_efficiency_pct)}%</td>
                  <td className="px-4 py-2.5 tabular-nums">{fmtNum(b.contamination_pct)}%</td>
                  <td className="px-4 py-2.5 tabular-nums">{b.cycle_duration_days ?? "Active"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Transparent Future ML Readiness Section */}
      <div className="card p-5 border-dashed border-[#C7C1B2] bg-[#FCFBF8]">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
          <h3 className="text-sm font-display font-semibold flex items-center gap-2 text-[#2E3833]">
            <BrainCircuit className="w-4 h-4 text-coffee-600" /> Phase 2 Machine-Learning Readiness
          </h3>
          <Badge variant="coffee">{ml.status}</Badge>
        </div>
        <p className="text-xs text-[#5C6661] mb-4">{ml.disclaimer}</p>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4 text-xs">
          <div>
            <div className="flex justify-between mb-1">
              <span>Completed production batches collected</span>
              <span className="font-mono font-semibold">{ml.completed_batches_current} / {ml.completed_batches_target}</span>
            </div>
            <div className="h-2 bg-[#E9E5DB] rounded-full overflow-hidden">
              <div className="h-full bg-forest-600 rounded-full" style={{ width: `${Math.min(100, (ml.completed_batches_current / ml.completed_batches_target) * 100)}%` }} />
            </div>
          </div>
          <div>
            <div className="flex justify-between mb-1">
              <span>Historical IoT sensor records collected</span>
              <span className="font-mono font-semibold">{ml.sensor_readings_current.toLocaleString()} / {ml.sensor_readings_target.toLocaleString()}</span>
            </div>
            <div className="h-2 bg-[#E9E5DB] rounded-full overflow-hidden">
              <div className="h-full bg-coffee-600 rounded-full" style={{ width: `${Math.min(100, (ml.sensor_readings_current / ml.sensor_readings_target) * 100)}%` }} />
            </div>
          </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-[11px] text-[#4A5550]">
          <div>
            <div className="font-semibold text-[#1C2421] mb-1">Planned Feature Inputs</div>
            <div className="flex flex-wrap gap-1.5">
              {ml.planned_inputs.map((x: string) => <span key={x} className="px-2 py-0.5 rounded-md bg-white border border-stone-border">{x}</span>)}
            </div>
          </div>
          <div>
            <div className="font-semibold text-[#1C2421] mb-1">Planned Validated Outputs</div>
            <div className="flex flex-wrap gap-1.5">
              {ml.planned_outputs.map((x: string) => <span key={x} className="px-2 py-0.5 rounded-md bg-white border border-stone-border">{x}</span>)}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

