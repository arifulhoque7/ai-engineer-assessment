import dotenv from "dotenv";

dotenv.config();

export const config = {
  port: process.env.PORT || 49400,
  jwtSecret: process.env.JWT_SECRET || "dev-insecure-secret",
  jwtExpiresIn: "7d",
};
