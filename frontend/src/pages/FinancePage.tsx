import React, { useEffect, useState } from "react";
import { Banknote, Download, Plus, Receipt, TrendingUp } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Badge, LoadingSpinner, Modal, SectionHeader, StatCard } from "../components/ui";
import { apiRequest, buildUnitQuery, downloadFile, fmtETB, fmtNum } from "../lib/api";
import { ProductionUnit, ROLE_CAN_WRITE_PROD, User } from "../types";

export function FinancePage({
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
  const [subTab, setSubTab] = useState<"overview" | "sales" | "expenses">("overview");
  const [summary, setSummary] = useState<any>(null);
  const [sales, setSales] = useState<any[]>([]);
  const [expenses, setExpenses] = useState<any[]>([]);
  const [batches, setBatches] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const [saleOpen, setSaleOpen] = useState(false);
  const [expOpen, setExpOpen] = useState(false);

  const defaultUnit = unitId || user.unit_id || units[0]?.id || 1;
  const [saleForm, setSaleForm] = useState<any>({
    unit_id: defaultUnit, batch_id: "", product_name: "Fresh Oyster Mushroom",
    product_type: "fresh_oyster", sale_date: new Date().toISOString().slice(0, 10),
    quantity_sold_kg: 15, quantity_retained_kg: 1, quantity_spoiled_kg: 0,
    unit_price_etb: 440, buyer_name: "", buyer_type: "local_market",
  });
  const [expForm, setExpForm] = useState<any>({
    unit_id: defaultUnit, batch_id: "", expense_date: new Date().toISOString().slice(0, 10),
    category: "packaging_transport", cost_type: "variable", description: "", amount_etb: 1500, receipt_ref: "",
  });

  const canWrite = ROLE_CAN_WRITE_PROD.has(user.role);

  async function loadAll() {
    setLoading(true);
    try {
      const q = buildUnitQuery(unitId);
      const [sm, sl, ex, bt] = await Promise.all([
        apiRequest(`/api/v1/finance/summary${q}`),
        apiRequest(`/api/v1/finance/sales${q}`),
        apiRequest(`/api/v1/finance/expenses${q}`),
        apiRequest(`/api/v1/production/batches${q}`),
      ]);
      setSummary(sm);
      setSales(sl);
      setExpenses(ex);
      setBatches(bt);
    } catch (e: any) {
      notify(e.message, "error");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAll();
  }, [unitId]);

  async function submitSale(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/api/v1/finance/sales", {
        method: "POST",
        body: JSON.stringify({
          ...saleForm,
          unit_id: Number(saleForm.unit_id),
          batch_id: saleForm.batch_id ? Number(saleForm.batch_id) : null,
          quantity_sold_kg: Number(saleForm.quantity_sold_kg),
          quantity_retained_kg: Number(saleForm.quantity_retained_kg),
          quantity_spoiled_kg: Number(saleForm.quantity_spoiled_kg),
          unit_price_etb: Number(saleForm.unit_price_etb),
        }),
      });
      setSaleOpen(false);
      notify("Sale recorded and revenue updated.");
      loadAll();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  async function submitExp(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/api/v1/finance/expenses", {
        method: "POST",
        body: JSON.stringify({
          ...expForm,
          unit_id: Number(expForm.unit_id),
          batch_id: expForm.batch_id ? Number(expForm.batch_id) : null,
          amount_etb: Number(expForm.amount_etb),
        }),
      });
      setExpOpen(false);
      notify("Expense recorded.");
      loadAll();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  if (loading || !summary) return <LoadingSpinner label="Loading enterprise & market ledger..." />;

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Market & Enterprise Management"
        subtitle="Track mushroom sales, operating expenses, gross margins, unsold harvest, and break-even volume (ETB)."
        actions={
          <div className="flex flex-wrap gap-2">
            <button onClick={() => downloadFile(`/api/v1/finance/sales/export.csv${buildUnitQuery(unitId)}`, "sales.csv")} className="btn-secondary text-xs">
              <Download className="w-3.5 h-3.5" /> Sales CSV
            </button>
            <button onClick={() => downloadFile(`/api/v1/finance/expenses/export.csv${buildUnitQuery(unitId)}`, "expenses.csv")} className="btn-secondary text-xs">
              <Download className="w-3.5 h-3.5" /> Expenses CSV
            </button>
            {canWrite && (
              <>
                <button onClick={() => setExpOpen(true)} className="btn-secondary text-xs">
                  <Receipt className="w-3.5 h-3.5" /> Log Expense
                </button>
                <button onClick={() => setSaleOpen(true)} className="btn-primary text-xs">
                  <Plus className="w-3.5 h-3.5" /> Record Sale
                </button>
              </>
            )}
          </div>
        }
      />

      <div className="grid grid-cols-2 lg:grid-cols-6 gap-3">
        <StatCard label="Total Sales Revenue" value={fmtETB(summary.total_sales_revenue_etb)} icon={<Banknote className="w-4 h-4" />} tone="forest" />
        <StatCard label="Total Expenses" value={fmtETB(summary.total_expenses_etb)} subtext={`Var: ${fmtETB(summary.variable_expenses_etb)}`} tone="coffee" />
        <StatCard label="Gross Operating Margin" value={fmtETB(summary.gross_operating_margin_etb)} subtext={`${fmtNum(summary.gross_operating_margin_pct)}% margin`} icon={<TrendingUp className="w-4 h-4" />} tone={summary.gross_operating_margin_etb >= 0 ? "forest" : "red"} />
        <StatCard label="Avg Selling Price" value={`${fmtNum(summary.avg_selling_price_etb_per_kg, 0)} ETB/kg`} tone="blue" />
        <StatCard label="Unsold Production" value={`${fmtNum(summary.unsold_production_kg)} kg`} subtext={`Sold: ${fmtNum(summary.total_sold_kg)} kg`} tone="amber" />
        <StatCard label="Break-Even Volume" value={summary.break_even_volume_kg != null ? `${summary.break_even_volume_kg} kg` : "N/A"} subtext="See formula note below" tone="default" />
      </div>

      <div className="flex flex-wrap gap-1.5 border-b border-stone-border pb-2.5">
        {[["overview", "Profitability & Break-Even"], ["sales", `Sales Ledger (${sales.length})`], ["expenses", `Expenses (${expenses.length})`]].map(([k, label]) => (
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

      {subTab === "overview" && (
        <div className="space-y-4">
          <div className="rounded-xl bg-[#FAF9F5] border border-stone-border px-4 py-3 text-xs text-[#4A5550]">
            <strong className="text-[#1C2421]">Break-Even Methodology:</strong> {summary.break_even_note}
            {" "} · Avg Cost/Batch: <strong>{fmtETB(summary.avg_cost_per_batch_etb)}</strong> · Avg Revenue/Batch: <strong>{fmtETB(summary.avg_revenue_per_batch_etb)}</strong>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="card p-5">
              <h3 className="text-sm font-display font-semibold mb-3">Monthly Revenue vs Expenses (ETB)</h3>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={summary.monthly_series}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#ECE9E0" />
                    <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(v: any) => fmtETB(v)} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="revenue_etb" name="Revenue (ETB)" fill="#1F4E3D" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="expenses_etb" name="Expenses (ETB)" fill="#8B5A2B" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
            <div className="card p-5">
              <h3 className="text-sm font-display font-semibold mb-3">Expenses by Category (ETB)</h3>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={summary.expenses_by_category} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" stroke="#ECE9E0" />
                    <XAxis type="number" tick={{ fontSize: 10 }} />
                    <YAxis type="category" dataKey="category" width={120} tick={{ fontSize: 10 }} tickFormatter={(v) => String(v).replace(/_/g, " ")} />
                    <Tooltip formatter={(v: any) => fmtETB(v)} />
                    <Bar dataKey="amount_etb" fill="#A36B38" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="card overflow-hidden">
            <div className="px-5 py-3.5 border-b border-stone-border"><h3 className="text-sm font-display font-semibold">Per-Batch Cost &amp; Revenue</h3></div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-[#FAF9F5] text-[10px] uppercase text-[#5C6661]">
                  <tr><th className="px-4 py-3">Batch</th><th className="px-4 py-3">Unit</th><th className="px-4 py-3">Sold (kg)</th><th className="px-4 py-3">Revenue</th><th className="px-4 py-3">Direct Cost</th><th className="px-4 py-3">Gross Margin</th><th className="px-4 py-3">Margin %</th></tr>
                </thead>
                <tbody className="divide-y divide-stone-border">
                  {summary.per_batch.map((p: any) => (
                    <tr key={p.batch_id} className="hover:bg-[#FAF9F5]">
                      <td className="px-4 py-2.5 font-mono font-semibold">{p.batch_code}</td>
                      <td className="px-4 py-2.5">{p.unit_name}</td>
                      <td className="px-4 py-2.5 tabular-nums">{fmtNum(p.quantity_sold_kg)} kg</td>
                      <td className="px-4 py-2.5 tabular-nums">{fmtETB(p.revenue_etb)}</td>
                      <td className="px-4 py-2.5 tabular-nums">{fmtETB(p.cost_etb)}</td>
                      <td className={`px-4 py-2.5 tabular-nums font-semibold ${p.margin_etb >= 0 ? "text-forest-700" : "text-red-700"}`}>{fmtETB(p.margin_etb)}</td>
                      <td className="px-4 py-2.5 tabular-nums">{fmtNum(p.margin_pct)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {subTab === "sales" && (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-[#FAF9F5] text-[10px] uppercase text-[#5C6661]">
                <tr><th className="px-4 py-3">Code</th><th className="px-4 py-3">Date</th><th className="px-4 py-3">Product</th><th className="px-4 py-3">Batch</th><th className="px-4 py-3">Sold</th><th className="px-4 py-3">Ret./Spoil</th><th className="px-4 py-3">Price</th><th className="px-4 py-3">Revenue</th><th className="px-4 py-3">Buyer</th></tr>
              </thead>
              <tbody className="divide-y divide-stone-border">
                {sales.map((s) => (
                  <tr key={s.id} className="hover:bg-[#FAF9F5]">
                    <td className="px-4 py-2.5 font-mono font-semibold">{s.sale_code}</td>
                    <td className="px-4 py-2.5 tabular-nums">{s.sale_date}</td>
                    <td className="px-4 py-2.5">{s.product_name}</td>
                    <td className="px-4 py-2.5 font-mono">{s.batch_code || "—"}</td>
                    <td className="px-4 py-2.5 tabular-nums font-medium">{s.quantity_sold_kg} kg</td>
                    <td className="px-4 py-2.5 tabular-nums text-[#6E7A74]">{s.quantity_retained_kg} / {s.quantity_spoiled_kg} kg</td>
                    <td className="px-4 py-2.5 tabular-nums">{s.unit_price_etb} ETB</td>
                    <td className="px-4 py-2.5 tabular-nums font-semibold text-forest-700">{fmtETB(s.revenue_etb)}</td>
                    <td className="px-4 py-2.5">{s.buyer_name}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {subTab === "expenses" && (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-[#FAF9F5] text-[10px] uppercase text-[#5C6661]">
                <tr><th className="px-4 py-3">Code</th><th className="px-4 py-3">Date</th><th className="px-4 py-3">Category</th><th className="px-4 py-3">Type</th><th className="px-4 py-3">Description</th><th className="px-4 py-3">Batch</th><th className="px-4 py-3">Amount</th></tr>
              </thead>
              <tbody className="divide-y divide-stone-border">
                {expenses.map((e) => (
                  <tr key={e.id} className="hover:bg-[#FAF9F5]">
                    <td className="px-4 py-2.5 font-mono font-semibold">{e.expense_code}</td>
                    <td className="px-4 py-2.5 tabular-nums">{e.expense_date}</td>
                    <td className="px-4 py-2.5">{e.category.replace(/_/g, " ")}</td>
                    <td className="px-4 py-2.5"><Badge variant={e.cost_type === "fixed" ? "blue" : "neutral"}>{e.cost_type}</Badge></td>
                    <td className="px-4 py-2.5">{e.description}</td>
                    <td className="px-4 py-2.5 font-mono">{e.batch_code || "Overhead"}</td>
                    <td className="px-4 py-2.5 tabular-nums font-semibold">{fmtETB(e.amount_etb)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Sale Modal */}
      <Modal open={saleOpen} onClose={() => setSaleOpen(false)} title="Record Mushroom Sale">
        <form onSubmit={submitSale} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label-text">Unit</label><select className="input-field" value={saleForm.unit_id} onChange={(e) => setSaleForm({ ...saleForm, unit_id: e.target.value })}>{units.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</select></div>
            <div><label className="label-text">Batch (optional)</label><select className="input-field" value={saleForm.batch_id} onChange={(e) => setSaleForm({ ...saleForm, batch_id: e.target.value })}><option value="">Unlinked</option>{batches.map((b) => <option key={b.batch_id} value={b.batch_id}>{b.batch_code}</option>)}</select></div>
            <div><label className="label-text">Product Name</label><input className="input-field" value={saleForm.product_name} onChange={(e) => setSaleForm({ ...saleForm, product_name: e.target.value })} /></div>
            <div><label className="label-text">Sale Date</label><input type="date" className="input-field" required value={saleForm.sale_date} onChange={(e) => setSaleForm({ ...saleForm, sale_date: e.target.value })} /></div>
            <div><label className="label-text">Qty Sold (kg)</label><input type="number" step="0.5" className="input-field" required value={saleForm.quantity_sold_kg} onChange={(e) => setSaleForm({ ...saleForm, quantity_sold_kg: e.target.value })} /></div>
            <div><label className="label-text">Unit Price (ETB/kg)</label><input type="number" step="1" className="input-field" required value={saleForm.unit_price_etb} onChange={(e) => setSaleForm({ ...saleForm, unit_price_etb: e.target.value })} /></div>
            <div><label className="label-text">Retained/Consumed (kg)</label><input type="number" step="0.5" className="input-field" value={saleForm.quantity_retained_kg} onChange={(e) => setSaleForm({ ...saleForm, quantity_retained_kg: e.target.value })} /></div>
            <div><label className="label-text">Lost/Spoiled (kg)</label><input type="number" step="0.5" className="input-field" value={saleForm.quantity_spoiled_kg} onChange={(e) => setSaleForm({ ...saleForm, quantity_spoiled_kg: e.target.value })} /></div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label-text">Buyer Name</label><input className="input-field" required placeholder="e.g. Hawassa Central Market" value={saleForm.buyer_name} onChange={(e) => setSaleForm({ ...saleForm, buyer_name: e.target.value })} /></div>
            <div>
              <label className="label-text">Buyer Type</label>
              <select className="input-field" value={saleForm.buyer_type} onChange={(e) => setSaleForm({ ...saleForm, buyer_type: e.target.value })}>
                <option value="local_market">Local Market</option>
                <option value="hotel_restaurant">Hotel / Restaurant</option>
                <option value="institution">Institution / Canteen</option>
                <option value="retailer">Retailer</option>
                <option value="direct">Direct / Household</option>
              </select>
            </div>
          </div>
          <div className="text-right text-xs text-forest-700 font-semibold">
            Calculated Revenue: {fmtETB((Number(saleForm.quantity_sold_kg) || 0) * (Number(saleForm.unit_price_etb) || 0))}
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setSaleOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Save Sale</button>
          </div>
        </form>
      </Modal>

      {/* Expense Modal */}
      <Modal open={expOpen} onClose={() => setExpOpen(false)} title="Record Production or Operating Expense">
        <form onSubmit={submitExp} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label-text">Unit</label><select className="input-field" value={expForm.unit_id} onChange={(e) => setExpForm({ ...expForm, unit_id: e.target.value })}>{units.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</select></div>
            <div><label className="label-text">Batch (optional)</label><select className="input-field" value={expForm.batch_id} onChange={(e) => setExpForm({ ...expForm, batch_id: e.target.value })}><option value="">Unit Overhead</option>{batches.map((b) => <option key={b.batch_id} value={b.batch_id}>{b.batch_code}</option>)}</select></div>
            <div>
              <label className="label-text">Category</label>
              <select className="input-field" value={expForm.category} onChange={(e) => setExpForm({ ...expForm, category: e.target.value })}>
                <option value="substrate_collection">Substrate &amp; collection</option>
                <option value="spawn">Grain spawn</option>
                <option value="pasteurization_fuel">Pasteurization fuel</option>
                <option value="packaging_transport">Packaging &amp; transport</option>
                <option value="labor">Labor</option>
                <option value="water_utilities">Water &amp; utilities</option>
                <option value="equipment_maintenance">Equipment maintenance</option>
                <option value="other">Other</option>
              </select>
            </div>
            <div>
              <label className="label-text">Cost Type</label>
              <select className="input-field" value={expForm.cost_type} onChange={(e) => setExpForm({ ...expForm, cost_type: e.target.value })}>
                <option value="variable">Variable (scales with batch)</option>
                <option value="fixed">Fixed (overhead)</option>
              </select>
            </div>
            <div><label className="label-text">Date</label><input type="date" className="input-field" required value={expForm.expense_date} onChange={(e) => setExpForm({ ...expForm, expense_date: e.target.value })} /></div>
            <div><label className="label-text">Amount (ETB)</label><input type="number" step="1" className="input-field" required value={expForm.amount_etb} onChange={(e) => setExpForm({ ...expForm, amount_etb: e.target.value })} /></div>
          </div>
          <div><label className="label-text">Description</label><input className="input-field" required placeholder="e.g. Ventilated trays & delivery" value={expForm.description} onChange={(e) => setExpForm({ ...expForm, description: e.target.value })} /></div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setExpOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-coffee">Save Expense</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

