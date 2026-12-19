# One-Sentence Homepage v3 — Nebius Token Factory

Type your name and profession, get a clean, shareable .cv-style personal
homepage in seconds — no signup, no design skills.

v3 adds a core AI feature: the "AI 生成一句" button calls
[Nebius Token Factory](https://tokenfactory.nebius.com/) (OpenAI-compatible
API) through a small server-side proxy and writes the one-liner live from
your name, profession, city and skills. The page shows a live badge with the
model name, latency and token usage for every generation. If the AI is
unavailable, it falls back to a local line bank so the page always works.

## Run

```bash
NEBIUS_API_KEY=<your key> python app.py
# open http://127.0.0.1:8000
```

- `NEBIUS_API_KEY` (required for AI generation): create one in the Token
  Factory console under API keys. It is read from the environment only and
  never committed to this repo.
- `NEBIUS_MODEL` (optional): defaults to
  `meta-llama/Meta-Llama-3.1-8B-Instruct-fast`.
- `PORT` (optional): defaults to 8000.

Zero dependencies: Python standard library only (`index.html` + `app.py`).
The `/api/generate` endpoint is rate-limited per IP and caps output tokens
to keep usage predictable.

Live demo: https://y0b4kmck-flask-one-sentence-homepag.apps-5.websson.cloud/

Built for the Merry Shipmas Open build challenge, Nebius Power-Up.
