import express from "express";
import fs from "fs";
import path from "path";
import crypto from "crypto";
import { fileURLToPath } from "url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const LOG_PATH = path.resolve(__dirname, "published.log");

const app = express();
app.use(express.json({ limit: "5mb" }));

function persist(entry) {
  fs.appendFileSync(LOG_PATH, JSON.stringify(entry) + "\n");
}

function fakeId(platform) {
  return `${platform}_${Date.now()}_${crypto.randomBytes(4).toString("hex")}`;
}

function publishHandler(platform) {
  return (req, res) => {
    const postId = fakeId(platform);
    const entry = {
      platform,
      postId,
      receivedAt: new Date().toISOString(),
      payload: req.body || {},
    };
    console.log(`[${platform}] publish ->`, JSON.stringify(entry.payload));
    persist(entry);
    res.json({ ok: true, platform, postId });
  };
}

app.get("/health", (_req, res) => res.json({ ok: true }));
app.post("/facebook/publish", publishHandler("facebook"));
app.post("/instagram/publish", publishHandler("instagram"));

const PORT = process.env.PORT || 49102;
app.listen(PORT, () => {
  console.log(`mock-endpoints listening on :${PORT} (log: ${LOG_PATH})`);
});
