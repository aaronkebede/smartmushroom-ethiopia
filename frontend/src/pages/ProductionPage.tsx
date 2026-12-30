import React, { useEffect, useState } from "react";
import { AlertOctagon, ArrowRight, CheckCircle2, Download, Plus, Sprout } from "lucide-react";
import { Badge, LoadingSpinner, Modal, SectionHeader } from "../components/ui";
import { apiRequest, buildUnitQuery, downloadFile, fmtNum } from "../lib/api";
import { ProductionUnit, ROLE_CAN_WRITE_PROD, User } from "../types";

export function ProductionPage({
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
  const [batches, setBatches] = useState<any[]>([]);
  const [stages, setStages] = useState<any[]>([]);
  const [subBatches, setSubBatches] = useState<any[]>([]);
  const [formulations, setFormulations] = useState<any[]>([]);
  const [reminders, setReminders] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState("");

  const [createOpen, setCreateOpen] = useState(false);
  const [detailBatch, setDetailBatch] = useState<any>(null);
  const [harvestModal, setHarvestModal] = useState(false);
  const [contamModal, setContamModal] = useState(false);

  const defaultUnit = unitId || user.unit_id || units[0]?.id || 1;
  const [batchForm, setBatchForm] = useState<any>({
    unit_id: defaultUnit,
    strain: "Pleurotus ostreatus",
    substrate_batch_id: "",
    formulation_id: "",
    spawn_source: "ECUSTA-HLI Mycology Lab",
    spawn_quantity_kg: 5,
    substrate_dry_kg: 100,
    total_bags: 100,
    current_stage: 2,
    substrate_prep_date: new Date().toISOString().slice(0, 10),
    notes: "",
  });
  const [harvestForm, setHarvestForm] = useState<any>({
    harvest_date: new Date().toISOString().slice(0, 10),
    flush_number: 1,
    fresh_yield_kg: 25,
    quality_grade: "A",
    bags_harvested: 80,
    notes: "",
  });
  const [contamForm, setContamForm] = useState<any>({
    record_date: new Date().toISOString().slice(0, 10),
    record_type: "contamination",
    contaminant_or_cause: "Trichoderma (green mold)",
    affected_bags: 3,
    loss_kg: 2.5,
    severity: "medium",
    action_taken: "Isolated and removed affected bags.",
  });

  const canWrite = ROLE_CAN_WRITE_PROD.has(user.role);

  async function loadAll() {
    setLoading(true);
    try {
      const q = buildUnitQuery(unitId);
      const [b, st, sb, fm, rm] = await Promise.all([
        apiRequest(`/api/v1/production/batches${q}${statusFilter ? `${q ? "&" : "?"}status=${statusFilter}` : ""}`),
        apiRequest(`/api/v1/production/stages`),
        apiRequest(`/api/v1/waste/substrate-batches${q}`),
        apiRequest(`/api/v1/waste/formulations${q}`),
        apiRequest(`/api/v1/production/reminders${q}`),
      ]);
      setBatches(b);
      setStages(st);
      setSubBatches(sb);
      setFormulations(fm);
      setReminders(rm);
    } catch (e: any) {
      notify(e.message, "error");
    } finally {
      setLoading(false);
    }
  }

  async function openDetail(id: number) {
    try {
      const d = await apiRequest(`/api/v1/production/batches/${id}`);
      setDetailBatch(d);
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  useEffect(() => {
    loadAll();
  }, [unitId, statusFilter]);

  async function submitBatch(e: React.FormEvent) {
    e.preventDefault();
    try {
      const res = await apiRequest("/api/v1/production/batches", {
        method: "POST",
        body: JSON.stringify({
          ...batchForm,
          unit_id: Number(batchForm.unit_id),
          substrate_batch_id: batchForm.substrate_batch_id ? Number(batchForm.substrate_batch_id) : null,
          formulation_id: batchForm.formulation_id ? Number(batchForm.formulation_id) : null,
          spawn_quantity_kg: Number(batchForm.spawn_quantity_kg),
          substrate_dry_kg: Number(batchForm.substrate_dry_kg),
          total_bags: Number(batchForm.total_bags),
          current_stage: Number(batchForm.current_stage),
        }),
      });
      setCreateOpen(false);
      notify(`Created production batch ${res.batch_code}.`);
      loadAll();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  async function advanceStage(batch: any, targetStage: number) {
    try {
      await apiRequest(`/api/v1/production/batches/${batch.batch_id}`, {
        method: "PATCH",
        body: JSON.stringify({
          current_stage: targetStage,
          status: targetStage === 9 ? "completed" : "active",
          stage_note: `Updated via production pipeline to stage ${targetStage}`,
        }),
      });
      notify(`${batch.batch_code} moved to stage ${targetStage}.`);
      await Promise.all([loadAll(), openDetail(batch.batch_id)]);
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  async function submitHarvest(e: React.FormEvent) {
    e.preventDefault();
    if (!detailBatch) return;
    try {
      await apiRequest("/api/v1/production/harvests", {
        method: "POST",
        body: JSON.stringify({
          batch_id: detailBatch.batch_id,
          ...harvestForm,
          flush_number: Number(harvestForm.flush_number),
          fresh_yield_kg: Number(harvestForm.fresh_yield_kg),
          bags_harvested: harvestForm.bags_harvested ? Number(harvestForm.bags_harvested) : null,
        }),
      });
      setHarvestModal(false);
      notify(`Harvest logged for ${detailBatch.batch_code} — BE recalculated!`);
      await Promise.all([loadAll(), openDetail(detailBatch.batch_id)]);
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  async function submitContam(e: React.FormEvent) {
    e.preventDefault();
    if (!detailBatch) return;
    try {
      await apiRequest("/api/v1/production/contaminations", {
        method: "POST",
        body: JSON.stringify({
          batch_id: detailBatch.batch_id,
          ...contamForm,
          affected_bags: Number(contamForm.affected_bags),
          loss_kg: Number(contamForm.loss_kg),
        }),
      });
      setContamModal(false);
      notify(`Contamination/loss logged for ${detailBatch.batch_code}.`);
      await Promise.all([loadAll(), openDetail(detailBatch.batch_id)]);
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  if (loading && batches.length === 0) return <LoadingSpinner label="Loading production batches..." />;

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Mushroom Production Management"
        subtitle="Track every batch across all 9 lifecycle stages from waste collection to spent substrate reuse."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <select className="input-field py-1.5 text-xs w-36" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">All Statuses</option>
              <option value="active">Active</option>
              <option value="completed">Completed</option>
            </select>
            <button onClick={() => downloadFile(`/api/v1/production/batches/export.csv${buildUnitQuery(unitId)}`, "production_batches.csv")} className="btn-secondary text-xs">
              <Download className="w-3.5 h-3.5" /> CSV
            </button>
            {canWrite && (
              <button onClick={() => setCreateOpen(true)} className="btn-primary text-xs">
                <Plus className="w-3.5 h-3.5" /> New Batch
              </button>
            )}
          </div>
        }
      />

      {/* Reminders strip */}
      {reminders.length > 0 && (
        <div className="card p-4 bg-coffee-50/60 border-coffee-200">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-coffee-700 mb-2">Production Activity Reminders</div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2">
            {reminders.map((r, i) => (
              <div key={i} className="text-xs text-[#3C4742] bg-white rounded-xl border border-coffee-200/70 px-3 py-2">
                <span className="font-mono font-semibold text-coffee-700">{r.batch_code}</span> · {r.message}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Batch cards */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {batches.map((b) => (
          <div key={b.batch_id} className="card p-5 space-y-3 hover:border-[#CFCAC0] transition cursor-pointer" onClick={() => openDetail(b.batch_id)}>
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-2">
                  <Sprout className="w-4 h-4 text-forest-700" />
                  <span className="font-mono font-bold text-sm text-[#1C2421]">{b.batch_code}</span>
                  <Badge variant={b.status === "completed" ? "forest" : b.status === "active" ? "blue" : "red"}>{b.status}</Badge>
                </div>
                <div className="text-xs text-[#5C6661] mt-0.5">{b.unit_name} · <em>{b.strain}</em></div>
              </div>
              <div className="text-right">
                <div className="text-xs text-[#6E7A74]">Biological Efficiency</div>
                <div className="font-display font-bold text-lg text-forest-700 tabular-nums">{fmtNum(b.biological_efficiency_pct)}%</div>
              </div>
            </div>

            {/* 9-stage mini bar */}
            <div>
              <div className="flex items-center justify-between text-[11px] mb-1">
                <span className="font-medium text-[#3C4742]">Stage {b.current_stage}/9: {b.current_stage_name}</span>
                <span className="text-[#6E7A74]">{b.formulation_code || "Custom"}</span>
              </div>
              <div className="grid grid-cols-9 gap-1">
                {[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => (
                  <div
                    key={n}
                    className={`h-2 rounded-full ${
                      n < b.current_stage ? "bg-forest-600" : n === b.current_stage ? "bg-coffee-500" : "bg-[#EAE6DC]"
                    }`}
                    title={stages.find((s) => s.number === n)?.name || `Stage ${n}`}
                  />
                ))}
              </div>
            </div>

            <div className="grid grid-cols-4 gap-2 pt-1 text-center text-xs">
              <div className="rounded-lg bg-[#F8F6F1] p-2"><div className="text-[10px] text-[#6E7A74]">Dry Sub.</div><div className="font-semibold tabular-nums">{fmtNum(b.substrate_dry_kg, 0)} kg</div></div>
              <div className="rounded-lg bg-forest-50/70 p-2"><div className="text-[10px] text-forest-700">Harvest</div><div className="font-semibold tabular-nums">{fmtNum(b.fresh_yield_kg)} kg</div></div>
              <div className="rounded-lg bg-[#F8F6F1] p-2"><div className="text-[10px] text-[#6E7A74]">Contam.</div><div className="font-semibold tabular-nums">{fmtNum(b.contamination_pct)}%</div></div>
              <div className="rounded-lg bg-[#F8F6F1] p-2"><div className="text-[10px] text-[#6E7A74]">Bags</div><div className="font-semibold tabular-nums">{b.total_bags}</div></div>
            </div>
          </div>
        ))}
      </div>

      {/* Batch Detail Modal */}
      <Modal open={!!detailBatch} onClose={() => setDetailBatch(null)} title={detailBatch ? `Batch ${detailBatch.batch_code}` : ""} maxWidth="max-w-3xl">
        {detailBatch && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="text-sm font-medium">{detailBatch.unit_name}</div>
                <div className="text-xs text-[#6E7A74]">
                  Strain: <em>{detailBatch.strain}</em> · Substrate: {detailBatch.substrate_batch_code || "Unlinked"} · Spawn: {detailBatch.spawn_source} ({detailBatch.spawn_quantity_kg} kg)
                </div>
              </div>
              {canWrite && (
                <div className="flex flex-wrap gap-2">
                  <button onClick={() => setHarvestModal(true)} className="btn-primary text-xs py-1.5">
                    + Log Harvest
                  </button>
                  <button onClick={() => setContamModal(true)} className="btn-secondary text-xs py-1.5">
                    <AlertOctagon className="w-3.5 h-3.5 text-amber-600" /> Log Loss / Mold
                  </button>
                </div>
              )}
            </div>

            {/* 9-stage interactive pipeline */}
            <div className="rounded-xl border border-stone-border p-4 bg-[#FAF9F5]">
              <div className="text-xs font-semibold mb-3">9-Stage Production Lifecycle</div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                {stages.map((s) => {
                  const done = s.number < detailBatch.current_stage;
                  const cur = s.number === detailBatch.current_stage;
                  return (
                    <div
                      key={s.number}
                      className={`rounded-xl border p-2.5 text-xs flex items-center justify-between gap-2 ${
                        cur
                          ? "bg-coffee-50 border-coffee-500 text-coffee-700 font-semibold"
                          : done
                          ? "bg-forest-50 border-forest-200 text-forest-700"
                          : "bg-white border-stone-border text-[#6E7A74]"
                      }`}
                    >
                      <span className="truncate">{s.number}. {s.name}</span>
                      {done && <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />}
                    </div>
                  );
                })}
              </div>
              {canWrite && detailBatch.current_stage < 9 && (
                <div className="mt-3 flex justify-end">
                  <button onClick={() => advanceStage(detailBatch, detailBatch.current_stage + 1)} className="btn-coffee text-xs py-1.5">
                    Advance to Stage {detailBatch.current_stage + 1} <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              )}
            </div>

            {/* Performance KPIs */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center text-xs">
              <div className="card p-3"><div className="text-[#6E7A74]">Fresh Yield</div><div className="text-lg font-bold tabular-nums">{fmtNum(detailBatch.fresh_yield_kg)} kg</div></div>
              <div className="card p-3"><div className="text-[#6E7A74]">Biological Eff.</div><div className="text-lg font-bold text-forest-700 tabular-nums">{fmtNum(detailBatch.biological_efficiency_pct)}%</div></div>
              <div className="card p-3"><div className="text-[#6E7A74]">Contamination</div><div className="text-lg font-bold tabular-nums">{detailBatch.contaminated_bags} bags ({fmtNum(detailBatch.contamination_pct)}%)</div></div>
              <div className="card p-3"><div className="text-[#6E7A74]">Losses</div><div className="text-lg font-bold tabular-nums">{fmtNum(detailBatch.loss_kg)} kg</div></div>
            </div>

            {/* Harvests & Contaminations tables */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <h4 className="text-xs font-semibold mb-2">Harvest Flushes ({detailBatch.harvests?.length || 0})</h4>
                <div className="border border-stone-border rounded-xl overflow-hidden text-xs">
                  <table className="w-full text-left">
                    <thead className="bg-[#FAF9F5] text-[10px] uppercase text-[#5C6661]"><tr><th className="p-2">Date</th><th className="p-2">Flush</th><th className="p-2">Qty</th><th className="p-2">Grade</th></tr></thead>
                    <tbody className="divide-y divide-stone-border">
                      {(detailBatch.harvests || []).map((h: any) => (
                        <tr key={h.id}><td className="p-2 tabular-nums">{h.harvest_date}</td><td className="p-2">#{h.flush_number}</td><td className="p-2 font-semibold tabular-nums">{h.fresh_yield_kg} kg</td><td className="p-2">{h.quality_grade}</td></tr>
                      ))}
                      {(!detailBatch.harvests || detailBatch.harvests.length === 0) && <tr><td colSpan={4} className="p-3 text-center text-[#6E7A74]">No harvests logged yet.</td></tr>}
                    </tbody>
                  </table>
                </div>
              </div>
              <div>
                <h4 className="text-xs font-semibold mb-2">Contamination &amp; Losses ({detailBatch.contaminations?.length || 0})</h4>
                <div className="border border-stone-border rounded-xl overflow-hidden text-xs">
                  <table className="w-full text-left">
                    <thead className="bg-[#FAF9F5] text-[10px] uppercase text-[#5C6661]"><tr><th className="p-2">Date</th><th className="p-2">Cause</th><th className="p-2">Bags</th><th className="p-2">Loss</th></tr></thead>
                    <tbody className="divide-y divide-stone-border">
                      {(detailBatch.contaminations || []).map((c: any) => (
                        <tr key={c.id}><td className="p-2 tabular-nums">{c.record_date}</td><td className="p-2">{c.contaminant_or_cause}</td><td className="p-2">{c.affected_bags}</td><td className="p-2 tabular-nums">{c.loss_kg} kg</td></tr>
                      ))}
                      {(!detailBatch.contaminations || detailBatch.contaminations.length === 0) && <tr><td colSpan={4} className="p-3 text-center text-[#6E7A74]">No contamination or losses recorded.</td></tr>}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          </div>
        )}
      </Modal>

      {/* New Batch Modal */}
      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Create New Mushroom Production Batch">
        <form onSubmit={submitBatch} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label-text">Production Unit</label>
              <select className="input-field" value={batchForm.unit_id} onChange={(e) => setBatchForm({ ...batchForm, unit_id: e.target.value })}>
                {units.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}
              </select>
            </div>
            <div>
              <label className="label-text">Strain</label>
              <select className="input-field" value={batchForm.strain} onChange={(e) => setBatchForm({ ...batchForm, strain: e.target.value })}>
                <option value="Pleurotus ostreatus">Pleurotus ostreatus</option>
                <option value="Pleurotus pulmonarius">Pleurotus pulmonarius</option>
                <option value="Pleurotus florida">Pleurotus florida</option>
              </select>
            </div>
            <div>
              <label className="label-text">Substrate Batch</label>
              <select className="input-field" value={batchForm.substrate_batch_id} onChange={(e) => setBatchForm({ ...batchForm, substrate_batch_id: e.target.value })}>
                <option value="">Optional link...</option>
                {subBatches.map((sb) => <option key={sb.id} value={sb.id}>{sb.batch_code} ({sb.total_dry_kg} kg dry)</option>)}
              </select>
            </div>
            <div>
              <label className="label-text">Formulation</label>
              <select className="input-field" value={batchForm.formulation_id} onChange={(e) => setBatchForm({ ...batchForm, formulation_id: e.target.value })}>
                <option value="">Select formulation...</option>
                {formulations.map((f) => <option key={f.id} value={f.id}>{f.code} – {f.name}</option>)}
              </select>
            </div>
            <div><label className="label-text">Dry Substrate Weight (kg)</label><input type="number" step="0.5" className="input-field" required value={batchForm.substrate_dry_kg} onChange={(e) => setBatchForm({ ...batchForm, substrate_dry_kg: e.target.value })} /></div>
            <div><label className="label-text">Total Bags / Blocks</label><input type="number" className="input-field" required value={batchForm.total_bags} onChange={(e) => setBatchForm({ ...batchForm, total_bags: e.target.value })} /></div>
            <div><label className="label-text">Spawn Source</label><input className="input-field" value={batchForm.spawn_source} onChange={(e) => setBatchForm({ ...batchForm, spawn_source: e.target.value })} /></div>
            <div><label className="label-text">Spawn Qty (kg)</label><input type="number" step="0.5" className="input-field" value={batchForm.spawn_quantity_kg} onChange={(e) => setBatchForm({ ...batchForm, spawn_quantity_kg: e.target.value })} /></div>
          </div>
          <div>
            <label className="label-text">Starting Lifecycle Stage</label>
            <select className="input-field" value={batchForm.current_stage} onChange={(e) => setBatchForm({ ...batchForm, current_stage: e.target.value })}>
              {stages.map((s) => <option key={s.number} value={s.number}>Stage {s.number}: {s.name}</option>)}
            </select>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Create Batch</button>
          </div>
        </form>
      </Modal>

      {/* Log Harvest Modal */}
      <Modal open={harvestModal} onClose={() => setHarvestModal(false)} title="Log Mushroom Harvest Flush">
        <form onSubmit={submitHarvest} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label-text">Harvest Date</label><input type="date" className="input-field" required value={harvestForm.harvest_date} onChange={(e) => setHarvestForm({ ...harvestForm, harvest_date: e.target.value })} /></div>
            <div><label className="label-text">Flush #</label><input type="number" min="1" className="input-field" value={harvestForm.flush_number} onChange={(e) => setHarvestForm({ ...harvestForm, flush_number: e.target.value })} /></div>
            <div><label className="label-text">Fresh Yield (kg)</label><input type="number" step="0.1" className="input-field" required value={harvestForm.fresh_yield_kg} onChange={(e) => setHarvestForm({ ...harvestForm, fresh_yield_kg: e.target.value })} /></div>
            <div>
              <label className="label-text">Quality Grade</label>
              <select className="input-field" value={harvestForm.quality_grade} onChange={(e) => setHarvestForm({ ...harvestForm, quality_grade: e.target.value })}>
                <option value="A">Grade A (Prime)</option>
                <option value="B">Grade B (Standard)</option>
                <option value="C">Grade C (Processing/Dry)</option>
              </select>
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setHarvestModal(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Save Harvest</button>
          </div>
        </form>
      </Modal>

      {/* Log Contamination Modal */}
      <Modal open={contamModal} onClose={() => setContamModal(false)} title="Log Contamination or Production Loss">
        <form onSubmit={submitContam} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label-text">Date</label><input type="date" className="input-field" required value={contamForm.record_date} onChange={(e) => setContamForm({ ...contamForm, record_date: e.target.value })} /></div>
            <div>
              <label className="label-text">Record Type</label>
              <select className="input-field" value={contamForm.record_type} onChange={(e) => setContamForm({ ...contamForm, record_type: e.target.value })}>
                <option value="contamination">Contamination</option>
                <option value="loss">Production / Handling Loss</option>
              </select>
            </div>
          </div>
          <div><label className="label-text">Contaminant or Cause</label><input className="input-field" required value={contamForm.contaminant_or_cause} onChange={(e) => setContamForm({ ...contamForm, contaminant_or_cause: e.target.value })} /></div>
          <div className="grid grid-cols-3 gap-3">
            <div><label className="label-text">Affected Bags</label><input type="number" className="input-field" value={contamForm.affected_bags} onChange={(e) => setContamForm({ ...contamForm, affected_bags: e.target.value })} /></div>
            <div><label className="label-text">Loss (kg)</label><input type="number" step="0.1" className="input-field" value={contamForm.loss_kg} onChange={(e) => setContamForm({ ...contamForm, loss_kg: e.target.value })} /></div>
            <div>
              <label className="label-text">Severity</label>
              <select className="input-field" value={contamForm.severity} onChange={(e) => setContamForm({ ...contamForm, severity: e.target.value })}>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
              </select>
            </div>
          </div>
          <div><label className="label-text">Corrective Action</label><textarea rows={2} className="input-field" value={contamForm.action_taken} onChange={(e) => setContamForm({ ...contamForm, action_taken: e.target.value })} /></div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setContamModal(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-coffee">Save Record</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

