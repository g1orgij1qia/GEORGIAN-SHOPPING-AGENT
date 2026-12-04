# Hackathon judging demo (7–9 minutes)

## Scenario 0 — Georgian retailer fragmentation (1 minute)

1. Show the National Retailer Registry and search/filter controls.
2. Explain that it is an onboarding directory, not proof of live product feeds.
3. Point out that live integrations remain zero until stores authorize a feed/API and a successful sync occurs.

## Scenario A — Location and nearby discovery (1–2 minutes)

1. In Profile, click “ჩემი ლოკაცია” and allow the browser location permission, or type a street/intersection and explicitly consent to one-time geocoding.
2. Click “ახლომდებარე მაღაზიების მოძებნა”. In default settings, show synthetic DEMO branch pins and clearly explain they are not verified addresses.
3. Optionally show configured OSM Places provider if an owned/paid Overpass endpoint has been set in `.env` and the user has opted in. Explain OSM map records do not prove opening hours or stock.
4. Search nearby demo prices for “რძე” or “პური”. Point out that these are synthetic offers and are not attached to verified live stock at OSM shops.

## Scenario B — Smart meal planning and comparison (2 minutes)

1. Set household to 3, weekly budget to 150 GEL, vegetarian diet, and “სოკო” in avoid list. Enable AI profile consent.
2. Ask: “შემიდგინე 5-დღიანი ეკონომიური მენიუ 3 ადამიანისთვის; მინდა ქართული და მარტივად მოსამზადებელი კერძები.”
3. Show the model's tool choice, meal plan, ingredient list, mixed-store basket and single-store alternative.
4. Explain that total includes delivery fees and that the source is synthetic demo catalogue data.

## Scenario C — Edit and cancel the basket (1 minute)

1. Ask the agent: “კალათაში დაამატე 2 პური და 1 ლიტრი რძე”.
2. Show the draft cart update and the UI quantity controls.
3. Change a quantity manually, remove one product, then clear the draft cart with confirmation.
4. Explain that every cart change invalidates any previous Checkout approval.

## Scenario D — Mock wallet, policy and approval (2 minutes)

1. Show the fictional 100 GEL starting balance and add 25 GEL of mock credit.
2. Set maximum basket to 50 GEL and try to prepare a larger basket; Backend Policy blocks it.
3. Prepare a Checkout preview and show exact lines, delivery fee, total and available mock balance.
4. Approve and execute the Mock Sandbox payment; show the simulated debit and transaction history.
5. Open an issue/Refund request and show it is recorded as a request only, not an automatic refund.

## What to emphasize

- The app has a real LLM Function Calling path when an API key is configured; without it, it uses a limited deterministic fallback.
- User can edit/cancel a persistent draft cart, manage a mock wallet, and find nearby stores through location consent.
- LLM is not the policy engine and has no money-moving tool.
- Real Georgian merchant feeds, verified branch coordinates and bank Sandbox credentials remain integration dependencies; no live coverage should be claimed.
