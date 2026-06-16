import { Router } from "express";
import { prisma } from "../prisma.js";
import { asyncHandler, HttpError } from "../middleware/errors.js";
import { requireAuth, requireRole } from "../middleware/auth.js";

const router = Router();

async function getVendorOrThrow(userId) {
  const vendor = await prisma.vendor.findUnique({ where: { userId } });
  if (!vendor) throw new HttpError(403, "No vendor profile for this user");
  return vendor;
}

// GET /api/vendor/jobs  (vendor) — received jobs / orders for this vendor
router.get(
  "/jobs",
  requireAuth,
  requireRole("VENDOR"),
  asyncHandler(async (req, res) => {
    const vendor = await getVendorOrThrow(req.user.id);
    const orders = await prisma.order.findMany({
      where: { vendorId: vendor.id },
      include: {
        service: true,
        user: { select: { id: true, name: true, email: true } },
        transaction: true,
      },
      orderBy: { createdAt: "desc" },
    });
    res.json(orders);
  })
);

// GET /api/vendor/dashboard  (vendor) — quick stats
router.get(
  "/dashboard",
  requireAuth,
  requireRole("VENDOR"),
  asyncHandler(async (req, res) => {
    const vendor = await getVendorOrThrow(req.user.id);
    const [serviceCount, orders] = await Promise.all([
      prisma.service.count({ where: { vendorId: vendor.id } }),
      prisma.order.findMany({
        where: { vendorId: vendor.id },
        include: { transaction: true },
      }),
    ]);
    const paidOrders = orders.filter((o) => o.transaction?.status === "PAID");
    const revenueCents = paidOrders.reduce((s, o) => s + o.amountCents, 0);
    res.json({
      vendor: { id: vendor.id, displayName: vendor.displayName, rating: vendor.rating },
      serviceCount,
      orderCount: orders.length,
      paidOrderCount: paidOrders.length,
      revenueCents,
    });
  })
);

export default router;
