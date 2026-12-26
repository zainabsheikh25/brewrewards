"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  Camera,
  CheckCircle2,
  Clock,
  Coffee,
  Gift,
  RefreshCw,
  RotateCcw,
  ScanLine,
  ShieldAlert,
  Sparkles,
  Zap,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch, newIdempotencyKey } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useToast } from "@/components/ToastProvider";
import type { RedeemResult, ScanLookupData, StampResult } from "@/lib/types";

const QUICK_TOKENS = [
  { label: "Zara (8/8 Ready)", token: "BR-CEDAR-ZARA01" },
  { label: "Omar (5/8)", token: "BR-CEDAR-OMAR02" },
  { label: "Sana (0/8)", token: "BR-CEDAR-SANA09" },
  { label: "Kumo Card (Test T3 Block)", token: "BR-KUMO-MEHAK1" },
];

export default function StaffScannerPage() {
  const { user, loading: authLoading } = useAuth();
  const toast = useToast();

  const [tokenInput, setTokenInput] = useState("");
  const [lookup, setLookup] = useState<ScanLookupData | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionBusy, setActionBusy] = useState<"stamp" | "redeem" | null>(null);
  const [error, setError] = useState("");
  const [lastResult, setLastResult] = useState<{
    kind: "stamp" | "redeem";
    message: string;
    latencyMs: number;
    replay: boolean;
    walletStatus: string;
    walletError: string | null;
    idemKey: string;
  } | null>(null);
  const [nameConfirmed, setNameConfirmed] = useState(true);
  const [cooldown, setCooldown] = useState(0);
  const [cameraOpen, setCameraOpen] = useState(false);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setInterval(() => setCooldown((c) => Math.max(0, c - 1)), 1000);
    return () => clearInterval(t);
  }, [cooldown]);

  useEffect(() => {
    return () => {
      stopCamera();
    };
  }, []);

  function stopCamera() {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((tr) => tr.stop());
      streamRef.current = null;
    }
    setCameraOpen(false);
  }

  async function startCamera() {
    if (typeof window === "undefined" || !navigator.mediaDevices?.getUserMedia) {
      toast.push("Camera access unavailable in this browser. Paste a token below.", "info");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
      streamRef.current = stream;
      setCameraOpen(true);
      setTimeout(() => {
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          videoRef.current.play().catch(() => {});
        }
        // Use BarcodeDetector if available (Chrome/Android)
        const BD = (window as unknown as { BarcodeDetector?: new (opts: { formats: string[] }) => { detect: (src: HTMLVideoElement) => Promise<{ rawValue: string }[]> } }).BarcodeDetector;
        if (!BD) {
          toast.push("Live QR auto-detect requires Chrome/Edge. You can also enter the token manually.", "info");
          return;
        }
        const detector = new BD({ formats: ["qr_code"] });
        const poll = setInterval(async () => {
          if (!videoRef.current || !streamRef.current) {
            clearInterval(poll);
            return;
          }
          try {
            const codes = await detector.detect(videoRef.current);
            if (codes.length > 0 && codes[0].rawValue) {
              clearInterval(poll);
              stopCamera();
              setTokenInput(codes[0].rawValue);
              performLookup(codes[0].rawValue);
            }
          } catch {
            // ignore transient frame errors
          }
        }, 500);
      }, 150);
    } catch {
      toast.push("Camera permission denied. Enter or tap a card token instead.", "error");
    }
  }

  async function performLookup(rawToken?: string) {
    const token = (rawToken ?? tokenInput).trim();
    if (!token) return;
    setBusy(true);
    setError("");
    setLastResult(null);
    try {
      const data = await apiFetch<ScanLookupData>("/scans/lookup", {
        method: "POST",
        auth: true,
        body: JSON.stringify({ card_token: token }),
      });
      setLookup(data);
      setCooldown(data.cooldown_remaining_seconds);
      setNameConfirmed(true);
    } catch (err) {
      setLookup(null);
      setError(err instanceof Error ? err.message : "Lookup failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleAddStamp(replayKey?: string) {
    if (!lookup) return;
    const key = replayKey || newIdempotencyKey("stamp");
    setActionBusy("stamp");
    setError("");
    try {
      const res = await apiFetch<StampResult>("/stamps", {
        method: "POST",
        auth: true,
        idempotencyKey: key,
        body: JSON.stringify({ card_token: lookup.card_token, idempotency_key: key }),
      });
      setLastResult({
        kind: "stamp",
        message: res.idempotent_replay
          ? `Idempotent retry ignored — balance stays ${res.stamp_balance}/${res.stamps_required}`
          : `Stamp added! Balance is now ${res.stamp_balance}/${res.stamps_required}`,
        latencyMs: res.latency_ms,
        replay: res.idempotent_replay,
        walletStatus: res.wallet_sync_status,
        walletError: res.wallet_error,
        idemKey: key,
      });
      toast.push(res.idempotent_replay ? "Duplicate request safely ignored (T1)." : "Stamp confirmed!", res.idempotent_replay ? "info" : "success");
      await refreshLookupOnly(lookup.card_token);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add stamp.");
    } finally {
      setActionBusy(null);
    }
  }

  async function handleRedeem(replayKey?: string) {
    if (!lookup) return;
    const key = replayKey || newIdempotencyKey("redeem");
    setActionBusy("redeem");
    setError("");
    try {
      const res = await apiFetch<RedeemResult>("/redemptions", {
        method: "POST",
        auth: true,
        idempotencyKey: key,
        body: JSON.stringify({
          card_token: lookup.card_token,
          idempotency_key: key,
          customer_name_confirmed: nameConfirmed,
        }),
      });
      setLastResult({
        kind: "redeem",
        message: res.idempotent_replay
          ? `Retry ignored — reward already redeemed`
          : `Redeemed ${res.reward_label}! Remaining balance: ${res.stamp_balance}`,
        latencyMs: res.latency_ms,
        replay: res.idempotent_replay,
        walletStatus: res.wallet_sync_status,
        walletError: res.wallet_error,
        idemKey: key,
      });
      toast.push(res.idempotent_replay ? "Duplicate redemption safely ignored." : "Reward redeemed!", res.idempotent_replay ? "info" : "success");
      await refreshLookupOnly(lookup.card_token);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Redemption rejected.");
    } finally {
      setActionBusy(null);
    }
  }

  async function refreshLookupOnly(token: string) {
    try {
      const data = await apiFetch<ScanLookupData>("/scans/lookup", {
        method: "POST",
        auth: true,
        body: JSON.stringify({ card_token: token }),
      });
      setLookup(data);
      setCooldown(data.cooldown_remaining_seconds);
    } catch {
      // keep existing state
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

  if (!user) {
    return (
      <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
        <Navbar />
        <main className="container-narrow" style={{ padding: "80px 20px", textAlign: "center" }}>
          <div className="surface panel-pad-lg">
            <ScanLine size={32} color="#3e6254" style={{ marginBottom: 12 }} />
            <h1 style={{ fontSize: 24, fontWeight: 700 }}>Staff Scanner</h1>
            <p style={{ color: "var(--ink-secondary)", marginTop: 8 }}>
              Sign in as café staff or owner to scan loyalty passes and add stamps.
            </p>
            <Link href="/login" className="btn btn-primary" style={{ marginTop: 20 }}>
              Sign in to continue
            </Link>
          </div>
        </main>
      </div>
    );
  }

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <Navbar />
      <main className="container" style={{ maxWidth: 880, padding: "36px 24px 64px" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", flexWrap: "wrap", gap: 12, marginBottom: 24 }}>
          <div>
            <h1 style={{ fontSize: 28, fontWeight: 700 }}>Counter Scanner</h1>
            <p style={{ fontSize: 14, color: "var(--ink-secondary)", marginTop: 4 }}>
              Signed in to <strong>{user.cafe_name || "All cafés (Admin)"}</strong> · Scan, verify name, tap once.
            </p>
          </div>
          <button
            type="button"
            className={`btn btn-sm ${cameraOpen ? "btn-danger-soft" : "btn-secondary"}`}
            onClick={() => (cameraOpen ? stopCamera() : startCamera())}
          >
            <Camera size={15} /> {cameraOpen ? "Close Camera" : "Scan with Camera"}
          </button>
        </div>

        {/* Camera Viewport */}
        {cameraOpen && (
          <div className="surface panel-pad" style={{ marginBottom: 20, textAlign: "center" }}>
            <video
              ref={videoRef}
              playsInline
              muted
              style={{ width: "100%", maxWidth: 420, borderRadius: 16, background: "#f4f0e9" }}
            />
            <p style={{ fontSize: 13, color: "var(--ink-muted)", marginTop: 10 }}>Point camera at the guest&apos;s QR loyalty card</p>
          </div>
        )}

        {/* Token Input Panel */}
        <div className="surface panel-pad" style={{ marginBottom: 20 }}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              performLookup();
            }}
            style={{ display: "flex", gap: 10, flexWrap: "wrap" }}
          >
            <input
              id="scanner-token-input"
              className="input mono"
              placeholder="Enter or scan card token (e.g. BR-CEDAR-OMAR02)"
              value={tokenInput}
              onChange={(e) => setTokenInput(e.target.value)}
              style={{ flex: 1, minWidth: 220 }}
            />
            <button id="scanner-lookup-btn" type="submit" className="btn btn-primary" disabled={busy || !tokenInput.trim()}>
              {busy ? <span className="spinner" /> : <><ScanLine size={16} /> Look up</>}
            </button>
          </form>

          <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginTop: 14, alignItems: "center" }}>
            <span style={{ fontSize: 12, color: "var(--ink-muted)", fontWeight: 550 }}>Quick test:</span>
            {QUICK_TOKENS.map((qt) => (
              <button
                key={qt.token}
                type="button"
                className="btn btn-secondary btn-sm"
                style={{ fontSize: 12, padding: "5px 11px" }}
                onClick={() => {
                  setTokenInput(qt.token);
                  performLookup(qt.token);
                }}
              >
                {qt.label}
              </button>
            ))}
          </div>
        </div>

        {/* Error / Tenant Block Alert */}
        {error && (
          <div className="callout callout-danger fade-in" style={{ marginBottom: 20 }}>
            <ShieldAlert size={18} style={{ flexShrink: 0, marginTop: 1 }} />
            <div>
              <strong>Action blocked</strong>
              <div style={{ marginTop: 2 }}>{error}</div>
            </div>
          </div>
        )}

        {/* Confirmation Result Banner */}
        {lastResult && (
          <div
            className={`callout fade-in ${lastResult.walletStatus === "failed" ? "callout-warn" : lastResult.replay ? "callout-info" : "callout-success"}`}
            style={{ marginBottom: 20, justifyContent: "space-between", flexWrap: "wrap", alignItems: "center" }}
          >
            <div style={{ display: "flex", gap: 10, alignItems: "flex-start" }}>
              <CheckCircle2 size={19} style={{ flexShrink: 0, marginTop: 1 }} />
              <div>
                <strong>{lastResult.message}</strong>
                <div style={{ fontSize: 12.5, marginTop: 3, display: "flex", flexWrap: "wrap", gap: 12 }}>
                  <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                    <Zap size={12} /> Confirmed in <strong className="tabular">{lastResult.latencyMs}ms</strong>
                  </span>
                  <span>Wallet: <strong>{lastResult.walletStatus}</strong></span>
                  {lastResult.walletError && <span>({lastResult.walletError} — queued for retry)</span>}
                </div>
              </div>
            </div>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => (lastResult.kind === "stamp" ? handleAddStamp(lastResult.idemKey) : handleRedeem(lastResult.idemKey))}
              title="Send the exact same Idempotency-Key again to verify duplicate protection (T1)"
            >
              <RotateCcw size={13} /> Retry Same Request
            </button>
          </div>
        )}

        {/* Looked-up Member Card */}
        {lookup && (
          <div className="surface panel-pad-lg fade-in">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", flexWrap: "wrap", gap: 14 }}>
              <div>
                <div style={{ fontSize: 12, fontWeight: 600, color: "var(--ink-muted)", textTransform: "uppercase", letterSpacing: "0.04em" }}>
                  Verify member name
                </div>
                <h2 style={{ fontSize: 28, fontWeight: 700, marginTop: 2 }}>{lookup.customer_name}</h2>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 10, marginTop: 6, fontSize: 13, color: "var(--ink-secondary)" }}>
                  <span className="mono">{lookup.card_token}</span>
                  <span>·</span>
                  <span>Phone: {lookup.customer_phone_masked}</span>
                </div>
              </div>
              <div style={{ display: "flex", flexDirection: "column", alignItems: "flex-end", gap: 6 }}>
                <StatusBadge value={lookup.status} />
                <StatusBadge value={lookup.wallet_sync_status} />
              </div>
            </div>

            {/* Balance & Limits Strip */}
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))",
                gap: 12,
                marginTop: 22,
                padding: 16,
                borderRadius: 14,
                background: "var(--bg-soft)",
              }}
            >
              <div>
                <div style={{ fontSize: 12, color: "var(--ink-muted)" }}>Stamps</div>
                <div style={{ fontSize: 24, fontWeight: 700, fontFamily: "var(--font-display)" }} className="tabular">
                  {lookup.stamp_balance} / {lookup.stamps_required}
                </div>
              </div>
              <div>
                <div style={{ fontSize: 12, color: "var(--ink-muted)" }}>Today&apos;s stamps</div>
                <div style={{ fontSize: 24, fontWeight: 700, fontFamily: "var(--font-display)" }} className="tabular">
                  {lookup.stamps_today} / {lookup.daily_stamp_limit}
                </div>
              </div>
              <div>
                <div style={{ fontSize: 12, color: "var(--ink-muted)" }}>Cooldown</div>
                <div style={{ fontSize: 20, fontWeight: 650, color: cooldown > 0 ? "var(--warn-ink)" : "var(--success-ink)", display: "flex", alignItems: "center", gap: 5 }}>
                  <Clock size={16} />
                  {cooldown > 0 ? `${cooldown}s` : "Ready"}
                </div>
              </div>
            </div>

            {cooldown > 0 && (
              <div className="callout callout-warn" style={{ marginTop: 16 }}>
                Cooldown active — wait <strong className="tabular">{cooldown}s</strong> before adding another stamp.
              </div>
            )}

            {/* Primary 2-tap Actions */}
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: 12, marginTop: 20 }}>
              <button
                id="btn-add-stamp"
                type="button"
                className="btn btn-primary btn-lg"
                disabled={actionBusy !== null || cooldown > 0 || lookup.stamps_today >= lookup.daily_stamp_limit}
                onClick={() => handleAddStamp()}
              >
                {actionBusy === "stamp" ? <span className="spinner" /> : <><Coffee size={18} /> Add +1 Stamp</>}
              </button>

              <button
                id="btn-redeem-reward"
                type="button"
                className={`btn btn-lg ${lookup.can_redeem ? "btn-latte" : "btn-secondary"}`}
                disabled={actionBusy !== null || !lookup.can_redeem || !nameConfirmed}
                onClick={() => handleRedeem()}
              >
                {actionBusy === "redeem" ? (
                  <span className="spinner" />
                ) : (
                  <><Gift size={18} /> {lookup.can_redeem ? `Redeem: ${lookup.reward}` : "Reward not earned yet"}</>
                )}
              </button>
            </div>

            {lookup.can_redeem && (
              <label className="check-row" style={{ marginTop: 12, background: "var(--latte-soft)", borderColor: "rgba(182, 122, 76, 0.2)" }}>
                <input type="checkbox" checked={nameConfirmed} onChange={(e) => setNameConfirmed(e.target.checked)} />
                <span style={{ fontSize: 13 }}>
                  <Sparkles size={13} style={{ display: "inline", marginRight: 4, color: "var(--latte)" }} />
                  Confirmed guest&apos;s name (<strong>{lookup.customer_name}</strong>) before redemption (copied-card check)
                </span>
              </label>
            )}

            {/* Recent Activity */}
            <div style={{ marginTop: 24, paddingTop: 18, borderTop: "1px solid var(--border-hairline)" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
                <h3 style={{ fontSize: 14, fontWeight: 650, color: "var(--ink-secondary)" }}>Recent Activity</h3>
                <button className="btn btn-ghost btn-sm" onClick={() => refreshLookupOnly(lookup.card_token)}>
                  <RefreshCw size={13} /> Refresh
                </button>
              </div>
              {lookup.recent_events.length === 0 ? (
                <p style={{ fontSize: 13, color: "var(--ink-muted)" }}>No visits yet.</p>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                  {lookup.recent_events.map((ev, i) => (
                    <div key={i} style={{ display: "flex", justifyContent: "space-between", fontSize: 13, padding: "6px 10px", borderRadius: 8, background: "var(--bg-canvas)" }}>
                      <span>{ev.label}</span>
                      <span style={{ color: "var(--ink-muted)" }}>{new Date(ev.at).toLocaleString()}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
