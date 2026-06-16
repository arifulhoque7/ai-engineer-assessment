"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { priceFmt } from "@/components/Nav";
import { useAuth } from "@/lib/auth-context";
import type { Order, Service } from "@/lib/types";

export default function ServiceDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user } = useAuth();
  const [service, setService] = useState<Service | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api<Service>(`/services/${id}`, { auth: false })
      .then(setService)
      .catch((e) => setError(e.message));
  }, [id]);

  async function book() {
    setError("");
    if (!user) {
      router.push("/login");
      return;
    }
    if (user.role !== "USER") {
      setError("Only customers can book services.");
      return;
    }
    setBusy(true);
    try {
      // Create the order, then send the user into the checkout flow.
      const order = await api<Order>("/orders", {
        method: "POST",
        body: { serviceId: id },
      });
      router.push(`/checkout/${order.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Booking failed");
    } finally {
      setBusy(false);
    }
  }

  if (error && !service) return <p className="py-8 text-red-600">{error}</p>;
  if (!service) return <p className="py-8 text-gray-500">Loading...</p>;

  return (
    <div className="py-8">
      <h1 className="text-2xl font-bold">{service.title}</h1>
      <p className="mt-1 text-sm text-gray-500">
        {service.category?.name} • {service.vendor?.displayName}
        {service.vendor?.rating ? ` • ★ ${service.vendor.rating}` : ""}
      </p>
      <p className="mt-4 text-gray-700">{service.description}</p>
      <p className="mt-4 text-2xl font-bold text-indigo-600">
        {priceFmt(service.priceCents)}
      </p>

      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}

      <button
        onClick={book}
        disabled={busy}
        className="mt-4 rounded bg-indigo-600 px-6 py-2 text-white hover:bg-indigo-700 disabled:opacity-50"
      >
        {busy ? "..." : "Book now"}
      </button>
    </div>
  );
}
