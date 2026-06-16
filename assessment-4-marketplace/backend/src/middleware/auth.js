import jwt from "jsonwebtoken";
import { config } from "../config.js";
import { HttpError } from "./errors.js";

// Verifies the Bearer JWT and attaches { id, role, email } to req.user.
export function requireAuth(req, _res, next) {
  const header = req.headers.authorization || "";
  const token = header.startsWith("Bearer ") ? header.slice(7) : null;
  if (!token) return next(new HttpError(401, "Missing auth token"));

  try {
    req.user = jwt.verify(token, config.jwtSecret);
    next();
  } catch {
    next(new HttpError(401, "Invalid or expired token"));
  }
}

// Restricts a route to one or more roles. Use after requireAuth.
export function requireRole(...roles) {
  return (req, _res, next) => {
    if (!req.user) return next(new HttpError(401, "Not authenticated"));
    if (!roles.includes(req.user.role)) {
      return next(new HttpError(403, "Forbidden: insufficient role"));
    }
    next();
  };
}
