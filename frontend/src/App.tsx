import { useEffect, useState } from "react";
import {
  Activity,
  Banknote,
  Building2,
  Calculator,
  Coffee,
  FileBarChart2,
  LayoutDashboard,
  LogOut,
  Menu,
  Recycle,
  Shield,
  Sprout,
  X,
} from "lucide-react";
import { BrandLogo } from "./components/BrandLogo";
import { Badge, LoadingSpinner, Toast } from "./components/ui";
import { apiRequest, getToken, setToken } from "./lib/api";
import { AdminPage } from "./pages/AdminPage";
import { DashboardPage } from "./pages/DashboardPage";
import { FinancePage } from "./pages/FinancePage";
import { ImpactReportsPage } from "./pages/ImpactReportsPage";
import { IoTPage } from "./pages/IoTPage";
import { LoginPage } from "./pages/LoginPage";
import { ProductionPage } from "./pages/ProductionPage";
import { SMSPage } from "./pages/SMSPage";
import { WastePage } from "./pages/WastePage";
import { YieldAnalyticsPage } from "./pages/YieldAnalyticsPage";
import { AuthMeta, ProductionUnit, User } from "./types";

const NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "iot", label: "IoT Monitoring", icon: Activity },
  { id: "waste", label: "Coffee Waste & Substrates", icon: Coffee },
  { id: "production", label: "Production Batches", icon: Sprout },
  { id: "yield", label: "Yield & BE Analytics", icon: Calculator },
  { id: "sms", label: "Spent Substrate (SMS)", icon: Recycle },
  { id: "finance", label: "Market & Enterprise", icon: Banknote },
  { id: "reports", label: "Impact & Reports", icon: FileBarChart2 },
  { id: "admin", label: "Governance & Hardware", icon: Shield },
];

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [meta, setMeta] = useState<AuthMeta | null>(null);
  const [units, setUnits] = useState<ProductionUnit[]>([]);
  const [selectedUnitId, setSelectedUnitId] = useState<number | null>(null);
  const [tab, setTab] = useState("dashboard");
  const [mobileMenu, setMobileMenu] = useState(false);
  const [booting, setBooting] = useState(true);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  function notify(message: string, type: "success" | "error" = "success") {
    setToast({ message, type });
    setTimeout(() => setToast((prev) => (prev?.message === message ? null : prev)), 4000);
  }

  async function loadSessionContext(activeUser: User) {
    try {
      const [uList, m] = await Promise.all([
        apiRequest<ProductionUnit[]>("/api/v1/units"),
        apiRequest<AuthMeta>("/api/v1/auth/meta"),
      ]);
      setUnits(uList);
      setMeta(m);
      if (["community_leader", "data_entry"].includes(activeUser.role) && activeUser.unit_id) {
        setSelectedUnitId(activeUser.unit_id);
      }
    } catch (e) {
      // handled gracefully
    }
  }

  useEffect(() => {
    const token = getToken();
    if (!token) {
      setBooting(false);
      return;
    }
    apiRequest<User>("/api/v1/auth/me")
      .then(async (u) => {
        setUser(u);
        await loadSessionContext(u);
      })
      .catch(() => {
        setToken(null);
      })
      .finally(() => setBooting(false));
  }, []);

  async function handleLogin(loggedInUser: User, loginMeta: AuthMeta | null) {
    setUser(loggedInUser);
    if (loginMeta) setMeta(loginMeta);
    await loadSessionContext(loggedInUser);
    setTab("dashboard");
  }

  function handleLogout() {
    setToken(null);
    setUser(null);
    setSelectedUnitId(null);
  }

  if (booting) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#F6F4EE]">
        <LoadingSpinner label="Initializing SmartMushroom-Ethiopia..." />
      </div>
    );
  }

  if (!user) {
    return <LoginPage onLogin={handleLogin} />;
  }

  const isUnitScoped = ["community_leader", "data_entry"].includes(user.role);

  return (
    <div className="min-h-screen flex bg-[#F6F4EE]">
      {/* Mobile overlay */}
      {mobileMenu && (
        <div className="fixed inset-0 z-40 bg-black/40 lg:hidden" onClick={() => setMobileMenu(false)} />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed lg:sticky top-0 left-0 z-50 h-screen w-64 bg-forest-900 text-white flex flex-col transition-transform duration-200 ${
          mobileMenu ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        }`}
      >
        <div className="p-4 flex items-center justify-between border-b border-white/10">
          <div className="flex items-center gap-2.5">
            <BrandLogo className="w-9 h-9" />
            <div className="leading-tight">
              <div className="font-display font-bold text-sm">SmartMushroom</div>
              <div className="text-[10px] text-forest-200/80">Ethiopia · SCBM-PMS</div>
            </div>
          </div>
          <button onClick={() => setMobileMenu(false)} className="lg:hidden p-1 text-forest-200 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto p-3 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => { setTab(item.id); setMobileMenu(false); }}
                className={`w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-xs font-medium transition ${
                  active
                    ? "bg-white/15 text-white shadow-sm"
                    : "text-forest-100/80 hover:bg-white/10 hover:text-white"
                }`}
              >
                <Icon className={`w-4 h-4 shrink-0 ${active ? "text-[#E3C8A8]" : "text-forest-200/70"}`} />
                <span className="truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-3.5 border-t border-white/10 space-y-2.5">
          <div className="rounded-xl bg-white/10 p-3 text-xs">
            <div className="font-semibold truncate">{user.full_name}</div>
            <div className="text-[11px] text-forest-200/90 mt-0.5">{user.role_label}</div>
            {user.unit_name && <div className="text-[10px] text-[#E3C8A8] mt-1 truncate">{user.unit_name}</div>}
          </div>
          <button onClick={handleLogout} className="w-full flex items-center justify-center gap-2 rounded-xl border border-white/15 py-2 text-xs font-medium text-forest-100 hover:bg-white/10 transition">
            <LogOut className="w-3.5 h-3.5" /> Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top bar */}
        <header className="sticky top-0 z-30 bg-white/95 backdrop-blur border-b border-stone-border px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button onClick={() => setMobileMenu(true)} className="lg:hidden p-1.5 rounded-lg border border-stone-border hover:bg-[#F3F1EA]" aria-label="Open menu">
              <Menu className="w-5 h-5" />
            </button>
            <div className="flex items-center gap-2">
              <Building2 className="w-4 h-4 text-forest-700 hidden sm:block" />
              <select
                className="rounded-xl border border-stone-border bg-[#FAF9F5] px-3 py-1.5 text-xs font-medium text-[#1C2421] focus:border-forest-500 focus:outline-none"
                disabled={isUnitScoped}
                value={selectedUnitId || ""}
                onChange={(e) => setSelectedUnitId(e.target.value ? Number(e.target.value) : null)}
              >
                {!isUnitScoped && <option value="">All Production Units (ECUSTA + 3 Community)</option>}
                {units.map((u) => (
                  <option key={u.id} value={u.id}>{u.name}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {meta?.provenance?.is_illustrative_seed ? (
              <Badge variant="coffee">Illustrative Seed Data · Prototype Demo</Badge>
            ) : (
              <Badge variant="forest">Live Operational Records</Badge>
            )}
            <span className="hidden md:inline text-[11px] text-[#6E7A74]">ECUSTA-HLI · GEF SGP OP8</span>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 max-w-[1440px] w-full mx-auto">
          {tab === "dashboard" && <DashboardPage unitId={selectedUnitId} onNavigate={setTab} />}
          {tab === "iot" && <IoTPage unitId={selectedUnitId} user={user} units={units} notify={notify} />}
          {tab === "waste" && <WastePage unitId={selectedUnitId} user={user} units={units} notify={notify} />}
          {tab === "production" && <ProductionPage unitId={selectedUnitId} user={user} units={units} notify={notify} />}
          {tab === "yield" && <YieldAnalyticsPage unitId={selectedUnitId} />}
          {tab === "sms" && <SMSPage unitId={selectedUnitId} user={user} notify={notify} />}
          {tab === "finance" && <FinancePage unitId={selectedUnitId} user={user} units={units} notify={notify} />}
          {tab === "reports" && <ImpactReportsPage unitId={selectedUnitId} user={user} units={units} notify={notify} />}
          {tab === "admin" && <AdminPage user={user} units={units} onUnitsChanged={() => loadSessionContext(user)} notify={notify} />}
        </main>
      </div>

      {toast && <Toast message={toast.message} type={toast.type} onClose={() => setToast(null)} />}
    </div>
  );
}

export default App;

