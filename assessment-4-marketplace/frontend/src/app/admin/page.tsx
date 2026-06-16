"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Protected } from "@/components/Protected";
import type { Category, Role, User } from "@/lib/types";

interface AdminUser extends User {
  vendor?: { id: string; displayName: string } | null;
}

function AdminInner() {
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [cat, setCat] = useState({ name: "", slug: "" });
  const [error, setError] = useState("");

  async function load() {
    const [u, c] = await Promise.all([
      api<AdminUser[]>("/admin/users"),
      api<Category[]>("/categories", { auth: false }),
    ]);
    setUsers(u);
    setCategories(c);
  }

  useEffect(() => {
    load().catch((e) => setError(e.message));
  }, []);

  async function changeRole(id: string, role: Role) {
    await api(`/admin/users/${id}/role`, { method: "PATCH", body: { role } });
    await load();
  }

  async function deleteUser(id: string) {
    if (!confirm("Delete this user?")) return;
    try {
      await api(`/admin/users/${id}`, { method: "DELETE" });
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Delete failed");
    }
  }

  async function addCategory(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    try {
      await api("/categories", { method: "POST", body: cat });
      setCat({ name: "", slug: "" });
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Create failed");
    }
  }

  async function deleteCategory(id: string) {
    if (!confirm("Delete this category?")) return;
    try {
      await api(`/categories/${id}`, { method: "DELETE" });
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Delete failed (in use?)");
    }
  }

  return (
    <div className="py-6">
      <h1 className="mb-4 text-2xl font-bold">Admin</h1>
      {error && <p className="mb-3 text-sm text-red-600">{error}</p>}

      <section className="mb-8">
        <h2 className="mb-3 font-semibold">Users</h2>
        <div className="space-y-2">
          {users.map((u) => (
            <div
              key={u.id}
              className="flex items-center justify-between rounded border bg-white p-3"
            >
              <div>
                <p className="font-medium">
                  {u.name}{" "}
                  <span className="text-xs text-gray-500">({u.email})</span>
                </p>
                {u.vendor && (
                  <p className="text-xs text-gray-500">
                    Vendor: {u.vendor.displayName}
                  </p>
                )}
              </div>
              <div className="flex items-center gap-2 text-sm">
                <select
                  value={u.role}
                  onChange={(e) => changeRole(u.id, e.target.value as Role)}
                  className="rounded border p-1"
                >
                  <option value="USER">USER</option>
                  <option value="VENDOR">VENDOR</option>
                  <option value="ADMIN">ADMIN</option>
                </select>
                <button
                  onClick={() => deleteUser(u.id)}
                  className="rounded bg-red-100 px-3 py-1 text-red-700 hover:bg-red-200"
                >
                  Delete
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section>
        <h2 className="mb-3 font-semibold">Categories</h2>
        <form onSubmit={addCategory} className="mb-3 flex gap-2">
          <input
            className="rounded border p-2"
            placeholder="Name"
            value={cat.name}
            onChange={(e) => setCat({ ...cat, name: e.target.value })}
            required
          />
          <input
            className="rounded border p-2"
            placeholder="slug"
            value={cat.slug}
            onChange={(e) => setCat({ ...cat, slug: e.target.value })}
            required
          />
          <button className="rounded bg-indigo-600 px-4 py-2 text-white hover:bg-indigo-700">
            Add
          </button>
        </form>
        <div className="flex flex-wrap gap-2">
          {categories.map((c) => (
            <span
              key={c.id}
              className="flex items-center gap-2 rounded bg-gray-100 px-3 py-1 text-sm"
            >
              {c.name}
              <button
                onClick={() => deleteCategory(c.id)}
                className="text-red-600 hover:underline"
              >
                ×
              </button>
            </span>
          ))}
        </div>
      </section>
    </div>
  );
}

export default function AdminPage() {
  return (
    <Protected roles={["ADMIN"]}>
      <AdminInner />
    </Protected>
  );
}
