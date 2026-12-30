import React, { useEffect, useState } from "react";
import { Coffee, Download, Layers, PackagePlus, Plus, Trash2 } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Badge, LoadingSpinner, Modal, SectionHeader, StatCard } from "../components/ui";
import { apiRequest, buildUnitQuery, downloadFile, fmtNum } from "../lib/api";
import { ProductionUnit, ROLE_CAN_WRITE_PROD, User } from "../types";

export function WastePage({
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
  const [subTab, setSubTab] = useState<"collections" | "formulations" | "batches" | "sources">("collections");
  const [summary, setSummary] = useState<any>(null);
  const [collections, setCollections] = useState<any[]>([]);
  const [formulations, setFormulations] = useState<any[]>([]);
  const [subBatches, setSubBatches] = useState<any[]>([]);
  const [sources, setSources] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const [wcOpen, setWcOpen] = useState(false);
  const [sbOpen, setSbOpen] = useState(false);
  const [formOpen, setFormOpen] = useState(false);

  const defaultUnit = unitId || user.unit_id || units[0]?.id || 1;
  const [wcForm, setWcForm] = useState<any>({
    unit_id: defaultUnit, waste_source_id: "", waste_type: "coffee_husk",
    collection_date: new Date().toISOString().slice(0, 10),
    quantity_kg: 100, quantity_used_kg: 70, quantity_rejected_kg: 2,
    moisture_condition: "dry", moisture_pct: 11.5, supplier_label: "",
    processing_method: "Sun drying & chopping", storage_condition: "Dry elevated sacks, covered shed",
  });
  const [sbForm, setSbForm] = useState<any>({
    unit_id: defaultUnit, formulation_id: "",
    preparation_date: new Date().toISOString().slice(0, 10),
    coffee_waste_kg: 70, other_residue_kg: 20, supplement_kg: 10, total_wet_kg: 270,
    processing_method: "Soaking, chopping & steam pasteurization", pasteurization_status: "completed", moisture_pct: 65,
  });
  const [formDef, setFormDef] = useState<any>({
    code: "", name: "", description: "", target_moisture_pct: 65,
    ingredients: [
      { ingredient: "Coffee husk (dry)", qty_kg: 70, category: "coffee_waste" },
      { ingredient: "Maize residue", qty_kg: 20, category: "maize_residue" },
      { ingredient: "Wheat bran & lime", qty_kg: 10, category: "supplement" },
    ],
  });

  const canWrite = ROLE_CAN_WRITE_PROD.has(user.role);
  const canCreateForm = user.role === "admin" || user.role === "technical_officer";

  async function loadAll() {
    setLoading(true);
    try {
      const q = buildUnitQuery(unitId);
      const [s, c, f, sb, ws] = await Promise.all([
        apiRequest(`/api/v1/waste/summary${q}`),
        apiRequest(`/api/v1/waste/collections${q}`),
        apiRequest(`/api/v1/waste/formulations${q}`),
        apiRequest(`/api/v1/waste/substrate-batches${q}`),
        apiRequest(`/api/v1/waste/sources`),
      ]);
      setSummary(s);
      setCollections(c);
      setFormulations(f);
      setSubBatches(sb);
      setSources(ws);
    } catch (e: any) {
      notify(e.message, "error");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAll();
  }, [unitId]);

  async function submitWaste(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/api/v1/waste/collections", {
        method: "POST",
        body: JSON.stringify({
          ...wcForm,
          unit_id: Number(wcForm.unit_id),
          waste_source_id: wcForm.waste_source_id ? Number(wcForm.waste_source_id) : null,
          quantity_kg: Number(wcForm.quantity_kg),
          quantity_used_kg: Number(wcForm.quantity_used_kg),
          quantity_rejected_kg: Number(wcForm.quantity_rejected_kg),
          moisture_pct: wcForm.moisture_pct ? Number(wcForm.moisture_pct) : null,
        }),
      });
      setWcOpen(false);
      notify("Coffee/agricultural waste collection logged.");
      loadAll();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  async function submitSubBatch(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/api/v1/waste/substrate-batches", {
        method: "POST",
        body: JSON.stringify({
          ...sbForm,
          unit_id: Number(sbForm.unit_id),
          formulation_id: sbForm.formulation_id ? Number(sbForm.formulation_id) : null,
          coffee_waste_kg: Number(sbForm.coffee_waste_kg),
          other_residue_kg: Number(sbForm.other_residue_kg),
          supplement_kg: Number(sbForm.supplement_kg),
          total_wet_kg: sbForm.total_wet_kg ? Number(sbForm.total_wet_kg) : null,
          moisture_pct: sbForm.moisture_pct ? Number(sbForm.moisture_pct) : null,
        }),
      });
      setSbOpen(false);
      notify("Substrate batch created.");
      loadAll();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  async function submitFormulation(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/api/v1/waste/formulations", {
        method: "POST",
        body: JSON.stringify({
          ...formDef,
          target_moisture_pct: Number(formDef.target_moisture_pct),
          ingredients: formDef.ingredients.map((i: any) => ({ ...i, qty_kg: Number(i.qty_kg) })),
        }),
      });
      setFormOpen(false);
      notify("Substrate formulation added.");
      loadAll();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  if (loading && !summary) return <LoadingSpinner label="Loading waste & substrate records..." />;

  const formChart = formulations.map((f) => ({
    code: f.code,
    coffee_pct: f.coffee_waste_pct,
    be_pct: f.performance?.biological_efficiency_pct || 0,
    contam_pct: f.performance?.contamination_pct || 0,
  }));

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Coffee Waste & Substrate Management"
        subtitle="Circular feedstock tracking from Sidama coffee-processing stations into oyster mushroom substrates."
        actions={
          <div className="flex flex-wrap gap-2">
            <button onClick={() => downloadFile(`/api/v1/waste/collections/export.csv${buildUnitQuery(unitId)}`, "waste_collections.csv")} className="btn-secondary text-xs">
              <Download className="w-3.5 h-3.5" /> CSV
            </button>
            {canWrite && (
              <>
                <button onClick={() => setSbOpen(true)} className="btn-secondary text-xs">
                  <PackagePlus className="w-3.5 h-3.5" /> New Substrate Batch
                </button>
                <button onClick={() => setWcOpen(true)} className="btn-coffee text-xs">
                  <Plus className="w-3.5 h-3.5" /> Register Waste
                </button>
              </>
            )}
          </div>
        }
      />

      {/* Calculated KPI strip */}
      <div className="grid grid-cols-2 lg:grid-cols-6 gap-3">
        <StatCard label="Coffee Waste Received" value={`${fmtNum(summary?.total_coffee_waste_received_kg, 0)} kg`} tone="coffee" icon={<Coffee className="w-4 h-4" />} />
        <StatCard label="Coffee Waste Used" value={`${fmtNum(summary?.total_coffee_waste_used_kg, 0)} kg`} tone="forest" />
        <StatCard label="Other Residues Used" value={`${fmtNum(summary?.total_other_residues_used_kg, 0)} kg`} tone="default" />
        <StatCard label="Substrate Prepared" value={`${fmtNum(summary?.total_substrate_prepared_kg, 0)} kg`} subtext="Dry basis" tone="forest" icon={<Layers className="w-4 h-4" />} />
        <StatCard label="Remaining in Storage" value={`${fmtNum(summary?.quantity_remaining_in_storage_kg, 0)} kg`} tone="blue" />
        <StatCard label="Rejected / Discarded" value={`${fmtNum(summary?.quantity_rejected_or_discarded_kg, 0)} kg`} tone="amber" icon={<Trash2 className="w-4 h-4" />} />
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-1.5 border-b border-stone-border pb-2.5">
        {[
          ["collections", `Waste Collections (${collections.length})`],
          ["formulations", `Formulations & Comparison (${formulations.length})`],
          ["batches", `Substrate Batches (${subBatches.length})`],
          ["sources", `Suppliers / Sources (${sources.length})`],
        ].map(([k, label]) => (
          <button
            key={k}
            onClick={() => setSubTab(k as any)}
            className={`px-3.5 py-1.5 rounded-xl text-xs font-medium transition ${
              subTab === k ? "bg-coffee-600 text-white" : "bg-white border border-stone-border text-[#4A5550] hover:bg-[#F3F1EA]"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {subTab === "collections" && (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-[#FAF9F5] text-[#4A5550] uppercase tracking-wider text-[10px]">
                <tr>
                  <th className="px-4 py-3">Code</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Supplier / Source</th>
                  <th className="px-4 py-3">Received</th>
                  <th className="px-4 py-3">Used</th>
                  <th className="px-4 py-3">Remaining</th>
                  <th className="px-4 py-3">Moisture</th>
                  <th className="px-4 py-3">Processing &amp; Storage</th>
                  <th className="px-4 py-3">Sub. Batch</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-border">
                {collections.map((c) => (
                  <tr key={c.id} className="hover:bg-[#FAF9F5]">
                    <td className="px-4 py-3 font-mono font-semibold">{c.record_code}</td>
                    <td className="px-4 py-3 tabular-nums whitespace-nowrap">{c.collection_date}</td>
                    <td className="px-4 py-3"><Badge variant={c.waste_type.startsWith("coffee") ? "coffee" : "neutral"}>{c.waste_type.replace(/_/g, " ")}</Badge></td>
                    <td className="px-4 py-3">
                      <div className="font-medium">{c.supplier_label}</div>
                      <div className="text-[10px] text-[#6E7A74]">{c.unit_name}</div>
                    </td>
                    <td className="px-4 py-3 tabular-nums font-medium">{fmtNum(c.quantity_kg, 1)} kg</td>
                    <td className="px-4 py-3 tabular-nums text-forest-700">{fmtNum(c.quantity_used_kg, 1)} kg</td>
                    <td className="px-4 py-3 tabular-nums">{fmtNum(c.quantity_remaining_kg, 1)} kg</td>
                    <td className="px-4 py-3">{c.moisture_condition}{c.moisture_pct ? ` (${c.moisture_pct}%)` : ""}</td>
                    <td className="px-4 py-3 max-w-[200px]">
                      <div>{c.processing_method}</div>
                      <div className="text-[10px] text-[#6E7A74]">{c.storage_condition}</div>
                    </td>
                    <td className="px-4 py-3 font-mono text-[11px]">{c.substrate_batch_code || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {subTab === "formulations" && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <p className="text-xs text-[#6E7A74]">Formulation figures are illustrative starting recipes; actual optima are established through pilot trials.</p>
            {canCreateForm && (
              <button onClick={() => setFormOpen(true)} className="btn-primary text-xs">
                <Plus className="w-3.5 h-3.5" /> New Formulation
              </button>
            )}
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            {formulations.map((f) => (
              <div key={f.id} className="card p-4 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-mono text-xs text-coffee-600 font-semibold">{f.code}</div>
                    <h4 className="font-display font-semibold text-sm">{f.name}</h4>
                  </div>
                  <Badge variant="forest">BE {fmtNum(f.performance?.biological_efficiency_pct)}%</Badge>
                </div>
                <p className="text-xs text-[#5C6661]">{f.description}</p>
                <div className="space-y-1.5 border-t border-stone-border pt-2.5">
                  {(f.ingredients || []).map((ing: any, idx: number) => (
                    <div key={idx} className="flex items-start justify-between gap-3 text-xs">
                      <span className="text-[#3C4742] leading-snug">{ing.ingredient}</span>
                      <span className="font-mono tabular-nums font-medium shrink-0 whitespace-nowrap">{ing.qty_kg} kg ({ing.pct}%)</span>
                    </div>
                  ))}
                </div>
                <div className="flex items-center justify-between text-[11px] pt-2 border-t border-stone-border text-[#5C6661]">
                  <span>Batches: <strong>{f.performance?.batch_count || 0}</strong></span>
                  <span>Yield: <strong>{fmtNum(f.performance?.fresh_yield_kg)} kg</strong></span>
                  <span>Contam: <strong>{fmtNum(f.performance?.contamination_pct)}%</strong></span>
                </div>
              </div>
            ))}
          </div>

          <div className="card p-5">
            <h3 className="text-sm font-display font-semibold mb-3">Substrate Formulation Performance Comparison</h3>
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={formChart}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#ECE9E0" />
                  <XAxis dataKey="code" tick={{ fontSize: 11 }} />
                  <YAxis unit="%" tick={{ fontSize: 11 }} />
                  <Tooltip contentStyle={{ borderRadius: 12, borderColor: "#E5E2D9", fontSize: 12 }} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="coffee_pct" name="Coffee Waste Share (%)" fill="#8B5A2B" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="be_pct" name="Biological Efficiency (%)" fill="#1F4E3D" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="contam_pct" name="Contamination (%)" fill="#D97706" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {subTab === "batches" && (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-[#FAF9F5] text-[#4A5550] uppercase tracking-wider text-[10px]">
                <tr>
                  <th className="px-4 py-3">Batch Code</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Unit / Formulation</th>
                  <th className="px-4 py-3">Coffee kg</th>
                  <th className="px-4 py-3">Other kg</th>
                  <th className="px-4 py-3">Dry Total</th>
                  <th className="px-4 py-3">Used / Rem</th>
                  <th className="px-4 py-3">Pasteurization</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-border">
                {subBatches.map((sb) => (
                  <tr key={sb.id} className="hover:bg-[#FAF9F5]">
                    <td className="px-4 py-3 font-mono font-semibold">{sb.batch_code}</td>
                    <td className="px-4 py-3 tabular-nums">{sb.preparation_date}</td>
                    <td className="px-4 py-3">
                      <div className="font-medium">{sb.formulation_name}</div>
                      <div className="text-[10px] text-[#6E7A74]">{sb.unit_name}</div>
                    </td>
                    <td className="px-4 py-3 tabular-nums">{fmtNum(sb.coffee_waste_kg, 0)}</td>
                    <td className="px-4 py-3 tabular-nums">{fmtNum(sb.other_residue_kg + sb.supplement_kg, 0)}</td>
                    <td className="px-4 py-3 tabular-nums font-semibold">{fmtNum(sb.total_dry_kg, 0)} kg</td>
                    <td className="px-4 py-3 tabular-nums">{fmtNum(sb.quantity_used_kg, 0)} / {fmtNum(sb.quantity_remaining_kg, 0)} kg</td>
                    <td className="px-4 py-3"><Badge variant={sb.pasteurization_status === "completed" ? "forest" : "amber"}>{sb.pasteurization_status}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {subTab === "sources" && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {sources.map((s) => (
            <div key={s.id} className="card p-4">
              <div className="flex items-center justify-between mb-1">
                <span className="font-mono text-xs text-coffee-600 font-semibold">{s.code}</span>
                <Badge variant="coffee">{s.source_type.replace(/_/g, " ")}</Badge>
              </div>
              <div className="font-display font-semibold text-sm">{s.name}</div>
              <div className="text-xs text-[#5C6661] mt-1">{s.location}</div>
              {s.notes && <div className="text-[11px] text-[#6E7A74] mt-2">{s.notes}</div>}
            </div>
          ))}
        </div>
      )}

      {/* Register Waste Modal */}
      <Modal open={wcOpen} onClose={() => setWcOpen(false)} title="Register Agricultural / Coffee Waste Collection">
        <form onSubmit={submitWaste} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label-text">Production Unit</label>
              <select className="input-field" value={wcForm.unit_id} onChange={(e) => setWcForm({ ...wcForm, unit_id: e.target.value })}>
                {units.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}
              </select>
            </div>
            <div>
              <label className="label-text">Collection Date</label>
              <input type="date" className="input-field" required value={wcForm.collection_date} onChange={(e) => setWcForm({ ...wcForm, collection_date: e.target.value })} />
            </div>
            <div>
              <label className="label-text">Waste Type</label>
              <select className="input-field" value={wcForm.waste_type} onChange={(e) => setWcForm({ ...wcForm, waste_type: e.target.value })}>
                <option value="coffee_husk">Coffee husk</option>
                <option value="coffee_parchment">Coffee parchment</option>
                <option value="coffee_pulp">Coffee pulp</option>
                <option value="maize_residue">Maize residue</option>
                <option value="enset_residue">Enset residue</option>
                <option value="other">Other</option>
              </select>
            </div>
            <div>
              <label className="label-text">Registered Source</label>
              <select className="input-field" value={wcForm.waste_source_id} onChange={(e) => {
                const ws = sources.find((x) => String(x.id) === e.target.value);
                setWcForm({ ...wcForm, waste_source_id: e.target.value, supplier_label: ws?.name || wcForm.supplier_label });
              }}>
                <option value="">-- Custom / Select --</option>
                {sources.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </div>
          </div>
          <div>
            <label className="label-text">Supplier Name or Code</label>
            <input className="input-field" required placeholder="e.g. Dore Bafano Washing Station" value={wcForm.supplier_label} onChange={(e) => setWcForm({ ...wcForm, supplier_label: e.target.value })} />
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div><label className="label-text">Received (kg)</label><input type="number" step="0.5" className="input-field" required value={wcForm.quantity_kg} onChange={(e) => setWcForm({ ...wcForm, quantity_kg: e.target.value })} /></div>
            <div><label className="label-text">Used (kg)</label><input type="number" step="0.5" className="input-field" value={wcForm.quantity_used_kg} onChange={(e) => setWcForm({ ...wcForm, quantity_used_kg: e.target.value })} /></div>
            <div><label className="label-text">Rejected (kg)</label><input type="number" step="0.5" className="input-field" value={wcForm.quantity_rejected_kg} onChange={(e) => setWcForm({ ...wcForm, quantity_rejected_kg: e.target.value })} /></div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label-text">Moisture Condition</label>
              <select className="input-field" value={wcForm.moisture_condition} onChange={(e) => setWcForm({ ...wcForm, moisture_condition: e.target.value })}>
                <option value="dry">Dry</option>
                <option value="moist">Moist</option>
                <option value="wet">Wet</option>
                <option value="measured">Measured (%)</option>
              </select>
            </div>
            <div><label className="label-text">Moisture % (optional)</label><input type="number" step="0.1" className="input-field" value={wcForm.moisture_pct} onChange={(e) => setWcForm({ ...wcForm, moisture_pct: e.target.value })} /></div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label-text">Processing Method</label><input className="input-field" value={wcForm.processing_method} onChange={(e) => setWcForm({ ...wcForm, processing_method: e.target.value })} /></div>
            <div><label className="label-text">Storage Condition</label><input className="input-field" value={wcForm.storage_condition} onChange={(e) => setWcForm({ ...wcForm, storage_condition: e.target.value })} /></div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setWcOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-coffee">Save Collection</button>
          </div>
        </form>
      </Modal>

      {/* New Substrate Batch Modal */}
      <Modal open={sbOpen} onClose={() => setSbOpen(false)} title="Create Substrate Batch">
        <form onSubmit={submitSubBatch} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label-text">Production Unit</label>
              <select className="input-field" value={sbForm.unit_id} onChange={(e) => setSbForm({ ...sbForm, unit_id: e.target.value })}>
                {units.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}
              </select>
            </div>
            <div>
              <label className="label-text">Formulation</label>
              <select className="input-field" value={sbForm.formulation_id} onChange={(e) => setSbForm({ ...sbForm, formulation_id: e.target.value })}>
                <option value="">Custom Mix</option>
                {formulations.map((f) => <option key={f.id} value={f.id}>{f.code} – {f.name}</option>)}
              </select>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div><label className="label-text">Coffee Waste (kg)</label><input type="number" step="0.5" className="input-field" value={sbForm.coffee_waste_kg} onChange={(e) => setSbForm({ ...sbForm, coffee_waste_kg: e.target.value })} /></div>
            <div><label className="label-text">Other Residue (kg)</label><input type="number" step="0.5" className="input-field" value={sbForm.other_residue_kg} onChange={(e) => setSbForm({ ...sbForm, other_residue_kg: e.target.value })} /></div>
            <div><label className="label-text">Supplements (kg)</label><input type="number" step="0.5" className="input-field" value={sbForm.supplement_kg} onChange={(e) => setSbForm({ ...sbForm, supplement_kg: e.target.value })} /></div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label-text">Preparation Date</label><input type="date" className="input-field" value={sbForm.preparation_date} onChange={(e) => setSbForm({ ...sbForm, preparation_date: e.target.value })} /></div>
            <div>
              <label className="label-text">Pasteurization Status</label>
              <select className="input-field" value={sbForm.pasteurization_status} onChange={(e) => setSbForm({ ...sbForm, pasteurization_status: e.target.value })}>
                <option value="pending">Pending</option>
                <option value="in_progress">In Progress</option>
                <option value="completed">Completed</option>
              </select>
            </div>
          </div>
          <div><label className="label-text">Processing Method</label><input className="input-field" value={sbForm.processing_method} onChange={(e) => setSbForm({ ...sbForm, processing_method: e.target.value })} /></div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setSbOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Create Batch</button>
          </div>
        </form>
      </Modal>

      {/* New Formulation Modal */}
      <Modal open={formOpen} onClose={() => setFormOpen(false)} title="Create Substrate Formulation">
        <form onSubmit={submitFormulation} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label-text">Code</label><input className="input-field font-mono" required placeholder="FORM-D" value={formDef.code} onChange={(e) => setFormDef({ ...formDef, code: e.target.value })} /></div>
            <div><label className="label-text">Target Moisture (%)</label><input type="number" className="input-field" value={formDef.target_moisture_pct} onChange={(e) => setFormDef({ ...formDef, target_moisture_pct: e.target.value })} /></div>
          </div>
          <div><label className="label-text">Name</label><input className="input-field" required placeholder="e.g. Husk + Sawdust Blend" value={formDef.name} onChange={(e) => setFormDef({ ...formDef, name: e.target.value })} /></div>
          <div className="space-y-2">
            <div className="text-xs font-medium text-[#4A5550]">Ingredients (dry basis)</div>
            {formDef.ingredients.map((ing: any, idx: number) => (
              <div key={idx} className="grid grid-cols-12 gap-2">
                <input className="input-field col-span-5 text-xs" value={ing.ingredient} onChange={(e) => {
                  const arr = [...formDef.ingredients]; arr[idx].ingredient = e.target.value; setFormDef({ ...formDef, ingredients: arr });
                }} />
                <input type="number" className="input-field col-span-3 text-xs" value={ing.qty_kg} onChange={(e) => {
                  const arr = [...formDef.ingredients]; arr[idx].qty_kg = e.target.value; setFormDef({ ...formDef, ingredients: arr });
                }} />
                <select className="input-field col-span-4 text-xs" value={ing.category} onChange={(e) => {
                  const arr = [...formDef.ingredients]; arr[idx].category = e.target.value; setFormDef({ ...formDef, ingredients: arr });
                }}>
                  <option value="coffee_waste">Coffee waste</option>
                  <option value="maize_residue">Maize residue</option>
                  <option value="supplement">Supplement</option>
                  <option value="other">Other</option>
                </select>
              </div>
            ))}
            <button type="button" onClick={() => setFormDef({ ...formDef, ingredients: [...formDef.ingredients, { ingredient: "Other residue", qty_kg: 10, category: "other" }] })} className="text-xs text-forest-700 hover:underline">
              + Add ingredient row
            </button>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setFormOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Save Formulation</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

