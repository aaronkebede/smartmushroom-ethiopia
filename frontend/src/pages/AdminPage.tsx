import React, { useEffect, useState } from "react";
import { Building2, Cpu, DatabaseBackup, Plus, RefreshCw, Shield, Trash2, UserPlus } from "lucide-react";
import { Badge, LoadingSpinner, Modal, SectionHeader } from "../components/ui";
import { apiRequest, downloadFile, fmtDateTime } from "../lib/api";
import { ProductionUnit, ROLE_CAN_ADMIN_USERS, ROLE_CAN_VIEW_AUDIT, User } from "../types";

export function AdminPage({
  user,
  units,
  onUnitsChanged,
  notify,
}: {
  user: User;
  units: ProductionUnit[];
  onUnitsChanged: () => void;
  notify: (msg: string, type?: "success" | "error") => void;
}) {
  const isAdmin = ROLE_CAN_ADMIN_USERS.has(user.role);
  const canAudit = ROLE_CAN_VIEW_AUDIT.has(user.role);
  const [subTab, setSubTab] = useState<"hardware" | "users" | "units" | "audit">(isAdmin ? "users" : "hardware");
  const [users, setUsers] = useState<any[]>([]);
  const [logs, setLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  const [userOpen, setUserOpen] = useState(false);
  const [unitOpen, setUnitOpen] = useState(false);
  const [userForm, setUserForm] = useState<any>({ username: "", email: "", full_name: "", password: "", role: "community_leader", unit_id: units[0]?.id || 1 });
  const [unitForm, setUnitForm] = useState<any>({ code: "", name: "", unit_type: "community_unit", location: "", district: "Hawassa Zuria", capacity_bags: 400, lead_contact_name: "" });

  async function loadAdminData() {
    if (!canAudit) return;
    setLoading(true);
    try {
      const [u, l] = await Promise.all([
        apiRequest("/api/v1/admin/users"),
        apiRequest("/api/v1/admin/audit-logs?limit=100"),
      ]);
      setUsers(u);
      setLogs(l);
    } catch (e: any) {
      notify(e.message, "error");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAdminData();
  }, []);

  async function createUser(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/api/v1/admin/users", {
        method: "POST",
        body: JSON.stringify({
          ...userForm,
          unit_id: ["community_leader", "data_entry"].includes(userForm.role) ? Number(userForm.unit_id) : null,
        }),
      });
      setUserOpen(false);
      setUserForm({ username: "", email: "", full_name: "", password: "", role: "community_leader", unit_id: units[0]?.id || 1 });
      notify("User account created.");
      loadAdminData();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  async function toggleUser(target: any) {
    try {
      await apiRequest(`/api/v1/admin/users/${target.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !target.is_active }),
      });
      notify(`${target.username} ${target.is_active ? "deactivated" : "reactivated"}.`);
      loadAdminData();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  async function createUnit(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/api/v1/units", {
        method: "POST",
        body: JSON.stringify({ ...unitForm, capacity_bags: Number(unitForm.capacity_bags) }),
      });
      setUnitOpen(false);
      notify("New production unit added.");
      onUnitsChanged();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  async function resetDemoSeed() {
    if (!window.confirm("Reset database to the fresh illustrative Sidama demo seed dataset?")) return;
    try {
      await apiRequest("/api/v1/admin/reset-demo-seed", { method: "POST" });
      notify("Demo seed reset complete. Reloading data...");
      onUnitsChanged();
      loadAdminData();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  async function clearToLive() {
    if (!window.confirm("Clear all illustrative seed operational records and switch to empty Live Operational Mode?")) return;
    try {
      await apiRequest("/api/v1/admin/clear-operational-data", { method: "POST" });
      notify("Cleared demo operational data. Ready for live sensor & field records.");
      loadAdminData();
    } catch (e: any) {
      notify(e.message, "error");
    }
  }

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Governance, Administration & Hardware Guide"
        subtitle="ECUSTA-HLI institutional control: RBAC users, production units, audit trail, backups, and ESP32 maintenance."
        actions={
          isAdmin ? (
            <div className="flex flex-wrap gap-2">
              <button onClick={() => downloadFile("/api/v1/admin/backup", "smartmushroom_backup.db")} className="btn-secondary text-xs">
                <DatabaseBackup className="w-3.5 h-3.5" /> Download Backup
              </button>
              <button onClick={resetDemoSeed} className="btn-secondary text-xs">
                <RefreshCw className="w-3.5 h-3.5" /> Reset Demo Seed
              </button>
              <button onClick={clearToLive} className="btn-coffee text-xs">
                <Trash2 className="w-3.5 h-3.5" /> Clear to Live Mode
              </button>
            </div>
          ) : undefined
        }
      />

      <div className="flex flex-wrap gap-1.5 border-b border-stone-border pb-2.5">
        {canAudit && <button onClick={() => setSubTab("users")} className={`px-3.5 py-1.5 rounded-xl text-xs font-medium ${subTab === "users" ? "bg-forest-700 text-white" : "bg-white border border-stone-border text-[#4A5550]"}`}>Users &amp; RBAC</button>}
        <button onClick={() => setSubTab("units")} className={`px-3.5 py-1.5 rounded-xl text-xs font-medium ${subTab === "units" ? "bg-forest-700 text-white" : "bg-white border border-stone-border text-[#4A5550]"}`}>Production Units</button>
        {canAudit && <button onClick={() => setSubTab("audit")} className={`px-3.5 py-1.5 rounded-xl text-xs font-medium ${subTab === "audit" ? "bg-forest-700 text-white" : "bg-white border border-stone-border text-[#4A5550]"}`}>Audit Log</button>}
        <button onClick={() => setSubTab("hardware")} className={`px-3.5 py-1.5 rounded-xl text-xs font-medium ${subTab === "hardware" ? "bg-forest-700 text-white" : "bg-white border border-stone-border text-[#4A5550]"}`}>ESP32 Hardware &amp; Maintenance</button>
      </div>

      {loading && <LoadingSpinner />}

      {subTab === "users" && canAudit && (
        <div className="card overflow-hidden">
          <div className="px-5 py-3.5 border-b border-stone-border flex items-center justify-between">
            <h3 className="text-sm font-display font-semibold flex items-center gap-2"><Shield className="w-4 h-4 text-forest-700" /> Role-Based User Accounts (7 Roles)</h3>
            {isAdmin && <button onClick={() => setUserOpen(true)} className="btn-primary text-xs"><UserPlus className="w-3.5 h-3.5" /> Add User</button>}
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-[#FAF9F5] text-[10px] uppercase text-[#5C6661]">
                <tr><th className="px-4 py-3">User</th><th className="px-4 py-3">Role</th><th className="px-4 py-3">Unit Scope</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Last Login</th>{isAdmin && <th className="px-4 py-3 text-right">Action</th>}</tr>
              </thead>
              <tbody className="divide-y divide-stone-border">
                {users.map((u) => (
                  <tr key={u.id} className="hover:bg-[#FAF9F5]">
                    <td className="px-4 py-3"><div className="font-semibold">{u.full_name}</div><div className="text-[11px] text-[#6E7A74] font-mono">{u.username} · {u.email}</div></td>
                    <td className="px-4 py-3"><Badge variant="forest">{u.role_label}</Badge></td>
                    <td className="px-4 py-3">{u.unit_name}</td>
                    <td className="px-4 py-3"><Badge variant={u.is_active ? "forest" : "red"}>{u.is_active ? "Active" : "Deactivated"}</Badge></td>
                    <td className="px-4 py-3 text-[#6E7A74]">{fmtDateTime(u.last_login_at)}</td>
                    {isAdmin && (
                      <td className="px-4 py-3 text-right">
                        {u.id !== user.id && (
                          <button onClick={() => toggleUser(u)} className="btn-secondary text-[11px] py-1 px-2.5">
                            {u.is_active ? "Deactivate" : "Reactivate"}
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {subTab === "units" && (
        <div className="space-y-3">
          {isAdmin && (
            <div className="flex justify-end">
              <button onClick={() => setUnitOpen(true)} className="btn-primary text-xs"><Plus className="w-3.5 h-3.5" /> Add Production Unit</button>
            </div>
          )}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {units.map((u) => (
              <div key={u.id} className="card p-4 space-y-2">
                <div className="flex items-start justify-between">
                  <div>
                    <div className="font-mono text-xs text-coffee-600 font-semibold">{u.code}</div>
                    <h4 className="font-display font-semibold text-sm flex items-center gap-1.5"><Building2 className="w-4 h-4 text-forest-700" /> {u.name}</h4>
                  </div>
                  <Badge variant={u.unit_type === "demo_center" ? "coffee" : "forest"}>{u.unit_type.replace(/_/g, " ")}</Badge>
                </div>
                <div className="text-xs text-[#5C6661]">{u.location} · {u.district}</div>
                <div className="text-xs text-[#4A5550]">Capacity: <strong>{u.capacity_bags} bags</strong> · Lead: {u.lead_contact_name || "—"}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {subTab === "audit" && canAudit && (
        <div className="card overflow-hidden">
          <div className="px-5 py-3.5 border-b border-stone-border"><h3 className="text-sm font-display font-semibold">Timestamped Audit Trail</h3></div>
          <div className="overflow-x-auto max-h-[520px]">
            <table className="w-full text-xs text-left">
              <thead className="bg-[#FAF9F5] text-[10px] uppercase text-[#5C6661] sticky top-0">
                <tr><th className="px-4 py-2.5">Timestamp</th><th className="px-4 py-2.5">Actor</th><th className="px-4 py-2.5">Action</th><th className="px-4 py-2.5">Entity</th><th className="px-4 py-2.5">Details</th></tr>
              </thead>
              <tbody className="divide-y divide-stone-border">
                {logs.map((l) => (
                  <tr key={l.id} className="hover:bg-[#FAF9F5]">
                    <td className="px-4 py-2 whitespace-nowrap text-[#6E7A74]">{fmtDateTime(l.created_at)}</td>
                    <td className="px-4 py-2 font-mono">{l.username} <span className="text-[#6E7A74]">({l.role})</span></td>
                    <td className="px-4 py-2"><Badge variant="neutral">{l.action}</Badge></td>
                    <td className="px-4 py-2">{l.entity_type} #{l.entity_id}</td>
                    <td className="px-4 py-2 font-mono text-[10px] text-[#5C6661] max-w-sm truncate">{JSON.stringify(l.details)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {subTab === "hardware" && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="card p-5 space-y-3">
            <h3 className="text-sm font-display font-semibold flex items-center gap-2"><Cpu className="w-4 h-4 text-forest-700" /> ESP32 Prototype Hardware &amp; Pinout</h3>
            <p className="text-xs text-[#5C6661]">
              Full Arduino/PlatformIO firmware is included at <code>iot/esp32_firmware/smartmushroom_esp32.ino</code>.
              SHT31 (I²C) is recommended over DHT22 for sustained 80–95% mushroom fruiting-room humidity.
            </p>
            <table className="w-full text-xs border border-stone-border rounded-xl overflow-hidden">
              <thead className="bg-[#FAF9F5]"><tr><th className="p-2 text-left">Component</th><th className="p-2 text-left">ESP32 Pin / Bus</th><th className="p-2 text-left">Priority</th></tr></thead>
              <tbody className="divide-y divide-stone-border">
                <tr><td className="p-2 font-medium">SHT31 Temp/RH (0x44)</td><td className="p-2 font-mono">SDA=21, SCL=22 (3.3V)</td><td className="p-2">Essential</td></tr>
                <tr><td className="p-2 font-medium">SSD1306 OLED (0x3C)</td><td className="p-2 font-mono">SDA=21, SCL=22 (I²C)</td><td className="p-2">Recommended</td></tr>
                <tr><td className="p-2 font-medium">DS18B20 Substrate Probe</td><td className="p-2 font-mono">GPIO 4 (4.7kΩ pull-up)</td><td className="p-2">Recommended</td></tr>
                <tr><td className="p-2 font-medium">microSD Module (Offline Queue)</td><td className="p-2 font-mono">CS=5, SCK=18, MOSI=23, MISO=19</td><td className="p-2">Essential</td></tr>
                <tr><td className="p-2 font-medium">SCD41 / MH-Z19B CO₂</td><td className="p-2 font-mono">I²C or UART2 (16/17)</td><td className="p-2">Optional</td></tr>
              </tbody>
            </table>
          </div>
          <div className="card p-5 space-y-3">
            <h3 className="text-sm font-display font-semibold">Humid-Environment Maintenance Checklist</h3>
            <ul className="space-y-2 text-xs text-[#3C4742] list-disc pl-5 leading-relaxed">
              <li><strong>Weekly:</strong> Gently wipe condensation off enclosure exterior and verify OLED reading matches a reference hygrometer within ±2% RH / ±0.5°C.</li>
              <li><strong>Bi-weekly:</strong> Inspect IP65 box rubber gasket, cable glands, and desiccant pack inside electronics housing (keep sensors in breathable PTFE-filtered cavity).</li>
              <li><strong>Monthly:</strong> Test offline buffering by disconnecting Wi-Fi for 15 minutes; confirm microSD <code>/queue.jsonl</code> drains on reconnect with zero duplicate rows.</li>
              <li><strong>Per Batch:</strong> Sanitize DS18B20 stainless probe tip with 70% alcohol before inserting into new substrate blocks.</li>
              <li><strong>Data Governance:</strong> Run regular DB backups from this page or schedule <code>scripts/backup.sh</code>. ECUSTA-HLI retains institutional ownership.</li>
            </ul>
            <div className="rounded-xl bg-[#1C2421] text-forest-100 p-3 font-mono text-[11px] overflow-x-auto">
              python3 iot/simulator.py --unit ESP32-ECUSTA-01 --key sme_demo_ecusta_room_01_key --offline-burst 5
            </div>
          </div>
        </div>
      )}

      {/* Add User Modal */}
      <Modal open={userOpen} onClose={() => setUserOpen(false)} title="Create User Account">
        <form onSubmit={createUser} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label-text">Username</label><input className="input-field" required value={userForm.username} onChange={(e) => setUserForm({ ...userForm, username: e.target.value })} /></div>
            <div><label className="label-text">Full Name</label><input className="input-field" required value={userForm.full_name} onChange={(e) => setUserForm({ ...userForm, full_name: e.target.value })} /></div>
            <div><label className="label-text">Email</label><input type="email" className="input-field" required value={userForm.email} onChange={(e) => setUserForm({ ...userForm, email: e.target.value })} /></div>
            <div><label className="label-text">Password (min 6 chars)</label><input type="password" className="input-field" required minLength={6} value={userForm.password} onChange={(e) => setUserForm({ ...userForm, password: e.target.value })} /></div>
            <div>
              <label className="label-text">Role</label>
              <select className="input-field" value={userForm.role} onChange={(e) => setUserForm({ ...userForm, role: e.target.value })}>
                <option value="admin">System Administrator</option>
                <option value="project_manager">Project Manager</option>
                <option value="technical_officer">Technical Officer</option>
                <option value="iot_officer">IoT Monitoring Officer</option>
                <option value="community_leader">Community Production Leader</option>
                <option value="data_entry">Data-Entry Officer</option>
                <option value="viewer">Viewer / Evaluator</option>
              </select>
            </div>
            {["community_leader", "data_entry"].includes(userForm.role) && (
              <div><label className="label-text">Assigned Unit</label><select className="input-field" value={userForm.unit_id} onChange={(e) => setUserForm({ ...userForm, unit_id: e.target.value })}>{units.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</select></div>
            )}
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setUserOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Create User</button>
          </div>
        </form>
      </Modal>

      {/* Add Unit Modal */}
      <Modal open={unitOpen} onClose={() => setUnitOpen(false)} title="Add Production Unit">
        <form onSubmit={createUnit} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label-text">Unit Code</label><input className="input-field font-mono" required placeholder="UNIT-HZ-04" value={unitForm.code} onChange={(e) => setUnitForm({ ...unitForm, code: e.target.value })} /></div>
            <div><label className="label-text">Unit Type</label><select className="input-field" value={unitForm.unit_type} onChange={(e) => setUnitForm({ ...unitForm, unit_type: e.target.value })}><option value="community_unit">Community Unit</option><option value="demo_center">Demo / Training Center</option></select></div>
          </div>
          <div><label className="label-text">Name</label><input className="input-field" required value={unitForm.name} onChange={(e) => setUnitForm({ ...unitForm, name: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label-text">Location</label><input className="input-field" required value={unitForm.location} onChange={(e) => setUnitForm({ ...unitForm, location: e.target.value })} /></div>
            <div><label className="label-text">District</label><input className="input-field" value={unitForm.district} onChange={(e) => setUnitForm({ ...unitForm, district: e.target.value })} /></div>
            <div><label className="label-text">Bag Capacity</label><input type="number" className="input-field" value={unitForm.capacity_bags} onChange={(e) => setUnitForm({ ...unitForm, capacity_bags: e.target.value })} /></div>
            <div><label className="label-text">Lead Contact</label><input className="input-field" value={unitForm.lead_contact_name} onChange={(e) => setUnitForm({ ...unitForm, lead_contact_name: e.target.value })} /></div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setUnitOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Create Unit</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

