# What remains open

- **No live settlement.** All prices, payments and calendar advances in the demo are simulated. No real provider contract, bank, KYC or wallet is connected. Production settlement would need merchant-side idempotency, confirmed provider receipts and reconciliation.
- **Local trust only.** X-User is a selector for synthetic identities. No authentication or internet deployment. Production needs authenticated account ownership, access checks, retention controls and event-log access restrictions.
- **Language coverage.** This is a bounded router with read-only model classification. Free-form multi-turn context, arbitrary relative dates and complex Hindi variants are incomplete. Provide explicit dates, INR amounts and cadence for unambiguous requests. Use the structured routes for changes.
- **Operations.** A single-process poller and SQLite are appropriate for a local demonstration. Production needs a durable worker, bounded backoff, alerting and an explicit consent policy before catching up missed payments. Offline due dates settle at recovery prices in the demo.
- **Verification scope.** The Python flow and HTTP service were exercised locally. The Docker build and a live Gemini call were not tested. Optional voice, additional finance specialists and the separate anomaly-reporting bonus are out of scope.
