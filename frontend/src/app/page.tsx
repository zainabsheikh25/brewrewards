"use client";

import React, { useState } from "react";
import Link from "next/link";
import { ArrowRight, Check, QrCode, ScanLine, Shield, Sparkles, Wallet, BarChart3, Clock } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { CardPreview } from "@/components/CardPreview";
import { BrandLogo } from "@/components/BrandLogo";

export default function HomePage() {
  const [demoStamps, setDemoStamps] = useState(5);

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <Navbar />

      <main style={{ flex: 1 }}>
        {/* Hero */}
        <section className="container">
          <div className="hero-grid">
            <div className="fade-in" style={{ display: "flex", flexDirection: "column", gap: 22 }}>
              <h1 style={{ fontSize: "clamp(38px, 5vw, 56px)", fontWeight: 700, letterSpacing: "-0.035em", lineHeight: 1.08 }}>
                Loyalty cards that live in every pocket, not the trash.
              </h1>
              <p style={{ fontSize: 17, color: "var(--ink-secondary)", lineHeight: 1.6, maxWidth: 500 }}>
                BrewRewards replaces paper stamp cards with calm, instant digital passes. Guests join by QR in under a
                minute, baristas stamp in two taps, and owners see who keeps coming back.
              </p>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 12, marginTop: 4 }}>
                <Link href="/join/cedar-and-steam" className="btn btn-primary btn-lg">
                  Try Customer Join <ArrowRight size={17} />
                </Link>
                <Link href="/login" className="btn btn-secondary btn-lg">
                  Open Staff &amp; Owner Demo
                </Link>
              </div>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 22, paddingTop: 10, fontSize: 13.5, color: "var(--ink-secondary)" }}>
                <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                  <Check size={15} color="#3e6254" /> No app download
                </span>
                <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                  <Check size={15} color="#3e6254" /> Under 2s scan confirmation
                </span>
                <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                  <Check size={15} color="#3e6254" /> Consent-first reminders
                </span>
              </div>
            </div>

            <div className="fade-in" style={{ display: "flex", flexDirection: "column", gap: 16 }}>
              <div
                style={{
                  borderRadius: 26,
                  overflow: "hidden",
                  border: "1px solid var(--border-hairline)",
                  boxShadow: "var(--shadow-md)",
                  background: "#fff",
                  position: "relative",
                }}
              >
                <img
                  src="/images/hero-latte.jpg"
                  alt="Artisan latte on a pale limestone counter"
                  style={{ width: "100%", height: 260, objectFit: "cover", display: "block" }}
                />
              </div>

              <div style={{ marginTop: -56, padding: "0 18px", position: "relative", zIndex: 2 }}>
                <CardPreview
                  cafeName="Cedar & Steam"
                  customerName="Omar Siddiqui"
                  stampBalance={demoStamps}
                  stampsRequired={8}
                  reward="Free handcrafted coffee"
                  cardToken="BR-CEDAR-OMAR02"
                  compact
                />
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: 12, padding: "0 4px" }}>
                  <span style={{ fontSize: 12.5, color: "var(--ink-muted)" }}>Interactive preview — tap to test</span>
                  <div style={{ display: "flex", gap: 8 }}>
                    <button
                      onClick={() => setDemoStamps((s) => (s >= 8 ? 0 : s + 1))}
                      className="btn btn-primary btn-sm"
                    >
                      {demoStamps >= 8 ? "Redeem & Reset" : "+ Add Stamp"}
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Three-step Workflow */}
        <section className="container" style={{ padding: "40px 24px 64px" }}>
          <div style={{ maxWidth: 560, marginBottom: 32 }}>
            <h2 style={{ fontSize: 30, fontWeight: 700 }}>Built for quiet mornings and busy rushes</h2>
            <p style={{ color: "var(--ink-secondary)", marginTop: 8 }}>
              Three frictionless surfaces keep customers, baristas, and café owners in sync without training manuals.
            </p>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 18 }}>
            {[
              {
                icon: <QrCode size={20} color="#3e6254" />,
                title: "1. Scan counter QR & join",
                body: "Customers enter name, phone and a password, toggle optional reminders separately, and immediately save a web or Google Wallet card.",
                href: "/join/cedar-and-steam",
                cta: "Preview Join Flow",
              },
              {
                icon: <ScanLine size={20} color="#b67a4c" />,
                title: "2. Two-tap staff stamping",
                body: "Camera or token lookup verifies the guest's name, enforces cooldown and daily limits, and prevents duplicate retries via idempotency keys.",
                href: "/staff",
                cta: "Open Staff Scanner",
              },
              {
                icon: <BarChart3 size={20} color="#3e6254" />,
                title: "3. Retention & gentle nudges",
                body: "Track 14-day visits, weekday demand, active vs. inactive members, audit logs, and weekly reminders sent only with consent.",
                href: "/owner",
                cta: "Explore Dashboard",
              },
            ].map((item) => (
              <div key={item.title} className="surface surface-hover panel-pad" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
                <div
                  style={{
                    width: 42,
                    height: 42,
                    borderRadius: 12,
                    background: "var(--bg-soft)",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                  }}
                >
                  {item.icon}
                </div>
                <h3 style={{ fontSize: 18, fontWeight: 650 }}>{item.title}</h3>
                <p style={{ fontSize: 14, color: "var(--ink-secondary)", lineHeight: 1.55, flex: 1 }}>{item.body}</p>
                <Link href={item.href} style={{ fontSize: 13.5, fontWeight: 600, color: "var(--sage)", display: "inline-flex", alignItems: "center", gap: 5 }}>
                  {item.cta} <ArrowRight size={14} />
                </Link>
              </div>
            ))}
          </div>
        </section>

        {/* Live Sample Web Cards + Editorial Bar Photo */}
        <section className="container" style={{ padding: "12px 24px 72px" }}>
          <div className="surface" style={{ overflow: "hidden", display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))" }}>
            <div style={{ position: "relative", minHeight: 280 }}>
              <img
                src="/images/cafe-bar.jpg"
                alt="Sunlit minimalist specialty coffee bar"
                style={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }}
              />
            </div>
            <div className="panel-pad-lg" style={{ display: "flex", flexDirection: "column", justifyContent: "center", gap: 18 }}>
              <h2 style={{ fontSize: 28, fontWeight: 700 }}>Try the live seeded pilot cafés</h2>
              <p style={{ color: "var(--ink-secondary)", fontSize: 14.5, lineHeight: 1.6 }}>
                Explore two isolated tenant cafés right out of the box—complete with sample customer cards, reward-ready
                passes, inactive members with and without consent, and a simulated Google Wallet outage toggle.
              </p>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 10 }}>
                <Link href="/card/BR-CEDAR-ZARA01" className="btn btn-latte btn-sm">
                  <Sparkles size={14} /> Zara&apos;s Card (8/8 Ready)
                </Link>
                <Link href="/card/BR-CEDAR-OMAR02" className="btn btn-secondary btn-sm">
                  <Wallet size={14} /> Omar&apos;s Card (5/8)
                </Link>
                <Link href="/join/kumo-matcha-bar" className="btn btn-secondary btn-sm">
                  Kumo Matcha Bar
                </Link>
              </div>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 18, paddingTop: 8, borderTop: "1px solid var(--border-hairline)", fontSize: 12.5, color: "var(--ink-muted)" }}>
                <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}><Shield size={13} /> Argon2id &amp; JWT RBAC</span>
                <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}><Clock size={13} /> Cooldown &amp; Daily Limits</span>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer style={{ borderTop: "1px solid var(--border-hairline)", padding: "28px 0", background: "rgba(255,255,255,0.45)" }}>
        <div className="container" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12 }}>
          <BrandLogo size={26} />
          <span style={{ fontSize: 13, color: "var(--ink-muted)" }}>
            Multi-tenant café loyalty platform · FastAPI · Next.js · PostgreSQL · Redis &amp; Celery
          </span>
        </div>
      </footer>
    </div>
  );
}
