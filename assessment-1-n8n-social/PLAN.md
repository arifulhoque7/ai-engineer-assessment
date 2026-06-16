# Assessment 1 — AI Agent Workflow Automation (n8n + HITL)

## Goal
n8n workflow that ingests a post topic + schedule time, generates a 90–150 word LLM description, composites a brand-consistent image card (static logo top-right, dynamic title lower-middle), routes to a human for approve/reject/edit via Slack, then publishes to mock Facebook + Instagram endpoints on approval.

## Architecture
```
[Form/Webhook Trigger] -> topic + datetime
        |
        v
[Gemini LLM node] -> 90-150 word description (validated, retry loop)
        |
        v
[HTTP Request -> compositor service /render] -> PNG card (logo + title)
        |
        v
[Slack node] -> sends copy + card image, interactive Approve/Reject/Edit buttons
        |
        v
[Wait for Webhook] <- Slack interactivity callback resumes the workflow
        |
   approve / edit / reject
        |
        v
[Schedule gate] -> [HTTP -> mock /facebook/publish + /instagram/publish]
```

## Components
1. **`workflow.json`** — exported n8n workflow (lives in repo root of this folder).
2. **`compositor/`** — Node/Express service. `POST /render` takes `{title, body}`, draws a fixed 1080×1080 template with `sharp` compositing an SVG overlay over a base + the static `assets/logo.png` in the top-right; returns PNG. Guarantees pixel-perfect placement (deterministic coords, not AI image-gen).
3. **`mock-endpoints/`** — Express server exposing `POST /facebook/publish` and `POST /instagram/publish` that log + persist the payload, returning fake post IDs.
4. **`assets/logo.png`** — static brand logo.

## Must-Explain (answered in README)
- **90–150 word enforcement:** prompt sets hard bounds + self-count instruction; a Function node counts words and loops back to the LLM with a corrective prompt (regenerate, never truncate) until within range.
- **Image compositing pipeline:** sharp + SVG text layer at fixed coordinates; logo composited at `gravity: northeast` with margin; title rendered in lower-middle band. Deterministic → identical layout every run.
- **HITL pause/resume:** n8n `Wait` node in "resume on webhook" mode emits a `resumeUrl`; Slack interactive buttons POST the decision (and edited text) back to that URL, resuming execution.

## Deliverables
- [ ] `workflow.json`
- [ ] compositor service + Dockerfile
- [ ] mock publish endpoints
- [ ] README with the 3 explanations + run steps + 3-topic demo guide
