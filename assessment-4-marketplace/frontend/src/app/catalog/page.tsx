"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { priceFmt } from "@/components/Nav";
import type { Category, Service } from "@/lib/types";

export default function CatalogPage() {
  const [categories, setCategories] = useState<Category[]>([]);
  const [services, setServices] = useState<Service[]>([]);
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [loading, setLoading] = useState(true);

  // Load categories once.
  useEffect(() => {
    api<Category[]>("/categories", { auth: false }).then(setCategories).catch(() => {});
  }, []);

  // Reload services whenever filters change.
  useEffect(() => {
    setLoading(true);
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (category) params.set("category", category);
    const qs = params.toString();
    api<Service[]>(`/services${qs ? "?" + qs : ""}`, { auth: false })
      .then(setServices)
      .catch(() => setServices([]))
      .finally(() => setLoading(false));
  }, [q, category]);

  return (
    <div className="py-6">
      <h1 className="mb-4 text-2xl font-bold">Service Catalog</h1>

      <div className="mb-6 flex flex-wrap gap-3">
        <input
          className="flex-1 rounded border p-2"
          placeholder="Search services..."
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <select
          className="rounded border p-2"
          value={category}
          onChange={(e) => setCategory(e.target.value)}
        >
          <option value="">All categories</option>
          {categories.map((c) => (
            <option key={c.id} value={c.slug}>
              {c.name}
            </option>
          ))}
        </select>
      </div>

      {loading ? (
        <p className="text-gray-500">Loading...</p>
      ) : services.length === 0 ? (
        <p className="text-gray-500">No services found.</p>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {services.map((s) => (
            <Link
              key={s.id}
              href={`/services/${s.id}`}
              className="rounded border bg-white p-4 hover:shadow"
            >
              <div className="flex justify-between">
                <h3 className="font-semibold">{s.title}</h3>
                <span className="font-bold text-indigo-600">
                  {priceFmt(s.priceCents)}
                </span>
              </div>
              <p className="mt-1 text-sm text-gray-600 line-clamp-2">
                {s.description}
              </p>
              <p className="mt-2 text-xs text-gray-500">
                {s.category?.name} • {s.vendor?.displayName}
              </p>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
