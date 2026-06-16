# Assessment 1 — n8n Social Media Automation (Human-in-the-Loop)

An n8n workflow that ingests a post **topic** + **scheduled time**, generates a
**90–150 word** description with Google Gemini (validated by a regenerate loop,
never truncated), composites a brand-consistent **1080×1080** image card
(static logo top-right, dynamic title lower-middle, pixel-perfect via sharp +
SVG), routes the draft to a human in Slack for **Approve / Edit / Reject**, then
publishes to mock **Facebook** + **Instagram** endpoints on approval.

```
[Form Trigger] topic + scheduledAt
      -> [Init State]
      -> [Gemini Generate] (HTTP, gemini-2.5-flash)
      -> [Count Words] (Code) -> [Word Count OK? (IF)]
             |- in range -> [Render Card] -> [Card->Base64]
             |- out of range -> [Give Up? (IF)] -> [Prepare Retry] -> (loop to Gemini)
      -> [Slack Notify] (copy + card + buttons)
      -> [Wait For Decision] (resume-on-webhook)
      -> [Route Decision (Switch)]
             |- approve -> [Publish Facebook] -> [Publish Instagram]
             |- edit    -> [Edit -> Regenerate] -> (loop to Gemini)
             |- reject  -> [Rejected (No-op)]
```

## Repository layout

```
assessment-1-n8n-social/
├── workflow.json              # importable n8n workflow export
├── docker-compose.yml         # compositor (49101) + mock-endpoints (49102)
├── .env.example               # GEMINI_API_KEY / OPENAI_API_KEY / SLACK_WEBHOOK_URL
├── assets/
│   ├── make-logo.js           # generates the brand logo programmatically
│   ├── logo.png               # 200x200 generated logo (committed after build)
│   └── package.json
├── compositor/                # Express + sharp PNG card service
│   ├── server.js
│   ├── package.json
│   └── Dockerfile
└── mock-endpoints/            # Express mock FB/IG publish endpoints
    ├── server.js
    ├── package.json
    ├── Dockerfile
    └── published.log          # JSON-lines append log
```

## Setup & run

Requires **Node 22+** (or Docker).

### Option A — Docker (recommended)

```bash
cd assessment-1-n8n-social
# logo.png must exist before building the compositor image:
cd assets && npm install && node make-logo.js && cd ..
docker compose up --build
# compositor      -> http://localhost:49101
# mock-endpoints  -> http://localhost:49102
```

### Option B — run each service with Node directly

```bash
# 1. build the static logo (one time)
cd assets && npm install && node make-logo.js && cd ..

# 2. compositor service
cd compositor && npm install && PORT=49101 node server.js   # in its own terminal

# 3. mock publish endpoints
cd mock-endpoints && npm install && PORT=49102 node server.js  # in its own terminal
```

### Env vars

```bash
cp .env.example .env
# fill in:
#   GEMINI_API_KEY      (https://aistudio.google.com/apikey)  -> model: gemini-2.5-flash
#   SLACK_WEBHOOK_URL   (Slack incoming-webhook URL)
#   PUBLIC_BASE_URL     (public origin so Slack can fetch the card image — see below)
#   OPENAI_API_KEY      (optional, not used by the default workflow)
```

> **Model note:** the workflow calls `gemini-2.5-flash`. On some projects the
> free tier reports `limit: 0` for `gemini-2.0-flash`; `2.5-flash` is the working
> default.

### Make the card image visible in Slack (cloudflared — free)

Slack renders an `image_url` only if **Slack's servers can fetch it over the
internet** — a `localhost` URL will not display. The compositor builds each
card's URL from `PUBLIC_BASE_URL`. For a live demo, expose the compositor with a
free Cloudflare quick tunnel (no account needed):

```bash
brew install cloudflared                          # one time
cloudflared tunnel --url http://localhost:49101     # prints https://<name>.trycloudflare.com
```

Put that origin in `.env` as `PUBLIC_BASE_URL`, then start the compositor with it:

```bash
PUBLIC_BASE_URL=https://<name>.trycloudflare.com PORT=49101 node compositor/server.js
```

Now `/render` returns `{ url: "https://<name>.trycloudflare.com/cards/<id>.png", data: "<base64>" }`,
and the Slack `image_url` resolves to a publicly fetchable card.

> **Remote approval:** the Approve/Edit/Reject buttons link to
> `{{ $execution.resumeUrl }}` which n8n generates from its own host. With
> default local n8n that is `http://localhost:49678/...` — clickable only on the
> same machine. To approve from another device, expose n8n too
> (`cloudflared tunnel --url http://localhost:49678`) and set n8n's
> `WEBHOOK_URL=https://<n8n-tunnel>` so `resumeUrl` is built as a public URL.

### Import the workflow into n8n

1. Start n8n (`npx n8n` or your existing instance).
2. **Workflows → Import from File →** select `workflow.json`.
3. Set the environment variables so `{{$env.GEMINI_API_KEY}}` and
   `{{$env.SLACK_WEBHOOK_URL}}` resolve. With Docker n8n, pass them via
   `-e GEMINI_API_KEY=... -e SLACK_WEBHOOK_URL=...`; with `npx n8n`, export them
   in the shell first.
4. Make sure n8n can reach `http://localhost:49101` and `http://localhost:49102`
   (if n8n itself runs in Docker, use `http://host.docker.internal:49101` etc.).
5. Activate the workflow and open the Form Trigger URL to submit a topic.

### Quick smoke test (no n8n needed)

```bash
# card as PNG
curl -X POST http://localhost:49101/render \
  -H 'Content-Type: application/json' \
  -d '{"title":"Launching Our New Eco-Friendly Packaging","body":"..."}' \
  -o card.png

# card as base64 JSON
curl -X POST "http://localhost:49101/render?format=base64" \
  -H 'Content-Type: application/json' -d '{"title":"Hello"}'

# mock publish
curl -X POST http://localhost:49102/facebook/publish -H 'Content-Type: application/json' -d '{"topic":"x"}'
curl -X POST http://localhost:49102/instagram/publish -H 'Content-Type: application/json' -d '{"topic":"x"}'
```

---

## Must-Explain

### (a) Enforcing 90–150 words via a regenerate loop (never truncate)

Two layers cooperate:

1. **Prompt-side bounds.** The Gemini prompt states the 90–150 word range as a
   *hard requirement*, instructs the model to **count its own words and silently
   revise before answering**, and to return only the post text (no title,
   hashtags header, preamble, or markdown). This gets most drafts in range on the
   first try.

2. **Deterministic validation + loop.** Output is never trusted. The
   **Count Words** Code node extracts `candidates[0].content.parts[].text`,
   tokenizes on whitespace (`split(/\s+/).filter(Boolean)`), and computes the
   real count. The **Word Count OK?** IF node branches:
   - **in range** → proceed to render.
   - **out of range** → a corrective prompt is built that tells the model the
     exact previous count and whether it was *too short* (add genuine substance,
     don't pad) or *too long* (write a fresh, tighter post — **do not cut the end
     off the previous draft**). The **Prepare Retry** node carries `topic`,
     `attempt`, and `corrective` back into **Gemini Generate**, which regenerates
     from scratch.

   We **regenerate, we never `substring()`**. Truncating would chop sentences
   mid-thought and break the 90-floor when text is too short; regeneration with a
   targeted corrective prompt produces a complete, in-range post. A
   **Give Up?** IF node caps the loop at `MAX_ATTEMPTS = 5` to avoid an infinite
   loop / runaway API spend, falling through to render the best available draft.

### (b) The sharp + SVG compositing pipeline (pixel-perfect logo + title)

`compositor/server.js` builds the card with fully **deterministic coordinates**
— no AI image generation, so the same input yields a byte-stable layout every
run:

1. **Background + title in one SVG.** A full 1080×1080 SVG holds a vertical
   gradient background, a small accent rule, and the title as a `<text>` element
   with multiple `<tspan>` lines, all `text-anchor="middle"` centered at
   `x = 540`. The title band starts at a fixed `y = 620` (the lower-middle band)
   with an `78px` line height.
2. **Word wrapping.** `wrapText()` does greedy wrapping using an approximate
   average glyph width (`fontSize * 0.55`) to compute a max chars-per-line for the
   `~900px` text column, then clamps to 4 lines with an ellipsis. Deterministic:
   identical title → identical break points.
3. **Logo composite.** The static `assets/logo.png` is resized to 200×200 and
   composited with `gravity: "northeast"` plus an explicit `top/left` offset for a
   precise **~40px** margin from the top-right corner — fixed every render, so
   branding is consistent across all posts.
4. `sharp` rasterizes the SVG to PNG and overlays the logo via `.composite()`.
   `/render` returns `image/png` by default, or
   `{format,mime,data}` JSON when called with `?format=base64`.

Because every coordinate, font size, gradient stop, and margin is a constant, the
logo lands in exactly the same place and the title sits in the same band on every
card — the "brand-consistent" guarantee.

### (c) Wait-node + Slack-webhook pause/resume architecture

After rendering, **Slack Notify** posts the copy + a card preview + an
`actions` block with **Approve / Edit / Reject** buttons. Each button's `url` is
built from `{{ $execution.resumeUrl }}` with a `?decision=approve|edit|reject`
query param.

The **Wait For Decision** node runs in **`resume: "webhook"`** mode. When
execution reaches it, n8n **suspends the workflow** and exposes a unique
**resume URL** (the value behind `$execution.resumeUrl`, with the
`webhookSuffix: "decision"`). The execution stays parked — consuming no CPU —
until that URL receives an HTTP request.

When the reviewer clicks a Slack button, Slack hits the resume URL; n8n
**rehydrates the exact paused execution** and continues from the Wait node,
passing the incoming request (query/body) downstream. **Route Decision** (a
Switch) reads `query.decision` (or `body.decision`) and branches:

- **approve** → `Publish Facebook` then `Publish Instagram` (mock endpoints).
- **edit** → `Edit -> Regenerate` seeds a corrective prompt (optionally a
  reviewer `note`) and loops back to Gemini for a fresh draft + re-review.
- **reject** → `Rejected (No-op)` records the rejection and stops.

This is true human-in-the-loop: the machine pauses indefinitely and only a human
action resumes it. (For production, replace the simple button `url` links with a
Slack interactivity endpoint that POSTs the decision — and any edited text — to
`resumeUrl`; the workflow side is unchanged.)

---

## Demo script — proving logo/text consistency

Run the compositor, then render these three topics. The **BRAND** logo lands in
the identical top-right spot and the title occupies the same lower-middle band
every time — only the wrapped text changes.

```bash
curl -X POST http://localhost:49101/render -H 'Content-Type: application/json' \
  -d '{"title":"Launching Our New Eco-Friendly Packaging This Summer","body":"..."}' -o demo1.png

curl -X POST http://localhost:49101/render -H 'Content-Type: application/json' \
  -d '{"title":"5 Productivity Hacks for Remote Teams","body":"..."}' -o demo2.png

curl -X POST http://localhost:49101/render -H 'Content-Type: application/json' \
  -d '{"title":"Behind the Scenes: How We Roast Our Single-Origin Coffee","body":"..."}' -o demo3.png
```

Open `demo1.png`, `demo2.png`, `demo3.png` side by side:

1. **Eco-friendly packaging** — wraps to 3 lines.
2. **Productivity hacks** — wraps to ~2 lines (shorter title, same band start).
3. **Single-origin coffee** — longer title, wraps near the 4-line clamp.

In all three the logo position, gradient, accent rule, and title band are
pixel-identical — that is the deterministic, brand-consistent compositing the
assessment asks for.

## What you must supply

- **`GEMINI_API_KEY`** — required for the LLM node (Google AI Studio).
- **`SLACK_WEBHOOK_URL`** — required for the Slack approval message.
- **`OPENAI_API_KEY`** — optional; the default workflow uses Gemini only.

The compositor and mock-endpoints services need **no** secrets.
