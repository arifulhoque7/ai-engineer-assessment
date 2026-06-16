// End-to-end chain test: replicates the n8n workflow steps against the live
// services (Gemini -> word-count gate -> compositor -> Slack -> mock publish).
// Run: node test-chain.mjs "Some Topic"
import fs from "fs";

// ---- load .env ----
const env = Object.fromEntries(
  fs.readFileSync(new URL("./.env", import.meta.url), "utf8")
    .split("\n").filter(l => l.includes("=") && !l.trim().startsWith("#"))
    .map(l => { const i = l.indexOf("="); return [l.slice(0, i).trim(), l.slice(i + 1).trim()]; })
);
const { GEMINI_API_KEY, SLACK_WEBHOOK_URL } = env;
const COMPOSITOR = "http://localhost:49101";
const MOCK = "http://localhost:49102";
const topic = process.argv[2] || "Smart Irrigation Saves Water";
const scheduledAt = "2026-06-20T10:00";

const wc = s => s.trim().split(/\s+/).filter(Boolean).length;

async function gemini(corrective = "") {
  const prompt = `You are a senior social media copywriter. Write a single social media post description about the topic below.

HARD REQUIREMENTS:
- The post MUST be between 90 and 150 words. This is a strict bound.
- Count the words yourself before answering and silently revise until you are inside the range.
- Return ONLY the post text. No title, no hashtags list header, no preamble, no word count, no markdown.
- Write in an engaging, brand-safe tone.

TOPIC: ${topic}
${corrective}`;
  const r = await fetch(
    `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${GEMINI_API_KEY}`,
    { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ contents: [{ role: "user", parts: [{ text: prompt }] }],
        generationConfig: { temperature: 0.7, maxOutputTokens: 1024 } }) });
  const j = await r.json();
  if (!r.ok) throw new Error("Gemini " + r.status + ": " + JSON.stringify(j).slice(0, 200));
  return j.candidates[0].content.parts.map(p => p.text).join("").trim();
}

(async () => {
  console.log("TOPIC:", topic, "\n");

  // 1+2. Generate with word-count regenerate loop (never truncate)
  let body, count, attempt = 0;
  do {
    attempt++;
    const corrective = count == null ? "" :
      `Your previous attempt had ${count} words, which is OUT OF RANGE. Rewrite to land strictly between 90 and 150 words. Do not truncate; rewrite naturally.`;
    body = await gemini(corrective);
    count = wc(body);
    console.log(`[step 1/2] attempt ${attempt}: ${count} words ${count >= 90 && count <= 150 ? "✅ in range" : "❌ out of range -> regenerate"}`);
  } while ((count < 90 || count > 150) && attempt < 5);
  console.log("\n--- copy ---\n" + body + "\n");

  // 3. Render card
  const rr = await fetch(`${COMPOSITOR}/render?format=json`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title: topic, body }) });
  const card = await rr.json();
  console.log("[step 3] card rendered:", card.url, "(base64 len " + card.data.length + ")");

  // 4. Slack notify
  const slack = await fetch(SLACK_WEBHOOK_URL, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: "New post draft for review", blocks: [
      { type: "section", text: { type: "mrkdwn", text: `*New post draft* — topic: *${topic}*\nScheduled: ${scheduledAt}  |  Words: ${count}` } },
      { type: "section", text: { type: "mrkdwn", text: body } },
      { type: "image", image_url: card.url, alt_text: "branded post card" },
      { type: "actions", elements: [
        { type: "button", text: { type: "plain_text", text: "Approve" }, style: "primary", url: "http://localhost:49678/?decision=approve" },
        { type: "button", text: { type: "plain_text", text: "Edit" }, url: "http://localhost:49678/?decision=edit" },
        { type: "button", text: { type: "plain_text", text: "Reject" }, style: "danger", url: "http://localhost:49678/?decision=reject" } ] } ] }) });
  console.log("[step 4] slack:", await slack.text());

  // 5. Simulate approval -> publish to mock FB + IG
  for (const platform of ["facebook", "instagram"]) {
    const p = await fetch(`${MOCK}/${platform}/publish`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ caption: body, imageUrl: card.url, scheduledAt }) });
    console.log(`[step 5] ${platform}:`, await p.text());
  }
  console.log("\n✅ chain complete");
})().catch(e => { console.error("❌", e.message); process.exit(1); });
