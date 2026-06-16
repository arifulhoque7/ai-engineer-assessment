"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Protected } from "@/components/Protected";
import { priceFmt } from "@/components/Nav";
import type { Order } from "@/lib/types";

function OrdersInner() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api<Order[]>("/orders/mine")
      .then(setOrders)
      .catch(() => setOrders([]))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <p className="py-8 text-gray-500">Loading...</p>;

  return (
    <div className="py-6">
      <h1 className="mb-4 text-2xl font-bold">My Orders</h1>
      {orders.length === 0 ? (
        <p className="text-gray-500">No orders yet.</p>
      ) : (
        <div className="space-y-3">
          {orders.map((o) => (
            <div key={o.id} className="rounded border bg-white p-4">
              <div className="flex justify-between">
                <h3 className="font-semibold">{o.service.title}</h3>
                <span className="font-bold">{priceFmt(o.amountCents)}</span>
              </div>
              <p className="mt-1 text-sm text-gray-500">
                Vendor: {o.vendor?.displayName}
              </p>
              <div className="mt-2 flex gap-2 text-xs">
                <span className="rounded bg-gray-100 px-2 py-1">
                  Order: {o.status}
                </span>
                <span
                  className={`rounded px-2 py-1 ${
                    o.transaction?.status === "PAID"
                      ? "bg-green-100 text-green-700"
                      : o.transaction?.status === "FAILED"
                      ? "bg-red-100 text-red-700"
                      : "bg-yellow-100 text-yellow-700"
                  }`}
                >
                  Payment: {o.transaction?.status ?? "N/A"}
                </span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function OrdersPage() {
  return (
    <Protected roles={["USER"]}>
      <OrdersInner />
    </Protected>
  );
}
