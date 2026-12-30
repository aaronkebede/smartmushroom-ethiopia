import React, { useEffect, useState } from "react";
import { ArrowRight, Leaf, ShieldCheck, Sprout, Wifi } from "lucide-react";
import { BrandLogo } from "../components/BrandLogo";
import { apiRequest, setToken } from "../lib/api";
import { AuthMeta, DemoAccount, User } from "../types";

export function LoginPage({ onLogin }: { onLogin: (user: User, meta: AuthMeta | null) => void }) {
  const [meta, setMeta] = useState<AuthMeta | null>(null);
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    apiRequest<AuthMeta>("/api/v1/auth/meta")
      .then((m) => setMeta(m))
      .catch(() => {});
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await apiRequest<{ access_token: string; user: User }>("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
      setToken(res.access_token);
      onLogin(res.user, meta);
    } catch (err: any) {
      setError(err.message || "Unable to sign in.");
    } finally {
      setLoading(false);
    }
  }

  function fillDemo(acct: DemoAccount) {
    setUsername(acct.username);
    setPassword(acct.password);
    setError(null);
  }

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-[#F6F4EE]">
      {/* Brand showcase panel */}
      <div className="lg:w-[48%] bg-forest-900 text-white p-8 lg:p-12 flex flex-col justify-between relative overflow-hidden">
        <div className="absolute -right-24 -top-24 w-80 h-80 rounded-full bg-forest-700/35 blur-3xl pointer-events-none" />
        <div className="absolute -left-16 bottom-0 w-72 h-72 rounded-full bg-coffee-600/20 blur-3xl pointer-events-none" />

        <div className="relative z-10">
          <div className="flex items-center gap-3 mb-10">
            <BrandLogo className="w-11 h-11" />
            <div>
              <div className="font-display font-bold text-lg tracking-tight">SmartMushroom-Ethiopia</div>
              <div className="text-xs text-forest-200/90">SCBM-PMS · ECUSTA-HLI</div>
            </div>
          </div>

          <div className="inline-flex items-center gap-2 rounded-full bg-white/10 border border-white/15 px-3 py-1 text-xs text-forest-100 mb-5">
            <Sprout className="w-3.5 h-3.5 text-[#E3C8A8]" />
            <span>GEF SGP OP8 Functional Prototype</span>
          </div>

          <h1 className="text-3xl lg:text-4xl font-display font-bold leading-tight tracking-tight mb-4">
            Coffee-Processing Waste to Smart Oyster Mushroom Production
          </h1>
          <p className="text-sm lg:text-[15px] text-forest-100/85 leading-relaxed max-w-lg">
            Integrated IoT environmental monitoring, circular substrate tracking, biological efficiency
            analytics, and community enterprise management for Hawassa Zuria and Hawassa City, Sidama, Ethiopia.
          </p>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mt-8">
            <div className="rounded-xl bg-white/10 border border-white/10 p-3.5">
              <Wifi className="w-4 h-4 text-[#B1D1BF] mb-2" />
              <div className="text-xs font-semibold">ESP32 + Offline Sync</div>
              <div className="text-[11px] text-forest-100/75 mt-0.5">Temp, RH, CO₂ &amp; microSD buffering</div>
            </div>
            <div className="rounded-xl bg-white/10 border border-white/10 p-3.5">
              <Leaf className="w-4 h-4 text-[#E3C8A8] mb-2" />
              <div className="text-xs font-semibold">Circular Bioeconomy</div>
              <div className="text-[11px] text-forest-100/75 mt-0.5">Coffee husk, parchment &amp; SMS reuse</div>
            </div>
            <div className="rounded-xl bg-white/10 border border-white/10 p-3.5">
              <ShieldCheck className="w-4 h-4 text-[#B1D1BF] mb-2" />
              <div className="text-xs font-semibold">7-Role RBAC</div>
              <div className="text-[11px] text-forest-100/75 mt-0.5">Institutional control &amp; audit trail</div>
            </div>
          </div>
        </div>

        <div className="relative z-10 mt-10 pt-5 border-t border-white/15 flex flex-wrap items-center justify-between gap-2 text-xs text-forest-200/80">
          <span>Ethiopian Catholic University of Saint Thomas Aquinas – Higher Learning Institute</span>
          <span>Sidama Region, Ethiopia</span>
        </div>
      </div>

      {/* Sign-in panel */}
      <div className="flex-1 flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md">
          <div className="card p-6 sm:p-8">
            <h2 className="text-xl font-display font-bold text-[#1C2421]">Sign in to the Platform</h2>
            <p className="text-sm text-[#5C6661] mt-1 mb-6">
              Access production dashboards, IoT telemetry, and GEF impact reports.
            </p>

            {error && (
              <div className="mb-4 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-red-700">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="label-text" htmlFor="login-username">Username or Email</label>
                <input
                  id="login-username"
                  type="text"
                  className="input-field"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  autoComplete="username"
                  required
                />
              </div>
              <div>
                <label className="label-text" htmlFor="login-password">Password</label>
                <input
                  id="login-password"
                  type="password"
                  className="input-field"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete="current-password"
                  placeholder="Enter password"
                  required
                />
              </div>
              <button type="submit" disabled={loading} className="btn-primary w-full py-2.5">
                {loading ? "Signing in..." : "Sign In"}
                <ArrowRight className="w-4 h-4" />
              </button>
            </form>

            {meta?.allow_demo_login_hints && meta.demo_accounts.length > 0 && (
              <div className="mt-6 pt-5 border-t border-stone-border">
                <div className="flex items-center justify-between mb-2.5">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-coffee-600">
                    Prototype Demo Role Accounts
                  </span>
                  <span className="text-[10px] text-[#6E7A74]">Click to autofill</span>
                </div>
                <div className="grid grid-cols-1 gap-1.5 max-h-56 overflow-y-auto pr-1">
                  {meta.demo_accounts.map((a) => (
                    <button
                      key={a.username}
                      type="button"
                      onClick={() => fillDemo(a)}
                      className="flex items-center justify-between rounded-xl border border-stone-border px-3 py-2 text-left text-xs transition hover:border-forest-500 hover:bg-forest-50/50"
                    >
                      <div>
                        <div className="font-semibold text-[#1C2421]">{a.role_label}</div>
                        <div className="text-[11px] text-[#5C6661]">
                          {a.username} · {a.full_name}
                        </div>
                      </div>
                      <span className="text-[10px] font-mono text-[#6E7A74] bg-[#F3F1EA] px-2 py-0.5 rounded-md">
                        {a.unit_code || "ALL"}
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

