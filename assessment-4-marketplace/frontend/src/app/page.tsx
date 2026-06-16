import Link from "next/link";

export default function HomePage() {
  return (
    <div className="py-12 text-center">
      <h1 className="text-3xl font-bold">Find trusted local services</h1>
      <p className="mt-3 text-gray-600">
        Cleaning, electrical, plumbing, AC repair and more — booked in minutes.
      </p>
      <div className="mt-6 flex justify-center gap-3">
        <Link
          href="/catalog"
          className="rounded bg-indigo-600 px-5 py-2 text-white hover:bg-indigo-700"
        >
          Browse services
        </Link>
        <Link
          href="/register"
          className="rounded border px-5 py-2 hover:bg-gray-100"
        >
          Become a vendor
        </Link>
      </div>
    </div>
  );
}
