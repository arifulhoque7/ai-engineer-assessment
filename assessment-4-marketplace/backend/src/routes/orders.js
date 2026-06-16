import { Router } from "express";
import { z } from "zod";
import { prisma } from "../prisma.js";
import { asyncHandler, HttpError } from "../middleware/errors.js";
import { requireAuth, requireRole } from "../middleware/auth.js";

const router = Router();

const createOrderSchema = z.object({
  serviceId: z.string().min(1),
  scheduledAt: z.string().datetime().optional(),
});

// POST /api/orders  (user) — book a service; creates Order (PENDING) + Transaction (PENDING)
router.post(
  "/",
  requireAuth,
  requireRole("USER"),
  asyncHandler(async (req, res) => {
    const data = createOrderSchema.parse(req.body);

    const service = await prisma.service.findUnique({
      where: { id: data.serviceId },
    });
    if (!service || !service.active) throw new HttpError(404, "Service not available");

    const order = await prisma.order.create({
      data: {
        userId: req.user.id,
        serviceId: service.id,
        vendorId: service.vendorId,
        amountCents: service.priceCents,
        scheduledAt: data.scheduledAt ? new Date(data.scheduledAt) : null,
        status: "PENDING",
        transaction: {
          create: {
            provider: "mock",
            status: "PENDING",
            amountCents: service.priceCents,
          },
        },
      },
      include: { service: true, transaction: true },
    });

    res.status(201).json(order);
  })
);

// GET /api/orders/mine  (user) — order history
router.get(
  "/mine",
  requireAuth,
  requireRole("USER"),
  asyncHandler(async (req, res) => {
    const orders = await prisma.order.findMany({
      where: { userId: req.user.id },
      include: {
        service: { include: { category: true } },
        vendor: { select: { displayName: true } },
        transaction: true,
      },
      orderBy: { createdAt: "desc" },
    });
    res.json(orders);
  })
);

export default router;
