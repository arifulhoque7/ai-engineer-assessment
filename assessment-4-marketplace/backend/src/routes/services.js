import { Router } from "express";
import { z } from "zod";
import { prisma } from "../prisma.js";
import { asyncHandler, HttpError } from "../middleware/errors.js";
import { requireAuth, requireRole } from "../middleware/auth.js";

const router = Router();

const serviceSchema = z.object({
  title: z.string().min(1),
  description: z.string().min(1),
  priceCents: z.number().int().positive(),
  categoryId: z.string().min(1),
  active: z.boolean().optional(),
});

// Resolve the Vendor row for the authenticated vendor user.
async function getVendorOrThrow(userId) {
  const vendor = await prisma.vendor.findUnique({ where: { userId } });
  if (!vendor) throw new HttpError(403, "No vendor profile for this user");
  return vendor;
}

// GET /api/services  (public) — list/search with optional category filter + text search
// query: ?q=text&category=slug&active=true
router.get(
  "/",
  asyncHandler(async (req, res) => {
    const { q, category } = req.query;

    const where = { active: true };
    if (category) where.category = { slug: String(category) };
    if (q) {
      const term = String(q);
      where.OR = [
        { title: { contains: term } },
        { description: { contains: term } },
      ];
    }

    const services = await prisma.service.findMany({
      where,
      include: {
        category: true,
        vendor: { select: { id: true, displayName: true, rating: true } },
      },
      orderBy: { createdAt: "desc" },
    });
    res.json(services);
  })
);

// GET /api/services/:id  (public)
router.get(
  "/:id",
  asyncHandler(async (req, res) => {
    const service = await prisma.service.findUnique({
      where: { id: req.params.id },
      include: {
        category: true,
        vendor: { select: { id: true, displayName: true, bio: true, rating: true } },
      },
    });
    if (!service) throw new HttpError(404, "Service not found");
    res.json(service);
  })
);

// --- Vendor CRUD ---

// GET /api/services/mine/list  (vendor) — own services
router.get(
  "/mine/list",
  requireAuth,
  requireRole("VENDOR"),
  asyncHandler(async (req, res) => {
    const vendor = await getVendorOrThrow(req.user.id);
    const services = await prisma.service.findMany({
      where: { vendorId: vendor.id },
      include: { category: true },
      orderBy: { createdAt: "desc" },
    });
    res.json(services);
  })
);

// POST /api/services  (vendor)
router.post(
  "/",
  requireAuth,
  requireRole("VENDOR"),
  asyncHandler(async (req, res) => {
    const data = serviceSchema.parse(req.body);
    const vendor = await getVendorOrThrow(req.user.id);

    const category = await prisma.category.findUnique({
      where: { id: data.categoryId },
    });
    if (!category) throw new HttpError(400, "Invalid categoryId");

    const service = await prisma.service.create({
      data: { ...data, vendorId: vendor.id },
      include: { category: true },
    });
    res.status(201).json(service);
  })
);

// PUT /api/services/:id  (vendor — must own)
router.put(
  "/:id",
  requireAuth,
  requireRole("VENDOR"),
  asyncHandler(async (req, res) => {
    const data = serviceSchema.partial().parse(req.body);
    const vendor = await getVendorOrThrow(req.user.id);

    const existing = await prisma.service.findUnique({ where: { id: req.params.id } });
    if (!existing || existing.vendorId !== vendor.id) {
      throw new HttpError(404, "Service not found");
    }

    const service = await prisma.service.update({
      where: { id: req.params.id },
      data,
      include: { category: true },
    });
    res.json(service);
  })
);

// DELETE /api/services/:id  (vendor — must own)
router.delete(
  "/:id",
  requireAuth,
  requireRole("VENDOR"),
  asyncHandler(async (req, res) => {
    const vendor = await getVendorOrThrow(req.user.id);
    const existing = await prisma.service.findUnique({ where: { id: req.params.id } });
    if (!existing || existing.vendorId !== vendor.id) {
      throw new HttpError(404, "Service not found");
    }
    await prisma.service.delete({ where: { id: req.params.id } });
    res.status(204).end();
  })
);

export default router;
