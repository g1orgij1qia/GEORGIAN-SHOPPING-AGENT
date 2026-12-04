let csrfToken = "";
let currentCheckout = null;
let draftItems = [];
let draftBasket = null;
let walletState = null;
let productNames = {};
let currentCoordinates = { latitude: null, longitude: null, location_source: null };
let busy = false;

const $ = (id) => document.getElementById(id);

function node(tag, className, text) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text !== undefined && text !== null) el.textContent = String(text);
  return el;
}

async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (options.body) headers["Content-Type"] = "application/json";
  if (["POST", "PUT", "PATCH", "DELETE"].includes((options.method || "GET").toUpperCase())) {
    headers["X-CSRF-Token"] = csrfToken;
  }
  let response;
  try {
    response = await fetch(path, { ...options, headers, credentials: "same-origin" });
  } catch (error) {
    const message = error?.name === "AbortError"
      ? "მოთხოვნის დრო ამოიწურა. სცადე ხელახლა."
      : "Backend-თან კავშირი ვერ დამყარდა. გადაამოწმე, გაშვებულია თუ არა FastAPI სერვერი და გვერდი იმავე localhost მისამართიდან გახსენი.";
    throw new Error(message);
  }
  let payload = {};
  try { payload = await response.json(); } catch (_) { payload = {}; }
  if (!response.ok) {
    let message = payload.detail || payload.message || `HTTP ${response.status}`;
    if (typeof message === "object") message = [message.message, ...(message.violations || [])].filter(Boolean).join(" — ");
    if (response.status === 502 && typeof message === "string") message += " თუ ეს AI მოთხოვნისას მოხდა, შეამოწმე OPENAI_API_KEY, OPENAI_MODEL და API ანგარიშის წვდომა.";
    throw new Error(String(message));
  }
  return payload;
}

let toastTimer;
function toast(message, isError = false) {
  const el = $("toast");
  el.textContent = message;
  el.classList.toggle("error", isError);
  el.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), 3600);
}

function setBusy(value) {
  busy = value;
  document.querySelectorAll("button").forEach((button) => {
    if (button.dataset.alwaysEnabled === "1") return;
    button.disabled = value;
  });
  $("agentMode").textContent = value ? "მუშაობს…" : "აგენტის მზადყოფნა";
}

function addMessage(role, text) {
  const row = node("div", `message ${role}`);
  const avatar = node("div", "avatar", role === "assistant" ? "G" : "შ" );
  const bubble = node("div", "bubble", text);
  row.append(avatar, bubble);
  $("chatLog").append(row);
  $("chatLog").scrollTop = $("chatLog").scrollHeight;
}

function renderSearch(results) {
  const wrap = node("div", "artifact");
  const head = node("div", "artifact-head");
  head.append(node("strong", "", "მოძიებული პროდუქტები"), node("span", "demo-tag", "DEMO ფასები"));
  wrap.append(head);
  if (!Array.isArray(results) || !results.length) {
    wrap.append(node("div", "empty-state compact", "შესაბამისი პროდუქტი ვერ მოიძებნა."));
    return wrap;
  }
  const grid = node("div", "product-grid");
  results.forEach((product) => {
    const card = node("div", "product-card");
    card.append(node("b", "", product.name));
    card.append(node("small", "", `${product.unit} · ${product.category}`));
    card.append(node("div", "product-price", `${Number(product.lowest_price_gel).toFixed(2)} ₾-დან`));
    card.append(node("small", "", `ყველაზე იაფი: ${product.lowest_store}`));
    const button = node("button", "", "კალათაში დამატება +");
    button.addEventListener("click", () => addToCart(product.canonical_id, 1, product.name));
    card.append(button);
    grid.append(card);
  });
  wrap.append(grid);
  return wrap;
}

function renderBasket(basket, title = "ოპტიმიზებული კალათა") {
  const wrap = node("div", "artifact");
  const head = node("div", "artifact-head");
  head.append(node("strong", "", title), node("span", "demo-tag", "მიწოდება ჩათვლილია"));
  wrap.append(head);
  const table = node("table", "basket-table");
  const thead = node("thead");
  const trh = node("tr");
  ["პროდუქტი", "მაღაზია", "რაოდ.", "ჯამი"].forEach((text) => trh.append(node("th", "", text)));
  thead.append(trh);
  const tbody = node("tbody");
  (basket.items || []).forEach((item) => {
    const tr = node("tr");
    tr.append(node("td", "", `${item.name} · ${item.unit}`));
    tr.append(node("td", "", item.store || item.store_id));
    tr.append(node("td", "", item.quantity));
    tr.append(node("td", "", `${Number(item.line_total_gel).toFixed(2)} ₾`));
    tbody.append(tr);
  });
  table.append(thead, tbody);
  wrap.append(table);
  const summary = node("div", "basket-summary");
  const subtotal = node("div"); subtotal.append(node("span", "", "პროდუქტები"), node("b", "", `${Number(basket.subtotal_gel || 0).toFixed(2)} ₾`));
  const delivery = node("div"); delivery.append(node("span", "", "მიწოდება"), node("b", "", `${Number(basket.delivery_fee_gel || 0).toFixed(2)} ₾`));
  const total = node("div"); total.append(node("span", "", "სულ"), node("b", "basket-total", `${Number(basket.total_gel || 0).toFixed(2)} ₾`));
  summary.append(subtotal, delivery, total);
  wrap.append(summary);
  const storeNames = (basket.stores || []).map((s) => s.name || s.store).join(", ");
  if (storeNames) wrap.append(node("div", "microcopy", `მაღაზიები: ${storeNames}`));
  if (basket.single_store_options?.length) {
    const alt = basket.single_store_options[0];
    wrap.append(node("div", "microcopy", `ერთ მაღაზიაში შეძენის იაფი ალტერნატივა: ${alt.store} — ${Number(alt.total_gel).toFixed(2)} ₾ მიწოდების ჩათვლით.`));
  }
  const action = node("div", "basket-action");
  const button = node("button", "primary-btn", "ამ კალათის Checkout →");
  button.addEventListener("click", () => startCheckout(basket.items));
  action.append(button); wrap.append(action);
  return wrap;
}

function renderMealPlan(data) {
  const wrap = node("div", "artifact");
  const head = node("div", "artifact-head");
  head.append(node("strong", "", data.occasion && data.occasion !== "ყოველდღიური კვება" ? `მენიუ: ${data.occasion}` : "კვების გეგმა"), node("span", "demo-tag", "საორიენტაციო გეგმა"));
  wrap.append(head);
  if (data.error) {
    wrap.append(node("div", "warning-note", data.error));
    return wrap;
  }
  if (data.guest_count) {
    const guestLine = node("div", "microcopy", `${data.guest_count} სტუმარზე გათვლილი მენიუ · საორიენტაციო პორციები`);
    wrap.append(guestLine);
  }
  (data.days || []).forEach((day) => {
    const block = node("div", "day-block");
    block.append(node("div", "day-title", day.day === 1 && data.occasion && data.occasion !== "ყოველდღიური კვება" ? "სუფრის მენიუ" : `დღე ${day.day}`));
    if ((day.meals || []).some((meal) => meal.description || meal.servings)) {
      const dishes = node("div", "supra-dish-list");
      (day.meals || []).forEach((meal) => {
        const dish = node("div", "supra-dish-card");
        const title = node("div", "supra-dish-title");
        title.append(node("strong", "", meal.name), node("span", "", meal.servings || ""));
        dish.append(title);
        if (meal.description) dish.append(node("p", "", meal.description));
        dishes.append(dish);
      });
      block.append(dishes);
    } else {
      const pills = node("div", "meal-pills");
      (day.meals || []).forEach((meal) => pills.append(node("span", "meal-pill", `${meal.name}${meal.kcal_per_serving ? ` · ~${meal.kcal_per_serving} კკალ` : ""}`)));
      block.append(pills);
    }
    wrap.append(block);
  });
  if (data.budget_note) wrap.append(node("div", data.within_budget === false ? "warning-note" : "success-note", data.budget_note));
  if (data.note) wrap.append(node("div", "microcopy", data.note));
  if (data.estimated_daily_kcal_per_person) {
    wrap.append(node("div", "microcopy", `დღიური შეფასება: ~${data.estimated_daily_kcal_per_person} კკალ / ადამიანი. კალორიები მიახლოებითია და სამედიცინო რეკომენდაცია არ არის.`));
  }
  if (data.basket && data.basket.items?.length) wrap.append(renderBasket(data.basket, "მენიუსთვის საჭირო პროდუქტები"));
  return wrap;
}

function renderArtifacts(artifacts) {
  const target = $("artifacts");
  target.replaceChildren();
  if (!artifacts || !artifacts.length) {
    target.append(node("div", "empty-state compact", "ამ პასუხში პროდუქტის/კალათის ობიექტი არ დაბრუნებულა."));
    $("resultCount").textContent = "1 პასუხი";
    return;
  }
  let count = 0;
  artifacts.forEach((artifact) => {
    if (artifact.type === "product_search") target.append(renderSearch(artifact.data || []));
    else if (artifact.type === "meal_plan") target.append(renderMealPlan(artifact.data || {}));
    else if (artifact.type === "basket_comparison") target.append(renderBasket(artifact.data || {}));
    else if (artifact.type === "nearby_stores") target.append(renderNearbyStores(artifact.data || [], "აგენტის მიერ მოძიებული ახლომდებარე ლოკაციები"));
    else if (artifact.type === "nearby_product_search") target.append(renderNearbyProductSearch(artifact.data || []));
    else if (artifact.type === "cart") { draftItems = Array.isArray(artifact.data) ? artifact.data : []; renderDraftBasket(); }
    count++;
  });
  $("resultCount").textContent = `${count} შედეგი`;
}

function renderDraftBasket() {
  const target = $("cartContent");
  if (!target) return;
  target.replaceChildren();
  $("cartCount").textContent = `${draftItems.length} პროდუქტი`;
  if (!draftItems.length) {
    draftBasket = null;
    target.append(node("div", "empty-state compact", "კალათა ცარიელია. დაამატე პროდუქტები ან სთხოვე აგენტს მისი შედგენა."));
    return;
  }
  const list = node("div", "cart-editor-list");
  draftItems.forEach((item) => {
    const row = node("div", "cart-editor-row");
    const info = node("div", "cart-editor-info");
    info.append(node("strong", "", item.name || productNames[item.canonical_id] || item.canonical_id));
    info.append(node("small", "", item.store_id ? `სასურველი მაღაზია: ${item.store_id}` : "მაღაზია შეირჩევა ოპტიმიზაციისას"));
    const controls = node("div", "cart-qty-controls");
    const minus = node("button", "mini-btn", "−");
    minus.addEventListener("click", () => changeCartQuantity(item.canonical_id, -1));
    const qty = node("b", "", item.quantity);
    const plus = node("button", "mini-btn", "+");
    plus.addEventListener("click", () => changeCartQuantity(item.canonical_id, 1));
    const remove = node("button", "remove-btn", "წაშლა");
    remove.addEventListener("click", () => removeFromCart(item.canonical_id));
    controls.append(minus, qty, plus, remove);
    row.append(info, controls); list.append(row);
  });
  target.append(list);
  if (draftBasket) {
    const summary = node("div", "wallet-checkout-note");
    summary.textContent = `სატესტო შეფასება: პროდუქტები ${Number(draftBasket.subtotal_gel || 0).toFixed(2)} ₾ · მიწოდება ${Number(draftBasket.delivery_fee_gel || 0).toFixed(2)} ₾ · ჯამი ${Number(draftBasket.total_gel || 0).toFixed(2)} ₾. საბოლოო ფასი Checkout-ზე ხელახლა მოწმდება.`;
    target.append(summary);
  }
  const actions = node("div", "cart-editor-actions");
  const checkout = node("button", "primary-btn", "კალათის ოპტიმიზაცია და Checkout →");
  checkout.addEventListener("click", () => startCheckout(draftItems));
  const clear = node("button", "danger-btn", "კალათის გაუქმება");
  clear.addEventListener("click", clearDraftCart);
  actions.append(checkout, clear); target.append(actions);
  target.append(node("div", "microcopy", "კალათის ცვლილება აუქმებს მანამდე მომზადებულ, მაგრამ ჯერ გადაუხდელ Checkout-ის თანხმობას."));
}

async function saveCart() {
  try {
    const result = await api("/api/cart", { method: "PUT", body: JSON.stringify({ items: draftItems.map((item) => ({ canonical_id: item.canonical_id, quantity: Number(item.quantity), ...(item.store_id ? { store_id: item.store_id } : {}) })) }) });
    draftItems = result.items || [];
    draftBasket = result.basket || null;
    renderDraftBasket();
    if (currentCheckout && ["pending_user_approval", "approved_by_user"].includes(currentCheckout.status)) {
      currentCheckout = null;
      renderCheckoutEmpty("კალათა შეიცვალა — საჭიროა ახალი Checkout-ის მომზადება.");
    }
    return result;
  } catch (error) {
    // Restore the authoritative server cart when a policy or validation check rejects the edit.
    try {
      const current = await api("/api/cart");
      draftItems = current.items || [];
      draftBasket = current.basket || null;
      renderDraftBasket();
    } catch (_) { /* Preserve the original API error for the user. */ }
    throw error;
  }
}

async function addToCart(canonicalId, quantity = 1, label = "პროდუქტი") {
  const existing = draftItems.find((x) => x.canonical_id === canonicalId);
  if (existing) existing.quantity = Math.min(30, existing.quantity + quantity);
  else draftItems.push({ canonical_id: canonicalId, quantity });
  try { await saveCart(); toast(`${label} დაემატა კალათას`); }
  catch (error) { toast(error.message, true); }
}

async function changeCartQuantity(canonicalId, delta) {
  const item = draftItems.find((x) => x.canonical_id === canonicalId);
  if (!item) return;
  item.quantity = Math.min(30, Math.max(0, item.quantity + delta));
  if (item.quantity === 0) draftItems = draftItems.filter((x) => x.canonical_id !== canonicalId);
  try { await saveCart(); }
  catch (error) { toast(error.message, true); }
}

async function removeFromCart(canonicalId) {
  draftItems = draftItems.filter((x) => x.canonical_id !== canonicalId);
  try { await saveCart(); toast("პროდუქტი წაიშალა კალათიდან."); }
  catch (error) { toast(error.message, true); }
}

async function clearDraftCart() {
  if (!window.confirm("ნამდვილად გააუქმო მთელი სატესტო კალათა?")) return;
  try {
    await api("/api/cart", { method: "DELETE" });
    draftItems = []; currentCheckout = null;
    renderDraftBasket(); renderCheckoutEmpty("კალათა გაუქმებულია.");
    toast("კალათა გაუქმებულია.");
  } catch (error) { toast(error.message, true); }
}

function renderCheckoutEmpty(message = "ჯერ შეკვეთა არ არის მომზადებული") {
  $("checkoutContent").replaceChildren(node("div", "empty-state compact", message));
}

function renderNearbyStores(stores, title = "ახლომდებარე მაღაზიები") {
  const wrap = node("div", "artifact");
  wrap.append(node("div", "artifact-head", title));
  if (!stores.length) {
    wrap.append(node("div", "empty-state compact", "მითითებულ რადიუსში მაღაზიის ჩანაწერი ვერ მოიძებნა."));
    return wrap;
  }
  stores.forEach((store) => {
    const row = node("div", "nearby-store-row");
    const details = node("div");
    details.append(node("strong", "", store.name || store.store_name || "მაღაზია"));
    const placeDetails = [store.city, store.district, store.address, store.shop_type].filter(Boolean).join(" · ");
    details.append(node("small", "", `${placeDetails ? `${placeDetails} · ` : ""}${Number(store.distance_km).toFixed(2)} კმ`));
    if (store.map_url && store.data_quality === "openstreetmap_mapped_place") {
      const link = node("a", "map-place-link", "OpenStreetMap-ში ნახვა ↗");
      link.href = store.map_url; link.target = "_blank"; link.rel = "noopener noreferrer";
      details.append(link);
    }
    row.append(details, node("span", "demo-tag", store.data_quality === "openstreetmap_mapped_place" ? "OSM რუკის ჩანაწერი" : "DEMO წერტილი"));
    wrap.append(row);
  });
  return wrap;
}

function renderNearbyProductSearch(products) {
  const wrap = node("div", "artifact");
  wrap.append(node("div", "artifact-head", "პროდუქტები ახლომდებარე სატესტო მაღაზიებში"));
  if (!products.length) { wrap.append(node("div", "empty-state compact", "ახლომდებარე დემო წერტილებში შეთავაზება ვერ მოიძებნა.")); return wrap; }
  products.forEach((product) => {
    const card = node("div", "product-card nearby-product-card");
    card.append(node("b", "", product.name));
    card.append(node("small", "", product.unit));
    (product.offers || []).forEach((offer) => card.append(node("div", "nearby-offer", `${offer.store} · ${offer.price_gel.toFixed(2)} ₾ · ${offer.distance_km} კმ`)));
    const add = node("button", "", "კალათაში დამატება +");
    add.addEventListener("click", () => addToCart(product.canonical_id, 1, product.name));
    card.append(add); wrap.append(card);
  });
  wrap.append(node("div", "warning-note", "ფასები და ფილიალების წერტილები სატესტოა."));
  return wrap;
}


async function startCheckout(items) {
  try {
    setBusy(true);
    const requestItems = items.map((item) => ({
      canonical_id: item.canonical_id,
      quantity: Number(item.quantity),
      ...(item.store_id ? { store_id: item.store_id } : {}),
    }));
    const result = await api("/api/checkout/preview", { method: "POST", body: JSON.stringify({ items: requestItems }) });
    currentCheckout = { ...result, approvalToken: null };
    renderCheckoutPreview();
    $("checkoutPanel").scrollIntoView({ behavior: "smooth", block: "start" });
    toast("კალათა მომზადებულია — გადახდამდე გადაამოწმე ყველა დეტალი.");
  } catch (error) { toast(error.message, true); }
  finally { setBusy(false); }
}

function renderCheckoutPreview() {
  const target = $("checkoutContent");
  target.replaceChildren();
  const c = currentCheckout;
  if (!c) return;
  (c.items || []).forEach((item) => {
    const row = node("div", "checkout-line");
    row.append(node("span", "", `${item.name} × ${item.quantity} · ${item.store}`));
    row.append(node("b", "", `${Number(item.line_total_gel).toFixed(2)} ₾`));
    target.append(row);
  });
  const totals = node("div", "checkout-total");
  const left = node("div"); left.append(node("div", "microcopy", `პროდუქტები ${Number(c.subtotal_gel).toFixed(2)} ₾ · მიწოდება ${Number(c.delivery_fee_gel).toFixed(2)} ₾`), node("strong", "", "საბოლოო თანხა"));
  totals.append(left, node("strong", "", `${Number(c.total_gel).toFixed(2)} ₾`));
  target.append(totals);
  const balance = Number(c.wallet?.balance_gel ?? walletState?.balance_gel ?? 0);
  target.append(node("div", "wallet-checkout-note", `სატესტო საფულის ბალანსი: ${balance.toFixed(2)} ₾ · ${balance >= Number(c.total_gel) ? "საკმარისია" : `აკლია ${(Number(c.total_gel) - balance).toFixed(2)} ₾ — შეავსე საფულე`}`));
  target.append(node("div", "mandate-meta", `Checkout Mandate: ${c.mandate?.type || "demo"} · SHA-256: ${(c.mandate?.checkout_hash || "").slice(0, 24)}… · ვადა: 5 წუთი`));
  if (!c.approvalToken) {
    const consent = node("div", "consent-box");
    const label = node("label");
    const checkbox = node("input"); checkbox.type = "checkbox"; checkbox.id = "approveCheck";
    label.append(checkbox, node("span", "", `ვეთანხმები ამ ზუსტ შეკვეთას (${Number(c.total_gel).toFixed(2)} ₾), ჩამოთვლილ პროდუქტებს, რაოდენობებსა და მაღაზიებს. მესმის, რომ შეკვეთა გადავა მხოლოდ Sandbox გადახდის ეტაპზე.`));
    consent.append(label); target.append(consent);
    const actions = node("div", "checkout-actions");
    const approve = node("button", "primary-btn", "ვადასტურებ ამ კალათას");
    approve.addEventListener("click", approveCheckout);
    actions.append(approve); target.append(actions);
    target.append(node("div", "warning-note", "მომხმარებლის თანხმობა მიბმულია კალათის hash-ზე და იწურება 5 წუთში. კალათის/ფასის ცვლილება ახალ თანხმობას მოითხოვს."));
  } else {
    target.append(node("div", "success-note", "თანხმობა მიღებულია. გადახდა ჯერ არ შესრულებულა. შემდეგი ღილაკი მხოლოდ სატესტო გადახდის პროცესს დაიწყებს."));
    const pay = node("button", "primary-btn full", "გადახდის Sandbox სიმულაცია →");
    pay.addEventListener("click", payCheckout);
    target.append(pay);
  }
}

async function approveCheckout() {
  const checked = $("approveCheck")?.checked;
  if (!checked) { toast("ჯერ მონიშნე შეკვეთის მკაფიო თანხმობა.", true); return; }
  try {
    setBusy(true);
    const result = await api("/api/checkout/approve", { method: "POST", body: JSON.stringify({ checkout_id: currentCheckout.checkout_id, confirmed: true }) });
    currentCheckout.approvalToken = result.approval_token;
    renderCheckoutPreview();
    toast("მომხმარებლის თანხმობა დადასტურდა.");
  } catch (error) { toast(error.message, true); }
  finally { setBusy(false); }
}

async function payCheckout() {
  if (!currentCheckout?.approvalToken) { toast("გადახდამდე საჭიროა თანხმობა.", true); return; }
  try {
    setBusy(true);
    const result = await api("/api/checkout/pay", { method: "POST", body: JSON.stringify({ checkout_id: currentCheckout.checkout_id, approval_token: currentCheckout.approvalToken }) });
    const box = node("div", "success-note");
    box.append(node("strong", "", `შეკვეთა: ${result.order_id}`));
    box.append(node("div", "", result.message));
    if (result.payment.checkout_url) {
      const link = node("a", "", "TBC Sandbox Checkout-ის გახსნა");
      link.href = result.payment.checkout_url; link.target = "_blank"; link.rel = "noopener noreferrer";
      box.append(link);
    }
    $("checkoutContent").replaceChildren(box);
    draftItems = [];
    await api("/api/cart", { method: "DELETE" });
    renderDraftBasket();
    await Promise.all([loadOrders(), loadWallet()]);
    toast("Sandbox პროცესი დასრულდა.");
  } catch (error) { toast(error.message, true); }
  finally { setBusy(false); }
}

async function loadOrders() {
  try {
    const orders = await api("/api/orders");
    const target = $("ordersContent"); target.replaceChildren();
    if (!orders.length) {
      target.append(node("div", "empty-state compact", "შეკვეთების ისტორია ცარიელია."));
      return;
    }
    orders.forEach((order) => {
      const card = node("div", "order-card");
      const top = node("div", "order-top");
      top.append(node("span", "order-id", order.id), node("span", "status-tag", order.status));
      card.append(top);
      const names = (order.items || []).map((x) => `${x.name} × ${x.quantity}`).join(" · ");
      card.append(node("div", "order-items", names));
      const bottom = node("div", "order-bottom");
      bottom.append(node("span", "microcopy", order.payment?.provider || "sandbox"), node("strong", "", `${Number(order.total_gel).toFixed(2)} ₾`));
      card.append(bottom);
      const form = node("div", "issue-form");
      const select = node("select");
      [["missing_item","პროდუქტი აკლია"],["wrong_item","სხვა პროდუქტი მოვიდა"],["quality","ხარისხის პრობლემა"],["delivery","მიწოდების პრობლემა"],["refund_request","Refund-ის მოთხოვნა"],["other","სხვა"]].forEach(([value,label]) => { const opt = node("option", "", label); opt.value = value; select.append(opt); });
      const note = node("input"); note.placeholder = "კომენტარი (არასავალდებულო)";
      const submit = node("button", "", "დაფიქსირება");
      submit.addEventListener("click", async () => {
        try {
          const result = await api(`/api/orders/${encodeURIComponent(order.id)}/issues`, { method: "POST", body: JSON.stringify({ issue_type: select.value, note: note.value }) });
          toast(result.message);
        } catch (error) { toast(error.message, true); }
      });
      form.append(select, note, submit); card.append(form); target.append(card);
    });
  } catch (error) { toast(error.message, true); }
}

async function loadWallet() {
  try {
    walletState = await api("/api/wallet");
    $("walletBalance").textContent = `${Number(walletState.balance_gel).toFixed(2)} ₾`;
    $("walletNotice").textContent = walletState.notice || "სატესტო საფულე";
    const target = $("walletTransactions"); target.replaceChildren();
    (walletState.transactions || []).slice(0, 4).forEach((tx) => {
      const row = node("div", "wallet-transaction");
      const isDebit = tx.type === "purchase";
      row.append(node("span", "", tx.description));
      row.append(node("b", isDebit ? "wallet-debit" : "wallet-credit", `${isDebit ? "−" : "+"}${Number(tx.amount_gel).toFixed(2)} ₾`));
      target.append(row);
    });
  } catch (error) { toast(error.message, true); }
}

async function topUpWallet() {
  const amount = Number($("topupAmount").value);
  if (!Number.isFinite(amount) || amount < 1 || amount > 1000) { toast("თანხა უნდა იყოს 1-დან 1000 ლარამდე.", true); return; }
  if (!window.confirm(`დაემატოს ${amount.toFixed(2)} ₾ სატესტო კრედიტი? რეალური ფული არ ჩამოიჭრება.`)) return;
  try {
    const result = await api("/api/wallet/topup", { method: "POST", body: JSON.stringify({ amount_gel: amount, confirmed: true }) });
    walletState = result.wallet;
    await loadWallet();
    toast(`სატესტო ბალანსი განახლდა: ${Number(walletState.balance_gel).toFixed(2)} ₾.`);
  } catch (error) { toast(error.message, true); }
}

function updateLocationStatus() {
  const status = $("locationStatus");
  if (currentCoordinates.latitude !== null && currentCoordinates.longitude !== null) {
    status.textContent = `ლოკაცია შენახულია (${currentCoordinates.location_source || "manual"}) · ${Number(currentCoordinates.latitude).toFixed(4)}, ${Number(currentCoordinates.longitude).toFixed(4)}`;
  } else status.textContent = "ლოკაცია ჯერ მითითებული არ არის. გამოიყენე გეოლოკაცია ან ქუჩის მისამართი.";
}

async function storeLocation(latitude, longitude, source) {
  currentCoordinates = { latitude, longitude, location_source: source };
  await saveProfile(false);
  updateLocationStatus();
  toast("ლოკაცია შენახულია. ახლა ახლომდებარე მაღაზიების ძიება შეგიძლია.");
}

function requestBrowserLocation() {
  if (!navigator.geolocation) { toast("ამ ბრაუზერში გეოლოკაცია მხარდაჭერილი არ არის.", true); return; }
  navigator.geolocation.getCurrentPosition(async (position) => {
    try {
      await storeLocation(position.coords.latitude, position.coords.longitude, "browser");
      await loadNearbyStores();
    } catch (error) { toast(error.message, true); }
  }, (error) => {
    const messages = { 1: "გეოლოკაციაზე წვდომა უარყოფილია.", 2: "მოწყობილობის მდებარეობა მიუწვდომელია.", 3: "გეოლოკაციის მოთხოვნის დრო ამოიწურა." };
    toast(messages[error.code] || "გეოლოკაციის მიღება ვერ მოხერხდა.", true);
  }, { enableHighAccuracy: true, timeout: 12000, maximumAge: 60000 });
}

async function geocodeStreetAddress() {
  const street = $("streetAddress").value.trim();
  if (street.length < 3) { toast("ჯერ მიუთითე ქუჩა და მისამართი.", true); return; }
  if (!$("geocodeConsent").checked) { toast("მისამართის გეოკოდირებისთვის საჭიროა OpenStreetMap-თან მონაცემის გაზიარებაზე თანხმობა.", true); return; }
  try {
    const result = await api("/api/location/geocode", { method: "POST", body: JSON.stringify({ city: $("location").value, district: $("district").value, street_address: street, consent_to_send: true }) });
    await storeLocation(result.latitude, result.longitude, "geocoded");
    $("locationStatus").textContent = `${result.display_name} · ${result.latitude.toFixed(5)}, ${result.longitude.toFixed(5)} · ${result.attribution}`;
    await loadNearbyStores();
  } catch (error) { toast(error.message, true); }
}

async function loadNearbyStores() {
  try {
    // Save both opt-in and opt-out so an unchecked box revokes previous consent.
    await saveProfile(false);
    const data = await api("/api/stores/nearby?radius_km=7");
    $("nearbyStores").replaceChildren(renderNearbyStores(data.results || []));
    $("nearbyStores").append(node("div", "warning-note", data.notice));
    if (data.attribution) $("nearbyStores").append(node("div", "map-attribution", data.attribution));
  } catch (error) {
    $("nearbyStores").replaceChildren(node("div", "warning-note", error.message));
  }
}

async function loadNearbyProducts() {
  const query = $("nearbyProductQuery").value.trim();
  if (query.length < 2) { toast("მიუთითე პროდუქტის დასახელება.", true); return; }
  try {
    const data = await api(`/api/products/nearby?query=${encodeURIComponent(query)}&radius_km=7`);
    $("nearbyProducts").replaceChildren(renderNearbyProductSearch(data.results || []));
    $("nearbyProducts").append(node("div", "warning-note", data.notice));
  } catch (error) {
    $("nearbyProducts").replaceChildren(node("div", "warning-note", error.message));
  }
}

function splitList(value) { return value.split(/[,;]+/).map((x) => x.trim()).filter(Boolean); }


const retailerStatusLabel = (status) => ({
  api_docs_public_access_unconfirmed: "API დოკუმენტაცია არსებობს · წვდომა დასადასტურებელია",
  discovered_contact_to_approach: "აღმოჩენილია · პარტნიორული კონტაქტი საჭიროა",
  directory_lead: "აღმოჩენის ჩანაწერი · გადამოწმება საჭიროა",
  platform_partnership_required: "პლატფორმასთან პარტნიორობა საჭიროა",
  connected: "Live ინტეგრირებულია",
  partner_api_key_required: "პარტნიორის API Key საჭიროა",
})[status] || "ინტეგრაციის სტატუსი დასაზუსტებელია";

async function loadRetailers() {
  const params = new URLSearchParams();
  const search = $("retailerSearch")?.value.trim();
  const city = $("retailerCity")?.value;
  const category = $("retailerCategory")?.value;
  if (search) params.set("search", search);
  if (city) params.set("city", city);
  if (category) params.set("category", category);
  try {
    const data = await api(`/api/retailers?${params.toString()}`);
    const overview = data.overview || {};
    $("retailerCoverage").textContent = `${overview.live_integrations || 0} live ინტეგრაცია`;
    const retailerCount = Number(overview.retailer_leads || data.retailers?.length || 0);
    if ($("navRetailerCount")) $("navRetailerCount").textContent = retailerCount;
    if ($("catalogHeroCount")) $("catalogHeroCount").textContent = retailerCount;
    const metrics = $("retailerMetrics");
    metrics.replaceChildren();
    [
      [overview.retailer_leads ?? 0, "აღმოჩენილი ქსელი / მაღაზია"],
      [overview.public_contacts ?? 0, "საჯარო კონტაქტი"],
      [overview.api_documentation_known ?? 0, "API დოკუმენტაცია"],
      [overview.live_integrations ?? 0, "Live მონაცემთა კავშირი"],
    ].forEach(([value, label]) => {
      const card = node("div", "retailer-metric");
      card.append(node("strong", "", value), node("span", "", label));
      metrics.append(card);
    });
    const list = $("retailerList");
    list.replaceChildren();
    if (!data.retailers?.length) {
      list.append(node("div", "empty-state compact", "ამ ფილტრებით მაღაზია ვერ მოიძებნა."));
      return;
    }
    data.retailers.forEach((retailer) => {
      const card = node("article", "retailer-card");
      const header = node("div", "retailer-card-head");
      header.append(node("strong", "", retailer.name));
      header.append(node("span", "retailer-status", retailer.integration_status === "connected" ? "LIVE" : "LEAD"));
      card.append(header);
      card.append(node("div", "retailer-categories", (retailer.categories || []).slice(0, 3).join(" · ")));
      card.append(node("p", "retailer-state", retailerStatusLabel(retailer.integration_status)));
      const cities = (retailer.known_cities || []).filter((x) => x !== "nationwide_unknown");
      card.append(node("div", "retailer-cities", cities.length ? cities.join(" · ") : "ქალაქები დასაზუსტებელია"));
      const contact = retailer.public_contact;
      const links = node("div", "retailer-links");
      if (contact?.email) links.append(node("span", "", contact.email));
      if (contact?.phone) links.append(node("span", "", contact.phone));
      const targetUrl = contact?.url || retailer.website || retailer.api_documentation_url;
      if (targetUrl && /^https:\/\//i.test(targetUrl)) {
        const a = node("a", "", retailer.api_documentation_url ? "API / წყარო ↗" : "ოფიციალური გვერდი ↗");
        a.href = targetUrl; a.target = "_blank"; a.rel = "noopener noreferrer";
        links.append(a);
      }
      if (links.childNodes.length) card.append(links);
      list.append(card);
    });
  } catch (error) {
    $("retailerCoverage").textContent = "რეესტრის ჩატვირთვა ვერ მოხერხდა";
    $("retailerList").replaceChildren(node("div", "warning-note", error.message));
  }
}

function activateView(viewId, options = {}) {
  document.querySelectorAll(".view-section").forEach((view) => {
    const active = view.id === viewId;
    view.classList.toggle("is-active", active);
    view.setAttribute("aria-hidden", active ? "false" : "true");
  });
  document.querySelectorAll("[data-view-target]").forEach((button) => {
    const active = button.dataset.viewTarget === viewId;
    button.classList.toggle("is-active", active);
    if (button.classList.contains("nav-link")) {
      if (active) button.setAttribute("aria-current", "page");
      else button.removeAttribute("aria-current");
    }
  });
  if (viewId === "shopsView") loadRetailers();
  if (!options.keepScroll) window.scrollTo({ top: 0, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
}

document.querySelectorAll("[data-view-target]").forEach((button) => {
  button.addEventListener("click", () => activateView(button.dataset.viewTarget));
});
document.querySelectorAll("[data-focus-chat]").forEach((button) => {
  button.addEventListener("click", () => {
    activateView("homeView");
    window.setTimeout(() => $("chatInput")?.focus(), 180);
  });
});

// Reveal dashboard panels progressively while preserving a usable no-JS fallback.
if ("IntersectionObserver" in window && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
  const revealObserver = new IntersectionObserver((entries, observer) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add("is-revealed");
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.08 });
  document.querySelectorAll(".panel").forEach((panel) => {
    panel.classList.add("reveal-on-scroll");
    revealObserver.observe(panel);
  });
}

async function bootstrap() {
  const data = await api("/api/bootstrap");
  csrfToken = data.csrf_token;
  const p = data.profile;
  productNames = Object.fromEntries((data.products || []).map((item) => [item.canonical_id, item.name]));
  $("household").value = p.household_size;
  $("weeklyBudget").value = p.weekly_budget;
  $("location").value = p.location;
  $("district").value = p.district;
  $("streetAddress").value = p.street_address || "";
  currentCoordinates = { latitude: p.latitude ?? null, longitude: p.longitude ?? null, location_source: p.location_source ?? null };
  $("nearbyMapConsent").checked = !!p.consent_to_query_external_map;
  updateLocationStatus();
  $("diet").value = p.diet;
  $("activity").value = p.activity_level;
  $("allergies").value = (p.allergies || []).join(", ");
  $("avoid").value = (p.avoid || []).join(", ");
  $("medicalConstraints").value = p.medical_food_constraints || "";
  $("preferences").value = p.preferences || "";
  $("calories").value = p.calorie_target || "";
  $("profileConsent").checked = !!p.consent_to_process_profile;
  const pol = data.policy;
  $("maxTotal").value = pol.max_cart_total;
  $("maxQty").value = pol.max_item_quantity;
  $("maxUnitPrice").value = pol.max_unit_price;
  document.querySelectorAll("#categories input").forEach((input) => input.checked = pol.allowed_categories.includes(input.value));
  $("agentMode").textContent = data.llm_enabled ? `LLM · ${data.llm_model || "Responses API"}` : "დემო Tool რეჟიმი";
  const connectionPill = $("connectionPill");
  if (connectionPill) {
    connectionPill.classList.toggle("is-live", !!data.llm_enabled);
    connectionPill.replaceChildren(node("i"), document.createTextNode(data.llm_enabled ? " AI KEY SET" : " DEMO MODE"));
    connectionPill.title = data.llm_enabled ? `API გასაღები კონფიგურირებულია · მოდელი: ${data.llm_model}. რეალური ხელმისაწვდომობა პირველი მოთხოვნისას მოწმდება.` : "OPENAI_API_KEY არ არის მითითებული — მუშაობს ლოკალური დემო რეჟიმი";
  }
  draftItems = data.cart || [];
  draftBasket = data.cart_basket || null;
  renderDraftBasket();
  await Promise.all([loadOrders(), loadRetailers(), loadWallet()]);
}

function collectProfile() {
  return {
    household_size: Number($("household").value), weekly_budget: Number($("weeklyBudget").value),
    location: $("location").value, district: $("district").value, street_address: $("streetAddress").value,
    latitude: currentCoordinates.latitude, longitude: currentCoordinates.longitude, location_source: currentCoordinates.location_source,
    consent_to_query_external_map: $("nearbyMapConsent").checked,
    diet: $("diet").value, activity_level: $("activity").value, allergies: splitList($("allergies").value),
    avoid: splitList($("avoid").value), medical_food_constraints: $("medicalConstraints").value, preferences: $("preferences").value,
    calorie_target: $("calories").value ? Number($("calories").value) : null,
    consent_to_process_profile: $("profileConsent").checked,
  };
}

async function saveProfile(showToast = true) {
  const result = await api("/api/profile", { method: "PUT", body: JSON.stringify(collectProfile()) });
  if (showToast) toast("პროფილი შენახულია.");
  return result.profile;
}

$("profileForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  try { await saveProfile(); }
  catch (error) { toast(error.message, true); }
});

$("policyForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const allowed = [...document.querySelectorAll("#categories input:checked")].map((el) => el.value);
  try {
    const result = await api("/api/policy", { method: "PUT", body: JSON.stringify({
      max_cart_total: Number($("maxTotal").value), max_item_quantity: Number($("maxQty").value),
      max_unit_price: Number($("maxUnitPrice").value), allowed_categories: allowed,
      require_human_approval: true, auto_purchase: false,
    }) });
    toast(`უფლებამოსილება შენახულია. მაქს. კალათა: ${result.policy.max_cart_total} ₾.`);
  } catch (error) { toast(error.message, true); }
});

$("chatForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = $("chatInput").value.trim();
  if (!message || busy) return;
  addMessage("user", message);
  $("chatInput").value = ""; $("charCount").textContent = "0 / 3000";
  try {
    setBusy(true);
    const result = await api("/api/chat", { method: "POST", body: JSON.stringify({ message }) });
    addMessage("assistant", result.answer);
    if (Array.isArray(result.cart_items)) { draftItems = result.cart_items; draftBasket = result.cart_basket || null; renderDraftBasket(); }
    renderArtifacts(result.artifacts || []);
  } catch (error) { addMessage("assistant", `შეცდომა: ${error.message}`); toast(error.message, true); }
  finally { setBusy(false); }
});

$("chatInput").addEventListener("input", () => { $("charCount").textContent = `${$("chatInput").value.length} / 3000`; });
document.querySelectorAll(".suggestions button").forEach((button) => button.addEventListener("click", () => { $("chatInput").value = button.dataset.prompt; $("chatForm").requestSubmit(); }));
$("loadOrders").addEventListener("click", loadOrders);
$("ordersReload").addEventListener("click", () => {
  activateView("homeView");
  loadOrders();
  window.setTimeout(() => $("ordersPanel").scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" }), 120);
});
$("retailerReload").addEventListener("click", loadRetailers);
let retailerSearchTimer = null;
$("retailerSearch").addEventListener("input", () => {
  clearTimeout(retailerSearchTimer);
  retailerSearchTimer = setTimeout(loadRetailers, 180);
});
$("retailerCity").addEventListener("change", loadRetailers);
$("retailerCategory").addEventListener("change", loadRetailers);
$("topupButton").addEventListener("click", topUpWallet);
$("useMyLocation").addEventListener("click", requestBrowserLocation);
$("geocodeAddress").addEventListener("click", geocodeStreetAddress);
$("findNearbyStores").addEventListener("click", loadNearbyStores);
$("findNearbyProducts").addEventListener("click", loadNearbyProducts);
$("nearbyMapConsent").addEventListener("change", () => saveProfile(false).catch((error) => toast(error.message, true)));
$("nearbyProductQuery").addEventListener("keydown", (event) => { if (event.key === "Enter") { event.preventDefault(); loadNearbyProducts(); } });

bootstrap().catch((error) => toast(`აპლიკაციის ინიციალიზაცია ვერ მოხერხდა: ${error.message}`, true));
