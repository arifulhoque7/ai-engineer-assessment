import express from "express";
import sharp from "sharp";
import path from "path";
import { fileURLToPath } from "url";
import fs from "fs";
import crypto from "crypto";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

// Logo lives in ../assets/logo.png relative to this service.
const LOGO_PATH = path.resolve(__dirname, "..", "assets", "logo.png");

// Rendered cards are persisted here and served at /cards/<id>.png so Slack
// (whose servers fetch image_url over the public internet) can display them.
// Set PUBLIC_BASE_URL to a tunnel origin (cloudflared/ngrok) for live Slack demos.
const CARDS_DIR = path.resolve(__dirname, "cards");
const PUBLIC_BASE_URL = (process.env.PUBLIC_BASE_URL || "http://localhost:49101").replace(/\/$/, "");
fs.mkdirSync(CARDS_DIR, { recursive: true });

const app = express();
app.use(express.json({ limit: "1mb" }));
app.use("/cards", express.static(CARDS_DIR));

// ---- Deterministic layout constants (pixel-perfect, no AI image gen) ----
const CANVAS = 1080; // square card
const BG_TOP = "#0f172a"; // slate-900
const BG_BOTTOM = "#1e3a8a"; // blue-900
const LOGO_SIZE = 200; // logo.png is 200x200
const LOGO_MARGIN = 40; // northeast margin
const TITLE_BAND_TOP = 620; // lower-middle band start (y)
const TITLE_FONT_SIZE = 64;
const TITLE_LINE_HEIGHT = 78;
const TITLE_MAX_LINES = 4;
const TITLE_SIDE_PADDING = 90; // left/right padding for wrapped text

/**
 * Escape XML special chars so arbitrary titles are safe inside SVG.
 */
function escapeXml(s) {
  return String(s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;");
}

/**
 * Greedy word-wrap based on an approximate average glyph width.
 * Deterministic: same input -> same line breaks every run.
 */
function wrapText(text, maxLines, fontSize, maxWidthPx) {
  const avgCharWidth = fontSize * 0.55; // approximation for the bundled sans font
  const maxChars = Math.max(1, Math.floor(maxWidthPx / avgCharWidth));
  const words = String(text).trim().split(/\s+/).filter(Boolean);
  const lines = [];
  let current = "";

  for (const word of words) {
    const candidate = current ? `${current} ${word}` : word;
    if (candidate.length <= maxChars) {
      current = candidate;
    } else {
      if (current) lines.push(current);
      current = word;
    }
  }
  if (current) lines.push(current);

  // Clamp to max lines, adding an ellipsis to the last visible line.
  if (lines.length > maxLines) {
    const visible = lines.slice(0, maxLines);
    const last = visible[maxLines - 1];
    visible[maxLines - 1] =
      last.length > 3 ? last.slice(0, last.length - 1) + "…" : last + "…";
    return visible;
  }
  return lines;
}

/**
 * Build the full-canvas SVG overlay: gradient background + wrapped title text
 * at deterministic coordinates in the lower-middle band.
 */
function buildSvg(title) {
  const maxTextWidth = CANVAS - TITLE_SIDE_PADDING * 2;
  const lines = wrapText(title, TITLE_MAX_LINES, TITLE_FONT_SIZE, maxTextWidth);

  const tspans = lines
    .map((line, i) => {
      const y = TITLE_BAND_TOP + i * TITLE_LINE_HEIGHT;
      return `<tspan x="${CANVAS / 2}" y="${y}">${escapeXml(line)}</tspan>`;
    })
    .join("");

  return `<?xml version="1.0" encoding="UTF-8"?>
<svg width="${CANVAS}" height="${CANVAS}" viewBox="0 0 ${CANVAS} ${CANVAS}" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="${BG_TOP}"/>
      <stop offset="100%" stop-color="${BG_BOTTOM}"/>
    </linearGradient>
  </defs>
  <rect width="${CANVAS}" height="${CANVAS}" fill="url(#bg)"/>
  <!-- accent rule above the title band -->
  <rect x="${TITLE_SIDE_PADDING}" y="${TITLE_BAND_TOP - 70}" width="120" height="8" rx="4" fill="#38bdf8"/>
  <text
    font-family="DejaVu Sans, Arial, Helvetica, sans-serif"
    font-size="${TITLE_FONT_SIZE}"
    font-weight="700"
    fill="#ffffff"
    text-anchor="middle">
    ${tspans}
  </text>
</svg>`;
}

/**
 * Render the card to a PNG buffer.
 */
async function renderCard(title) {
  const svg = buildSvg(title || "");
  const base = sharp(Buffer.from(svg)).png();

  const composites = [];
  if (fs.existsSync(LOGO_PATH)) {
    const logo = await sharp(LOGO_PATH)
      .resize(LOGO_SIZE, LOGO_SIZE, { fit: "inside" })
      .toBuffer();
    composites.push({
      input: logo,
      gravity: "northeast",
      top: LOGO_MARGIN,
      left: CANVAS - LOGO_SIZE - LOGO_MARGIN,
    });
  }

  return base
    .composite(composites.length ? composites : [])
    .png()
    .toBuffer();
}

app.get("/health", (_req, res) => res.json({ ok: true }));

app.post("/render", async (req, res) => {
  try {
    const { title, body } = req.body || {};
    // `body` (the LLM copy) is accepted for API completeness; the card shows
    // the title. Both are part of the documented contract.
    if (!title && !body) {
      return res.status(400).json({ error: "title or body required" });
    }
    const png = await renderCard(title || body || "");

    // Persist every render so it has a stable, publicly fetchable URL for Slack.
    const id = crypto.randomUUID();
    fs.writeFileSync(path.join(CARDS_DIR, `${id}.png`), png);
    const url = `${PUBLIC_BASE_URL}/cards/${id}.png`;

    // JSON mode: return both the public URL (for the Slack image block) and the
    // base64 (carried through the workflow for the approval payload).
    if (req.query.format === "json" || req.query.format === "base64") {
      return res.json({
        format: req.query.format,
        mime: "image/png",
        url,
        data: png.toString("base64"),
      });
    }

    // Binary mode still returns the URL via a header for convenience.
    res.set("Content-Type", "image/png");
    res.set("X-Card-Url", url);
    res.send(png);
  } catch (err) {
    console.error("render error:", err);
    res.status(500).json({ error: String(err.message || err) });
  }
});

const PORT = process.env.PORT || 49101;
app.listen(PORT, () => {
  console.log(`compositor listening on :${PORT} (logo: ${LOGO_PATH})`);
});
