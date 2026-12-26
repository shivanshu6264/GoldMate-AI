# GoldMate · Digital gold simulation

A local FastAPI assessment project for Simplify Money. Ask a question, inspect a time-limited quote, confirm a simulated purchase or schedule a recurring purchase. All entries are fictional. No external payment, identity check, broker or bank is connected.

## Start on a laptop

Use Python 3.12 with pip and venv, or Docker Compose. The first installation needs a network connection. No Gemini key, account, real name or payment details are needed.

**Windows** — extract the archive, open a terminal in the folder containing this file and run:

    py -3.12 run.py

**Linux / macOS** — run:

    python3.12 run.py

**Docker** — run:

    docker compose up --build

Open http://127.0.0.1:8000/docs to try the API. Native data lives under data/ in the project. The container uses a named volume. Ctrl+C stops the server. Use a different demo user to start a new example. Do not expose this server to the internet.

## Verify in another terminal

Use the same project directory. Each verification run creates a separate temporary SQLite database and a synthetic clock. It never moves the running server's clock. Do not use python -O because verify.py relies on assertions.

    py -3.12 run.py verify

On Linux/macOS use python3.12 run.py verify. In Docker run these commands:

    docker compose exec api python verify.py
    docker compose exec api python -m unittest discover -v

With dependencies already installed, the two Python commands above work directly. For a manual setup run python -m pip install -r requirements.txt followed by python -m uvicorn goldmate.api:create_app --factory.

The expected demo ends with **1 purchase + 3 instalments | 4 ledger rows**. The test suite covers all brief messages, month ends, duplicate requests, concurrent writers, an unavailable feed and mocked Gemini responses.

## Walk through the API

Use the same X-User value throughout, e.g. demo-02. It is a local selector, not authentication. Each POST needs an Idempotency-Key. Reuse that key only when retrying the same operation. Supply monetary amounts as decimal strings to preserve precision.

| Method and route | Request body or instruction | Result |
|---|---|---|
| GET /health, GET /price | No headers needed | Service and simulated feed |
| POST /chat | {"message":"Should I buy gold or put it in an FD?"} | Educational reply |
| POST /chat | {"message":"1000 ka gold le lo mere liye"} | Purchase preview |
| POST /quotes | {"amount":"10.00"} | Direct purchase preview |
| POST /confirm/{offer_id} | Copy the preview ID into the path, use a fresh key, no body | Receipt or active plan |
| POST /plans | {"amount":"500","frequency":"monthly","day":31} | SIP preview, also needs confirmation |
| GET /plans | X-User only | Plans and their next dates |
| POST /plans/{plan_id}/pause | Use the plan ID, fresh key, no body | Pause |
| POST /plans/{plan_id}/resume | Same convention | Skip past paused dates |
| POST /plans/{plan_id}/cancel | Same convention | Terminal cancellation |
| GET /ledger | X-User only | One row per simulated transaction |
| GET /events | X-User only | Ordered local audit log for that user |

Example from a shell with curl:

    curl -s http://127.0.0.1:8000/chat -H 'Content-Type: application/json' -H 'X-User: demo-02' -H 'Idempotency-Key: quote-01' -d '{"message":"Buy gold worth 333.33 rupees"}'
    curl -s -X POST http://127.0.0.1:8000/confirm/REPLACE_WITH_OFFER_ID -H 'X-User: demo-02' -H 'Idempotency-Key: confirm-01'
    curl -s http://127.0.0.1:8000/events -H 'X-User: demo-02'

The first response shows a simulated price and quantity. The second accepts only the stored offer. Replaying it returns the same receipt. Request a new quote with a new key after five minutes. Unknown order IDs return 404, key conflicts and expired previews 409, invalid amounts 422, an unavailable rate 503.

## Behaviour and configuration

- A purchase preview is never an instruction to move money. Asking for a price, mentioning a budget or sending an adversarial prompt cannot confirm anything. A pause or cancellation chat request explains the exact endpoint. The caller explicitly selects a plan.
- Only INR budgets are supported. Demo limits are ₹10 per buy, ₹100 per SIP instalment and ₹100,000 maximum. The sample buy price is ₹12,734.41/g before 3% GST. These are simulator choices derived from the supplied interface, not a current price or a statement of provider policy.
- The SIP scheduler starts with Uvicorn and polls every 30 seconds. Daily, weekly and monthly plans use India time. Supply start as YYYY-MM-DD, default today. Monthly day is optional. Each due date is priced at execution time. A confirmed plan due today can wait one polling interval.
- To simulate an outage, set PRICE_FILE before starting the native service. Point it to a plain-text file with one pre-tax INR/g value, e.g. 12734.41. Remove or corrupt that file to defer new pricing, then restore it. The worker catches up in batches of at most 31 dates per plan per pass. Already locked one-time quotes remain valid until expiry.
- Optional Gemini classification requires GEMINI_API_KEY and GEMINI_MODEL in the process environment. Set both to use a model available to your account with generateContent support. Without them the same demo uses deterministic routing. When enabled, text of questions routed to the classifier is sent to Google. Only six labels are accepted. Transaction logic remains local. Never put personal data or keys in example messages.
- Trace a user with GET /events. Match the message summary to the preview by request key, then the offer ID to its receipt or plan. Each instalment includes the plan, due date, rate and amount. A retry links to the original key. The event log records intent and normalised parameters in place of verbatim chat. HTTP validation failures before the route are outside this application log.

Read [decisions](docs/decisions.md), [AI disclosure](docs/ai-disclosure.md) and [limitations](docs/unfinished.md) before presenting this project.
