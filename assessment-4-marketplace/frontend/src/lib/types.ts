export type Role = "ADMIN" | "VENDOR" | "USER";

export interface User {
  id: string;
  email: string;
  name: string;
  role: Role;
}

export interface Category {
  id: string;
  name: string;
  slug: string;
}

export interface Service {
  id: string;
  title: string;
  description: string;
  priceCents: number;
  active: boolean;
  categoryId: string;
  category?: Category;
  vendor?: { id: string; displayName: string; bio?: string; rating: number };
}

export interface Transaction {
  id: string;
  status: "PENDING" | "PAID" | "FAILED";
  amountCents: number;
  provider: string;
}

export interface Order {
  id: string;
  status: string;
  amountCents: number;
  scheduledAt: string | null;
  service: Service;
  vendor?: { displayName: string };
  user?: { id: string; name: string; email: string };
  transaction?: Transaction;
}
