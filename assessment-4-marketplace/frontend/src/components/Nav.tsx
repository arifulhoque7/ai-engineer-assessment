"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";

// Role-aware navigation bar.
export function Nav() {
  const { user, logout } = useAuth();
  const router = useRouter();

  function handleLogout() {
    logout();
    router.push("/login");
  }

  return (
    <header className="border-b bg-white">
      <nav className="mx-auto flex max-w-5xl items-center justify-between p-4">
        <div className="flex items-center gap-4">
          <Link href="/" className="text-lg font-bold text-indigo-600">
            ServiceMarket
          </Link>
          <Link href="/catalog" className="text-sm text-gray-700 hover:underline">
            Catalog
          </Link>
          {user?.role === "USER" && (
            <Link href="/orders" className="text-sm text-gray-700 hover:underline">
              My Orders
            </Link>
          )}
          {user?.role === "VENDOR" && (
            <Link href="/vendor" className="text-sm text-gray-700 hover:underline">
              Vendor Dashboard
            </Link>
          )}
          {user?.role === "ADMIN" && (
            <Link href="/admin" className="text-sm text-gray-700 hover:underline">
              Admin
            </Link>
          )}
        </div>
        <div className="flex items-center gap-3 text-sm">
          {user ? (
            <>
              <span className="text-gray-500">
                {user.name} <span className="text-xs">({user.role})</span>
              </span>
              <button
                onClick={handleLogout}
                className="rounded bg-gray-200 px-3 py-1 hover:bg-gray-300"
              >
                Logout
              </button>
            </>
          ) : (
            <>
              <Link href="/login" className="hover:underline">
                Login
              </Link>
              <Link
                href="/register"
                className="rounded bg-indigo-600 px-3 py-1 text-white hover:bg-indigo-700"
              >
                Register
              </Link>
            </>
          )}
        </div>
      </nav>
    </header>
  );
}

export function priceFmt(cents: number) {
  return "৳" + (cents / 100).toLocaleString();
}
