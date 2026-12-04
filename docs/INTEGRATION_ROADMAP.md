# Integration roadmap — nationwide Georgian retail coverage

## Product objective

Build a unified offer index for Georgian food retail, not a fixed list of four supermarket demo records. Target coverage includes national and regional chains, franchise branches, independent neighbourhood shops, markets, bakeries, butchers, fishmongers, produce/dairy shops and online sellers.

"All stores" is a long-term coverage target. There is no single verified public feed that can guarantee the existence, current operating status, branches, prices and stock of every shop in Georgia. The application must display coverage and freshness honestly and must not claim complete national coverage until independently verified.

## Source acquisition strategy

Priority order:

1. Official, documented retailer API with credentials/permission.
2. Retailer-provided CSV/XML/JSON feed, SFTP or scheduled spreadsheet.
3. Approved and terms-compliant website extraction.
4. Merchant portal/manual upload for small retailers.
5. Public market directories only as discovery leads, not proof of catalogue access or retailer partnership.

Do not scrape private APIs, bypass login/CAPTCHA, evade access controls or reuse a third-party comparison platform's database without authorization.

## Connector contract

Each retailer adapter should implement the same logical methods:

- `health()` — connection and last successful sync.
- `fetch_branches()` — official branch IDs, addresses, coordinates and service zones.
- `fetch_catalog(cursor)` — products, barcode, SKU, brand, pack size and category.
- `fetch_offers(branch_id, cursor)` — regular/promotional price, currency, availability, minimum order and effective dates.
- `submit_order()` — only when a retailer-specific order API, contract and payment/merchant-of-record model exist; never assumed from catalogue access.
- `cancel_order()` / `get_order_status()` — only where the retailer supports them.

Normalized offer schema is defined in `app/retailers.py`. The connector registry and offer database are separate from LLM orchestration.

## National retailer registry

`data/retailers.json` is a seed list of prospects identified from public price-directory pages and official business websites. It contains a verified-as-of date, contact/public API notes and integration status. It is intentionally not labelled a complete list. Registry states:

- `directory_lead` / `discovered_contact_to_approach`: found, not contacted/connected.
- `api_docs_public_access_unconfirmed`: documentation exists, but access and terms must be confirmed.
- `partner_api_key_required`: published API requires a partner key.
- `partner_approved`: written permission/credentials verified.
- `connected`: recurring authorized sync has passed acceptance checks.
- `paused`: connector disabled due to terms, quality, outage or partner request.

Only `connected` sources may supply production offer comparisons. Demo fixtures are labelled `synthetic_demo` and excluded from production freshness metrics.

## First onboarding targets

The public sources checked on 2026-12-03 show a range of possible approaches:

- SPAR Georgia publishes a Grocery API documentation portal. Obtain/confirm authorization and API access before querying live data.
- Agrohub publishes an online shop, branch details and a public contact channel; a grocery catalogue/price/stock API or partner feed has not yet been verified.
- Nikora, Goodwill, Fresco and Europroduct publish official contact channels. Request catalogue, branch, price and stock feeds from their e-commerce/IT/commercial teams.
- Carrefour and smaller chains/specialty stores remain discovery leads until their legal operator and official contact/data channel are verified.

Detailed public contact references are maintained in `docs/RETAILER_ONBOARDING.md` and the JSON registry.

## Data model and quality requirements

Offer identity:

- `retailer_id`, `branch_id`, `external_product_id`, barcode/GTIN;
- product name, brand, pack size, unit/variant, category;
- current price in GEL, promotional price and validity window;
- stock status (`in_stock`, `low_stock`, `out_of_stock`, `unknown`);
- `updated_at`, `source_kind`, source reference and sync run ID.

Rules:

- Match by barcode first; never merge distinct pack sizes/variants.
- Use fuzzy/LLM matching only to suggest candidates; ambiguous records require review.
- Keep branch-specific prices and stock separate.
- Show "last updated" and retailer source for every offer.
- Downgrade stale data; do not present stale price/stock as guaranteed.
- Compare delivered basket total = item totals + each distinct store's delivery/minimum-order fees. Also calculate pickup/single-store alternatives when relevant.

## Branch discovery

Use official retailer branch lists/feeds or authorized geodata. Normalize city, region, address, branch identifiers and coordinates. A chain's national footprint must not be inferred from a single online delivery zone. Ask the user for city/district; request precise address only at fulfilment/checkout when necessary and with consent.

## Integration contact workflow

Track `discovered → contact_pending → contacted → technical_review → partner_approved → connected` with owner, last contact date, next follow-up, approved data scope, agreement reference and credentials secret reference. Public business contact channels are not necessarily technical contacts; ask to be routed to e-commerce, IT integration or commercial partnerships. Never store API secrets in the registry.

## Two-day hackathon scope

Deliver realistically:

- Directory API + seed prospect registry.
- Normalized offer schema and feed-row validation.
- At least one connected authorized feed/API only if a partner grants credentials during the event.
- Otherwise demonstrate the full flow with clearly labelled synthetic fixtures and a mock CSV feed.
- Coverage dashboard should show connected retailers, known contacts, last sync and stale/unknown coverage.

Do not promise production-wide "all stores" coverage during a two-day hackathon.

## Later stages

1. **Stage A:** 5–10 major chains and online grocers with formal data agreements.
2. **Stage B:** regional and category-specific shops; self-service merchant portal.
3. **Stage C:** long-tail independent retailers through lightweight CSV/mobile portal and distributor/market associations.
4. **Stage D:** order placement and fulfilment integrations, one retailer at a time, after payment, returns, substitution and merchant-of-record responsibilities are agreed.

## Payment and order integration

Catalogue/price access does not grant authority to order. For each retailer, agree who is Merchant of Record, who fulfils, who handles substitutions, cancellations, chargebacks and refunds. Georgian bank/payment adapters remain separate from retailer catalogue adapters. No live purchase is enabled by a product feed alone.
