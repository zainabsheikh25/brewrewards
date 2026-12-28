"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { Lock, ArrowRight } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { useAuth } from "@/lib/auth";
import { useToast } from "@/components/ToastProvider";

export default function LoginPage() {
  const router = useRouter();
  const { login } = useAuth();
  const toast = useToast();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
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
          </div>
        </div>
      </main>
    </div>
  );
}
