import { ZodError } from "zod";

// Wrap async route handlers so thrown errors hit the central error handler.
export const asyncHandler = (fn) => (req, res, next) =>
  Promise.resolve(fn(req, res, next)).catch(next);

// Throwable HTTP error with a status code.
export class HttpError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

// Centralized error-handling middleware (must be registered last).
export function errorHandler(err, req, res, _next) {
  if (err instanceof ZodError) {
    return res.status(400).json({
      error: "ValidationError",
      details: err.errors.map((e) => ({
        path: e.path.join("."),
        message: e.message,
      })),
    });
  }

  if (err instanceof HttpError) {
    return res.status(err.status).json({ error: err.message });
  }

  // Prisma "record not found" on update/delete
  if (err.code === "P2025") {
    return res.status(404).json({ error: "Resource not found" });
  }
  // Prisma unique constraint
  if (err.code === "P2002") {
    return res.status(409).json({ error: "Resource already exists" });
  }

  console.error(err);
  return res.status(500).json({ error: "Internal server error" });
}
