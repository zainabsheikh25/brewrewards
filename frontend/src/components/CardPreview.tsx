"use client";

import React from "react";
import { Coffee, Gift, Sparkles } from "lucide-react";

interface CardPreviewProps {
  cafeName: string;
  customerName?: string;
  stampBalance: number;
  stampsRequired: number;
  reward: string;
  cardToken?: string;
  accentColor?: string;
  compact?: boolean;
}

export function CardPreview({
  cafeName,
  customerName = "Guest Member",
  stampBalance,
  stampsRequired,
  reward,
  cardToken = "BR-DEMO-CARD",
  accentColor = "#3e6254",
  compact = false,
}: CardPreviewProps) {
  const filledCount = Math.min(stampBalance, stampsRequired);
  const rewardReady = stampBalance >= stampsRequired;
  const remaining = Math.max(0, stampsRequired - stampBalance);
  const pct = Math.min(100, Math.round((filledCount / Math.max(1, stampsRequired)) * 100));

  return (
    <div
      style={{
        position: "relative",
        borderRadius: compact ? 20 : 24,
        padding: compact ? 20 : 26,
        background: "linear-gradient(155deg, #ffffff 0%, #f7f4ee 100%)",
        border: "1px solid rgba(34, 30, 26, 0.08)",
        boxShadow: "0 20px 44px -20px rgba(34, 30, 26, 0.14), 0 2px 6px rgba(34, 30, 26, 0.03)",
        overflow: "hidden",
      }}
    >
      {/* Subtle light corner wash */}
      <div
        aria-hidden
        style={{
          position: "absolute",
          top: -40,
          right: -40,
          width: 150,
          height: 150,
          borderRadius: "50%",
          background: `${accentColor}16`,
          filter: "blur(24px)",
          pointerEvents: "none",
        }}
      />

      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12, position: "relative" }}>
        <div>
          <div style={{ fontSize: 12, fontWeight: 600, color: accentColor, letterSpacing: "0.04em", textTransform: "uppercase" }}>
            Loyalty Pass
          </div>
          <div style={{ fontFamily: "var(--font-display)", fontSize: compact ? 19 : 22, fontWeight: 700, marginTop: 2, letterSpacing: "-0.02em" }}>
            {cafeName}
          </div>
        </div>
        <div
          style={{
            padding: "6px 12px",
            borderRadius: 999,
            background: rewardReady ? "var(--latte-soft)" : "var(--sage-soft)",
            color: rewardReady ? "var(--latte)" : accentColor,
            fontSize: 12.5,
            fontWeight: 650,
            display: "inline-flex",
            alignItems: "center",
            gap: 5,
            fontVariantNumeric: "tabular-nums",
          }}
        >
          {rewardReady ? <Sparkles size={13} /> : <Coffee size={13} />}
          {stampBalance}/{stampsRequired}
        </div>
      </div>

      {/* Stamp Circles */}
      <div
        className="stamp-grid"
        style={{
          marginTop: compact ? 18 : 24,
          gridTemplateColumns: `repeat(${Math.min(stampsRequired, 6)}, 1fr)`,
          gap: compact ? 8 : 10,
        }}
      >
        {Array.from({ length: stampsRequired }).map((_, idx) => {
          const isFilled = idx < filledCount;
          const isLast = idx === stampsRequired - 1;
          return (
            <div
              key={idx}
              className={`stamp-dot ${isFilled ? "filled" : ""} ${isLast ? "reward-dot" : ""}`}
              style={{
                background: isFilled ? (isLast ? "var(--latte)" : accentColor) : undefined,
              }}
            >
              {isLast ? <Gift size={compact ? 14 : 16} /> : <Coffee size={compact ? 14 : 16} />}
            </div>
          );
        })}
      </div>

      {/* Subtle Progress Bar */}
      <div style={{ marginTop: compact ? 16 : 22 }}>
        <div
          style={{
            height: 6,
            borderRadius: 999,
            background: "rgba(34, 30, 26, 0.06)",
            overflow: "hidden",
          }}
        >
          <div
            style={{
              height: "100%",
              width: `${pct}%`,
              borderRadius: 999,
              background: rewardReady ? "var(--latte)" : accentColor,
              transition: "width 380ms cubic-bezier(0.22, 1, 0.36, 1)",
            }}
          />
        </div>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginTop: 10,
            fontSize: 13,
            color: "var(--ink-secondary)",
          }}
        >
          <span>
            {rewardReady ? (
              <strong style={{ color: "var(--latte)" }}>Ready: {reward}</strong>
            ) : (
              <>
                <strong style={{ color: "var(--ink-primary)" }}>{remaining} more</strong> for {reward}
              </>
            )}
          </span>
          <span className="mono" style={{ fontSize: 11.5, color: "var(--ink-muted)" }}>
            {cardToken}
          </span>
        </div>
      </div>

      <div
        style={{
          marginTop: compact ? 12 : 16,
          paddingTop: compact ? 10 : 12,
          borderTop: "1px dashed rgba(34, 30, 26, 0.1)",
          display: "flex",
          justifyContent: "space-between",
          fontSize: 12.5,
          color: "var(--ink-muted)",
        }}
      >
        <span>Member: <strong style={{ color: "var(--ink-primary)", fontWeight: 550 }}>{customerName}</strong></span>
        <span>Web &amp; Google Wallet</span>
      </div>
    </div>
  );
}
