import React, { useEffect, useState } from "react";
import { Download, FileBarChart2, FileSpreadsheet, FileText, Leaf, Plus, Users } from "lucide-react";
import { Badge, LoadingSpinner, Modal, SectionHeader, StatCard } from "../components/ui";
import { apiRequest, buildUnitQuery, downloadFile } from "../lib/api";
import { ProductionUnit, ROLE_CAN_GEN_REPORTS, ROLE_CAN_WRITE_PROD, User } from "../types";

export function ImpactReportsPage({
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
  const [subTab, setSubTab] = useState<"indicators" | "training" | "reports">("indicators");
  const [envData, setEnvData] = useState<any>(null);
  const [training, setTraining] = useState<any[]>([]);
  const [reports, setReports] = useState<any[]>([]);
  const [baselines, setBaselines] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const [trnOpen, setTrnOpen] = useState(false);
  const [rptOpen, setRptOpen] = useState(false);
  const [blOpen, setBlOpen] = useState(false);

  const defaultUnit = unitId || user.unit_id || units[0]?.id || 1;
  const today = new Date().toISOString().slice(0, 10);
  const monthStart = `${today.slice(0, 7)}-01`;

  const [trnForm, setTrnForm] = useState<any>({
    unit_id: defaultUnit, title: "", session_date: today, topic: "Substrate & Hygiene",
    facilitator: user.full_name, women_count: 15, youth_count: 10, men_count: 5, location: "Hawassa Zuria",
  });
  const [rptForm, setRptForm] = useState<any>({
    report_type: "monthly", title: "", period_start: monthStart, period_end: today, unit_id: unitId || "",
  });
  const [blForm, setBlForm] = useState<any>({
    baseline_date: today, unmanaged_waste_kg_per_month: 1850, evidence_source: "", verified: false, notes: "",
  });

  const canWrite = ROLE_CAN_WRITE_PROD.has(user.role);
  const canGen = ROLE_CAN_GEN_REPORTS.has(user.role);
  const canEditBaseline = user.role === "admin" || user.role === "project_manager" || user.role === "technical_officer";

  async function loadAll() {
    setLoading(true);
    try {
      const q = buildUnitQuery(unitId);
      const [e, t, r, b] = await Promise.all([
        apiRequest(`/api/v1/environmental/indicators${q}`),
        apiRequest(`/api/v1/environmental/training${q}`),
        apiRequest(`/api/v1/reports${q}`),
        apiRequest(`/api/v1/environmental/baselines`),
      ]);
      setEnvData(e);
      setTraining(t);
      setReports(r);
      setBaselines(b);
    } catch (e: any) {
      notify(e.message, "error");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAll();
  }, [unitId]);

  async function submitTraining(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/api/v1/environmental/training", {
        method: "POST",
        body: JSON.stringify({
          ...trnForm,
          unit_id: Number(trnForm.unit_id),
          women_count: Number(trnForm.women_count),
          youth_count: Number(trnForm.youth_count),
          men_count: Number(trnForm.men_count),
        }),
      });
      setTrnOpen(false);
      notify("Training session recorded (PII-protected aggregate counts).");
      loadAll();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  async function submitReport(e: React.FormEvent) {
    e.preventDefault();
    try {
      const res = await apiRequest("/api/v1/reports/generate", {
        method: "POST",
        body: JSON.stringify({
          report_type: rptForm.report_type,
          title: rptForm.title || null,
          period_start: rptForm.period_start,
          period_end: rptForm.period_end,
          unit_id: rptForm.unit_id ? Number(rptForm.unit_id) : null,
        }),
      });
      setRptOpen(false);
      notify(`Report ${res.report_code} generated — ready for CSV/PDF export.`);
      setSubTab("reports");
      loadAll();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  async function submitBaseline(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/api/v1/environmental/baselines", {
        method: "POST",
        body: JSON.stringify({
          ...blForm,
          unmanaged_waste_kg_per_month: Number(blForm.unmanaged_waste_kg_per_month),
        }),
      });
      setBlOpen(false);
      notify("Waste baseline evidence saved.");
      loadAll();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  if (loading || !envData) return <LoadingSpinner label="Calculating GEF SGP environmental indicators..." />;

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Environmental Impact & Project Reporting"
        subtitle="Automated tracking of all 10 GEF SGP OP8 circular bioeconomy indicators with CSV & PDF exports."
        actions={
          <div className="flex flex-wrap gap-2">
            {canGen && (
              <button onClick={() => setRptOpen(true)} className="btn-primary text-xs">
                <FileBarChart2 className="w-3.5 h-3.5" /> Generate Report
              </button>
            )}
          </div>
        }
      />

      <div className="flex flex-wrap gap-1.5 border-b border-stone-border pb-2.5">
        {[
          ["indicators", "10 Project Indicators"],
          ["training", `Women & Youth Training (${training.length})`],
          ["reports", `Generated Reports (${reports.length})`],
        ].map(([k, label]) => (
          <button
            key={k}
            onClick={() => setSubTab(k as any)}
            className={`px-3.5 py-1.5 rounded-xl text-xs font-medium transition ${
              subTab === k ? "bg-forest-700 text-white" : "bg-white border border-stone-border text-[#4A5550] hover:bg-[#F3F1EA]"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {subTab === "indicators" && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-2 gap-3">
            {envData.indicators.map((ind: any) => (
              <div key={ind.number} className="card p-4 flex items-start gap-3.5">
                <div className="w-8 h-8 rounded-xl bg-forest-50 text-forest-700 font-display font-bold text-sm flex items-center justify-center shrink-0">
                  {ind.number}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="text-xs font-medium text-[#4A5550]">{ind.label}</div>
                  <div className="flex items-baseline gap-2 mt-1">
                    <span className="text-2xl font-display font-bold text-[#1C2421] tabular-nums">{ind.value}</span>
                    <span className="text-xs text-[#6E7A74]">{ind.unit}</span>
                    {ind.number === 10 && (
                      <Badge variant={ind.has_verified_baseline ? "forest" : "amber"}>
                        {ind.has_verified_baseline ? "Baseline Verified" : "Pending Field Verification"}
                      </Badge>
                    )}
                  </div>
                  {ind.detail && <p className="text-[11px] text-[#6E7A74] mt-1 leading-snug">{ind.detail}</p>}
                </div>
              </div>
            ))}
          </div>

          {/* Baseline Evidence Card */}
          <div className="card p-5 space-y-3">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-sm font-display font-semibold flex items-center gap-2">
                  <Leaf className="w-4 h-4 text-forest-700" /> Indicator #10 Baseline Evidence Ledger
                </h3>
                <p className="text-xs text-[#6E7A74]">Estimated unmanaged waste reduction requires documented baseline evidence.</p>
              </div>
              {canEditBaseline && (
                <button onClick={() => setBlOpen(true)} className="btn-secondary text-xs">
                  <Plus className="w-3.5 h-3.5" /> Add Baseline Evidence
                </button>
              )}
            </div>
            <div className="divide-y divide-stone-border text-xs">
              {baselines.map((b) => (
                <div key={b.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-medium">{b.evidence_source}</span>
                    <span className="text-[#6E7A74]"> · {b.baseline_date} · {b.unmanaged_waste_kg_per_month} kg/month unmanaged</span>
                  </div>
                  <Badge variant={b.verified ? "forest" : "amber"}>{b.verified ? "Verified" : "Unverified Estimate"}</Badge>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {subTab === "training" && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <StatCard label="Women Trained" value={envData.women_trained} icon={<Users className="w-4 h-4" />} tone="forest" />
            <StatCard label="Youth Trained" value={envData.youth_trained} tone="coffee" />
            <StatCard label="Women & Youth Combined" value={envData.women_and_youth_trained} tone="forest" />
            <StatCard label="Men Trained" value={envData.men_trained} tone="default" />
          </div>
          <div className="card overflow-hidden">
            <div className="px-5 py-3.5 border-b border-stone-border flex items-center justify-between">
              <div className="text-xs text-[#5C6661]">Aggregate counts stored to protect participant personal information (Section 12).</div>
              {canWrite && (
                <button onClick={() => setTrnOpen(true)} className="btn-primary text-xs">
                  <Plus className="w-3.5 h-3.5" /> Log Training Session
                </button>
              )}
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-[#FAF9F5] text-[10px] uppercase text-[#5C6661]">
                  <tr><th className="px-4 py-3">Code</th><th className="px-4 py-3">Date</th><th className="px-4 py-3">Session Title</th><th className="px-4 py-3">Unit</th><th className="px-4 py-3">Women</th><th className="px-4 py-3">Youth</th><th className="px-4 py-3">Men</th><th className="px-4 py-3">Total</th></tr>
                </thead>
                <tbody className="divide-y divide-stone-border">
                  {training.map((t) => (
                    <tr key={t.id} className="hover:bg-[#FAF9F5]">
                      <td className="px-4 py-2.5 font-mono font-semibold">{t.session_code}</td>
                      <td className="px-4 py-2.5 tabular-nums">{t.session_date}</td>
                      <td className="px-4 py-2.5"><div className="font-medium">{t.title}</div><div className="text-[10px] text-[#6E7A74]">{t.facilitator} · {t.location}</div></td>
                      <td className="px-4 py-2.5">{t.unit_name}</td>
                      <td className="px-4 py-2.5 tabular-nums font-medium">{t.women_count}</td>
                      <td className="px-4 py-2.5 tabular-nums font-medium">{t.youth_count}</td>
                      <td className="px-4 py-2.5 tabular-nums">{t.men_count}</td>
                      <td className="px-4 py-2.5 tabular-nums font-bold text-forest-700">{t.total_participants}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {subTab === "reports" && (
        <div className="grid grid-cols-1 gap-3">
          {reports.map((r) => (
            <div key={r.id} className="card p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2 mb-1">
                  <FileText className="w-4 h-4 text-forest-700" />
                  <span className="font-mono text-xs font-semibold text-coffee-700">{r.report_code}</span>
                  <Badge variant="forest">{r.report_type}</Badge>
                  <Badge variant="neutral">{r.unit_name}</Badge>
                </div>
                <div className="font-display font-semibold text-sm">{r.title}</div>
                <div className="text-xs text-[#6E7A74] mt-0.5">Period: {r.period_start} to {r.period_end}</div>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <button onClick={() => downloadFile(`/api/v1/reports/${r.id}/export.csv`, `${r.report_code}.csv`)} className="btn-secondary text-xs">
                  <FileSpreadsheet className="w-3.5 h-3.5" /> CSV
                </button>
                <button onClick={() => downloadFile(`/api/v1/reports/${r.id}/export.pdf`, `${r.report_code}.pdf`)} className="btn-primary text-xs">
                  <Download className="w-3.5 h-3.5" /> PDF Report
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Generate Report Modal */}
      <Modal open={rptOpen} onClose={() => setRptOpen(false)} title="Generate Project Performance Report">
        <form onSubmit={submitReport} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label-text">Report Type</label>
              <select className="input-field" value={rptForm.report_type} onChange={(e) => setRptForm({ ...rptForm, report_type: e.target.value })}>
                <option value="monthly">Monthly</option>
                <option value="quarterly">Quarterly</option>
                <option value="annual">Annual</option>
                <option value="custom">Custom Period</option>
              </select>
            </div>
            <div>
              <label className="label-text">Scope</label>
              <select className="input-field" value={rptForm.unit_id} onChange={(e) => setRptForm({ ...rptForm, unit_id: e.target.value })}>
                <option value="">Project-Wide (All Units)</option>
                {units.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}
              </select>
            </div>
            <div><label className="label-text">Period Start</label><input type="date" className="input-field" required value={rptForm.period_start} onChange={(e) => setRptForm({ ...rptForm, period_start: e.target.value })} /></div>
            <div><label className="label-text">Period End</label><input type="date" className="input-field" required value={rptForm.period_end} onChange={(e) => setRptForm({ ...rptForm, period_end: e.target.value })} /></div>
          </div>
          <div><label className="label-text">Custom Title (optional)</label><input className="input-field" placeholder="Auto-generated if left blank" value={rptForm.title} onChange={(e) => setRptForm({ ...rptForm, title: e.target.value })} /></div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setRptOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Generate Snapshot</button>
          </div>
        </form>
      </Modal>

      {/* Training Modal */}
      <Modal open={trnOpen} onClose={() => setTrnOpen(false)} title="Log Capacity-Building / Training Session">
        <form onSubmit={submitTraining} className="space-y-3">
          <div><label className="label-text">Session Title</label><input className="input-field" required value={trnForm.title} onChange={(e) => setTrnForm({ ...trnForm, title: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label-text">Unit</label><select className="input-field" value={trnForm.unit_id} onChange={(e) => setTrnForm({ ...trnForm, unit_id: e.target.value })}>{units.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</select></div>
            <div><label className="label-text">Date</label><input type="date" className="input-field" required value={trnForm.session_date} onChange={(e) => setTrnForm({ ...trnForm, session_date: e.target.value })} /></div>
            <div><label className="label-text">Facilitator</label><input className="input-field" required value={trnForm.facilitator} onChange={(e) => setTrnForm({ ...trnForm, facilitator: e.target.value })} /></div>
            <div><label className="label-text">Location</label><input className="input-field" required value={trnForm.location} onChange={(e) => setTrnForm({ ...trnForm, location: e.target.value })} /></div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div><label className="label-text">Women Count</label><input type="number" min="0" className="input-field" value={trnForm.women_count} onChange={(e) => setTrnForm({ ...trnForm, women_count: e.target.value })} /></div>
            <div><label className="label-text">Youth Count</label><input type="number" min="0" className="input-field" value={trnForm.youth_count} onChange={(e) => setTrnForm({ ...trnForm, youth_count: e.target.value })} /></div>
            <div><label className="label-text">Men Count</label><input type="number" min="0" className="input-field" value={trnForm.men_count} onChange={(e) => setTrnForm({ ...trnForm, men_count: e.target.value })} /></div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setTrnOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Save Training Session</button>
          </div>
        </form>
      </Modal>

      {/* Baseline Modal */}
      <Modal open={blOpen} onClose={() => setBlOpen(false)} title="Record Unmanaged Waste Baseline Evidence">
        <form onSubmit={submitBaseline} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label-text">Baseline Date</label><input type="date" className="input-field" required value={blForm.baseline_date} onChange={(e) => setBlForm({ ...blForm, baseline_date: e.target.value })} /></div>
            <div><label className="label-text">Unmanaged Waste (kg/month)</label><input type="number" step="10" className="input-field" required value={blForm.unmanaged_waste_kg_per_month} onChange={(e) => setBlForm({ ...blForm, unmanaged_waste_kg_per_month: e.target.value })} /></div>
          </div>
          <div><label className="label-text">Evidence Source / Survey Reference</label><input className="input-field" required value={blForm.evidence_source} onChange={(e) => setBlForm({ ...blForm, evidence_source: e.target.value })} /></div>
          <label className="flex items-center gap-2 text-xs"><input type="checkbox" checked={blForm.verified} onChange={(e) => setBlForm({ ...blForm, verified: e.target.checked })} /> Verified by field survey / institutional review</label>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setBlOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Save Evidence</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

