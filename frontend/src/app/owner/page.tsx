"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import {
  LayoutDashboard,
  Users,
  SlidersHorizontal,
  Bell,
  QrCode,
  UserPlus,
  ClipboardList,
  Download,
  RefreshCw,
  Send,
  MapPin,
  Trash2,
  Copy,
  Printer,
  Wallet,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { StatusBadge } from "@/components/StatusBadge";
import { QrMatrix } from "@/components/QrMatrix";
import { API_URL, apiFetch, getAccessToken } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useToast } from "@/components/ToastProvider";
import type {
  AuditLogEntry,
  CafeDetail,
  DashboardData,
  EngagementRunResult,
  MemberSummary,
  MessageEntry,
  OutboxJob,
  UserSummary,
} from "@/lib/types";

type TabId = "overview" | "members" | "rules" | "reminders" | "qr" | "staff" | "audit";

export default function OwnerDashboardPage() {
  const { user, loading: authLoading } = useAuth();
  const toast = useToast();

  const cafeId = user?.cafe_slug || user?.cafe_id || "cedar-and-steam";

  const [tab, setTab] = useState<TabId>("overview");
  const [dashboard, setDashboard] = useState<DashboardData | null>(null);
  const [members, setMembers] = useState<MemberSummary[]>([]);
  const [memberFilter, setMemberFilter] = useState("all");
  const [memberSearch, setMemberSearch] = useState("");
  const [settings, setSettings] = useState<CafeDetail | null>(null);
  const [outbox, setOutbox] = useState<OutboxJob[]>([]);
  const [messages, setMessages] = useState<MessageEntry[]>([]);
  const [staffList, setStaffList] = useState<UserSummary[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [savingRules, setSavingRules] = useState(false);
  const [lastReminderRun, setLastReminderRun] = useState<EngagementRunResult | null>(null);

  // Staff creation form
  const [newStaffName, setNewStaffName] = useState("");
  const [newStaffEmail, setNewStaffEmail] = useState("");
  const [newStaffPass, setNewStaffPass] = useState("");
  const [newStaffRole, setNewStaffRole] = useState<"staff" | "owner">("staff");

  const loadAll = useCallback(async () => {
    if (!user || (user.role !== "owner" && user.role !== "admin")) return;
    setLoading(true);
    try {
      const [d, s, ob, msg, st, au] = await Promise.all([
        apiFetch<DashboardData>(`/cafes/${cafeId}/analytics`, { auth: true }),
        apiFetch<CafeDetail>(`/cafes/${cafeId}/settings`, { auth: true }),
        apiFetch<OutboxJob[]>(`/cafes/${cafeId}/wallet-outbox`, { auth: true }),
        apiFetch<MessageEntry[]>(`/cafes/${cafeId}/messages`, { auth: true }),
        apiFetch<UserSummary[]>(`/cafes/${cafeId}/staff`, { auth: true }),
        apiFetch<AuditLogEntry[]>(`/cafes/${cafeId}/audit-logs`, { auth: true }),
      ]);
      setDashboard(d);
      setSettings(s);
      setOutbox(ob);
      setMessages(msg);
      setStaffList(st);
      setAuditLogs(au);
    } catch (err) {
      toast.push(err instanceof Error ? err.message : "Failed to load dashboard.", "error");
    } finally {
      setLoading(false);
    }
  }, [user, cafeId, toast]);

  const loadMembers = useCallback(async () => {
    if (!user || (user.role !== "owner" && user.role !== "admin")) return;
    try {
      const q = new URLSearchParams({ filter: memberFilter, search: memberSearch }).toString();
      const m = await apiFetch<MemberSummary[]>(`/cafes/${cafeId}/members?${q}`, { auth: true });
      setMembers(m);
    } catch {
      // ignore
    }
  }, [user, cafeId, memberFilter, memberSearch]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  useEffect(() => {
    loadMembers();
  }, [loadMembers]);

  async function saveRules(e: React.FormEvent) {
    e.preventDefault();
    if (!settings) return;
    setSavingRules(true);
    try {
      const updated = await apiFetch<CafeDetail>(`/cafes/${cafeId}/rules`, {
        method: "PATCH",
        auth: true,
        body: JSON.stringify({
          name: settings.name,
          stamps_required: Number(settings.stamps_required),
          reward: settings.reward,
          cooldown_minutes: Number(settings.cooldown_minutes),
          daily_stamp_limit: Number(settings.daily_stamp_limit),
          inactivity_days: Number(settings.inactivity_days),
          nearby_message: settings.nearby_message,
          simulate_wallet_failure: settings.simulate_wallet_failure,
        }),
      });
      setSettings(updated);
      toast.push("Reward rules saved.", "success");
      loadAll();
      loadMembers();
    } catch (err) {
      toast.push(err instanceof Error ? err.message : "Could not save rules.", "error");
    } finally {
      setSavingRules(false);
    }
  }

  async function retryOutbox() {
    try {
      const res = await apiFetch<{ processed: number; succeeded: number; failed: number }>(`/cafes/${cafeId}/wallet-outbox/retry`, {
        method: "POST",
        auth: true,
      });
      toast.push(`Processed ${res.processed}: ${res.succeeded} synced, ${res.failed} still failing.`, res.failed > 0 ? "info" : "success");
      loadAll();
      loadMembers();
    } catch (err) {
      toast.push(err instanceof Error ? err.message : "Retry failed.", "error");
    }
  }

  async function runReminders() {
    try {
      const res = await apiFetch<EngagementRunResult>(`/cafes/${cafeId}/reminders/run`, {
        method: "POST",
        auth: true,
      });
      setLastReminderRun(res);
      toast.push(`Sent ${res.sent} reminder(s). Skipped ${res.skipped_no_consent} without consent, ${res.skipped_cooldown} weekly limit.`, "success");
      loadAll();
    } catch (err) {
      toast.push(err instanceof Error ? err.message : "Failed to run reminders.", "error");
    }
  }

  async function triggerNearby() {
    try {
      const res = await apiFetch<EngagementRunResult>(`/cafes/${cafeId}/nearby/trigger`, {
        method: "POST",
        auth: true,
        body: JSON.stringify({ radius_meters: 250 }),
      });
      setLastReminderRun(res);
      toast.push(`Nearby alert preview sent to ${res.sent} opted-in member(s).`, "success");
      loadAll();
    } catch (err) {
      toast.push(err instanceof Error ? err.message : "Failed to send nearby alerts.", "error");
    }
  }

  async function handleExportCsv() {
    const token = getAccessToken();
    const res = await fetch(`${API_URL}/cafes/${cafeId}/analytics/export`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) {
      toast.push("Export failed.", "error");
      return;
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `brewrewards-${cafeId}-members.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function handleDeleteMember(id: string, name: string) {
    if (!window.confirm(`Permanently delete ${name}'s membership and personal data?`)) return;
    try {
      await apiFetch(`/memberships/${id}`, { method: "DELETE", auth: true });
      toast.push(`Deleted ${name}'s data.`, "info");
      loadAll();
      loadMembers();
    } catch (err) {
      toast.push(err instanceof Error ? err.message : "Delete failed.", "error");
    }
  }

  async function handleAddStaff(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch(`/cafes/${cafeId}/staff`, {
        method: "POST",
        auth: true,
        body: JSON.stringify({
          name: newStaffName,
          email: newStaffEmail,
          password: newStaffPass,
          role: newStaffRole,
        }),
      });
      setNewStaffName("");
      setNewStaffEmail("");
      setNewStaffPass("");
      toast.push("Staff account created.", "success");
      loadAll();
    } catch (err) {
      toast.push(err instanceof Error ? err.message : "Could not create staff account.", "error");
    }
  }

  async function toggleStaffActive(member: UserSummary) {
    try {
      await apiFetch(`/cafes/${cafeId}/staff/${member.id}`, {
        method: "PATCH",
        auth: true,
        body: JSON.stringify({ is_active: !member.is_active }),
      });
      toast.push(`${member.name} ${member.is_active ? "deactivated" : "reactivated"}.`, "info");
      loadAll();
    } catch (err) {
      toast.push(err instanceof Error ? err.message : "Update failed.", "error");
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

  if (!user || (user.role !== "owner" && user.role !== "admin")) {
    return (
      <div style={{ minHeight: "100vh" }}>
        <Navbar />
        <main className="container-narrow" style={{ padding: "80px 20px", textAlign: "center" }}>
          <div className="surface panel-pad-lg">
            <LayoutDashboard size={32} color="#3e6254" style={{ marginBottom: 12 }} />
            <h1 style={{ fontSize: 24, fontWeight: 700 }}>Owner Dashboard</h1>
            <p style={{ color: "var(--ink-secondary)", marginTop: 8 }}>
              Sign in with an owner account to manage rewards, members, reminders, and analytics.
            </p>
            <Link href="/login" className="btn btn-primary" style={{ marginTop: 20 }}>
              Sign in as Owner
            </Link>
          </div>
        </main>
      </div>
    );
  }

  const joinUrl = typeof window !== "undefined" ? `${window.location.origin}/join/${cafeId}` : `http://localhost:3000/join/${cafeId}`;

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <Navbar />
      <main className="container" style={{ padding: "32px 24px 64px" }}>
        {/* Header */}
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", flexWrap: "wrap", gap: 16, marginBottom: 24 }}>
          <div>
            <div style={{ fontSize: 12.5, fontWeight: 600, color: "var(--sage)", textTransform: "uppercase", letterSpacing: "0.04em" }}>
              Owner Workspace
            </div>
            <h1 style={{ fontSize: 30, fontWeight: 700, marginTop: 2 }}>
              {dashboard?.cafe.name || user.cafe_name || "BrewRewards Café"}
            </h1>
          </div>
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
            <button onClick={loadAll} className="btn btn-secondary btn-sm">
              <RefreshCw size={14} /> Refresh
            </button>
            <button onClick={handleExportCsv} className="btn btn-secondary btn-sm">
              <Download size={14} /> Export CSV
            </button>
            <Link href="/staff" className="btn btn-primary btn-sm">
              Open Scanner
            </Link>
          </div>
        </div>

        {/* Navigation Tabs */}
        <div style={{ marginBottom: 24, overflowX: "auto" }}>
          <div className="tabs">
            {[
              { id: "overview", label: "Overview", icon: <LayoutDashboard size={14} /> },
              { id: "members", label: "Members", icon: <Users size={14} /> },
              { id: "rules", label: "Rules & Wallet", icon: <SlidersHorizontal size={14} /> },
              { id: "reminders", label: "Reminders", icon: <Bell size={14} /> },
              { id: "qr", label: "QR Poster", icon: <QrCode size={14} /> },
              { id: "staff", label: "Staff", icon: <UserPlus size={14} /> },
              { id: "audit", label: "Audit Log", icon: <ClipboardList size={14} /> },
            ].map((item) => (
              <button
                key={item.id}
                type="button"
                className={`tab-btn ${tab === item.id ? "active" : ""}`}
                onClick={() => setTab(item.id as TabId)}
              >
                {item.icon} {item.label}
              </button>
            ))}
          </div>
        </div>

        {loading || !dashboard ? (
          <div style={{ display: "flex", justifyContent: "center", padding: "70px 0" }}>
            <div className="spinner spinner-dark" style={{ width: 28, height: 28 }} />
          </div>
        ) : (
          <div className="fade-in">
            {/* OVERVIEW */}
            {tab === "overview" && (
              <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
                <div className="kpi-grid">
                  <div className="kpi-card">
                    <span className="kpi-label">Total Members</span>
                    <span className="kpi-value">{dashboard.summary.total_members}</span>
                    <span className="kpi-sub">{dashboard.summary.active_members} active · {dashboard.summary.inactive_members} inactive</span>
                  </div>
                  <div className="kpi-card">
                    <span className="kpi-label">Retention Rate</span>
                    <span className="kpi-value">{dashboard.summary.retention_rate}%</span>
                    <span className="kpi-sub">{dashboard.summary.repeat_rate}% repeat visitors</span>
                  </div>
                  <div className="kpi-card">
                    <span className="kpi-label">Total Stamps</span>
                    <span className="kpi-value">{dashboard.summary.total_stamps}</span>
                    <span className="kpi-sub">{dashboard.summary.rewards_ready} reward(s) ready now</span>
                  </div>
                  <div className="kpi-card">
                    <span className="kpi-label">Rewards Redeemed</span>
                    <span className="kpi-value">{dashboard.summary.total_redemptions}</span>
                    <span className="kpi-sub">{dashboard.summary.consent_rate}% opted into reminders</span>
                  </div>
                </div>

                {dashboard.summary.pending_outbox_jobs > 0 && (
                  <div className="callout callout-warn" style={{ justifyContent: "space-between", alignItems: "center", flexWrap: "wrap" }}>
                    <span>
                      <strong>{dashboard.summary.pending_outbox_jobs} Google Wallet update(s)</strong> waiting for retry. Stamps remain safely stored.
                    </span>
                    <button onClick={retryOutbox} className="btn btn-secondary btn-sm">
                      <Wallet size={14} /> Retry Now
                    </button>
                  </div>
                )}

                <div className="chart-grid">
                  <div className="surface panel-pad">
                    <h2 style={{ fontSize: 16.5, fontWeight: 650, marginBottom: 4 }}>Visits &amp; Redemptions (14 days)</h2>
                    <p style={{ fontSize: 12.5, color: "var(--ink-muted)", marginBottom: 16 }}>Daily stamps issued vs. rewards claimed</p>
                    <div style={{ width: "100%", height: 240 }}>
                      <ResponsiveContainer>
                        <AreaChart data={dashboard.daily_series} margin={{ top: 8, right: 8, left: -24, bottom: 0 }}>
                          <defs>
                            <linearGradient id="sageFill" x1="0" y1="0" x2="0" y2="1">
                              <stop offset="5%" stopColor="#3e6254" stopOpacity={0.22} />
                              <stop offset="95%" stopColor="#3e6254" stopOpacity={0.01} />
                            </linearGradient>
                          </defs>
                          <CartesianGrid strokeDasharray="3 3" stroke="rgba(34,30,26,0.06)" vertical={false} />
                          <XAxis dataKey="label" interval={1} padding={{ left: 6, right: 6 }} tick={{ fontSize: 11.5, fill: "#8a8076" }} axisLine={false} tickLine={false} />
                          <YAxis allowDecimals={false} tick={{ fontSize: 11.5, fill: "#8a8076" }} axisLine={false} tickLine={false} />
                          <Tooltip
                            contentStyle={{
                              background: "#fff",
                              border: "1px solid rgba(34,30,26,0.08)",
                              borderRadius: 12,
                              boxShadow: "0 10px 24px -10px rgba(34,30,26,0.12)",
                              fontSize: 12.5,
                            }}
                          />
                          <Area type="monotone" dataKey="stamps" stroke="#3e6254" strokeWidth={2.2} fill="url(#sageFill)" name="Stamps" />
                          <Area type="monotone" dataKey="redemptions" stroke="#b67a4c" strokeWidth={2} fill="transparent" name="Redemptions" />
                        </AreaChart>
                      </ResponsiveContainer>
                    </div>
                  </div>

                  <div className="surface panel-pad">
                    <h2 style={{ fontSize: 16.5, fontWeight: 650, marginBottom: 4 }}>Weekday Demand Baseline</h2>
                    <p style={{ fontSize: 12.5, color: "var(--ink-muted)", marginBottom: 16 }}>Simple average before Phase 2 forecasting</p>
                    <div style={{ width: "100%", height: 240 }}>
                      <ResponsiveContainer>
                        <BarChart data={dashboard.weekday_demand} margin={{ top: 8, right: 8, left: -24, bottom: 0 }}>
                          <CartesianGrid strokeDasharray="3 3" stroke="rgba(34,30,26,0.06)" vertical={false} />
                          <XAxis dataKey="day" tick={{ fontSize: 11.5, fill: "#8a8076" }} axisLine={false} tickLine={false} />
                          <YAxis allowDecimals={false} tick={{ fontSize: 11.5, fill: "#8a8076" }} axisLine={false} tickLine={false} />
                          <Tooltip
                            contentStyle={{
                              background: "#fff",
                              border: "1px solid rgba(34,30,26,0.08)",
                              borderRadius: 12,
                              fontSize: 12.5,
                            }}
                          />
                          <Bar dataKey="visits" fill="#b67a4c" radius={[8, 8, 2, 2]} name="Visits" />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* MEMBERS */}
            {tab === "members" && (
              <div className="surface panel-pad">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12, marginBottom: 18 }}>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                    {[
                      { id: "all", label: "All" },
                      { id: "active", label: "Active" },
                      { id: "inactive", label: "Inactive" },
                      { id: "reward_ready", label: "Reward Ready" },
                      { id: "consented", label: "Consented" },
                    ].map((f) => (
                      <button
                        key={f.id}
                        className={`btn btn-sm ${memberFilter === f.id ? "btn-primary" : "btn-secondary"}`}
                        onClick={() => setMemberFilter(f.id)}
                      >
                        {f.label}
                      </button>
                    ))}
                  </div>
                  <input
                    className="input"
                    placeholder="Search name or token..."
                    value={memberSearch}
                    onChange={(e) => setMemberSearch(e.target.value)}
                    style={{ maxWidth: 240, padding: "8px 13px", fontSize: 13.5 }}
                  />
                </div>

                <div className="table-wrap">
                  <table className="table">
                    <thead>
                      <tr>
                        <th>Member</th>
                        <th>Progress</th>
                        <th>Status</th>
                        <th>Last Visit</th>
                        <th>Consent</th>
                        <th>Wallet</th>
                        <th></th>
                      </tr>
                    </thead>
                    <tbody>
                      {members.length === 0 ? (
                        <tr><td colSpan={7} style={{ textAlign: "center", color: "var(--ink-muted)", padding: 32 }}>No matching members.</td></tr>
                      ) : (
                        members.map((m) => (
                          <tr key={m.id}>
                            <td>
                              <div style={{ fontWeight: 600 }}>{m.customer_name}</div>
                              <div className="mono" style={{ fontSize: 11.5, color: "var(--ink-muted)" }}>{m.card_token} · {m.phone_masked}</div>
                            </td>
                            <td className="tabular">
                              <strong>{m.stamp_balance}</strong>/{m.stamps_required}
                              <div style={{ fontSize: 11.5, color: "var(--ink-muted)" }}>{m.lifetime_stamps} total · {m.lifetime_redemptions} redeemed</div>
                            </td>
                            <td>
                              <StatusBadge value={m.status} />
                              {m.is_inactive && <span className="badge badge-danger" style={{ marginLeft: 6 }}>Inactive</span>}
                            </td>
                            <td style={{ fontSize: 13, color: "var(--ink-secondary)" }}>
                              {m.days_since_visit !== null ? `${m.days_since_visit}d ago` : "Never"}
                            </td>
                            <td>
                              {m.marketing_consent ? <span className="badge badge-success">Opted in</span> : <span className="badge badge-neutral">No</span>}
                            </td>
                            <td><StatusBadge value={m.wallet_sync_status} /></td>
                            <td style={{ textAlign: "right" }}>
                              <div style={{ display: "inline-flex", gap: 6 }}>
                                <Link href={`/card/${m.card_token}`} className="btn btn-ghost btn-sm">Card</Link>
                                <button onClick={() => handleDeleteMember(m.id, m.customer_name)} className="btn btn-ghost btn-sm" title="Delete member data">
                                  <Trash2 size={14} color="#9b3737" />
                                </button>
                              </div>
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* RULES & WALLET */}
            {tab === "rules" && settings && (
              <div className="two-col" style={{ alignItems: "start" }}>
                <form onSubmit={saveRules} className="surface panel-pad" style={{ display: "flex", flexDirection: "column", gap: 15 }}>
                  <h2 style={{ fontSize: 18, fontWeight: 700 }}>Reward &amp; Anti-Fraud Rules</h2>
                  <div className="field">
                    <label className="label">Café name</label>
                    <input className="input" value={settings.name} onChange={(e) => setSettings({ ...settings, name: e.target.value })} />
                  </div>
                  <div className="two-col" style={{ gap: 12 }}>
                    <div className="field">
                      <label className="label">Stamps required</label>
                      <input className="input" type="number" min={1} max={30} value={settings.stamps_required} onChange={(e) => setSettings({ ...settings, stamps_required: Number(e.target.value) })} />
                    </div>
                    <div className="field">
                      <label className="label">Cooldown (minutes)</label>
                      <input className="input" type="number" min={0} max={1440} value={settings.cooldown_minutes} onChange={(e) => setSettings({ ...settings, cooldown_minutes: Number(e.target.value) })} />
                    </div>
                  </div>
                  <div className="field">
                    <label className="label">Reward description</label>
                    <input className="input" value={settings.reward} onChange={(e) => setSettings({ ...settings, reward: e.target.value })} />
                  </div>
                  <div className="two-col" style={{ gap: 12 }}>
                    <div className="field">
                      <label className="label">Daily stamp limit</label>
                      <input className="input" type="number" min={1} max={50} value={settings.daily_stamp_limit} onChange={(e) => setSettings({ ...settings, daily_stamp_limit: Number(e.target.value) })} />
                    </div>
                    <div className="field">
                      <label className="label">Inactive after (days)</label>
                      <input className="input" type="number" min={1} max={180} value={settings.inactivity_days} onChange={(e) => setSettings({ ...settings, inactivity_days: Number(e.target.value) })} />
                    </div>
                  </div>
                  <div className="field">
                    <label className="label">Nearby notification copy</label>
                    <input className="input" value={settings.nearby_message} onChange={(e) => setSettings({ ...settings, nearby_message: e.target.value })} />
                  </div>

                  <div className="check-row" style={{ justifyContent: "space-between", alignItems: "center" }}>
                    <div>
                      <strong style={{ fontSize: 13.5, display: "block" }}>Simulate Google Wallet outage (Test T5)</strong>
                      <span style={{ fontSize: 12.5, color: "var(--ink-secondary)" }}>Forces pass updates to fail &amp; queue for retry while stamps still save.</span>
                    </div>
                    <button
                      type="button"
                      role="switch"
                      aria-checked={settings.simulate_wallet_failure}
                      className={`toggle ${settings.simulate_wallet_failure ? "on" : ""}`}
                      onClick={() => setSettings({ ...settings, simulate_wallet_failure: !settings.simulate_wallet_failure })}
                    />
                  </div>

                  <button type="submit" className="btn btn-primary" disabled={savingRules}>
                    {savingRules ? <span className="spinner" /> : "Save Rules"}
                  </button>
                </form>

                <div className="surface panel-pad" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10 }}>
                    <div>
                      <h2 style={{ fontSize: 18, fontWeight: 700 }}>Wallet Sync Outbox</h2>
                      <p style={{ fontSize: 12.5, color: "var(--ink-secondary)" }}>Automatic background retries when Wallet API fails</p>
                    </div>
                    <button onClick={retryOutbox} className="btn btn-secondary btn-sm">
                      <RefreshCw size={13} /> Retry Queue
                    </button>
                  </div>
                  <div className="table-wrap">
                    <table className="table">
                      <thead>
                        <tr><th>Operation</th><th>Status</th><th>Attempts</th><th>Error</th></tr>
                      </thead>
                      <tbody>
                        {outbox.length === 0 ? (
                          <tr><td colSpan={4} style={{ color: "var(--ink-muted)", textAlign: "center", padding: 24 }}>All wallet passes are in sync.</td></tr>
                        ) : (
                          outbox.slice(0, 12).map((j) => (
                            <tr key={j.id}>
                              <td className="mono" style={{ fontSize: 12 }}>{j.operation}</td>
                              <td><StatusBadge value={j.status} /></td>
                              <td className="tabular">{j.attempts}</td>
                              <td style={{ fontSize: 12, color: "var(--ink-secondary)", maxWidth: 180 }}>{j.last_error || "—"}</td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}

            {/* REMINDERS */}
            {tab === "reminders" && (
              <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
                <div className="surface panel-pad" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 16 }}>
                  <div>
                    <h2 style={{ fontSize: 19, fontWeight: 700 }}>Inactivity Reminders &amp; Nearby Alerts</h2>
                    <p style={{ fontSize: 13.5, color: "var(--ink-secondary)", marginTop: 4 }}>
                      Respects separate consent (T6) and enforces at most 1 reminder per ISO week (T4).
                    </p>
                  </div>
                  <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
                    <button onClick={runReminders} className="btn btn-primary">
                      <Send size={15} /> Run Weekly Reminders
                    </button>
                    <button onClick={triggerNearby} className="btn btn-secondary">
                      <MapPin size={15} /> Preview Nearby Alerts
                    </button>
                  </div>
                </div>

                {lastReminderRun && (
                  <div className="callout callout-info">
                    <div>
                      <strong>Last job ({lastReminderRun.job_type} · {lastReminderRun.week_key}):</strong>{" "}
                      Sent <strong>{lastReminderRun.sent}</strong> · Skipped no consent: <strong>{lastReminderRun.skipped_no_consent}</strong> · Skipped weekly limit: <strong>{lastReminderRun.skipped_cooldown}</strong>
                    </div>
                  </div>
                )}

                <div className="surface panel-pad">
                  <h3 style={{ fontSize: 16, fontWeight: 650, marginBottom: 12 }}>Message Log</h3>
                  <div className="table-wrap">
                    <table className="table">
                      <thead><tr><th>Type</th><th>Status</th><th>Content</th><th>Sent</th></tr></thead>
                      <tbody>
                        {messages.length === 0 ? (
                          <tr><td colSpan={4} style={{ textAlign: "center", color: "var(--ink-muted)", padding: 28 }}>No messages sent yet.</td></tr>
                        ) : (
                          messages.map((m) => (
                            <tr key={m.id}>
                              <td className="mono" style={{ fontSize: 12 }}>{m.type}</td>
                              <td><StatusBadge value={m.status} /></td>
                              <td style={{ fontSize: 13, maxWidth: 420 }}>{m.content}</td>
                              <td style={{ fontSize: 12.5, color: "var(--ink-muted)" }}>{new Date(m.sent_at).toLocaleString()}</td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}

            {/* QR POSTER */}
            {tab === "qr" && (
              <div className="container-narrow" style={{ maxWidth: 480 }}>
                <div className="surface panel-pad-lg" style={{ textAlign: "center", display: "flex", flexDirection: "column", alignItems: "center", gap: 18 }}>
                  <span className="badge badge-sage">Counter Sign-Up Poster</span>
                  <h2 style={{ fontSize: 28, fontWeight: 700 }}>{dashboard.cafe.name}</h2>
                  <p style={{ color: "var(--ink-secondary)", fontSize: 15 }}>
                    Scan to join our loyalty club &amp; collect <strong>{dashboard.cafe.stamps_required} stamps</strong> for a <strong>{dashboard.cafe.reward}</strong>.
                  </p>
                  <QrMatrix value={joinUrl} size={220} />
                  <div className="mono" style={{ fontSize: 12, color: "var(--ink-muted)", background: "var(--bg-soft)", padding: "6px 12px", borderRadius: 999 }}>
                    {joinUrl}
                  </div>
                  <div className="no-print" style={{ display: "flex", gap: 10, flexWrap: "wrap", justifyContent: "center" }}>
                    <button
                      className="btn btn-secondary btn-sm"
                      onClick={() => {
                        navigator.clipboard?.writeText(joinUrl);
                        toast.push("Join URL copied!", "success");
                      }}
                    >
                      <Copy size={14} /> Copy Link
                    </button>
                    <button className="btn btn-primary btn-sm" onClick={() => window.print()}>
                      <Printer size={14} /> Print Poster
                    </button>
                  </div>
                </div>
              </div>
            )}

            {/* STAFF */}
            {tab === "staff" && (
              <div className="two-col" style={{ alignItems: "start" }}>
                <div className="surface panel-pad">
                  <h2 style={{ fontSize: 18, fontWeight: 700, marginBottom: 14 }}>Team Accounts</h2>
                  <div className="table-wrap">
                    <table className="table">
                      <thead><tr><th>Name</th><th>Role</th><th>Status</th><th></th></tr></thead>
                      <tbody>
                        {staffList.map((s) => (
                          <tr key={s.id}>
                            <td>
                              <div style={{ fontWeight: 600 }}>{s.name}</div>
                              <div style={{ fontSize: 12, color: "var(--ink-muted)" }}>{s.email}</div>
                            </td>
                            <td><StatusBadge value={s.role} /></td>
                            <td><StatusBadge value={s.is_active ? "active" : "inactive"} /></td>
                            <td style={{ textAlign: "right" }}>
                              {s.id !== user.id && (
                                <button className="btn btn-secondary btn-sm" onClick={() => toggleStaffActive(s)}>
                                  {s.is_active ? "Disable" : "Enable"}
                                </button>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <form onSubmit={handleAddStaff} className="surface panel-pad" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
                  <h2 style={{ fontSize: 18, fontWeight: 700 }}>Add Staff Account</h2>
                  <div className="field">
                    <label className="label">Full name</label>
                    <input className="input" value={newStaffName} onChange={(e) => setNewStaffName(e.target.value)} required />
                  </div>
                  <div className="field">
                    <label className="label">Email</label>
                    <input className="input" type="email" value={newStaffEmail} onChange={(e) => setNewStaffEmail(e.target.value)} required />
                  </div>
                  <div className="field">
                    <label className="label">Temporary password (min 8 chars)</label>
                    <input className="input" type="password" minLength={8} value={newStaffPass} onChange={(e) => setNewStaffPass(e.target.value)} required />
                  </div>
                  <div className="field">
                    <label className="label">Role</label>
                    <select className="select" value={newStaffRole} onChange={(e) => setNewStaffRole(e.target.value as "staff" | "owner")}>
                      <option value="staff">Staff (Scanner only)</option>
                      <option value="owner">Owner (Full café access)</option>
                    </select>
                  </div>
                  <button type="submit" className="btn btn-primary">Create Account</button>
                </form>
              </div>
            )}

            {/* AUDIT LOG */}
            {tab === "audit" && (
              <div className="surface panel-pad">
                <h2 style={{ fontSize: 18, fontWeight: 700, marginBottom: 4 }}>Audit Log</h2>
                <p style={{ fontSize: 13, color: "var(--ink-secondary)", marginBottom: 16 }}>
                  Append-only trail of stamps, redemptions, rejected cooldown attempts, logins, and rule updates.
                </p>
                <div className="table-wrap">
                  <table className="table">
                    <thead><tr><th>Action</th><th>Actor</th><th>Details</th><th>Timestamp</th></tr></thead>
                    <tbody>
                      {auditLogs.map((log) => (
                        <tr key={log.id}>
                          <td className="mono" style={{ fontSize: 12.5 }}>{log.action}</td>
                          <td style={{ fontSize: 13 }}>{log.actor_label}</td>
                          <td className="mono" style={{ fontSize: 11.5, color: "var(--ink-secondary)", maxWidth: 320, overflow: "hidden", textOverflow: "ellipsis" }}>
                            {JSON.stringify(log.details)}
                          </td>
                          <td style={{ fontSize: 12.5, color: "var(--ink-muted)", whiteSpace: "nowrap" }}>
                            {new Date(log.created_at).toLocaleString()}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
