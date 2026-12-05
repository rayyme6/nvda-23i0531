# Autonomous replay agent

## Contract and implementation
Replay is configuration-only: DATA_MODE=replay, ROLL_NO, SESSION_ID, MARKET_API_URL, MARKET_API_TOKEN. API starts a background polling worker plus a separate evidence-delivery worker. Offline never creates a central client. Requests use bearer authentication and short timeouts; 429 honors Retry-After, transient failures retain the exact durable payload, nontransient POST errors stop retrying. OPEN decisions use server dates and verify session/event/as_of against the bars response. Raw responses are archived before validation, with unique paths even when corrected. Invalid or unhashable input is rejected and abstained. Valid window replaces covered dates in historical state, preserving earlier history only. No external data or calendar arithmetic. Prediction uses the actual active, hash-verified model with cutoff <= as_of.

SQLite state per roll/session stores immutable serialized payloads, receipt, attempts, retry time, history, delayed outcomes and pending retraining. Predictions and evidence use separate outboxes. The accepted counter increments only on an ACCEPTED receipt; retry/restart uses exact serialized bytes. JSONL exports record requests, receipts and operational actions without tokens. FINISHED settles valid matured targets and stops prediction polling; the evidence worker continues up to the supplied cutoff. State names: STARTING, OFFLINE_READY, WAITING, OPEN, CLOSED, FINISHED, AUTH_ERROR, STARTUP_ERROR, MODEL_UNAVAILABLE.

## Adaptation foundation
Distribution PSI and matured Brier excess are measured on valid data only. A newly detected signal queues a durable retraining request. The worker calls tracked training under a single-writer lock, leaving polling independent. Blocked or failed attempts retry when input changes. Rejected candidates preserve the incumbent. See [monitoring](monitoring.md) for measured drift, model lifecycle and alert verification.

## Local verification
Run python -m pytest -q tests/test_agent.py. HTTPX MockTransport emulates session/bars/prediction/evidence contracts using development history; no central access. Tests cover automatic API startup, duplicates, accepted-but-timeout restart, exact bytes, malformed data and raw archive, event mismatch, 429 and deadline, authoritative correction, final outcome and evidence receipt. CI runs these tests in the image. Do not set real replay credentials during development.

## Limitations
Local fixture is not instructor's hidden server. Operational counters are reconstructed for accepted predictions on restart but other process counters reset; Prometheus handles resets. Evidence log and SQLite updates are separate durable operations; SQLite is authoritative after a crash. The lifecycle worker is single-threaded; a blocked request resumes on a new valid snapshot. Delivery cutoff is honored when supplied by server. Full monitoring, live Slack alert proof and private replay remain to be verified.
