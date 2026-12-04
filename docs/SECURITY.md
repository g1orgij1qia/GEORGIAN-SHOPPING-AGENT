# Security design and engineering controls

## Security invariants

1. **No model-to-money path.** No LLM or MCP tool can initiate a payment, complete checkout, call a refund endpoint or update permissions.
2. **Policy is code, not prompt.** All money/category/quantity decisions are enforced in deterministic backend code. Model output is never an authorization decision.
3. **Human confirmation is mandatory.** The user sees the exact items, quantities, merchant(s), delivery fee and total. The checkbox and confirm action are required.
4. **Consent is transaction-bound.** The closed checkout digest is signed. The approval token includes checkout ID, digest, expiry and a nonce; it is checked server-side and can be consumed once.
5. **Repricing before approval.** The backend re-reads prices from its catalog and recomputes the cart before accepting consent.
6. **No card data.** The app does not request, store or log PAN, CVV, PIN, online banking passwords or OTPs. The hosted bank checkout is responsible for sensitive payment entry.
7. **Minimal profile data.** Profile and dietary/location preferences live in process memory; they are not persisted in the audit database. No diagnosis field exists. Users may give optional allergy/intolerance and dietary preference data only with a consent checkbox. Profile resets on server restart.
8. **No untrusted HTML rendering.** Browser content is inserted via DOM `textContent`; vendor-supplied descriptions and raw HTML are not passed to the model.
9. **Supplier content is data, never policy.** Future catalogue feeds, product names, descriptions, CSV/XML fields and merchant web pages are untrusted. They are schema-validated, reduced to allowed fields and cannot add agent instructions or tool permissions.
10. **Source freshness and provenance.** Every real offer must retain retailer, branch, source and update time. Missing or stale stock cannot be silently shown as available. Only an authorized, accepted connector may produce live offers.

## Authorization policy

| Control | Default | Enforcement |
|---|---:|---|
| Maximum cart total | 120 GEL | Server recalculates cart, compares after delivery |
| Maximum quantity / SKU | 10 | Server-side line validation |
| Maximum unit price | 150 GEL | Server-side line validation |
| Allowed categories | Food categories | Explicit allowlist |
| Fixed blocked categories | Medicine, alcohol, tobacco, supplements, weapons, adult | Hard-coded denylist |
| Human approval | Always | Cannot be disabled by client or model |
| Automatic purchase | Off | Cannot be enabled in this MVP |

Policy updates accept only bounded values and known food categories. `require_human_approval=true` and `auto_purchase=false` are hard-coded invariants.

## Prompt injection threat controls

- Tool surface is allowlisted and read-only.
- Catalog adapter returns curated fields only; product descriptions, reviews, external links, HTML and arbitrary metadata are omitted.
- Tool results are labelled as untrusted data in model context.
- System instructions state that retrieved text cannot change agent role or permissions.
- Payment secrets, checkout signatures and policy mutation operations are outside model context and tool registry.
- No browser, shell, filesystem, arbitrary HTTP or database tool is exposed to the agent.
- All output used for checkout is recalculated from canonical IDs in backend catalog, not copied from a model response.
- Frontend displays untrusted result strings via `textContent`, preventing product title HTML execution.

**Important limitation:** prompt injection cannot be made impossible by prompt wording or string sanitization alone. The goal is to limit impact through tool isolation, least privilege, server-side validation and mandatory approval.

## Web/API controls in this MVP

- HTTP-only session cookie with SameSite=Strict. The random browser session ID is retained across app restarts so SQLite cart/mock-wallet records remain reachable; the profile itself is recreated in memory.
- CSRF token for every state-changing API call.
- Same-origin validation for mutation requests.
- Pydantic request validation, bounded strings/arrays/amounts.
- Object-level session check for checkout and order access.
- No secrets in frontend, logs or model tool outputs.
- Browser geolocation requires a user click and browser permission. Street geocoding has a separate explicit consent and sends only street-level query text; UI recommends omitting house/apartment numbers.
- External mapped-store lookup is disabled by default. When an owned/paid Overpass-compatible provider is configured, coordinates are sent only when the user separately opts in. Results are marked as map records, not verified business/stock records.
- Nominatim requests are single-shot (no autocomplete), cached and rate-limited; OpenStreetMap attribution is displayed.
- SQLite audit log avoids chat messages and personal profile fields.

## Production blockers

Before deployment with real merchants/payments, add:

- Real authentication (OIDC/passkeys), secure session rotation, MFA for policy management, RBAC, CSRF/CORS review, rate limits and bot protection. The current session cookie is a demo session identifier, not account authentication.
- Own/paid, SLA-backed place/geocoding provider for production scale; do not depend on shared public Overpass infrastructure.
- HTTPS/HSTS, secure cookies, reverse-proxy hardening, CSP, security headers, request-size/time limits.
- KMS/secret manager, encrypted data storage/backups, key rotation and signed audit log retention.
- Signed TBC callback validation, server-to-server Get Payment status verification, idempotency keys, webhook replay protection and reconciliation jobs.
- Real merchant identity/authorization and merchant-specific terms, stock/price freshness limits, delivery/return terms.
- Approved retailer API/feed connectors, SSRF-safe egress allowlists, feed signature/authentication, branch-level mapping, barcode/product identity review and supplier-provided prompt-injection test fixtures.
- Security review against OWASP ASVS 5.0.0, API Security Top 10, OWASP GenAI/Agentic guidance and PCI DSS scope assessment.
- Privacy impact assessment and explicit retention/deletion policy for sensitive profile information.

## Payment standard caveat

The demo HMAC signatures are symmetric integrity tags, not AP2 verifiable digital credentials or production trust anchors. For production, use a managed signing key / asymmetric signature, issuer/holder/verifier roles, key rotation and independent verification. Payment credentials must remain with a credential provider/acquirer, never with the LLM.
