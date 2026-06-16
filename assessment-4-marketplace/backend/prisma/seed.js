import { PrismaClient } from "@prisma/client";
import bcrypt from "bcryptjs";

const prisma = new PrismaClient();

async function main() {
  console.log("Seeding database...");

  // Clean slate (dev only).
  await prisma.transaction.deleteMany();
  await prisma.order.deleteMany();
  await prisma.service.deleteMany();
  await prisma.category.deleteMany();
  await prisma.vendor.deleteMany();
  await prisma.user.deleteMany();

  const hash = (pw) => bcrypt.hashSync(pw, 10);

  // --- Users ---
  const admin = await prisma.user.create({
    data: {
      email: "admin@market.test",
      passwordHash: hash("admin123"),
      name: "Site Admin",
      role: "ADMIN",
    },
  });

  const vendor1User = await prisma.user.create({
    data: {
      email: "vendor1@market.test",
      passwordHash: hash("vendor123"),
      name: "Hasan Cleaning Co.",
      role: "VENDOR",
      vendor: {
        create: {
          displayName: "Hasan Cleaning Co.",
          bio: "Professional home cleaning services.",
          rating: 4.6,
        },
      },
    },
    include: { vendor: true },
  });

  const vendor2User = await prisma.user.create({
    data: {
      email: "vendor2@market.test",
      passwordHash: hash("vendor123"),
      name: "FixIt Electricians",
      role: "VENDOR",
      vendor: {
        create: {
          displayName: "FixIt Electricians",
          bio: "Licensed electricians for home and office.",
          rating: 4.8,
        },
      },
    },
    include: { vendor: true },
  });

  const endUser = await prisma.user.create({
    data: {
      email: "user@market.test",
      passwordHash: hash("user123"),
      name: "Karim Rahman",
      role: "USER",
    },
  });

  // --- Categories ---
  const categoryData = [
    { name: "Home Cleaning", slug: "home-cleaning" },
    { name: "Electrical", slug: "electrical" },
    { name: "Plumbing", slug: "plumbing" },
    { name: "AC Repair", slug: "ac-repair" },
    { name: "Beauty & Wellness", slug: "beauty-wellness" },
  ];
  const categories = {};
  for (const c of categoryData) {
    const cat = await prisma.category.create({ data: c });
    categories[c.slug] = cat;
  }

  // --- Services ---
  const v1 = vendor1User.vendor.id;
  const v2 = vendor2User.vendor.id;

  await prisma.service.createMany({
    data: [
      {
        vendorId: v1,
        categoryId: categories["home-cleaning"].id,
        title: "Full Apartment Deep Clean",
        description: "Top-to-bottom deep cleaning of up to a 3-bedroom apartment.",
        priceCents: 450000, // 4500.00
      },
      {
        vendorId: v1,
        categoryId: categories["home-cleaning"].id,
        title: "Sofa & Upholstery Cleaning",
        description: "Shampoo and steam cleaning for sofas and chairs.",
        priceCents: 180000,
      },
      {
        vendorId: v1,
        categoryId: categories["beauty-wellness"].id,
        title: "Home Spa & Massage (60 min)",
        description: "Relaxing full-body massage at your home.",
        priceCents: 250000,
      },
      {
        vendorId: v2,
        categoryId: categories["electrical"].id,
        title: "Wiring Inspection & Repair",
        description: "Full electrical safety inspection and minor repairs.",
        priceCents: 300000,
      },
      {
        vendorId: v2,
        categoryId: categories["ac-repair"].id,
        title: "AC Servicing & Gas Refill",
        description: "Split AC cleaning, servicing and gas top-up.",
        priceCents: 200000,
      },
      {
        vendorId: v2,
        categoryId: categories["plumbing"].id,
        title: "Emergency Plumbing Callout",
        description: "Same-day plumbing for leaks and blockages.",
        priceCents: 150000,
      },
    ],
  });

  console.log("Seed complete.");
  console.log("\nLogin credentials:");
  console.log("  ADMIN  -> admin@market.test  / admin123");
  console.log("  VENDOR -> vendor1@market.test / vendor123");
  console.log("  VENDOR -> vendor2@market.test / vendor123");
  console.log("  USER   -> user@market.test   / user123");
}

main()
  .catch((e) => {
    console.error(e);
    process.exit(1);
  })
  .finally(async () => {
    await prisma.$disconnect();
  });
