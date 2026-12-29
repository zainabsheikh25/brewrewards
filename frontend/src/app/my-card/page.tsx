"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Navbar } from "@/components/Navbar";
import { API_URL } from "@/lib/api";

type Cafe = { slug: string; name: string; token: string | null; stamps: number; required: number };
const KEY = "br_customer_token";

async function call(path: string, init: RequestInit = {}) {
  const token = localStorage.getItem(KEY);
  const res = await fetch(`${API_URL}/customer${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
  });
  const data = await res.json();
  if (!res.ok) {
    if (res.status === 401) localStorage.removeItem(KEY);
    throw new Error(typeof data.detail === "string" ? data.detail : "Check your details and try again.");
  }
  return data;
}

export default function MyCardPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [me, setMe] = useState<{ name: string; cafes: Cafe[] } | null>(null);
  const [form, setForm] = useState({ name: "", phone: "", email: "", username: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!localStorage.getItem(KEY)) return;
    try {
      setMe(await call("/cards"));
    } catch (err) {
      setError((err as Error).message);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const body = { ...form, email: form.email || undefined };
      const data = await call(`/${mode}`, { method: "POST", body: JSON.stringify(body) });
      localStorage.setItem(KEY, data.token);
      setForm({ name: "", phone: "", email: "", username: "", password: "" });
      await load();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function getCard(slug: string) {
    try {
      const card = await call(`/cafes/${slug}`, { method: "POST" });
      router.push(`/card/${card.card_token}`);
    } catch (err) {
      setError((err as Error).message);
    }
  }

  const field = (key: "name" | "phone" | "email" | "username" | "password", label: string, type: string) => (
    <div className="field">
      <label className="label" htmlFor={key}>{label}</label>
      <input id={key} className="input" type={type} required={key !== "email"} minLength={key === "password" ? 8 : undefined}
        value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} />
    </div>
  );

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <Navbar />
      <main style={{ flex: 1, display: "flex", alignItems: "center", justifyContent: "center", padding: "48px 16px" }}>
        <div className="surface panel-pad-lg" style={{ maxWidth: 460, width: "100%", display: "flex", flexDirection: "column", gap: 14 }}>
          <h1 style={{ fontSize: 23, fontWeight: 700 }}>
            {me ? `Hi, ${me.name}` : mode === "login" ? "Log in to your cards" : "Create your account"}
          </h1>
          {error && <div className="callout callout-danger">{error}</div>}
          {me ? (
            <>
              {me.cafes.map((c) =>
                c.token ? (
                  <Link key={c.slug} href={`/card/${c.token}`} className="btn btn-primary btn-block">
                    Open {c.name} card ({c.stamps}/{c.required})
                  </Link>
                ) : (
                  <button key={c.slug} className="btn btn-secondary btn-block" onClick={() => getCard(c.slug)}>
                    Get a {c.name} card
                  </button>
                )
              )}
              <button className="btn btn-secondary btn-sm" onClick={() => { localStorage.removeItem(KEY); setMe(null); }}>
                Log out
              </button>
            </>
          ) : (
            <form onSubmit={submit} style={{ display: "flex", flexDirection: "column", gap: 14 }}>
              {mode === "register" && field("name", "Full name", "text")}
              {field("phone", "Phone number", "tel")}
              {mode === "register" && field("email", "Email (optional)", "email")}
              {field("username", mode === "login" ? "Username" : "Username (letters, numbers, _ or .)", "text")}
              {field("password", "Password (at least 8 characters)", "password")}
              <button type="submit" className="btn btn-primary btn-lg btn-block" disabled={busy}>
                {mode === "login" ? "Log in" : "Create account"}
              </button>
              <button type="button" className="btn btn-secondary btn-sm"
                onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(""); }}>
                {mode === "login" ? "New here? Create an account" : "Already have an account? Log in"}
              </button>
            </form>
          )}
        </div>
      </main>
    </div>
  );
}
