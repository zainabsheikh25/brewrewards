"use client";

import React, { useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

type Scan = {
  target: string; status: "running" | "done" | "error" | "skipped"; command: string; summary_line: string;
  error: string | null; raw_output: string; flags: string[];
  ports: { port: number; protocol: string; service: string; version: string }[];
};
type Actor = {
  actor: string; email: string; score: number; trapped: boolean;
  fingerprint: { ip: string; os: string; browser: string; device: string };
  summary: { narrative: string; indicators: { title: string; points: number }[]; recommendations: string[] } | null;
  scan: Scan | null;
};
type Report = {
  threshold: number; actors: Actor[];
  log: { id: number; ts: number; email: string; action: string; detail: string; points: number }[];
};

const title = { fontSize: 16.5, fontWeight: 650, marginBottom: 12 } as const;
const empty = { fontSize: 13.5, color: "var(--ink-muted)" } as const;

export function DoppelgangerPanel() {
  const [data, setData] = useState<Report | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setData(await apiFetch<Report>("/doppel/report", { auth: true }));
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load the report.");
    }
  }, []);

  useEffect(() => {
    load();
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [load]);

  async function post(path: string) {
    try {
      await apiFetch(path, { method: "POST", auth: true });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed.");
    }
  }

  if (!data) return <div style={empty}>{error || "Loading..."}</div>;
  const trapped = data.actors.filter((a) => a.trapped);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      {error && <div className="callout callout-danger">{error}</div>}
      <div className="kpi-grid">
        {[
          ["Watched Sources", data.actors.length, "Attempts on owner sign-in"],
          ["Trapped", trapped.length, "Moved to the decoy board"],
          ["Highest Risk", Math.max(0, ...data.actors.map((a) => a.score)), `Threshold ${data.threshold}`],
          ["Scans Done", data.actors.filter((a) => a.scan?.status === "done").length, "Penetration section"],
        ].map(([label, value, sub]) => (
          <div className="kpi-card" key={label}>
            <span className="kpi-label">{label}</span>
            <span className="kpi-value">{value}</span>
            <span className="kpi-sub">{sub}</span>
          </div>
        ))}
      </div>

      <div className="surface panel-pad">
        <h2 style={title}>Attacker Fingerprints &amp; IP</h2>
        <div className="table-wrap">
          <table className="table">
            <thead><tr><th>Email tried</th><th>IP</th><th>OS</th><th>Browser</th><th>Device</th><th>Risk</th></tr></thead>
            <tbody>
              {data.actors.map((a) => (
                <tr key={a.actor}>
                  <td>{a.email}</td><td className="mono">{a.fingerprint.ip}</td><td>{a.fingerprint.os}</td>
                  <td>{a.fingerprint.browser}</td><td>{a.fingerprint.device}</td>
                  <td><span className={`badge ${a.trapped ? "badge-danger" : a.score > 0 ? "badge-warn" : "badge-success"}`}>{a.score}</span></td>
                </tr>
              ))}
              {data.actors.length === 0 && <tr><td colSpan={6} style={empty}>No activity yet.</td></tr>}
            </tbody>
          </table>
        </div>
      </div>

      <div className="surface panel-pad">
        <h2 style={title}>Summary: why the agent flagged them</h2>
        {trapped.length === 0 && <p style={empty}>No one has been flagged yet.</p>}
        {trapped.map((a) => a.summary && (
          <div key={a.actor} style={{ marginBottom: 18, fontSize: 13.5, lineHeight: 1.6 }}>
            <strong>{a.email}</strong> from <span className="mono">{a.fingerprint.ip}</span>
            <p style={{ margin: "6px 0" }}>{a.summary.narrative}</p>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
              {a.summary.indicators.map((i) => <span key={i.title} className="badge badge-danger">{i.title} +{i.points}</span>)}
            </div>
            <ul style={{ margin: "8px 0 0 18px" }}>{a.summary.recommendations.map((r) => <li key={r}>{r}</li>)}</ul>
          </div>
        ))}
      </div>

      <div className="surface panel-pad">
        <h2 style={title}>Penetration: Nmap scan of the intruder</h2>
        {trapped.length === 0 && <p style={empty}>No scans yet.</p>}
        {trapped.map((a) => (
          <div key={a.actor} style={{ marginBottom: 18, fontSize: 13.5 }}>
            <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
              <strong className="mono">{a.fingerprint.ip}</strong>
              <span className="badge badge-info">{a.scan?.status || "not scanned"}</span>
              <button className="btn btn-secondary btn-sm" disabled={a.scan?.status === "running"} onClick={() => post(`/doppel/scan/${a.actor}`)}>
                Perform scan
              </button>
            </div>
            {a.scan?.error && <p style={{ marginTop: 8 }}>{a.scan.error}</p>}
            {a.scan?.status === "done" && (
              <>
                <p style={{ margin: "8px 0" }}>{a.scan.summary_line}</p>
                {a.scan.flags.length > 0 && <div className="callout callout-warn">{a.scan.flags.join(" • ")}</div>}
                {a.scan.ports.length > 0 && (
                  <div className="table-wrap">
                    <table className="table">
                      <thead><tr><th>Port</th><th>Protocol</th><th>Service</th><th>Version</th></tr></thead>
                      <tbody>{a.scan.ports.map((p) => (
                        <tr key={`${p.protocol}${p.port}`}><td>{p.port}</td><td>{p.protocol}</td><td>{p.service}</td><td>{p.version || "-"}</td></tr>
                      ))}</tbody>
                    </table>
                  </div>
                )}
                <details style={{ marginTop: 8 }}>
                  <summary>Full nmap output</summary>
                  <pre className="mono" style={{ whiteSpace: "pre-wrap", fontSize: 11.5 }}>{a.scan.raw_output}</pre>
                </details>
              </>
            )}
          </div>
        ))}
      </div>

      <div className="surface panel-pad">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
          <h2 style={{ ...title, marginBottom: 0 }}>Live Activity Log</h2>
          <button className="btn btn-secondary btn-sm" onClick={() => window.confirm("Reset all Doppelganger demo data?") && post("/doppel/reset")}>
            Reset demo
          </button>
        </div>
        <div className="table-wrap" style={{ maxHeight: 340, overflowY: "auto" }}>
          <table className="table">
            <thead><tr><th>Time</th><th>Email</th><th>Action</th><th>Detail</th><th>Points</th></tr></thead>
            <tbody>
              {data.log.map((e) => (
                <tr key={e.id}>
                  <td>{new Date(e.ts * 1000).toLocaleTimeString()}</td><td>{e.email}</td><td>{e.action}</td>
                  <td>{e.detail}</td><td>{e.points}</td>
                </tr>
              ))}
              {data.log.length === 0 && <tr><td colSpan={5} style={empty}>No activity yet.</td></tr>}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
