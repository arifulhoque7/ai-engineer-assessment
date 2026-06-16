import { Router } from "express";
import { z } from "zod";
import { prisma } from "../prisma.js";
import { asyncHandler, HttpError } from "../middleware/errors.js";
import { requireAuth, requireRole } from "../middleware/auth.js";

const router = Router();

// All admin routes require ADMIN.
router.use(requireAuth, requireRole("ADMIN"));

// GET /api/admin/users — list all users
router.get(
  "/users",
  asyncHandler(async (_req, res) => {
    const users = await prisma.user.findMany({
      select: {
        id: true,
        email: true,
        name: true,
        role: true,
        createdAt: true,
        vendor: { select: { id: true, displayName: true } },
      },
      orderBy: { createdAt: "desc" },
    });
    res.json(users);
  })
);

const roleSchema = z.object({ role: z.enum(["ADMIN", "VENDOR", "USER"]) });

// PATCH /api/admin/users/:id/role — change a user's role
router.patch(
  "/users/:id/role",
  asyncHandler(async (req, res) => {
    const { role } = roleSchema.parse(req.body);
    const user = await prisma.user.update({
      where: { id: req.params.id },
      data: { role },
      select: { id: true, email: true, name: true, role: true },
    });
    res.json(user);
  })
);

// DELETE /api/admin/users/:id — remove a user (cascades to vendor/orders)
router.delete(
  "/users/:id",
  asyncHandler(async (req, res) => {
    if (req.params.id === req.user.id) {
      throw new HttpError(400, "Cannot delete yourself");
    }
    await prisma.user.delete({ where: { id: req.params.id } });
    res.status(204).end();
  })
);

export default router;
