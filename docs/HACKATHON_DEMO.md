# Hackathon final presentation demo (10 minutes including Q&A)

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

## Scenario C — Product catalogue and professional cart UX (1–1.5 minutes)

1. Open the separate Shops / Catalogue view and switch between Products and Retailers tabs.
2. Search “რძე”, filter by dairy, sort by price and open “compare all stores” on a product card.
3. Add milk, bread and eggs to the cart; show the header cart count.
4. In the cart, unselect one product, select a single product, use select-all, change quantities, remove a selected line and save another line for later.
5. Start Checkout with only the selected products and show the selected subtotal + delivery calculation.
6. Explain that a cart change invalidates any previous Checkout approval. Wishlist is stored locally in the current browser only.

## Scenario D — Failure recovery, wallet and partial Checkout (2 minutes)

1. Use the selected basket total to demonstrate a low-balance failure (for example, a 100 GEL mock wallet with a basket total above 100 GEL). The Backend must block payment with HTTP 402 and no debit.
2. Add mock credit through the visible Wallet control and explain that it is test credit, not real money.
3. Rebuild Checkout and re-confirm the exact selected lines and total. The old approval cannot be reused after cart changes.
4. Execute Mock Sandbox payment and show the simulated provider status, order ID, wallet debit and order history.
5. Verify the post-payment cart: purchased selected lines are removed; unselected products remain.
6. Open an issue/Refund request and show it is recorded as a request only, not an automatic refund.

## What to emphasize

- The app has a real LLM Function Calling path when an API key is configured; without it, it uses a limited deterministic fallback.
- User can edit/cancel a persistent draft cart, manage a mock wallet, and find nearby stores through location consent.
- LLM is not the policy engine and has no money-moving tool.
- Real Georgian merchant feeds, verified branch coordinates and bank Sandbox credentials remain integration dependencies; no live coverage should be claimed.


## Cart controls in the live demo (0.8.1)

Show individual selection, select-all, quantity controls, line removal, bulk deletion, save-for-later, and a per-line preferred-store selector. The selected-cart quote uses the selected retailer offers and delivery fee only. Demonstrate partial checkout: only selected items are charged/removed; unselected cart items remain. All displayed prices remain synthetic demo values.


## Recommended final sequence (8 minutes demo + 2 minutes Q&A)

1. **Problem / solution (1:15):** explain shopping fragmentation and the Georgian market context.
2. **User request (0:45):** ask for a Georgian supra for 6 guests within 120 GEL; show profile, dietary settings and location.
3. **AI decision (1:00):** show dishes, servings and the 16-line ingredient list; explain the fallback is available if the live LLM call fails.
4. **Catalogue and retailer offers (0:50):** search a product, compare offer rows and add from a chosen retailer. Clearly mark all prices as synthetic.
5. **Editable cart (1:00):** add the generated basket, select/deselect lines, adjust quantity, remove an item, save-for-later, and lock a product to a specific retailer.
6. **Quote and approval (0:50):** show selected-only quote including delivery, Checkout preview, cart hash and explicit approval.
7. **Failure recovery (0:50):** start with 100 GEL mock wallet against the 114.10 GEL selected cart; show HTTP 402 and no debit; top up 25 GEL.
8. **Sandbox status (0:40):** re-confirm the checkout, execute Mock payment, show `payment_simulated`, order ID, wallet debit and remaining unselected cart line.
9. **Technology and safety (0:50):** Python/FastAPI, OpenAI Responses API/Function Calling, MCP server, SQLite, independent policy engine, AP2-inspired mandate; distinguish mock from live integrations.
10. **Q&A (2:00).**

This sequence was verified against the deterministic local planner with synthetic catalogue data: 6 guests, 16 ingredient lines, selected basket 114.10 GEL including delivery, initial 100 GEL wallet blocked with HTTP 402, 25 GEL top-up, successful Mock Sandbox payment, and unselected `oats` line retained in cart. Do not present these synthetic prices or the Mock payment as live retail/bank transactions.

The result artifact's **კალათაში დამატება** button transfers generated ingredients to the editable cart, where the user may select lines and edit quantities/store preferences before checkout.
