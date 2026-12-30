import React, { useEffect, useState } from "react";
import { ClipboardCheck, Plus, Recycle, ShieldAlert } from "lucide-react";
import { Badge, LoadingSpinner, Modal, SectionHeader, StatCard } from "../components/ui";
import { apiRequest, buildUnitQuery, fmtNum } from "../lib/api";
import { ROLE_CAN_ASSESS_SMS, ROLE_CAN_WRITE_PROD, User } from "../types";

export function SMSPage({
  unitId,
  user,
  notify,
}: {
  unitId: number | null;
  user: User;
  notify: (msg: string, type?: "success" | "error") => void;
}) {
  const [data, setData] = useState<any>(null);
  const [batches, setBatches] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [createOpen, setCreateOpen] = useState(false);
  const [assessItem, setAssessItem] = useState<any>(null);

  const [form, setForm] = useState<any>({
    batch_id: "",
    quantity_generated_kg: 140,
    collection_date: new Date().toISOString().slice(0, 10),
    storage_method: "Covered aerobic compost pit",
    composting_method: "Co-composting with dry leaves",
    reuse_destination: "",
  });

  const canWrite = ROLE_CAN_WRITE_PROD.has(user.role);
  const canAssess = ROLE_CAN_ASSESS_SMS.has(user.role);

  async function loadAll() {
    setLoading(true);
    try {
      const q = buildUnitQuery(unitId);
      const [s, b] = await Promise.all([
        apiRequest(`/api/v1/sms${q}`),
        apiRequest(`/api/v1/production/batches${q}`),
      ]);
      setData(s);
      setBatches(b);
      if (b.length > 0 && !form.batch_id) setForm((prev: any) => ({ ...prev, batch_id: b[0].batch_id }));
    } catch (e: any) {
      notify(e.message, "error");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAll();
  }, [unitId]);

  async function submitCreate(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/api/v1/sms", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          batch_id: Number(form.batch_id),
          quantity_generated_kg: Number(form.quantity_generated_kg),
        }),
      });
      setCreateOpen(false);
      notify("Spent substrate lot logged with status 'Pending Quality Assessment'.");
      loadAll();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  async function submitAssessment(e: React.FormEvent) {
    e.preventDefault();
    if (!assessItem) return;
    try {
      await apiRequest(`/api/v1/sms/${assessItem.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          quality_status: assessItem.quality_status,
          ph_value: assessItem.ph_value ? Number(assessItem.ph_value) : null,
          moisture_pct: assessItem.moisture_pct ? Number(assessItem.moisture_pct) : null,
          maturity_visual_ok: Boolean(assessItem.maturity_visual_ok),
          quality_notes: assessItem.quality_notes,
          reuse_destination: assessItem.reuse_destination,
          quantity_reused_kg: Number(assessItem.quantity_reused_kg || 0),
          quantity_discarded_kg: Number(assessItem.quantity_discarded_kg || 0),
        }),
      });
      setAssessItem(null);
      notify("Spent substrate quality & reuse record updated.");
      loadAll();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  if (loading || !data) return <LoadingSpinner label="Loading spent substrate records..." />;
  const s = data.summary;

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Spent Mushroom Substrate (SMS) Management"
        subtitle="Track post-harvest circular reuse, composting, and mandatory quality/maturity verification."
        actions={
          canWrite ? (
            <button onClick={() => setCreateOpen(true)} className="btn-primary text-xs">
              <Plus className="w-3.5 h-3.5" /> Record Spent Substrate
            </button>
          ) : undefined
        }
      />

      {/* Safety Disclaimer Banner */}
      <div className="rounded-2xl border border-amber-300/80 bg-amber-50 p-4 flex items-start gap-3">
        <ShieldAlert className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
        <div className="text-xs text-amber-900 leading-relaxed">
          <strong className="font-semibold">Quality &amp; Safety Gate:</strong> {s.reuse_safety_notice}
          {" "}The backend API blocks logging agricultural reuse until quality status is marked <code>approved</code>.
        </div>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
        <StatCard label="SMS Generated" value={`${fmtNum(s.total_generated_kg, 0)} kg`} icon={<Recycle className="w-4 h-4" />} tone="coffee" />
        <StatCard label="Reused (Approved)" value={`${fmtNum(s.total_reused_kg, 0)} kg`} tone="forest" />
        <StatCard label="Pending Assessment" value={`${fmtNum(s.pending_assessment_kg, 0)} kg`} tone="amber" />
        <StatCard label="Approved Lot Total" value={`${fmtNum(s.approved_kg, 0)} kg`} tone="blue" />
        <StatCard label="Discarded" value={`${fmtNum(s.total_discarded_kg, 0)} kg`} tone="default" />
      </div>

      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-[#FAF9F5] text-[#4A5550] uppercase tracking-wider text-[10px]">
              <tr>
                <th className="px-4 py-3">Batch</th>
                <th className="px-4 py-3">Date</th>
                <th className="px-4 py-3">Generated</th>
                <th className="px-4 py-3">Composting / Method</th>
                <th className="px-4 py-3">Quality Status</th>
                <th className="px-4 py-3">pH / Moist</th>
                <th className="px-4 py-3">Reused / Discarded</th>
                <th className="px-4 py-3">Destination</th>
                {canAssess && <th className="px-4 py-3 text-right">Assess</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-border">
              {data.records.map((r: any) => (
                <tr key={r.id} className="hover:bg-[#FAF9F5]">
                  <td className="px-4 py-3">
                    <div className="font-mono font-semibold">{r.batch_code}</div>
                    <div className="text-[10px] text-[#6E7A74]">{r.unit_name}</div>
                  </td>
                  <td className="px-4 py-3 tabular-nums">{r.collection_date}</td>
                  <td className="px-4 py-3 tabular-nums font-medium">{fmtNum(r.quantity_generated_kg, 0)} kg</td>
                  <td className="px-4 py-3 max-w-[180px]">{r.composting_method || r.storage_method}</td>
                  <td className="px-4 py-3">
                    <Badge variant={r.quality_status === "approved" ? "forest" : r.quality_status === "pending_assessment" ? "amber" : "red"}>
                      {r.quality_status.replace(/_/g, " ")}
                    </Badge>
                  </td>
                  <td className="px-4 py-3 tabular-nums">
                    {r.ph_value != null ? `pH ${r.ph_value}` : "—"} / {r.moisture_pct != null ? `${r.moisture_pct}%` : "—"}
                  </td>
                  <td className="px-4 py-3 tabular-nums">{fmtNum(r.quantity_reused_kg, 0)} / {fmtNum(r.quantity_discarded_kg, 0)} kg</td>
                  <td className="px-4 py-3 max-w-[170px] text-[#4A5550]">{r.reuse_destination || "TBD"}</td>
                  {canAssess && (
                    <td className="px-4 py-3 text-right">
                      <button onClick={() => setAssessItem({ ...r })} className="btn-secondary text-[11px] py-1 px-2.5">
                        <ClipboardCheck className="w-3.5 h-3.5" /> Review
                      </button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Record Spent Mushroom Substrate">
        <form onSubmit={submitCreate} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label-text">Production Batch</label>
              <select className="input-field" value={form.batch_id} onChange={(e) => setForm({ ...form, batch_id: e.target.value })}>
                {batches.map((b) => <option key={b.batch_id} value={b.batch_id}>{b.batch_code} ({b.unit_name})</option>)}
              </select>
            </div>
            <div><label className="label-text">Collection Date</label><input type="date" className="input-field" required value={form.collection_date} onChange={(e) => setForm({ ...form, collection_date: e.target.value })} /></div>
            <div><label className="label-text">Quantity Generated (kg)</label><input type="number" step="0.5" className="input-field" required value={form.quantity_generated_kg} onChange={(e) => setForm({ ...form, quantity_generated_kg: e.target.value })} /></div>
            <div><label className="label-text">Storage Method</label><input className="input-field" value={form.storage_method} onChange={(e) => setForm({ ...form, storage_method: e.target.value })} /></div>
          </div>
          <div><label className="label-text">Composting / Maturation Method</label><input className="input-field" value={form.composting_method} onChange={(e) => setForm({ ...form, composting_method: e.target.value })} /></div>
          <div><label className="label-text">Planned Reuse Destination</label><input className="input-field" placeholder="e.g. Compost trial / soil amendment" value={form.reuse_destination} onChange={(e) => setForm({ ...form, reuse_destination: e.target.value })} /></div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Log as Pending Assessment</button>
          </div>
        </form>
      </Modal>

      <Modal open={!!assessItem} onClose={() => setAssessItem(null)} title={`Quality & Maturity Assessment · ${assessItem?.batch_code}`}>
        {assessItem && (
          <form onSubmit={submitAssessment} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="label-text">Quality Assessment Status</label>
                <select className="input-field" value={assessItem.quality_status} onChange={(e) => setAssessItem({ ...assessItem, quality_status: e.target.value })}>
                  <option value="pending_assessment">Pending Assessment</option>
                  <option value="approved">Approved for Compost / Soil Amendment</option>
                  <option value="quarantined">Quarantined (needs further curing)</option>
                  <option value="rejected">Rejected (discard)</option>
                </select>
              </div>
              <div><label className="label-text">pH Value (0–14)</label><input type="number" step="0.1" className="input-field" value={assessItem.ph_value ?? ""} onChange={(e) => setAssessItem({ ...assessItem, ph_value: e.target.value })} /></div>
              <div><label className="label-text">Moisture (%)</label><input type="number" step="0.5" className="input-field" value={assessItem.moisture_pct ?? ""} onChange={(e) => setAssessItem({ ...assessItem, moisture_pct: e.target.value })} /></div>
              <div className="flex items-center pt-5">
                <label className="flex items-center gap-2 text-xs">
                  <input type="checkbox" checked={Boolean(assessItem.maturity_visual_ok)} onChange={(e) => setAssessItem({ ...assessItem, maturity_visual_ok: e.target.checked })} />
                  Visual maturity &amp; mold check passed
                </label>
              </div>
              <div><label className="label-text">Qty Reused (kg)</label><input type="number" step="0.5" className="input-field" value={assessItem.quantity_reused_kg} onChange={(e) => setAssessItem({ ...assessItem, quantity_reused_kg: e.target.value })} /></div>
              <div><label className="label-text">Qty Discarded (kg)</label><input type="number" step="0.5" className="input-field" value={assessItem.quantity_discarded_kg} onChange={(e) => setAssessItem({ ...assessItem, quantity_discarded_kg: e.target.value })} /></div>
            </div>
            <div><label className="label-text">Reuse Destination</label><input className="input-field" value={assessItem.reuse_destination || ""} onChange={(e) => setAssessItem({ ...assessItem, reuse_destination: e.target.value })} /></div>
            <div><label className="label-text">Assessment Notes</label><textarea rows={2} className="input-field" value={assessItem.quality_notes || ""} onChange={(e) => setAssessItem({ ...assessItem, quality_notes: e.target.value })} /></div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setAssessItem(null)} className="btn-secondary">Cancel</button>
              <button type="submit" className="btn-primary">Save Assessment</button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}

