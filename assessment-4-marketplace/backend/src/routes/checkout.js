import { Router } from "express";
import { z } from "zod";
import { prisma } from "../prisma.js";
import { asyncHandler, HttpError } from "../middleware/errors.js";
import { requireAuth, requireRole } from "../middleware/auth.js";

const router = Router();

// --- Mock payment gateway -------------------------------------------------
// Simulates a sandbox PSP (Stripe-like): create a payment intent, then confirm
// it. No external calls. The caller can force the result for testing.

function createPaymentIntent(amountCents) {
  return {
    id: "pi_mock_" + Math.random().toString(36).slice(2, 12),
    amountCents,
    clientSecret: "secret_" + Math.random().toString(36).slice(2, 18),
    status: "requires_confirmation",
  };
}

function confirmPaymentIntent(intentId, { forceFail }) {
  // In real life the PSP decides. Here we simulate: success unless forced to fail.
  return {
    id: intentId,
    status: forceFail ? "failed" : "succeeded",
  };
}
// --------------------------------------------------------------------------

const intentSchema = z.object({ orderId: z.string().min(1) });
const confirmSchema = z.object({
  orderId: z.string().min(1),
  paymentIntentId: z.string().min(1),
  // optional test hook: { simulate: "fail" } forces a failed payment
  simulate: z.enum(["success", "fail"]).optional(),
});

async function loadOwnedOrder(orderId, userId) {
  const order = await prisma.order.findUnique({
    where: { id: orderId },
    include: { transaction: true },
  });
  if (!order || order.userId !== userId) throw new HttpError(404, "Order not found");
  return order;
}

// POST /api/checkout/intent  (user) — create a sandbox payment intent for an order
router.post(
  "/intent",
  requireAuth,
  requireRole("USER"),
  asyncHandler(async (req, res) => {
    const { orderId } = intentSchema.parse(req.body);
    const order = await loadOwnedOrder(orderId, req.user.id);

    if (order.transaction?.status === "PAID") {
      throw new HttpError(409, "Order already paid");
    }

    const intent = createPaymentIntent(order.amountCents);

    await prisma.transaction.update({
      where: { orderId: order.id },
      data: { providerRef: intent.id, status: "PENDING" },
    });

    res.json({
      paymentIntentId: intent.id,
      clientSecret: intent.clientSecret,
      amountCents: intent.amountCents,
      status: intent.status,
    });
  })
);

// POST /api/checkout/confirm  (user) — confirm the intent → mark Transaction PAID/FAILED
router.post(
  "/confirm",
  requireAuth,
  requireRole("USER"),
  asyncHandler(async (req, res) => {
    const { orderId, paymentIntentId, simulate } = confirmSchema.parse(req.body);
    const order = await loadOwnedOrder(orderId, req.user.id);

    if (!order.transaction || order.transaction.providerRef !== paymentIntentId) {
      throw new HttpError(400, "Payment intent does not match order");
    }
    if (order.transaction.status === "PAID") {
      throw new HttpError(409, "Order already paid");
    }

    const result = confirmPaymentIntent(paymentIntentId, {
      forceFail: simulate === "fail",
    });

    const paid = result.status === "succeeded";

    // Update transaction and order status together.
    const [transaction] = await prisma.$transaction([
      prisma.transaction.update({
        where: { orderId: order.id },
        data: { status: paid ? "PAID" : "FAILED" },
      }),
      prisma.order.update({
        where: { id: order.id },
        data: { status: paid ? "CONFIRMED" : "CANCELLED" },
      }),
    ]);

    res.json({
      paid,
      transactionStatus: transaction.status,
      orderStatus: paid ? "CONFIRMED" : "CANCELLED",
    });
  })
);

export default router;
