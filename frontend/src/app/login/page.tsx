"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { Lock, ArrowRight, Coffee, ShieldCheck, Store } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { useAuth } from "@/lib/auth";
import { useToast } from "@/components/ToastProvider";

const DEMO_ACCOUNTS = [
  { label: "Owner · Cedar & Steam", email: "owner@cedarsteam.cafe", pass: "Owner@1234", icon: <Store size={14} />, target: "/owner" },
  { label: "Staff · Cedar & Steam", email: "staff@cedarsteam.cafe", pass: "Staff@1234", icon: <Coffee size={14} />, target: "/staff" },
  { label: "Platform Admin", email: "admin@brewrewards.app", pass: "Admin@1234", icon: <ShieldCheck size={14} />, target: "/admin" },
  { label: "Owner · Kumo Matcha", email: "owner@kumomatcha.cafe", pass: "Matcha@1234", icon: <Store size={14} />, target: "/owner" },
];

export default function LoginPage() {
  const router = useRouter();
  const { login } = useAuth();
  const toast = useToast();

  const [email, setEmail] = useState("owner@cedarsteam.cafe");
  const [password, setPassword] = useState("Owner@1234");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const user = await login(email, password);
      toast.push(`Welcome back, ${user.name}.`, "success");
      if (user.role === "admin") router.push("/admin");
      else if (user.role === "owner") router.push("/owner");
      else router.push("/staff");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not sign in.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <Navbar />
      <main style={{ flex: 1, display: "flex", alignItems: "center", justifyContent: "center", padding: "48px 16px" }}>
        <div className="container-narrow fade-in" style={{ maxWidth: 460 }}>
          <div className="surface panel-pad-lg">
            <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 8 }}>
              <div style={{ width: 38, height: 38, borderRadius: 11, background: "var(--sage-soft)", display: "flex", alignItems: "center", justifyContent: "center", color: "var(--sage)" }}>
                <Lock size={18} />
              </div>
              <div>
                <h1 style={{ fontSize: 23, fontWeight: 700 }}>Sign in to BrewRewards</h1>
                <p style={{ fontSize: 13.5, color: "var(--ink-secondary)" }}>Role-based access with tenant isolation</p>
              </div>
            </div>

            {error && (
              <div className="callout callout-danger" style={{ marginTop: 18 }}>
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: 15, marginTop: 22 }}>
              <div className="field">
                <label className="label" htmlFor="login-email">Email address</label>
                <input
                  id="login-email"
                  className="input"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                  autoComplete="email"
                />
              </div>

              <div className="field">
                <label className="label" htmlFor="login-password">Password</label>
                <input
                  id="login-password"
                  className="input"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  autoComplete="current-password"
                />
              </div>

              <button id="login-submit" type="submit" className="btn btn-primary btn-lg btn-block" disabled={busy} style={{ marginTop: 4 }}>
                {busy ? <span className="spinner" /> : <>Sign in <ArrowRight size={16} /></>}
              </button>
            </form>

            <div style={{ marginTop: 26, paddingTop: 20, borderTop: "1px solid var(--border-hairline)" }}>
              <div style={{ fontSize: 12, fontWeight: 600, color: "var(--ink-muted)", textTransform: "uppercase", letterSpacing: "0.04em", marginBottom: 10 }}>
                Quick-fill demo accounts
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
                {DEMO_ACCOUNTS.map((acc) => (
                  <button
                    key={acc.email}
                    type="button"
                    className="btn btn-secondary btn-sm"
                    style={{ justifyContent: "flex-start", fontSize: 12.5, padding: "8px 11px" }}
                    onClick={() => {
                      setEmail(acc.email);
                      setPassword(acc.pass);
                      setError("");
                    }}
                  >
                    {acc.icon}
                    <span style={{ overflow: "hidden", textOverflow: "ellipsis" }}>{acc.label}</span>
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
