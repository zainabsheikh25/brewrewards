import React from "react";

export function BrandLogo({ size = 32, showWordmark = true }: { size?: number; showWordmark?: boolean }) {
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 10 }}>
      <span
        style={{
          width: size,
          height: size,
          borderRadius: 10,
          background: "linear-gradient(145deg, #4b7463 0%, #365649 100%)",
          display: "inline-flex",
          alignItems: "center",
          justifyContent: "center",
          boxShadow: "0 4px 12px -4px rgba(62, 98, 84, 0.45)",
          flexShrink: 0,
        }}
      >
        <svg width={size * 0.56} height={size * 0.56} viewBox="0 0 24 24" fill="none">
          <path
            d="M4 9h12v5a6 6 0 0 1-12 0V9Z"
            stroke="#FFFFFF"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d="M16 10h2a2.5 2.5 0 0 1 0 5h-2"
            stroke="#FFFFFF"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d="M7 5.5c0-1 .8-1.5.8-2.5M11.5 5.5c0-1 .8-1.5.8-2.5"
            stroke="#F5E6D3"
            strokeWidth="1.8"
            strokeLinecap="round"
          />
        </svg>
      </span>
      {showWordmark && (
        <span
          style={{
            fontFamily: "var(--font-display)",
            fontWeight: 700,
            fontSize: 18,
            letterSpacing: "-0.03em",
            color: "var(--ink-primary)",
          }}
        >
          Brew<span style={{ color: "var(--sage)" }}>Rewards</span>
        </span>
      )}
    </span>
  );
}
