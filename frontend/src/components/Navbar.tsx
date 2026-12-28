"use client";

import React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { LogOut, QrCode, ScanLine, LayoutDashboard, ShieldCheck } from "lucide-react";
import { BrandLogo } from "./BrandLogo";
import { useAuth } from "@/lib/auth";

export function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout } = useAuth();

  const isActive = (href: string) => pathname === href || (href !== "/" && pathname.startsWith(href));

  return (
    <header className="navbar no-print">
      <div className="container navbar-inner">
        <Link href="/" aria-label="BrewRewards home">
          <BrandLogo />
        </Link>

        <nav className="nav-links" aria-label="Primary navigation">
          <Link href="/join/cedar-and-steam" className={`nav-link nav-hide-mobile ${isActive("/join") ? "active" : ""}`}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              <QrCode size={14} /> Join Café
            </span>
          </Link>
          <Link href="/my-card" className={`nav-link ${isActive("/my-card") || isActive("/card") ? "active" : ""}`}>
            My Card
          </Link>
          <Link href="/staff" className={`nav-link ${isActive("/staff") ? "active" : ""}`}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              <ScanLine size={14} /> Scanner
            </span>
          </Link>
          <Link href="/owner" className={`nav-link ${isActive("/owner") ? "active" : ""}`}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              <LayoutDashboard size={14} /> Dashboard
            </span>
          </Link>
          {user?.role === "admin" && (
            <Link href="/admin" className={`nav-link ${isActive("/admin") ? "active" : ""}`}>
              <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                <ShieldCheck size={14} /> Admin
              </span>
            </Link>
          )}
        </nav>

        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          {user ? (
            <>
              <span
                className="nav-hide-mobile"
                style={{ fontSize: 13, color: "var(--ink-secondary)", display: "inline-flex", alignItems: "center", gap: 8 }}
              >
                <span className="badge badge-sage" style={{ textTransform: "capitalize" }}>{user.role}</span>
                <span>{user.name}</span>
              </span>
              <button
                onClick={() => {
                  logout();
                  router.push("/");
                }}
                className="btn btn-secondary btn-sm"
                title="Sign out"
              >
                <LogOut size={14} /> Sign out
              </button>
            </>
          ) : (
            <Link href="/login" className="btn btn-primary btn-sm">
              Sign in
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
