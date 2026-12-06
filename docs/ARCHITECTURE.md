# Architecture — Georgian Shopping Agent MVP 0.4

## 1. Component map

```text
Browser — Georgian UI
  ├─ Chat / meal planning
  ├─ Profile / dietary preferences
  ├─ Browser geolocation or street geocoding
  ├─ Nearby stores + nearby product demo search
  ├─ Editable/cancellable draft cart
  └─ Mock wallet / checkout consent
          │ REST/JSON + CSRF
          ▼
FastAPI
  ├─ Session + CSRF boundary
  ├─ Agent Orchestrator (OpenAI Responses API + Function Calling)
  │    ├─ search_products
  │    ├─ plan_meals
  │    ├─ compare_baskets
  │    ├─ find_nearby_stores
  │    ├─ search_nearby_products
  │    └─ update_draft_cart
  ├─ Catalog / Meal Planner / Basket Optimizer
  ├─ Retailer Registry + future partner-offer connector contract
  ├─ Location service
  │    ├─ Browser GPS
  │    ├─ Nominatim street-level geocoding
  │    ├─ optional configured Overpass-compatible Places provider
  │    └─ clearly labelled synthetic branch points when no provider is enabled
  ├─ Independent Policy Engine
  ├─ Cart / Wallet service
  ├─ Checkout + AP2-inspired mandates
  └─ Mock payment + post-purchase issues
          │
          ▼
SQLite
  ├─ cart lines
  ├─ mock wallet + wallet transactions
  ├─ orders + issues
  └─ audit events

Separate stdio MCP server — catalogue, meal plan and basket tools only.
```

## 2. Data persistence

| Data | Storage | Lifecycle |
|---|---|---|
| Draft cart | SQLite, keyed by browser-session hash | Survives app restart while browser session cookie is retained |
| Mock wallet and transactions | SQLite, keyed by browser-session hash | Survives app restart while cookie is retained; fictional test credit only |
| Orders / issues / audit events | SQLite | Persistent local demo records |
| Profile, coordinates, dietary preferences, policy and chat history | Process memory | Reset on server restart; profile is not written to SQLite |
| Active Checkout and one-time in-memory token consumption | Process memory | Reset on server restart; pending Checkout must be prepared again |
| Geocoder/Places result cache | Process memory | Cache expires or resets on restart |

The MVP has no user registration, login, or multi-device identity. The browser cookie identifies a demo session, not a verified personal account.

## 3. Agent and trust boundary

The LLM receives bounded profile fields only if the user enables profile consent. It receives coarse location labels (city/district), not exact coordinates. Exact coordinates remain in backend session state and are used by location services.

Tool calling is dynamic: the model interprets the request and selects from the allowlisted tool schemas. A maximum of five tool-call turns is permitted; parallel tool calls are disabled. Tool results are passed back as untrusted data. Product names, future merchant descriptions and external map tags cannot add tools or change system policy.

`update_draft_cart` can mutate only the draft list. The model has no payment, order-completion, wallet top-up, refund or policy mutation tool. The backend validates every changed cart line against the server catalog and policy. Any cart edit invalidates previous pending/approved Checkout state.

## 4. Location and retailer discovery

### Browser geolocation

The user clicks “ჩემი ლოკაცია”. The browser prompts for Geolocation permission; HTTPS is required except for localhost. Coordinates are sent to the same-origin backend to find nearby results. No continuous/background tracking exists.

### Street geocoding

The user enters street or intersection, selects a separate consent checkbox, then submits once. Nominatim requests are serialized, cached and rate-limited; no autocomplete is used. The UI advises against entering house/apartment numbers. Results must show OpenStreetMap attribution.

### Nearby store discovery

Without a configured POI endpoint, the app returns a small synthetic demo branch dataset in Tbilisi, Batumi and Kutaisi. Every result is visibly marked DEMO and must not be taken as a real store address.

Optionally, `OVERPASS_URL` can point to an owned or paid Overpass-compatible endpoint. A separate consent flag must be set before approximate coordinates are sent to that external provider. The adapter queries OSM-mapped grocery shop features, caches results for 15 minutes and serializes calls. OSM records are not proof of current opening status, active business, stock or exact address correctness.

Shared public Overpass endpoints are not configured by default because public servers may be overloaded and their policies discourage app backends from relying on them for production traffic. Use an owned/paid endpoint or a commercial Places service for production.

### Nearby product prices

`/api/products/nearby` uses the demo branch coordinates and synthetic retailer offers. It is not yet linked to live OSM places or branch-specific retailer inventory. The UI and API identify the data as synthetic. A real implementation requires merchant-authorized live offers with retailer ID, branch ID, GTIN/SKU, price, stock timestamp and fulfillment data.

## 5. Cart and basket optimizer

Cart operations:

- `add`: insert a new canonical product or increase quantity.
- `set_quantity`: set an exact quantity; zero removes the line.
- `remove`: remove a specific product.
- `clear`: cancel the entire draft cart.

The UI provides +/- controls, line removal and clear-all confirmation. Agent and UI changes are persisted to SQLite. After a cart change, any prior Checkout consent is invalidated.

The basket optimizer minimizes:

`Σ(product offer price × quantity) + Σ(delivery fee for each distinct store)`

It returns mixed-store and single-store alternatives. The demo uses synthetic offers for four retailer IDs.

## 6. Wallet and checkout

A fresh browser session receives a fictional 100 GEL mock balance. The user can add mock credit (1–1000 GEL per top-up) with explicit confirmation. Successful Mock Checkout debits the mock wallet. It never contacts a bank or charges a card.

Checkout process:

```text
DRAFT
  → server-side catalog repricing
  → Policy Engine
  → Checkout Preview + signed cart digest
  → user approves exact items and total
  → price/cart/policy check again
  → one-time expiring approval token
  → Payment Mandate
  → Mock Sandbox wallet debit and payment simulation
  → Order record
  → Issue/refund request record (manual handling only)
```

The demo mandates use local HMAC-SHA256 integrity. They are AP2-inspired but not a complete AP2 VC/SD-JWT trust implementation.

## 7. Retailer connector architecture

The retailer registry is a discovery/onboarding list, not a live product marketplace. A future `RetailerAdapter` should return normalized `PartnerOffer` records:

- retailer ID and branch ID;
- canonical product ID, merchant SKU/GTIN, name, unit/pack size;
- price, currency, availability/stock, and source timestamp;
- fulfillment and delivery fee/threshold;
- provenance and merchant source reference.

The offer resolver must reject untrusted HTML/instructions and keep source freshness. No Georgian retailer live feed is connected in this MVP.

## 8. Protocol status

- **OpenAI Responses API Function Calling:** active in web agent.
- **MCP:** separate stdio server; web agent does not yet use an MCP Client transport.
- **AP2:** local mandate/approval-inspired model only.
- **ACP / UCP:** future connector/session adapter directions, not active wire protocol integrations.

See `../README.md` for setup, full real-vs-mock status and API endpoints.


### Selected-cart quote and partial checkout (0.8.1)

The browser lets a customer select individual cart lines or select all. Selection is not trusted for price calculation: the UI posts only the selected SKU IDs and quantities to `POST /api/cart/quote`. The backend re-runs `optimize_basket` against the server-side demo catalogue and includes delivery fees only for the stores used by that selected subset. The quote endpoint is read-only and does not create a checkout mandate.

When the customer starts checkout, the selected lines are submitted again to `/api/checkout/preview`, which recomputes prices and applies the independent policy engine. After confirmed Mock payment success, the backend removes only the purchased canonical product IDs from the persistent draft cart. Items that were not selected remain. If payment is pending/unknown or fails, the cart is not pruned.

The catalogue has client-side search, category filters, sort order, per-product store-offer comparison, and a browser-local wishlist/save-for-later list. Wishlist state is stored in `localStorage` and is not an authenticated cloud account feature.


### Retailer preferences per cart line (0.8.1)

Each cart line may optionally carry `store_id`. The basket optimizer respects a pinned retailer only when the product is actually present in that retailer's offer map. `/api/cart/quote` receives the selected subset including any store preferences; the returned total includes delivery fees only for stores needed by that subset.
