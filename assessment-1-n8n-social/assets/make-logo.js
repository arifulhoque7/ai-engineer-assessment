// Generates a deterministic 200x200 brand logo: colored circle + "BRAND" initials.
// Run: node assets/make-logo.js  (from repo root) or node make-logo.js (from assets/)
import sharp from "sharp";
import path from "path";
import { fileURLToPath } from "url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.resolve(__dirname, "logo.png");

const SIZE = 200;

const svg = `<?xml version="1.0" encoding="UTF-8"?>
<svg width="${SIZE}" height="${SIZE}" viewBox="0 0 ${SIZE} ${SIZE}" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#38bdf8"/>
      <stop offset="100%" stop-color="#2563eb"/>
    </linearGradient>
  </defs>
  <circle cx="100" cy="100" r="96" fill="url(#g)" stroke="#ffffff" stroke-width="6"/>
  <text x="100" y="118"
        font-family="DejaVu Sans, Arial, Helvetica, sans-serif"
        font-size="34" font-weight="800" fill="#ffffff"
        text-anchor="middle">BRAND</text>
</svg>`;

await sharp(Buffer.from(svg)).png().toFile(OUT);
console.log("wrote", OUT);
