"use client";

import { useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { Protected } from "@/components/Protected";

function CheckoutInner() {
  const { orderId } = useParams<{ orderId: string }>();
  const router = useRouter();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  // Drives the sandbox payment: create intent -> confirm. `simulate` lets the
  // user force a failed payment to exercise the FAILED path.
  async function pay(simulate: "success" | "fail") {
    setError("");
    setBusy(true);
    try {
      const intent = await api<{ paymentIntentId: string }>("/checkout/intent", {
        method: "POST",
        body: { orderId },
      });
      const result = await api<{ paid: boolean }>("/checkout/confirm", {
        method: "POST",
        body: {
          orderId,
          paymentIntentId: intent.paymentIntentId,
          simulate,
        },
      });
      if (result.paid) {
        router.push("/success");
      } else {
        setError("Payment failed. Please try again.");
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Checkout failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-md py-10">
      <h1 className="mb-2 text-2xl font-bold">Checkout</h1>
      <p className="mb-6 text-sm text-gray-600">
        This uses a sandbox (mock) payment gateway. No real card is charged.
      </p>

      {error && <p className="mb-4 text-sm text-red-600">{error}</p>}

      <div className="space-y-3">
        <button
          onClick={() => pay("success")}
          disabled={busy}
          className="w-full rounded bg-green-600 py-2 text-white hover:bg-green-700 disabled:opacity-50"
        >
          {busy ? "Processing..." : "Pay (simulate success)"}
        </button>
        <button
          onClick={() => pay("fail")}
          disabled={busy}
          className="w-full rounded border border-red-300 py-2 text-red-600 hover:bg-red-50 disabled:opacity-50"
        >
          Pay (simulate failure)
        </button>
      </div>
    </div>
  );
}

export default function CheckoutPage() {
  return (
    <Protected roles={["USER"]}>
      <CheckoutInner />
    </Protected>
  );
}
