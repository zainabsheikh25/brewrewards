"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ShieldCheck, Plus, RefreshCw, ExternalLink } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useToast } from "@/components/ToastProvider";
import type { AdminOverview, AuditLogEntry } from "@/lib/types";

export default function AdminPage() {
  const { user, loading: authLoading } = useAuth();
  const toast = useToast();

  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);

  const [form, setForm] = useState({
    name: "",
    slug: "",
    address: "",
    stamps_required: 8,
    reward: "Free handcrafted coffee",
    tier: "pro",
    owner_name: "",
    owner_email: "",
    owner_password: "",
  });

  const load = useCallback(async () => {
    if (!user || user.role !== "admin") return;
    setLoading(true);
    try {
      const [ov, au] = await Promise.all([
        apiFetch<AdminOverview>("/admin/overview", { auth: true }),
        apiFetch<AuditLogEntry[]>("/admin/audit-logs", { auth: true }),
      ]);
      setOverview(ov);
      setAuditLogs(au);
    } catch (err) {
      toast.push(err instanceof Error ? err.message : "Failed to load admin console.", "error");
    } finally {
      setLoading(false);
    }
  }, [user, toast]);

  useEffect(() => {
    load();
  }, [load]);

  async function toggleActive(id: string, current: boolean) {
    try {
      await apiFetch(`/admin/cafes/${id}`, {
        method: "PATCH",
        auth: true,
        body: JSON.stringify({ is_active: !current }),
      });
      toast.push(`Café ${current ? "suspended" : "activated"}.`, "info");
      load();
    } catch (err) {
      toast.push(err instanceof Error ? err.message : "Update failed.", "error");
    }
  }

  async function createCafe(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/admin/cafes", {
        method: "POST",
        auth: true,
        body: JSON.stringify({ ...form, stamps_required: Number(form.stamps_required) }),
      });
      toast.push(`Onboarded ${form.name} with zero code changes.`, "success");
      setShowCreate(false);
      setForm({
        name: "",
        slug: "",
        address: "",
        stamps_required: 8,
        reward: "Free handcrafted coffee",
        tier: "pro",
        owner_name: "",
        owner_email: "",
        owner_password: "",
      });
      load();
    } catch (err) {
      toast.push(err instanceof Error ? err.message : "Could not create café.", "error");
    }
  }

  if (authLoading) {
    return (
      <div style={{ minHeight: "100vh" }}>
        <Navbar />
        <div style={{ display: "flex", justifyContent: "center", padding: "90px 0" }}>
          <div className="spinner spinner-dark" style={{ width: 28, height: 28 }} />
        </div>
      </div>
    );
  }

  if (!user || user.role !== "admin") {
    return (
      <div style={{ minHeight: "100vh" }}>
        <Navbar />
        <main className="container-narrow" style={{ padding: "80px 20px", textAlign: "center" }}>
          <div className="surface panel-pad-lg">
            <ShieldCheck size={32} color="#3e6254" style={{ marginBottom: 12 }} />
            <h1 style={{ fontSize: 24, fontWeight: 700 }}>Platform Admin</h1>
            <p style={{ color: "var(--ink-secondary)", marginTop: 8 }}>Sign in with the platform admin account to manage cafés.</p>
            <Link href="/login" className="btn btn-primary" style={{ marginTop: 20 }}>Sign in as Admin</Link>
          </div>
        </main>
      </div>
    );
  }

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <Navbar />
      <main className="container" style={{ padding: "32px 24px 64px" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", flexWrap: "wrap", gap: 14, marginBottom: 24 }}>
          <div>
            <div style={{ fontSize: 12.5, fontWeight: 600, color: "var(--sage)", textTransform: "uppercase", letterSpacing: "0.04em" }}>
              Multi-Tenant Governance
            </div>
            <h1 style={{ fontSize: 30, fontWeight: 700 }}>Platform Admin</h1>
          </div>
          <div style={{ display: "flex", gap: 10 }}>
            <button onClick={load} className="btn btn-secondary btn-sm"><RefreshCw size={14} /> Refresh</button>
            <button onClick={() => setShowCreate(!showCreate)} className="btn btn-primary btn-sm">
              <Plus size={15} /> Onboard Café
            </button>
          </div>
        </div>

        {showCreate && (
          <form onSubmit={createCafe} className="surface panel-pad-lg fade-in" style={{ marginBottom: 24 }}>
            <h2 style={{ fontSize: 18, fontWeight: 700, marginBottom: 16 }}>Onboard New Café Tenant</h2>
            <div className="two-col" style={{ gap: 14 }}>
              <div className="field">
                <label className="label">Café name</label>
                <input
                  className="input"
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value, slug: e.target.value.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") })}
                  required
                />
              </div>
              <div className="field">
                <label className="label">URL slug</label>
                <input className="input mono" value={form.slug} onChange={(e) => setForm({ ...form, slug: e.target.value })} pattern="^[a-z0-9-]+$" required />
              </div>
              <div className="field">
                <label className="label">Address</label>
                <input className="input" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
              </div>
              <div className="field">
                <label className="label">Plan tier</label>
                <select className="select" value={form.tier} onChange={(e) => setForm({ ...form, tier: e.target.value })}>
                  <option value="basic">Basic</option>
                  <option value="pro">Pro</option>
                  <option value="enterprise">Enterprise</option>
                </select>
              </div>
              <div className="field">
                <label className="label">Stamps required</label>
                <input className="input" type="number" min={1} max={30} value={form.stamps_required} onChange={(e) => setForm({ ...form, stamps_required: Number(e.target.value) })} />
              </div>
              <div className="field">
                <label className="label">Reward</label>
                <input className="input" value={form.reward} onChange={(e) => setForm({ ...form, reward: e.target.value })} required />
              </div>
              <div className="field">
                <label className="label">Owner name</label>
                <input className="input" value={form.owner_name} onChange={(e) => setForm({ ...form, owner_name: e.target.value })} required />
              </div>
              <div className="field">
                <label className="label">Owner email</label>
                <input className="input" type="email" value={form.owner_email} onChange={(e) => setForm({ ...form, owner_email: e.target.value })} required />
              </div>
              <div className="field">
                <label className="label">Owner password (min 8 chars)</label>
                <input className="input" type="password" minLength={8} value={form.owner_password} onChange={(e) => setForm({ ...form, owner_password: e.target.value })} required />
              </div>
            </div>
            <div style={{ display: "flex", gap: 10, marginTop: 18 }}>
              <button type="submit" className="btn btn-primary">Create Café &amp; Owner</button>
              <button type="button" className="btn btn-secondary" onClick={() => setShowCreate(false)}>Cancel</button>
            </div>
          </form>
        )}

        {loading || !overview ? (
          <div style={{ display: "flex", justifyContent: "center", padding: "70px 0" }}>
            <div className="spinner spinner-dark" style={{ width: 28, height: 28 }} />
          </div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
            <div className="kpi-grid">
              <div className="kpi-card">
                <span className="kpi-label">Active Cafés</span>
                <span className="kpi-value">{overview.summary.active_cafes} / {overview.summary.total_cafes}</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">Total Members</span>
                <span className="kpi-value">{overview.summary.total_members}</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">Total Stamps</span>
                <span className="kpi-value">{overview.summary.total_stamps}</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">Total Redemptions</span>
                <span className="kpi-value">{overview.summary.total_redemptions}</span>
              </div>
            </div>

            <div className="surface panel-pad">
              <h2 style={{ fontSize: 18, fontWeight: 700, marginBottom: 14 }}>Registered Cafés</h2>
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr><th>Café</th><th>Tier</th><th>Members</th><th>Stamps</th><th>Failed Wallet Jobs</th><th>Status</th><th></th></tr>
                  </thead>
                  <tbody>
                    {overview.cafes.map((c) => (
                      <tr key={c.id}>
                        <td>
                          <div style={{ fontWeight: 600 }}>{c.name}</div>
                          <div className="mono" style={{ fontSize: 11.5, color: "var(--ink-muted)" }}>/join/{c.slug}</div>
                        </td>
                        <td><span className="badge badge-sage" style={{ textTransform: "capitalize" }}>{c.tier}</span></td>
                        <td className="tabular">{c.member_count}</td>
                        <td className="tabular">{c.stamp_count}</td>
                        <td className="tabular">{c.failed_wallet_jobs > 0 ? <span className="badge badge-danger">{c.failed_wallet_jobs}</span> : "0"}</td>
                        <td><StatusBadge value={c.is_active ? "active" : "inactive"} /></td>
                        <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                          <Link href={`/join/${c.slug}`} className="btn btn-ghost btn-sm"><ExternalLink size={13} /></Link>
                          <button className="btn btn-secondary btn-sm" onClick={() => toggleActive(c.id, c.is_active)}>
                            {c.is_active ? "Suspend" : "Activate"}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="surface panel-pad">
              <h2 style={{ fontSize: 18, fontWeight: 700, marginBottom: 14 }}>Platform Audit Stream</h2>
              <div className="table-wrap">
                <table className="table">
                  <thead><tr><th>Action</th><th>Actor</th><th>Time</th></tr></thead>
                  <tbody>
                    {auditLogs.slice(0, 15).map((l) => (
                      <tr key={l.id}>
                        <td className="mono" style={{ fontSize: 12.5 }}>{l.action}</td>
                        <td style={{ fontSize: 13 }}>{l.actor_label}</td>
                        <td style={{ fontSize: 12.5, color: "var(--ink-muted)" }}>{new Date(l.created_at).toLocaleString()}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
