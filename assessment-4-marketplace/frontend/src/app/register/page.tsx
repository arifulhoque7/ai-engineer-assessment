"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import type { Role } from "@/lib/types";

export default function RegisterPage() {
  const { register } = useAuth();
  const router = useRouter();
  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    role: "USER" as Role,
    displayName: "",
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function set<K extends keyof typeof form>(key: K, value: (typeof form)[K]) {
    setForm((f) => ({ ...f, [key]: value }));
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const user = await register({
        name: form.name,
        email: form.email,
        password: form.password,
        role: form.role,
        displayName: form.role === "VENDOR" ? form.displayName : undefined,
      });
      router.push(user.role === "VENDOR" ? "/vendor" : "/catalog");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-sm py-10">
      <h1 className="mb-4 text-2xl font-bold">Register</h1>
      <form onSubmit={onSubmit} className="space-y-3">
        <input
          className="w-full rounded border p-2"
          placeholder="Full name"
          value={form.name}
          onChange={(e) => set("name", e.target.value)}
          required
        />
        <input
          className="w-full rounded border p-2"
          type="email"
          placeholder="Email"
          value={form.email}
          onChange={(e) => set("email", e.target.value)}
          required
        />
        <input
          className="w-full rounded border p-2"
          type="password"
          placeholder="Password (min 6 chars)"
          value={form.password}
          onChange={(e) => set("password", e.target.value)}
          required
        />
        <select
          className="w-full rounded border p-2"
          value={form.role}
          onChange={(e) => set("role", e.target.value as Role)}
        >
          <option value="USER">Customer</option>
          <option value="VENDOR">Vendor</option>
        </select>
        {form.role === "VENDOR" && (
          <input
            className="w-full rounded border p-2"
            placeholder="Business / display name"
            value={form.displayName}
            onChange={(e) => set("displayName", e.target.value)}
          />
        )}
        {error && <p className="text-sm text-red-600">{error}</p>}
        <button
          disabled={busy}
          className="w-full rounded bg-indigo-600 py-2 text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {busy ? "..." : "Create account"}
        </button>
      </form>
    </div>
  );
}
