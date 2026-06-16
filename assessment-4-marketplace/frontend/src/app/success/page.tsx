import Link from "next/link";

export default function SuccessPage() {
  return (
    <div className="py-16 text-center">
      <h1 className="text-3xl font-bold text-green-600">Payment successful</h1>
      <p className="mt-3 text-gray-600">
        Your booking is confirmed. The vendor has been notified.
      </p>
      <div className="mt-6 flex justify-center gap-3">
        <Link
          href="/orders"
          className="rounded bg-indigo-600 px-5 py-2 text-white hover:bg-indigo-700"
        >
          View my orders
        </Link>
        <Link href="/catalog" className="rounded border px-5 py-2 hover:bg-gray-100">
          Browse more
        </Link>
      </div>
    </div>
  );
}
