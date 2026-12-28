"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { Wallet, ShieldCheck, Trash2, Code2, X, Copy, Check } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { CardPreview } from "@/components/CardPreview";
import { QrMatrix } from "@/components/QrMatrix";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch } from "@/lib/api";
import type { CardData, WalletLinkData } from "@/lib/types";
import { useToast } from "@/components/ToastProvider";

export default function CustomerCardPage() {
  const params = useParams<{ token: string }>();
  const router = useRouter();
  const toast = useToast();
  const token = params?.token || "";

  const [card, setCard] = useState<CardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [walletModal, setWalletModal] = useState<WalletLinkData | null>(null);
  const [copied, setCopied] = useState(false);

  const loadCard = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiFetch<CardData>(`/cards/${token}`);
      setCard(data);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Card not found");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    if (token) loadCard();
  }, [token, loadCard]);

  async function toggleConsent(field: "marketing_consent" | "nearby_consent") {
    if (!card) return;
    const nextMarketing = field === "marketing_consent" ? !card.marketing_consent : card.marketing_consent;
    const nextNearby = field === "nearby_consent" ? !card.nearby_consent : card.nearby_consent;
    try {
      const updated = await apiFetch<CardData>(`/cards/${card.card_token}/consent`, {
        method: "PATCH",
        body: JSON.stringify({ marketing_consent: nextMarketing, nearby_consent: nextNearby }),
      });
      setCard(updated);
      toast.push("Privacy preferences updated.", "success");
    } catch (err) {
      toast.push(err instanceof Error ? err.message : "Failed to update preferences.", "error");
    }
  }

  async function openWalletLink() {
    if (!card) return;
    try {
      const data = await apiFetch<WalletLinkData>(`/cards/${card.card_token}/wallet-link`);
      setWalletModal(data);
    } catch (err) {
      toast.push(err instanceof Error ? err.message : "Wallet service temporarily unavailable. Your web card still works!", "error");
    }
  }

  async function handleDelete() {
    if (!card) return;
    const confirmed = window.confirm("Delete your loyalty card and personal data permanently?");
    if (!confirmed) return;
    try {
      await apiFetch(`/cards/${card.card_token}`, { method: "DELETE" });
      toast.push("Your card and data have been deleted.", "info");
      router.push("/");
    } catch (err) {
      toast.push(err instanceof Error ? err.message : "Deletion failed.", "error");
    }
  }

  function copyToken() {
    if (!card) return;
    navigator.clipboard?.writeText(card.card_token);
    setCopied(true);
    toast.push("Card token copied.", "success");
    setTimeout(() => setCopied(false), 1800);
  }

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <Navbar />
      <main className="container-narrow" style={{ flex: 1, padding: "36px 20px 64px", maxWidth: 600 }}>
        {loading ? (
          <div style={{ display: "flex", justifyContent: "center", padding: "80px 0" }}>
            <div className="spinner spinner-dark" style={{ width: 28, height: 28 }} />
          </div>
        ) : !card ? (
          <div className="surface panel-pad-lg" style={{ textAlign: "center" }}>
            <h2>Card not found</h2>
            <p style={{ color: "var(--ink-secondary)", marginTop: 8 }}>{error}</p>
            <Link href="/join/cedar-and-steam" className="btn btn-primary" style={{ marginTop: 18 }}>
              Join Cedar &amp; Steam
            </Link>
          </div>
        ) : (
          <div className="fade-in" style={{ display: "flex", flexDirection: "column", gap: 20 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
              <div>
                <h1 style={{ fontSize: 24, fontWeight: 700 }}>Your Loyalty Card</h1>
                <p style={{ fontSize: 13.5, color: "var(--ink-secondary)" }}>Show this QR code at the counter to earn stamps</p>
              </div>
              <div style={{ display: "flex", gap: 8 }}>
                <StatusBadge value={card.status} />
                <StatusBadge value={card.wallet_sync_status} />
              </div>
            </div>

            {card.wallet_sync_status === "failed" && (
              <div className="callout callout-warn">
                Wallet sync is currently retrying in the background. Your <strong>{card.stamp_balance} stamp(s)</strong> are safely saved on this web card.
              </div>
            )}

            <CardPreview
              cafeName={card.cafe_name}
              customerName={card.customer_name}
              stampBalance={card.stamp_balance}
              stampsRequired={card.stamps_required}
              reward={card.reward}
              cardToken={card.card_token}
              accentColor={card.brand_color}
            />

            {/* QR Code & Wallet Action */}
            <div className="surface panel-pad" style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 16 }}>
              <QrMatrix value={card.card_token} size={172} />
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <span className="mono" style={{ fontSize: 13.5, color: "var(--ink-secondary)", background: "var(--bg-soft)", padding: "5px 12px", borderRadius: 999 }}>
                  {card.card_token}
                </span>
                <button className="btn btn-ghost btn-sm" onClick={copyToken} title="Copy card token">
                  {copied ? <Check size={14} color="#275e45" /> : <Copy size={14} />}
                </button>
              </div>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 10, justifyContent: "center", width: "100%" }}>
                <button onClick={openWalletLink} className="btn btn-primary">
                  <Wallet size={16} /> Add to Google Wallet
                </button>
                <span className="badge badge-neutral" style={{ padding: "8px 13px", fontSize: 12.5 }}>
                  iPhone Web Card Active
                </span>
              </div>
              <div style={{ display: "flex", gap: 24, fontSize: 13, color: "var(--ink-secondary)", paddingTop: 6, borderTop: "1px solid var(--border-hairline)", width: "100%", justifyContent: "center" }}>
                <span>Lifetime stamps: <strong className="tabular">{card.lifetime_stamps}</strong></span>
                <span>Rewards claimed: <strong className="tabular">{card.lifetime_redemptions}</strong></span>
              </div>
            </div>

            {/* Privacy & Consent Controls */}
            <div className="surface panel-pad" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <ShieldCheck size={18} color="#3e6254" />
                <h2 style={{ fontSize: 16.5, fontWeight: 650 }}>Privacy &amp; Preferences</h2>
              </div>

              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
                <div>
                  <div style={{ fontSize: 14, fontWeight: 550 }}>Inactivity reminders</div>
                  <div style={{ fontSize: 12.5, color: "var(--ink-secondary)" }}>Max once per week when you haven&apos;t visited</div>
                </div>
                <button
                  type="button"
                  role="switch"
                  aria-checked={card.marketing_consent}
                  className={`toggle ${card.marketing_consent ? "on" : ""}`}
                  onClick={() => toggleConsent("marketing_consent")}
                />
              </div>

              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
                <div>
                  <div style={{ fontSize: 14, fontWeight: 550 }}>Nearby café alerts</div>
                  <div style={{ fontSize: 12.5, color: "var(--ink-secondary)" }}>Geofenced prompt when near {card.cafe_name}</div>
                </div>
                <button
                  type="button"
                  role="switch"
                  aria-checked={card.nearby_consent}
                  className={`toggle ${card.nearby_consent ? "on" : ""}`}
                  onClick={() => toggleConsent("nearby_consent")}
                />
              </div>

              <div style={{ paddingTop: 12, borderTop: "1px solid var(--border-hairline)", display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
                <span style={{ fontSize: 12.5, color: "var(--ink-muted)" }}>
                  Phone on file: {card.customer_phone_masked}
                </span>
                <button onClick={handleDelete} className="btn btn-danger-soft btn-sm">
                  <Trash2 size={14} /> Delete my data
                </button>
              </div>
            </div>
          </div>
        )}
      </main>

      {/* Google Wallet Preview Modal */}
      {walletModal && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(34, 30, 26, 0.35)",
            backdropFilter: "blur(4px)",
            zIndex: 80,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: 20,
          }}
          onClick={() => setWalletModal(null)}
        >
          <div className="surface panel-pad-lg" style={{ maxWidth: 520, width: "100%", maxHeight: "85vh", overflowY: "auto" }} onClick={(e) => e.stopPropagation()}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <Code2 size={18} color="#3e6254" />
                <h3 style={{ fontSize: 18, fontWeight: 700 }}>Google Wallet Pass</h3>
              </div>
              <button className="btn btn-ghost btn-sm" onClick={() => setWalletModal(null)}><X size={16} /></button>
            </div>
            <div className="callout callout-info" style={{ marginBottom: 14 }}>
              {walletModal.note}
            </div>
            {walletModal.mode === "google_wallet_live" && (
              <a href={walletModal.save_url} target="_blank" rel="noreferrer" className="btn btn-primary btn-block" style={{ marginBottom: 14 }}>
                <Wallet size={16} /> Open Signed Google Wallet Link
              </a>
            )}
            <div style={{ fontSize: 12, fontWeight: 600, color: "var(--ink-muted)", marginBottom: 6 }}>LOYALTY OBJECT PAYLOAD</div>
            <pre
              className="mono"
              style={{
                background: "var(--bg-soft)",
                border: "1px solid var(--border-hairline)",
                borderRadius: 12,
                padding: 14,
                fontSize: 12,
                overflowX: "auto",
                margin: 0,
                lineHeight: 1.5,
              }}
            >
              {JSON.stringify(walletModal.payload_preview, null, 2)}
            </pre>
            <p style={{ fontSize: 12.5, color: "var(--ink-muted)", marginTop: 12 }}>
              Apple Wallet status: <strong style={{ color: "var(--ink-secondary)" }}>Phase 2 roadmap</strong> (iPhone guests use this live Web Card).
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
