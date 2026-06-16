"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Protected } from "@/components/Protected";
import { priceFmt } from "@/components/Nav";
import type { Category, Order, Service } from "@/lib/types";

function VendorInner() {
  const [services, setServices] = useState<Service[]>([]);
  const [jobs, setJobs] = useState<Order[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [error, setError] = useState("");

  const empty = { title: "", description: "", price: "", categoryId: "" };
  const [form, setForm] = useState(empty);
  const [editingId, setEditingId] = useState<string | null>(null);

  async function load() {
    const [s, j, c] = await Promise.all([
      api<Service[]>("/services/mine/list"),
      api<Order[]>("/vendor/jobs"),
      api<Category[]>("/categories", { auth: false }),
    ]);
    setServices(s);
    setJobs(j);
    setCategories(c);
    if (!form.categoryId && c[0]) setForm((f) => ({ ...f, categoryId: c[0].id }));
  }

  useEffect(() => {
    load().catch((e) => setError(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    const body = {
      title: form.title,
      description: form.description,
      priceCents: Math.round(parseFloat(form.price) * 100),
      categoryId: form.categoryId,
    };
    try {
      if (editingId) {
        await api(`/services/${editingId}`, { method: "PUT", body });
      } else {
        await api("/services", { method: "POST", body });
      }
      setForm({ ...empty, categoryId: categories[0]?.id ?? "" });
      setEditingId(null);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Save failed");
    }
  }

  function startEdit(s: Service) {
    setEditingId(s.id);
    setForm({
      title: s.title,
      description: s.description,
      price: String(s.priceCents / 100),
      categoryId: s.categoryId,
    });
  }

  async function remove(id: string) {
    if (!confirm("Delete this service?")) return;
    await api(`/services/${id}`, { method: "DELETE" });
    await load();
  }

  return (
    <div className="py-6">
      <h1 className="mb-4 text-2xl font-bold">Vendor Dashboard</h1>
      {error && <p className="mb-3 text-sm text-red-600">{error}</p>}

      <section className="mb-8 rounded border bg-white p-4">
        <h2 className="mb-3 font-semibold">
          {editingId ? "Edit service" : "Add a service"}
        </h2>
        <form onSubmit={submit} className="grid gap-3 sm:grid-cols-2">
          <input
            className="rounded border p-2"
            placeholder="Title"
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
            required
          />
          <input
            className="rounded border p-2"
            type="number"
            step="0.01"
            min="0"
            placeholder="Price (e.g. 2500)"
            value={form.price}
            onChange={(e) => setForm({ ...form, price: e.target.value })}
            required
          />
          <textarea
            className="rounded border p-2 sm:col-span-2"
            placeholder="Description"
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
            required
          />
          <select
            className="rounded border p-2"
            value={form.categoryId}
            onChange={(e) => setForm({ ...form, categoryId: e.target.value })}
            required
          >
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
          <div className="flex gap-2">
            <button className="rounded bg-indigo-600 px-4 py-2 text-white hover:bg-indigo-700">
              {editingId ? "Update" : "Create"}
            </button>
            {editingId && (
              <button
                type="button"
                onClick={() => {
                  setEditingId(null);
                  setForm({ ...empty, categoryId: categories[0]?.id ?? "" });
                }}
                className="rounded border px-4 py-2"
              >
                Cancel
              </button>
            )}
          </div>
        </form>
      </section>

      <section className="mb-8">
        <h2 className="mb-3 font-semibold">My Services</h2>
        <div className="space-y-2">
          {services.map((s) => (
            <div
              key={s.id}
              className="flex items-center justify-between rounded border bg-white p-3"
            >
              <div>
                <p className="font-medium">{s.title}</p>
                <p className="text-xs text-gray-500">
                  {s.category?.name} • {priceFmt(s.priceCents)}
                </p>
              </div>
              <div className="flex gap-2 text-sm">
                <button
                  onClick={() => startEdit(s)}
                  className="rounded bg-gray-200 px-3 py-1 hover:bg-gray-300"
                >
                  Edit
                </button>
                <button
                  onClick={() => remove(s.id)}
                  className="rounded bg-red-100 px-3 py-1 text-red-700 hover:bg-red-200"
                >
                  Delete
                </button>
              </div>
            </div>
          ))}
          {services.length === 0 && (
            <p className="text-sm text-gray-500">No services yet.</p>
          )}
        </div>
      </section>

      <section>
        <h2 className="mb-3 font-semibold">Received Jobs</h2>
        <div className="space-y-2">
          {jobs.map((o) => (
            <div key={o.id} className="rounded border bg-white p-3">
              <p className="font-medium">{o.service.title}</p>
              <p className="text-xs text-gray-500">
                Customer: {o.user?.name} • {priceFmt(o.amountCents)} • Order:{" "}
                {o.status} • Payment: {o.transaction?.status}
              </p>
            </div>
          ))}
          {jobs.length === 0 && (
            <p className="text-sm text-gray-500">No jobs yet.</p>
          )}
        </div>
      </section>
    </div>
  );
}

export default function VendorPage() {
  return (
    <Protected roles={["VENDOR"]}>
      <VendorInner />
    </Protected>
  );
}
