# Slide Q&A server

The web slides have an **Ask a question** panel (button, or the Q or ? key; it works in full screen too). It sends the student's question, with the current slide's own content, to a Q&A server and shows the answer. This folder has a small reference server that implements the protocol. It needs only Python 3 (standard library).

## Protocol

The C++ course's slide viewer uses the same protocol, so one server can answer both courses.

```
POST {server_url}/ask
Content-Type: application/json

{"course": "CS 4550 Database Management Systems",
 "deck": "lecture-17-etl",
 "slide_number": 21,
 "slide_title": "Data quality checks",
 "slide_text": "Check the data before anyone uses it ...",
 "question": "Why stop the run when a check fails?"}

200 {"answer": "markdown text"}
4xx or 5xx {"error": "a message a student can read"}
```

The viewer sends nothing else: no name, no account, no cookies (`credentials: 'omit'`) and no referrer. `GET /health` returns `{"ok": true, "mode": "stub"}`.

## Run it

```bash
python3 server/qa_server.py                       # stub mode, http://127.0.0.1:8765
python3 server/qa_server.py --delay 10            # stub mode that answers after 10 seconds
```

Stub mode answers from the slide text alone, with no AI, so you can test the panel. To answer with Claude, set a key in the environment (never in a file in this repository) and choose the mode:

```bash
export ANTHROPIC_API_KEY=...                      # your own key, from the Anthropic console
QA_MODE=anthropic python3 server/qa_server.py --host 0.0.0.0 --port 8765
```

| Setting | Flag | Environment | Default |
|---|---|---|---|
| Mode | `--mode stub\|anthropic` | `QA_MODE` | `stub` |
| Model | `--model` | `QA_MODEL` | `claude-sonnet-5-6` |
| Allowed web origins (CORS) | `--origins` | `QA_ALLOWED_ORIGINS` | `https://teachingow.github.io`, `http://localhost:8000`, `http://127.0.0.1:8000`; `*` allows any |
| Questions per client address per minute | `--rate` | `QA_RATE_PER_MINUTE` | 20 |

The system prompt asks for short answers grounded in the slide, and tells the model not to write solutions to graded work. The server keeps nothing: it logs the request line only, never the question or the slide text. A question is cut at 2,000 characters and the slide text at 8,000.

## Point the slides at the server

Set `server_url` in [`content/qa.json`](../content/qa.json) and push:

```json
{"course": "CS 4550 Database Management Systems", "server_url": "https://qa.example.edu", "timeout_seconds": 60}
```

With `server_url` empty (the default), the panel says that the Q&A server is not configured. To try a server without changing the file, add `?server=` to a deck's address, for example `.../lectures/library/17_ETL/index.html?server=http://localhost:8765#21`.

The slides are served over HTTPS, so a server that students use must be HTTPS too (for example behind a campus reverse proxy); browsers block calls from an HTTPS page to plain HTTP, except (in Chrome and Firefox) to `localhost`. The server sends `Access-Control-Allow-Private-Network: true` so that Chrome lets the public slides call a server on your own machine while you test.

## Test

The panel was tested against the stub server for: an answer with markdown, the "not configured" note, a server that is down, a reply that takes 10 seconds (the panel says it is still working after 8 seconds and shows the answer when it arrives), an address that is not `http` or `https` (ignored), the rate limit (HTTP 429 after 20 questions a minute), and that typing in the box does not move the slides.
