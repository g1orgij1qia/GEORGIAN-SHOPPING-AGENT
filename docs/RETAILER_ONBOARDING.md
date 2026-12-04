# National Retailer Integration & Outreach

## Purpose

The product target is nationwide discovery and comparison across Georgian food retailers: chain stores, franchise branches, independent groceries, markets, butchers, fishmongers, bakeries, produce shops, dairy shops and online grocery sellers.

**Coverage is an objective, not a claim.** The seed registry is an initial prospect list assembled from publicly visible retailer directories and official retailer pages. It is not an official or exhaustive national register. A retailer is not considered integrated merely because its name, website, branches or public contact details appear in the registry.

## Integration channels (priority order)

1. **Official retailer API** — preferred for product IDs/barcodes, regular and promotional prices, stock, branch IDs, fulfilment options and order handoff.
2. **Retailer-provided feed** — signed/secured CSV, XML, JSON, SFTP or HTTPS feed with a documented refresh interval.
3. **Retailer-approved website connector** — only where the retailer permits automated access and the site's terms, robots policy, rate limits and authentication requirements are respected. No login bypass, private endpoint abuse or CAPTCHA bypass.
4. **Merchant portal** — small shops can upload a CSV/Excel file and maintain their product/branch/price information themselves.
5. **Manual assisted onboarding** — operator imports a merchant-provided spreadsheet and verifies the first records with the retailer.

Third-party price-comparison sites may be used as *market discovery leads* or approached for a data partnership. Their catalogue must not be scraped, copied or treated as an API unless a permitted interface and authorization are confirmed.

## Retailer contact and onboarding workflow

For each retailer, the operator should:

1. Find the legal business name and official website; distinguish the chain owner from an individual franchisee.
2. Use an official public corporate contact channel and ask to be routed to the e-commerce, IT/integration, commercial or digital partnerships team.
3. Explain the service and request written permission / a partnership agreement for catalogue, price, stock and branch data.
4. Ask which data exchange method is supported: API, CSV/XML/JSON feed, SFTP, merchant portal or scheduled spreadsheet.
5. Agree on permitted fields, update frequency, branch coverage, promotions, tax/price display, delivery/pickup, product substitutions, data retention, attribution, rate limits and incident contacts.
6. Receive credentials through a secure channel; never ask a shop to email passwords or put keys in chat/README.
7. Run a test sync, reconcile sample GTIN/EAN barcodes and branch IDs with the merchant, and verify the displayed price/availability manually.
8. Sign off the source and move its status from `discovered` to `partner_approved` and then `connected` only after successful authenticated synchronization.
9. Monitor freshness and errors. Automatically downgrade or hide stale offers rather than presenting them as current.

The public phone numbers/emails in `data/retailers.json` are business contact details published by those organizations or their official pages. They are not necessarily technical integration contacts. This project has not contacted these organizations or received permission/credentials.

## Initial prospect list and public channels checked (2026-12-03)

| Retailer | Public contact / technical signal | What is still required |
|---|---|---|
| SPAR Georgia | Grocery API docs: <https://api.spargeorgia.com/index.html>; official contact: <https://spargeorgia.com/en/contact>; `office@spar-georgia.com`, +995 32 2434545 | Confirm API authorization, endpoints, allowed use, branch-level pricing/stock and credentials |
| Agrohub | Official contact: <https://agrohub.com.ge/contact-us/>; `info@agrohub.ge`, +995 32 2440707 | Ask for catalogue/price/stock feed and technical integration contact |
| Nikora | Official contact: <https://nikora.nikoraltd.ge/contact>; `info@nikora.ge`, +995 591 03 05 94 | Ask for catalogue/price/stock feed and integration contact |
| Goodwill | Official website: <https://www.goodwill.ge/>; `info@goodwill.ge`, +995 577 300 307 | Ask for API/feed and branch-level availability |
| Fresco | Official contact: <https://www.fresco.ge/en/contacts>; `info@fresco.ge`, +995 32 2907907 | Ask for product feed and branch/service area coverage |
| Europroduct | Official contact: <https://europroduct.ge/contact>; `info@europroduct.ge`, +995 32 2652545 | Ask for catalogue/prices/promotions/stock feed and terms |
| Carrefour Georgia | Appears in public store directories | Verify current legal operator and official partnership contact, then request data access |
| 2 Nabiji, Magniti, Ioli, Rkoni, Belmart, Naturali, Wolt Market and specialist food shops | Listed as retailer discovery leads in public price directories | Verify legal operator, current status, official contact and integration route individually |

## Standard offer record

Every offer must be source-attributed and branch-scoped. The current typed validation contract in `app/retailers.py` uses:

```json
{
  "retailer_id": "spar_georgia",
  "branch_id": "branch-identifier-from-retailer",
  "external_product_id": "retailer-sku",
  "barcode": "ean-gtin-if-available",
  "product_name": "სრული დასახელება",
  "brand": "ბრენდი",
  "pack_size": "1 ლ",
  "unit_price_gel": 4.5,
  "stock_status": "in_stock",
  "updated_at": "2026-12-03T10:00:00+04:00",
  "source_kind": "official_api",
  "source_reference": "merchant-api or approved feed identifier"
}
```

The data pipeline should retain a source timestamp. Suggested display policy: `fresh` up to 24h, `aging` 24–72h, `stale` above 72h. Production policy should be retailer-specific and stricter for perishable/volatile products. Never convert missing stock into `in_stock`.

## Product identity and matching

- Prefer GTIN/EAN barcode as the primary cross-store key.
- If no barcode exists, match on brand + normalized product name + pack size/weight + variant.
- Keep separate package sizes and variants distinct (e.g., 500 g vs 1 kg, lactose-free vs regular).
- Use AI only to suggest uncertain matches; require deterministic checks or human review before merging.
- Preserve original retailer SKU/name for traceability.

## Branch and service-area model

A retailer chain and a physical branch are different entities. Each offer should resolve to a concrete branch or fulfilment center. Maintain:

- retailer ID, branch ID and branch name;
- address, city, region and coordinates from an authorized/trusted source;
- click-and-collect / delivery capability;
- delivery areas, minimum order and fee if supplied;
- branch-specific stock and offer validity;
- source URL and last successful sync.

Do not infer exact user location. Ask for city/district first; request a delivery address only during user-controlled checkout when required.

## Security and operational controls

- Keep partner credentials in environment secrets or a secrets manager, never in source control or model context.
- Treat product titles, descriptions, images, feeds and merchant HTML as untrusted data. Strip scripts/markup and never interpret supplier text as agent instructions.
- Use allowlisted hostnames, TLS, timeouts, response-size limits, schema validation and per-merchant rate limits.
- Isolate each retailer adapter. A single partner outage must not break the overall shopping plan.
- Record source, sync time, row count, parse errors and freshness metrics.
- Never let an agent-supplied URL decide where backend code fetches data (SSRF protection).

## Important source distinction

`epartners.agrosphere.ge` belongs to **Agrosphere**, an agricultural-input/equipment supplier, not to Agrohub supermarket. Its API documentation must not be presented as an Agrohub integration. Agrosphere can be considered a separate future supplier category only if the product scope expands to farm/agricultural supplies.

## Current MVP status

Implemented now:

- Seed retailer discovery registry (`data/retailers.json`).
- Read-only endpoints: `GET /api/retailers`, `GET /api/retailers/overview`.
- Search filters by name, city and category.
- Typed normalized partner-offer contract and feed-row validation helper.

Not implemented / not connected:

- No retailer has supplied credentials or entered a data partnership in this project.
- No live retailer price/stock sync or branch database is active.
- No automated email/phone outreach is sent by the application.
- No partner-feed ingestion endpoint or merchant portal is exposed yet.
- The shopping demo continues to use synthetic offers; the new retailer registry is an onboarding directory, not a live product catalogue.
