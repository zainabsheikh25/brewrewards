"use client";

import React, { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowRight, MapPin, Gift, ShieldCheck } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { CardPreview } from "@/components/CardPreview";
import { apiFetch } from "@/lib/api";
import type { CafePublic, CardData } from "@/lib/types";
import { useToast } from "@/components/ToastProvider";

export default function JoinCafePage() {
  const params = useParams<{ slug: string }>();
  const router = useRouter();
  const toast = useToast();
  const slug = params?.slug || "cedar-and-steam";

  const [cafe, setCafe] = useState<CafePublic | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [marketingConsent, setMarketingConsent] = useState(false);
  const [nearbyConsent, setNearbyConsent] = useState(false);

  useEffect(() => {
    setLoading(true);
    apiFetch<CafePublic>(`/cafes/${slug}/public`)
      .then((c) => {
        setCafe(c);
        setError("");
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Café not found"))
      .finally(() => setLoading(false));
  }, [slug]);

  async function handleJoin(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const card = await apiFetch<CardData>(`/cafes/${slug}/join`, {
        method: "POST",
        body: JSON.stringify({
          name: name.trim(),
          phone: phone.trim(),
          email: email.trim() || undefined,
          username: username.trim(),
          password,
          marketing_consent: marketingConsent,
          nearby_consent: nearbyConsent,
        }),
      });
      if (card.customer_token) localStorage.setItem("br_customer_token", card.customer_token);
      if (card.already_member) {
        toast.push("Welcome back! Opening your existing loyalty card.", "info");
      } else {
        toast.push("You're in! Your digital card is ready.", "success");
      }
      router.push(`/card/${card.card_token}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not complete sign-up.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <Navbar />
      <main className="container" style={{ flex: 1, padding: "40px 24px 64px" }}>
        {loading ? (
          <div style={{ display: "flex", justifyContent: "center", padding: "80px 0" }}>
            <div className="spinner spinner-dark" style={{ width: 28, height: 28 }} />
          </div>
        ) : !cafe ? (
          <div className="container-narrow">
            <div className="surface panel-pad-lg" style={{ textAlign: "center" }}>
              <h2>Café unavailable</h2>
              <p style={{ color: "var(--ink-secondary)", marginTop: 8 }}>{error || "This QR link is no longer active."}</p>
              <Link href="/" className="btn btn-secondary" style={{ marginTop: 18 }}>Back home</Link>
            </div>
          </div>
        ) : (
          <div className="two-col fade-in" style={{ alignItems: "start", gap: 36 }}>
            <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
              <div>
                <span className="badge badge-sage">Join in under 1 minute</span>
                <h1 style={{ fontSize: 36, fontWeight: 700, marginTop: 12 }}>{cafe.name}</h1>
                <p style={{ fontSize: 15.5, color: "var(--ink-secondary)", marginTop: 8, lineHeight: 1.6 }}>
                  {cafe.description}
                </p>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 16, marginTop: 14, fontSize: 13.5, color: "var(--ink-muted)" }}>
                  {cafe.address && (
                    <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                      <MapPin size={14} /> {cafe.address}
                    </span>
                  )}
                  <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                    <Gift size={14} color="#b67a4c" /> {cafe.stamps_required} stamps → {cafe.reward}
                  </span>
                </div>
              </div>

              <CardPreview
                cafeName={cafe.name}
                customerName={name || "Your Name"}
                stampBalance={0}
                stampsRequired={cafe.stamps_required}
                reward={cafe.reward}
                accentColor={cafe.brand_color}
              />

              <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, color: "var(--ink-muted)" }}>
                <ShieldCheck size={15} color="#3e6254" />
                Minimal data collected. Opt out or delete your card anytime.
              </div>
            </div>

            <div className="surface panel-pad-lg">
              <h2 style={{ fontSize: 22, fontWeight: 700 }}>Get your digital stamp card</h2>
              <p style={{ fontSize: 13.5, color: "var(--ink-secondary)", marginTop: 4 }}>
                Already a member? Enter the same phone number, username and password to reopen your card.
              </p>

              {error && (
                <div className="callout callout-danger" style={{ marginTop: 16 }}>
                  {error}
                </div>
              )}

              <form onSubmit={handleJoin} style={{ display: "flex", flexDirection: "column", gap: 16, marginTop: 22 }}>
                <div className="field">
                  <label className="label" htmlFor="join-name">Full name</label>
                  <input
                    id="join-name"
                    className="input"
                    placeholder="e.g. Ayesha Khan"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    required
                  />
                </div>

                <div className="field">
                  <label className="label" htmlFor="join-phone">Phone number</label>
                  <input
                    id="join-phone"
                    className="input"
                    type="tel"
                    placeholder="+92 300 1234567"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    required
                  />
                </div>

                <div className="field">
                  <label className="label" htmlFor="join-email">Email (optional — for card recovery)</label>
                  <input
                    id="join-email"
                    className="input"
                    type="email"
                    placeholder="you@example.com"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                  />
                </div>

                <div className="field">
                  <label className="label" htmlFor="join-username">Username (letters, numbers, _ or .)</label>
                  <input
                    id="join-username"
                    className="input"
                    minLength={3}
                    maxLength={30}
                    pattern="[A-Za-z0-9_.]+"
                    autoCapitalize="none"
                    autoComplete="username"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    required
                  />
                </div>

                <div className="field">
                  <label className="label" htmlFor="join-password">Password (at least 8 characters)</label>
                  <input
                    id="join-password"
                    className="input"
                    type="password"
                    minLength={8}
                    maxLength={128}
                    autoComplete="new-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                  />
                </div>

                <div style={{ display: "flex", flexDirection: "column", gap: 10, paddingTop: 4 }}>
                  <div style={{ fontSize: 12, fontWeight: 600, color: "var(--ink-muted)", textTransform: "uppercase", letterSpacing: "0.04em" }}>
                    Optional communication preferences
                  </div>
                  <label className="check-row" htmlFor="consent-marketing">
                    <input
                      id="consent-marketing"
                      type="checkbox"
                      checked={marketingConsent}
                      onChange={(e) => setMarketingConsent(e.target.checked)}
                    />
                    <span style={{ fontSize: 13, lineHeight: 1.45 }}>
                      <strong style={{ display: "block", fontWeight: 600 }}>Gentle inactivity reminders</strong>
                      <span style={{ color: "var(--ink-secondary)" }}>At most once a week if you haven&apos;t visited in a while.</span>
                    </span>
                  </label>
                  <label className="check-row" htmlFor="consent-nearby">
                    <input
                      id="consent-nearby"
                      type="checkbox"
                      checked={nearbyConsent}
                      onChange={(e) => setNearbyConsent(e.target.checked)}
                    />
                    <span style={{ fontSize: 13, lineHeight: 1.45 }}>
                      <strong style={{ display: "block", fontWeight: 600 }}>Nearby café pass alerts</strong>
                      <span style={{ color: "var(--ink-secondary)" }}>Show a reminder on your saved wallet pass when close by.</span>
                    </span>
                  </label>
                </div>

                <button id="join-submit" type="submit" className="btn btn-primary btn-lg btn-block" disabled={submitting}>
                  {submitting ? <span className="spinner" /> : <>Create My Card <ArrowRight size={17} /></>}
                </button>
              </form>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
