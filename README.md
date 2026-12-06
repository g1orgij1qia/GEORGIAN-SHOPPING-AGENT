# Georgian Shopping Agent — MVP 0.8.1

ქართული AI Shopping Agent, რომელიც მომხმარებლის ბუნებრივი ენის მოთხოვნას გარდაქმნის კვების/სუფრის გეგმად, პროდუქტის ძიებად, შეთავაზებებისა და კალათის შედარებად და რედაქტირებად შესყიდვის კალათად. პროექტი გათვლილია ჰაკათონის პროტოტიპზე: რეალური AI orchestration და backend კონტროლები მუშაობს, ხოლო მაღაზიების კატალოგი/ფასები/მარაგი და გადახდა ამ ვერსიაში სატესტოა.

> **მნიშვნელოვანი:** ამ არქივში არ არის ჩართული ქართული მაღაზიების ცოცხალი კატალოგები ან რეალური საბანკო გადახდა. პროდუქტებისა და ფილიალების მონაცემები სინთეზური დემოა. საფულეში ნაჩვენები თანხაც სატესტო კრედიტია და რეალურ ფულს არ წარმოადგენს.

## 1. ფუნქციონალი

- ქართული დიალოგი ბუნებრივი ენით: მომხმარებელი წერს, რა სურს იყიდოს, რამდენი ადამიანისთვის, რა პერიოდისთვის, რა ბიუჯეტით და რა კვებითი შეზღუდვებით.
- კვების/მენიუსა და ქართული სუფრის დაგეგმვა; სუფრისთვის გამოითვლება სტუმრების რაოდენობა, კერძები, ინგრედიენტების კალათა და სატესტო ბიუჯეტი. პირდაპირ მოთხოვნაში ან თანხმობით შენახულ პროფილში მითითებული ვეგეტარიანული/ვეგანური/პესკეტარიანული რეჟიმი და გარკვეული ალერგენები გეგმაში აისახება; ალერგენის შემცველი შესაბამისი კერძი გამოირიცხება. ეს არ ამოწმებს ჯვარედინ დაბინძურებას და სამედიცინო უსაფრთხოების გარანტია არ არის.
- დამოუკიდებელი პროდუქტების კატალოგი: სწრაფი ძიება, კატეგორიით ფილტრაცია, ფასით/სახელით დალაგება და თითოეული პროდუქტის შეთავაზებების შედარება მაღაზიების მიხედვით.
- რჩეულები და „მოგვიანებით საყიდლად“ სია ინახება მიმდინარე ბრაუზერის localStorage-ში; ეს სია ანგარიშებსა და მოწყობილობებს შორის არ სინქრონდება.
- დემო მაღაზიების შეთავაზებების შედარება და კალათის ოპტიმიზაცია მიწოდების საფასურის ჩათვლით.
- ახლომდებარე მაღაზიების მოძებნა ბრაუზერის გეოლოკაციით ან ქუჩის/გზაჯვარედინის ხელით მითითებით.
- ახლომდებარე შეთავაზებების ძიება პროდუქტის დასახელებით.
- კალათის რედაქტირება: პროდუქტის ინდივიდუალური მონიშვნა, ყველას მონიშვნა, მონიშნულის მასობრივი წაშლა, რაოდენობის გაზრდა/შემცირება, ერთი ხაზის წაშლა, „მოგვიანებით საყიდლად“ გადატანა და მთლიანი draft კალათის გაუქმება.
- ნაწილობრივი Checkout: გადახდაზე გადადის მხოლოდ მონიშნული ხაზები; წარმატებული Mock გადახდის შემდეგ ნაყიდი პროდუქტები იშლება, ხოლო არამონიშნული პროდუქტები კალათაში რჩება.
- კალათის შეჯამება: მონიშნული პროდუქტების ღირებულება, მათ შესაბამის მაღაზიებზე მიწოდების საფასური და ჯამი.
- მომხმარებლის პროფილი: ოჯახის წევრები, ბიუჯეტი, კვების ტიპი, აქტივობა, ალერგიები/აუტანლობა, ასარიდებელი ინგრედიენტები, გემოვნება და დღიური კალორიულობის სამიზნე.
- სატესტო საფულე: საწყისი ბალანსი, სატესტო კრედიტის დამატება, ოპერაციების ისტორია და Mock Checkout-ისას ჩამოჭრის სიმულაცია.
- დამოუკიდებელი Backend Policy Engine, Checkout Mandate, მომხმარებლის თანხმობა, ერთჯერადი approval token და audit trail.
- შეკვეთის შემდგომი პრობლემის ან Refund მოთხოვნის დაფიქსირება; რეალური თანხის დაბრუნება ავტომატური არ არის.

### API შეფერხებისას მუშაობა

თუ OpenAI API-ზე მოთხოვნა ვერ სრულდება (მაგალითად 401/403/404/429, Timeout ან ქსელის შეცდომა), ჩატი აღარ წყდება მხოლოდ HTTP 502-ით. აგენტი გადადის ლოკალურ წესებზე დაფუძნებულ დამგეგმავზე, აბრუნებს მხარდაჭერილ შედეგს და იმავე პასუხში მიუთითებს API-ის სავარაუდო პრობლემის ტიპს. დაუმოწმებელი AI Tool-call-ის draft კალათის ცვლილება fallback-ის დროს უქმდება.

ქართული სუფრის მოთხოვნებისთვის (`სუფრა`, `სტუმრებისთვის`, `წვეულება`) არსებობს ცალკე დეტერმინისტული მენიუ. 6 სტუმრის საცდელი, ეკონომიური გეგმა მოიცავს ხინკალს, იმერულ ხაჭაპურს, ლობიოს, ბადრიჯანს ნიგვზით, ქართულ სალათსა და მჭადს. ყველა ფასი მკაფიოდ მონიშნულია როგორც სინთეზური DEMO; ეს არ არის რეალური მაღაზიის შეთავაზება.

## 2. ტექნოლოგიები, AI მოდელი და პროტოკოლები

| ტექნოლოგია | გამოყენება |
|---|---|
| Python 3.11+ | backend და agent orchestration |
| FastAPI + Uvicorn | REST API და ვებაპლიკაციის სერვერი |
| Pydantic v2 | API payload-ებისა და Tool არგუმენტების ვალიდაცია |
| SQLite | draft კალათა, სატესტო საფულე, ოპერაციები, შეკვეთები და audit log |
| OpenAI Python SDK | მოდელთან Responses API კავშირი |
| GPT-6.2 Sol (`gpt-6.2-sol`) | ნაგულისხმევი აგენტური მოდელი; `OPENAI_MODEL`-ით იცვლება |
| OpenAI Responses API Function Calling | მოდელი დინამიკურად ირჩევს backend-ის მიერ დაშვებულ ინსტრუმენტებს |
| MCP Python SDK | ცალკე stdio MCP server კატალოგის/მენიუს/კალათის read-only ფუნქციებისთვის |
| HTTPX | Nominatim და სურვილისამებრ Overpass-compatible provider-ის HTTP მოთხოვნები |
| HTML, CSS, Vanilla JavaScript | ქართული responsive UI — ცალკე პროდუქტისა და მაღაზიების კატალოგის ჩანართები, კალათის მონიშვნა/მასობრივი მოქმედებები, რჩეულები, ფასის შედარება და motion ანიმაციები |
| HMAC-SHA256 + SHA-256 | სატესტო Mandate-ის ხელმოწერა და კალათის შინაარსის მიბმა |

### AI მოდელის არჩევა

ნაგულისხმევად გამოყენებულია `gpt-6.2-sol`, რადგან OpenAI-ის მიმდინარე მოდელების სახელმძღვანელო მას ყოველდღიური აგენტური workflow-ებისთვის რეკომენდაციას უწევს. Responses API მხარს უჭერს Function Calling-ს; პროექტი იყენებს `reasoning.effort = medium` პარამეტრს და მაქსიმუმ ხუთ tool-call ციკლს. მოდელის ხელმისაწვდომობა კონკრეტულ API ანგარიშზე შეიძლება განსხვავდებოდეს — საჭიროების შემთხვევაში `.env`-ში მიუთითე შენს ანგარიშში ჩართული მოდელის ID.

ოფიციალური დოკუმენტაცია:
- [OpenAI Models](https://developers.openai.com/api/docs/models)
- [Model selection](https://developers.openai.com/api/docs/guides/model-selection)
- [Function calling](https://developers.openai.com/api/docs/guides/function-calling)

### Tool Calling — რა შეუძლია AI-ს

| Tool | მიზანი | უფლებამოსილება |
|---|---|---|
| `search_products` | პროდუქტის მოძიება | მხოლოდ კითხვა |
| `plan_meals` | მენიუს/სუფრის დაგეგმვა | მხოლოდ გამოთვლა; ბიუჯეტი, კვების ტიპი და ალერგენები ცალკე არგუმენტებად გადაეცემა |
| `compare_baskets` | რამდენიმე მაღაზიის კალათის შედარება | მხოლოდ გამოთვლა |
| `find_nearby_stores` | ახლომდებარე მაღაზიების/დემო წერტილების მოძიება | მხოლოდ კითხვა |
| `search_nearby_products` | ახლომდებარე დემო შეთავაზებების ნახვა | მხოლოდ კითხვა |
| `update_draft_cart` | draft კალათის დამატება/რედაქტირება/გასუფთავება | მხოლოდ draft; არა Checkout და არა გადახდა |

მოდელს **არ აქვს** `pay`, `complete_checkout`, `refund`, `top_up_wallet` ან `update_policy` ინსტრუმენტი. თანხის ჩამოჭრის/Checkout-ის უფლებამოსილებას LLM ვერ გასცემს.

### პროტოკოლები და შესაბამისობის ზღვარი

| სტანდარტი / პროტოკოლი | პროექტში სტატუსი |
|---|---|
| HTTP REST/JSON | რეალიზებულია FastAPI-ით |
| OpenAI Responses API Function Calling | რეალიზებულია; ვებაგენტის ინსტრუმენტები backend dispatcher-ით სრულდება |
| MCP | ცალკე stdio MCP Server რეალიზებულია. ამ ვერსიაში ვებაგენტის Tool Calling MCP Client-ით არ გადის — ეს ორი ინტერფეისი ცალ-ცალკეა |
| AP2 | AP2-inspired Mandate/approval flow; სრული AP2 თავსებადობა არ არის |
| ACP | არქიტექტურულად გათვალისწინებული მომავალი adapter; live ACP არ არის |
| UCP | არქიტექტურულად გათვალისწინებული მომავალი merchant capability adapter; live UCP არ არის |
| OWASP ASVS / API Security / GenAI guidance | უსაფრთხოების დიზაინის საცნობარო ჩარჩო; სერტიფიცირებული შესაბამისობა არ მტკიცდება |
| NIST AI RMF | AI რისკების მართვის დიზაინის ჩარჩო |

AP2-inspired დემო ქმნის Checkout/Payment Mandate JSON payload-ებს, კალათის hash-ს, HMAC ხელმოწერასა და ვადიან ერთჯერად approval token-ს. ეს არ არის AP2-ის სრული Verifiable Digital Credential/SD-JWT და public-key trust chain.

## 3. სისტემის დიზაინი

```text
┌─────────────────────────────────────────────────────────────┐
│ Browser — ქართული Web UI                                    │
│ Chat · Profile · Location · Nearby Search · Cart · Wallet   │
└────────────────────────────┬────────────────────────────────┘
                             │ REST/JSON + CSRF
                             ▼
┌─────────────────────────────────────────────────────────────┐
│ FastAPI Backend                                              │
│                                                             │
│  Agent Orchestrator ── OpenAI Responses API / Tool Calling   │
│       │                                                     │
│       ├── Intent understanding / clarifying question        │
│       ├── Product search / meal planning                    │
│       ├── Basket comparison / draft cart editing             │
│       └── Nearby search (only with saved coordinates)        │
│                                                             │
│  Domain services                                            │
│       ├── Catalog + Meal Planner + Basket Optimizer          │
│       ├── Retailer Registry + Partner Offer contract         │
│       ├── Location: browser GPS / Nominatim / optional OSM   │
│       └── Wallet + Orders + Issues                           │
│                                                             │
│  Independent Policy Engine                                  │
│       ├── allowed categories / hard denylist                 │
│       ├── max basket / quantity / unit price                 │
│       └── human approval always required                     │
│                                                             │
│  Checkout & Payment boundary                                 │
│       ├── server-side repricing + cart hash                  │
│       ├── Checkout/Payment Mandate + one-time approval       │
│       └── Mock Sandbox provider (default)                    │
└────────────────────────────┬────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────┐
│ SQLite                                                       │
│ Cart · Mock Wallet · Wallet transactions · Orders · Issues  │
│ Audit events                                                 │
└─────────────────────────────────────────────────────────────┘

Separate process: MCP Server (stdio; no payment tools)
```

### ძირითადი workflow

1. მომხმარებელი ქართულად აღწერს მიზანს: ყოველდღიური კვება, რამდენიმე დღიანი მენიუ, სუფრა, პროდუქტი, ბიუჯეტი ან ახლომდებარე მაღაზია.
2. AI ადგენს განზრახვასა და საჭირო პარამეტრებს. თუ ერთი კრიტიკული დეტალი აკლია, სვამს მაქსიმუმ ერთ მიზნობრივ შეკითხვას; დანარჩენში იყენებს მხოლოდ მომხმარებლის მიერ AI-სთვის გაზიარებულ პროფილს.
3. AI ირჩევს საჭირო Tool-ს. Tool აბრუნებს სტრუქტურირებულ შედეგს, ხოლო ფასების ჯამს backend კალკულატორი ითვლის.
4. Basket Optimizer ადარებს მთლიან ფასს: პროდუქტის ფასი × რაოდენობა + თითოეული უნიკალური მაღაზიის მიწოდების საფასური.
5. მომხმარებელს შეუძლია AI-ს სთხოვოს კალათის შეცვლა ან UI-დან მონიშნოს ცალკეული პროდუქტები, გამოიყენოს ყველას მონიშვნა, შეცვალოს რაოდენობები, წაშალოს ერთი ან რამდენიმე პროდუქტი ან გადაიტანოს მოგვიანებით საყიდლებში. Checkout-ში გადადის მხოლოდ მონიშნული პროდუქტები. ნებისმიერი ცვლილება აუქმებს ძველი Checkout-ის pending/approved მდგომარეობას.
6. Checkout თავიდან ითვლის ფასს და Policy Engine ამოწმებს თანხას, რაოდენობასა და კატეგორიებს.
7. მომხმარებელი ხედავს საბოლოო პროდუქტებსა და ფასს. მხოლოდ მისი მკაფიო თანხმობის შემდეგ იქმნება ერთჯერადი approval token.
8. Mock payment სრულდება მხოლოდ სატესტო საფულიდან. რეალური ბანკის გადახდა არ ხდება.

### კალათის ოპტიმიზაცია

```text
სრული ღირებულება = Σ(პროდუქტის ფასი × რაოდენობა)
                + Σ(არჩეული თითოეული მაღაზიის მიწოდების საფასური)
```

Optimizer აბრუნებს როგორც შერეული მაღაზიების ყველაზე იაფ ვარიანტს, ასევე ერთი მაღაზიიდან შეძენის ალტერნატივებს. დემო მონაცემებში ფილიალების ფასები არ არის რეალური.

## 4. ლოკაცია და ახლომდებარე მაღაზიები

მომხმარებელს აქვს ორი გზა:

- **ჩემი ლოკაცია:** ბრაუზერის `navigator.geolocation` API. ბრაუზერი ითხოვს მომხმარებლის ნებართვას; HTTPS აუცილებელია, გარდა `localhost`-ის გამონაკლისისა.
- **ქუჩა / გზაჯვარედინი:** მომხმარებელი უთითებს ქუჩას, უბანსა და ქალაქს და ცალკე მონიშნავს თანხმობას. Backend აკეთებს ერთჯერად Nominatim geocoding მოთხოვნას. ავტოკომპლიტი/ხშირი მოთხოვნები არ გამოიყენება. უმჯობესია არ შეიყვანო სახლის, ბინის ან სადარბაზოს ნომერი.

Nominatim public service-ის გამოყენებისას საჭიროა იდენტიფიცირებადი User-Agent, მაქსიმუმ 1 მოთხოვნა წამში და OpenStreetMap ატრიბუცია. პროექტი იყენებს მოთხოვნის კეშს და სიხშირის შეზღუდვას. იხილე [Nominatim Usage Policy](https://operations.osmfoundation.org/policies/nominatim/) და [Browser Geolocation API](https://developer.mozilla.org/en-US/docs/Web/API/Geolocation/getCurrentPosition).

### OpenStreetMap Places — სურვილისამებრ

თუ `OVERPASS_URL` მიუთითებს საკუთარ ან ფასიან Overpass-compatible სერვერზე, მომხმარებლის ცალკე თანხმობის შემდეგ შესაძლებელია რეალურ OSM რუკაზე მონიშნული კვების მაღაზიების მიღება. მონაცემი არ ადასტურებს, რომ მაღაზია დღეს ღიაა, მუშაობს, ან აქვს პროდუქტი მარაგში. Public Overpass shared endpoints ნაგულისხმევად არ არის ჩართული; მათი სტაბილურობა და გამოყენების პირობები production backend-ისთვის გარანტირებული არ არის.

თუ `OVERPASS_URL` ცარიელია ან მომხმარებელს თანხმობა არ მიუცია, ვებაპლიკაცია აჩვენებს მხოლოდ სინთეზურ DEMO წერტილებს. Nearby Product Search ამ ვერსიაში კვლავ დემო ფასებს აბრუნებს და ეს შეთავაზებები არ უნდა ჩაითვალოს რეალურ OSM ფილიალში დადასტურებულ მარაგად. Overpass-ის ადმინისტრირებისა და გამოყენების დეტალები: [Overpass API Wiki](https://wiki.openstreetmap.org/wiki/Overpass_API).

## 5. Profile, Cart და Mock Wallet

### Profile

პროფილის პარამეტრები მოიცავს ოჯახის ზომას, კვების ტიპს, აქტივობას, ალერგიებს/აუტანლობას, ასარიდებელ ინგრედიენტებს, გემოვნებას, კალორიულობის სამიზნესა და კვირის ბიუჯეტს. AI-ს კვებითი პარამეტრები გადაეცემა მხოლოდ შესაბამისი consent checkbox-ის ჩართვის შემთხვევაში.

პროფილი (მათ შორის კვებითი და ლოკაციის პარამეტრები) ინახება მხოლოდ პროცესის მეხსიერებაში და სერვერის restart-ისას იშლება. MVP-ს არ აქვს მომხმარებლის რეგისტრაცია/login ან მრავალმოწყობილობიანი პროფილი.

### Cart და მაღაზიის UX

Draft კალათა ინახება SQLite-ში browser session ID-ით და გადარჩება აპლიკაციის restart-ს იმავე ბრაუზერის cookie-ის შენარჩუნების შემთხვევაში. შესაძლებელია ინდივიდუალური/მასობრივი მონიშვნა, მხოლოდ არჩეული პროდუქტების Checkout, რაოდენობის შეცვლა, ერთი ან რამდენიმე ხაზის წაშლა, მოგვიანებით საყიდლად შენახვა და მთლიანი კალათის გაუქმება. კალათის შეჯამება ითვლის მონიშნული პროდუქტების ფასს და მხოლოდ მათ შესაბამის მაღაზიებზე მიწოდების საფასურს. ნაწილობრივი წარმატებული Mock Checkout-ის შემდეგ ნაყიდი ხაზები იშლება, დანარჩენი კალათაში რჩება. კალათის შეცვლა აუქმებს მანამდე მიღებულ Checkout თანხმობას.

პროდუქტების ცალკე კატალოგს აქვს ძიება, კატეგორიის ფილტრი, ფასით/სახელით დალაგება, მაღაზიების შეთავაზებების შედარება და რჩეულების ფილტრი. რჩეულები ინახება მხოლოდ ამ ბრაუზერის localStorage-ში; ისინი არ არის ანგარიშზე სინქრონიზებული wishlist.

### Mock Wallet

- ახალი browser session იღებს 100.00 GEL-ის სატესტო საწყის კრედიტს.
- მომხმარებელს შეუძლია დაამატოს 1–1000 GEL სატესტო კრედიტი მკაფიო confirmation-ით.
- Mock Checkout წარმატებისას თანხა აკლდება სატესტო ბალანსს და ინახება ტრანზაქციის ჩანაწერი.
- თუ Mock Provider შეცდომას დააბრუნებს, სატესტო ჩამოჭრა ბრუნდება.
- ეს არ არის საბანკო ანგარიში, დეპოზიტი ან რეალური ფულის გადარიცხვა. ბარათის მონაცემები არ მოითხოვება.

## 6. რა არის რეალური და რა არის Mock

| ნაწილი | სტატუსი ამ ვერსიაში |
|---|---|
| ქართული UI და FastAPI REST API | რეალიზებულია |
| OpenAI Responses API + Function Calling | რეალური ინტეგრაციაა, როცა API key დაყენებულია |
| AI-ის გარეშე რეჟიმი | მარტივი წესებზე დაფუძნებული fallback; სრული AI არ არის |
| MCP stdio Server | რეალიზებულია; ვებაგენტს MCP Client ჯერ არ უკავშირდება |
| კატალოგის პროდუქტები და ფასები | სინთეზური DEMO |
| SPAR/Nikora/Agrohub/Goodwill და სხვა ქსელების live feeds | არ არის დაკავშირებული; retailer registry მხოლოდ onboarding/discovery სიაა |
| ფილიალების ლოკაცია | ნაგულისხმევად სინთეზური DEMO წერტილები |
| OSM mapped shops | მხოლოდ `OVERPASS_URL` კონფიგურაციისა და მომხმარებლის თანხმობისას; OSM ჩანაწერი არ უდრის live stock-ს |
| ქუჩის geocoding | რეალური Nominatim API მოთხოვნა მომხმარებლის მოქმედებისა და consent-ის შემდეგ |
| Browser geolocation | რეალური ბრაუზერის შესაძლებლობა მომხმარებლის permission-ით |
| კალათის განახლება/გაუქმება | რეალური backend ოპერაცია SQLite-ზე |
| Profile | მიმდინარე პროცესის მეხსიერება; მუდმივი შენახვა არა |
| საფულე და top-up | 100% Mock; სატესტო კრედიტი, SQLite ტრანზაქციები |
| Checkout approval / policy / audit | backend-ში რეალურად სრულდება, მაგრამ მხოლოდ demo catalog-ზე |
| Payment | Mock Sandbox; რეალურ ანგარიშს ან ბარათს არ ეხება |
| Refund | მოთხოვნის/საჩივრის რეგისტრაცია; ავტომატური თანხის დაბრუნება არ არის |

**საქართველოს ყველა მაღაზიის რეალური დაფარვა ჯერ არ არის მიღწეული.** ამისთვის საჭიროა თითოეულ ქსელთან პირდაპირი ხელშეკრულება ან ოფიციალურად დაშვებული API/Feed, ფილიალის დონის კატალოგი და მარაგის განახლების SLA. რეესტრში შეტანილი მაღაზიის ჩანაწერი live ინტეგრაციას არ ნიშნავს.

## 7. Setup & Run instructions

### მოთხოვნები

- Python 3.11 ან უფრო ახალი
- Windows PowerShell / macOS / Linux terminal
- სურვილისამებრ OpenAI API key — რეალური LLM Tool Calling-ისთვის

### Windows PowerShell

```powershell
# გადადი პროექტის საქაღალდეში
cd georgian-shopping-agent

# შექმენი და გაააქტიურე virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1

# დააყენე dependency-ები
pip install -r requirements.txt

# შექმენი .env კონფიგურაცია
Copy-Item .env.example .env

# გახსენი .env და სურვილისამებრ მიუთითე:
# OPENAI_API_KEY=...
# OPENAI_MODEL=gpt-6.2-sol
# GEOCODER_USER_AGENT=GeorgianShoppingAgent/0.8.1 (contact: you@example.com)

# გაუშვი სერვერი
python -m uvicorn app.main:app --reload --env-file .env
```

შემდეგ გახსენი:

- Web UI: <http://127.0.0.1:8000>
- API docs: <http://127.0.0.1:8000/docs>
- Health: <http://127.0.0.1:8000/api/health>

### macOS / Linux

```bash
cd georgian-shopping-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edit .env and optionally set OPENAI_API_KEY / OPENAI_MODEL
python -m uvicorn app.main:app --reload --env-file .env
```

### Docker

```bash
cp .env.example .env
# optionally edit .env

docker compose up --build
```

პირველი გაშვებისას შეიქმნება `data/agent.sqlite3`. არ წაშალო `data/` საქაღალდე, თუ გინდა შეინარჩუნო cart/wallet/order demo ჩანაწერები.

### OpenAI-ის ჩართვა

`.env`-ში:

```dotenv
OPENAI_API_KEY=your_api_key_here
OPENAI_MODEL=gpt-6.2-sol
```

API key ინახება backend გარემოში და ბრაუზერში არ იგზავნება. თუ API key არ არის მითითებული, აპი მაინც გაეშვება `demo_fallback` რეჟიმში. ამ რეჟიმში პასუხები საკვანძო სიტყვებისა და შეზღუდული წესების მიხედვით მუშავდება; სრულფასოვანი ენობრივი გააზრება და დინამიკური Function Calling არ იმუშავებს.

### API შეცდომების დიაგნოსტიკა

`/api/health` აბრუნებს `ai_enabled`, `ai_model` და `payment_mode` ველებს. ეს საშუალებას იძლევა გაირკვეს, ჩაიტვირთა თუ არა `.env` და დაინახოს რომელი მოდელის ID გამოიყენება (API გასაღები არასოდეს ბრუნდება).

ჩატის API შეცდომისას backend terminal-ში იწერება exception-ის ტიპი და provider request ID, ხოლო UI აჩვენებს გამოსასწორებელ მიზეზს:

| HTTP/provider error | რას ნიშნავს / რა უნდა შემოწმდეს |
|---|---|
| `401 AuthenticationError` | `OPENAI_API_KEY` არასწორია, ცარიელია ან გაუქმებულია |
| `403 PermissionDeniedError` | API Project-ს ამ მოდელზე წვდომა არ აქვს |
| `404 NotFoundError` | მოდელის ID ან Project-ის ხელმისაწვდომობა დასაზუსტებელია |
| `429 RateLimitError` | Usage/Billing ლიმიტი ან მოთხოვნების სიჩქარეა შესამოწმებელი |
| `400 BadRequestError` | SDK/API payload, Responses API მხარდაჭერა ან Tool JSON Schema უნდა შემოწმდეს |
| `APIConnectionError` / `APITimeoutError` | ქსელი, firewall ან timeout უნდა შემოწმდეს |

ამ ვერსიაში ნაგულისხმევი `gpt-6.2-sol` არის OpenAI-ის მიმდინარე API კატალოგში მითითებული Model ID და აღწერილია Responses API/Tools მხარდაჭერით. ამიტომ, თუ შენს გარემოში API შეცდომა ისევ ჩნდება, პირველ რიგში შეამოწმე გასაღების სისწორე, API Billing/Usage, მოდელის Project-ზე წვდომა და სერვერის ტერმინალის ზუსტი შეცდომა. [OpenAI Models](https://developers.openai.com/api/docs/models) · [Function Calling](https://developers.openai.com/api/docs/guides/function-calling)

### ქუჩის geocoding და OSM Places კონფიგურაცია

`.env.example`-ში `GEOCODER_USER_AGENT` შეცვალე აპლიკაციის იდენტიფიცირებადი მნიშვნელობითა და საკონტაქტო ელფოსტით.

OSM მაღაზიების რუკის ჩანაწერების მისაღებად გამოიყენე საკუთარი ან ფასიანი Overpass-compatible endpoint:

```dotenv
OVERPASS_URL=https://your-owned-or-paid-overpass-host/api/interpreter
OVERPASS_USER_AGENT=GeorgianShoppingAgent/0.8.1 (contact: you@example.com)
```

`OVERPASS_URL` ცარიელი დატოვე, თუ ასეთი პროვაიდერი არ გაქვს. საერთო საჯარო Overpass სერვერზე production აპის დაყრდნობა არ არის რეკომენდებული. UI-ში მომხმარებელმა ცალკე უნდა ჩართოს გარე რუკის მონაცემებზე თანხმობა.

### MCP Server-ის გაშვება

MCP Server ცალკე stdio პროცესია:

```bash
python -m app.mcp_server
```

ის გამოსადეგია MCP-compatible host-თან დასაკავშირებლად. ვებაპლიკაციის ჩატის აგენტი ამ ვერსიაში OpenAI Function Calling-ს იყენებს backend dispatcher-ზე და არა MCP Client-ზე.

## 8. ძირითადი API endpoints

| Method | Endpoint | დანიშნულება |
|---|---|---|
| GET | `/api/bootstrap` | საწყისი UI state, profile, policy, catalog, cart, wallet |
| GET/PUT | `/api/profile` | პროფილის მიღება/განახლება |
| GET/PUT | `/api/policy` | შესყიდვის ლიმიტები |
| POST | `/api/chat` | Georgian AI Agent |
| GET/PUT/DELETE | `/api/cart` | კალათის ნახვა/განახლება/გაუქმება |
| POST | `/api/cart/quote` | მხოლოდ მონიშნული პროდუქტების ხელახალი ოპტიმიზაცია და მიწოდების ზუსტი სატესტო დათვლა |
| GET/POST | `/api/wallet`, `/api/wallet/topup` | სატესტო საფულე და კრედიტის დამატება |
| POST | `/api/location/geocode` | მომხმარებლის თანხმობით street geocoding |
| GET | `/api/stores/nearby` | ახლომდებარე მაღაზიები/რუკის ჩანაწერები |
| GET | `/api/products/nearby` | ახლომდებარე სატესტო პროდუქტების შეთავაზებები |
| GET | `/api/retailers` | retailer registry-ის ძიება/ფილტრაცია |
| POST | `/api/checkout/preview` | checkout preview და policy check |
| POST | `/api/checkout/approve` | ზუსტი კალათის მომხმარებლის თანხმობა |
| POST | `/api/checkout/pay` | Mock payment |
| GET | `/api/orders` | შეკვეთების ისტორია |
| POST | `/api/orders/{id}/issues` | პრობლემის/Refund მოთხოვნის დაფიქსირება |

მუტაციური API მოთხოვნები მოითხოვს session-bound CSRF token-ს (`X-CSRF-Token`), რომელიც `/api/bootstrap` პასუხში ბრუნდება.

## 9. უსაფრთხოება და სტაბილურობა

- **Prompt Injection:** კატალოგის/მაღაზიის ტექსტი და Tool output ითვლება არასანდო მონაცემად; მათში ჩაწერილი ბრძანებები არ სრულდება.
- **Least privilege:** AI იღებს მხოლოდ კონკრეტულ, allowlist Tool-ებს; გადახდისა და თანხის დამატების Tool არ არსებობს.
- **Policy Engine:** კატეგორია, რაოდენობა, მაქსიმალური ერთეულის ფასი და კალათის მაქსიმუმი server-side მოწმდება.
- **Human approval:** Checkout-ის საბოლოო ჯამი, პროდუქტი, მაღაზია და მიწოდება მომხმარებელს ეჩვენება. თანხმობა მიბმულია კალათის hash-ზე და ერთჯერად დროით შეზღუდულ token-ზე.
- **Stale cart protection:** კალათის ცვლილება ან ფასის ცვლილება ძველ თანხმობას აუქმებს.
- **CSRF / Origin checks:** state-changing API endpoint-ები CSRF token-სა და დაშვებულ Origin-ს ამოწმებს.
- **Session isolation:** browser session ID შემთხვევითია, HttpOnly cookie-ში ინახება; SQLite ჩანაწერები ამ ID-ის hash-ს უკავშირდება.
- **No card data:** აპი არ ითხოვს ბარათის ნომერს, CVV-ს, PIN-ს ან ინტერნეტბანკის პაროლს.
- **External location data:** გეოლოკაცია მხოლოდ ღილაკზე დაჭერით და ბრაუზერის permission-ით; geocoding და external POI query ცალკე consent-ს მოითხოვს.

პროდუქციისა და კვებითი ინფორმაციის მონაცემები დემოა. კალორიები მიახლოებითია; სისტემა არ სვამს დიაგნოზს და არ იძლევა სამედიცინო რეკომენდაციას.

## 10. ტესტირება

```bash
python -m py_compile app/*.py
node --check app/static/app.js
python -m pytest -q
```

ტესტები ფარავს API/CSRF-ს, პოლიტიკის ბლოკირებას, Checkout-ის თანხმობას, ფასის ცვლილებას, ერთჯერად token-ს, draft კალათის რედაქტირებასა და გაუქმებას, მონიშნული კალათის server-side quote-ს, ნაწილობრივ Checkout-ს, სატესტო საფულის შევსებას/ჩამოჭრას, სესიიდან SQLite მონაცემების აღდგენას, ლოკაციის მოთხოვნებს, 6 სტუმრის ქართული სუფრის გეგმასა და API შეცდომისას ლოკალურ fallback-ს.

## 11. პროექტის სტრუქტურა

```text
georgian-shopping-agent/
├── app/
│   ├── main.py            # FastAPI routes, session, cart/wallet/checkout
│   ├── agent.py           # OpenAI Responses API Tool Calling + fallback
│   ├── catalog.py         # synthetic catalog, retailer prices, basket optimizer
│   ├── planner.py         # meal/table planning
│   ├── policy.py          # independent authorization checks
│   ├── mandates.py        # checkout/payment mandates and signatures
│   ├── payments.py        # mock provider + isolated TBC adapter
│   ├── places.py          # optional Overpass-compatible OSM places adapter
│   ├── retailers.py       # Georgian retailer seed registry
│   ├── mcp_server.py      # separate MCP stdio server
│   ├── db.py              # SQLite persistence and audit
│   └── static/            # Georgian HTML/CSS/JS interface
├── data/                  # SQLite runtime data (not included in clean ZIP)
├── docs/                  # architecture, security, retailer onboarding, demo
├── tests/
├── .env.example
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

## 12. შემდეგი განვითარების ეტაპები

1. SPAR/Agrohub/Nikora და სხვა ქსელებთან ოფიციალური API/feed წვდომის შეთანხმება.
2. თითოეული retailer-ის რეალური product/branch/stock adapter და source freshness SLA.
3. რეალური branch coordinates და delivery-area validation; OSM ჩანაწერი გამოიყენოს მხოლოდ აღმოჩენისთვის.
4. მომხმარებლის ავტორიზაცია, პროფილის დაცული შენახვა და მოწყობილობებს შორის სინქრონიზაცია.
5. ნამდვილი bank test environment-ის მიღება ბანკისგან; ამის შემდეგ hosted checkout adapter-ის end-to-end ტესტირება.
6. სრულფასოვანი refund/chargeback reconciliation და customer support workflow.
7. MCP Client-ის დაკავშირება web agent-ის orchestration-ში და AP2/ACP/UCP შესაბამისობის ცალკე შემოწმება.

## დოკუმენტები

- [Architecture](docs/ARCHITECTURE.md)
- [Threat model](docs/THREAT_MODEL.md)
- [Security notes](docs/SECURITY.md)
- [Retailer onboarding](docs/RETAILER_ONBOARDING.md)
- [Retailer partnership email template](docs/RETAILER_PARTNERSHIP_EMAIL_TEMPLATE.md)
- [Integration roadmap](docs/INTEGRATION_ROADMAP.md)
- [Hackathon demo script](docs/HACKATHON_DEMO.md)


## 13. აუდიტის შენიშვნები (MVP 0.8.1)

- OpenAI API/agent orchestration-ის გამონაკლისისას FastAPI route ცდილობს ლოკალურ fallback-ს; მხოლოდ AI შეცდომის გამო ჩატი 502-ით აღარ უნდა დასრულდეს. Backend-ის მონაცემთა ბაზის ან სხვა შიდა შეცდომა მაინც უნდა გამოჩნდეს როგორც რეალური სერვერული შეცდომა და ჩაიწეროს log-ში.
- ყოველდღიური მენიუს planner ცდილობს ბიუჯეტზე გადასვლისას იმავე კვების კატეგორიაში უფრო იაფი რეცეპტებით ჩანაცვლებას; თუ დემო კატალოგის ყველაზე იაფი კომბინაციაც ვერ ეტევა, ამას პირდაპირ აღნიშნავს და არ აცხადებს, რომ ბიუჯეტი დაცულია. მენიუს Tool-ს აქვს ბიუჯეტის, დიეტის, ალერგენებისა და ასარიდებელი ინგრედიენტების ველები. სუფრის დამგეგმავი ამოიღებს იმ კერძებს, რომელთა ძირითადი ინგრედიენტი მომხმარებლის მიერ მითითებულ შეზღუდვას ემთხვევა. ეს არის კონსერვატიული კატალოგური გაფილტვრა და არა სამედიცინო გარანტია; ჯვარედინი დაბინძურება/შეფუთვის ეტიკეტი არ მოწმდება.
- `.env.example` აღარ შეიცავს copy-paste საჯარო signing secret-ს. Production გარემოში `APP_SECRET` უნდა მიეწოდოს საიდუმლო მენეჯმენტიდან და იყოს მინიმუმ 32 სიმბოლო.
- Frontend asset URL-ებზე cache-busting ვერსია განახლებულია `0.8.1`-ზე, რათა ძველი JS/CSS cache არ დარჩეს.
- Production რეჟიმში `APP_SECRET`-ის არარსებობა/სიგრძე პირდაპირ მოწმდება; შემთხვევით გენერირებული დროებითი გასაღები Production გაშვებისთვის აღარ მიიღება.
- ავტომატური ტესტები: 69 (მათ შორის სრული 6-სტუმრიანი სუფრის დემო workflow).


## 14. Demo UX 0.8.1

- პროდუქტების კატალოგი მაღაზიების ხედში ცალკე ჩანართად: ძიება, კატეგორიები, დალაგება და შეთავაზებების შედარება.
- კალათის UX: თითოეული პროდუქტის checkbox, ყველას მონიშვნა, მონიშნულის წაშლა, save-for-later, რაოდენობის კონტროლი და მონიშნული შეკვეთის თანხის შეჯამება.
- Wishlist/save-for-later ინახება ბრაუზერის localStorage-ში და არ არის cloud account feature.
- Partial checkout: მხოლოდ არჩეული SKU-ები მიდის Checkout-ზე; წარმატებული Mock გადახდისას შეძენილი ხაზები იშლება, ხოლო არარჩეული პროდუქტი რჩება კალათაში.
- ნავიგაციაში ჩანს კალათის ერთეულების რაოდენობა.
- ახალი UI cache key და API version: `0.8.1`.


## 15. Cart and store-choice UX (MVP 0.8.1)

- Cart rows can be selected individually or all at once; bulk remove and save-for-later are supported.
- Quantity can be incremented/decremented and each item can be removed independently.
- A shopper can pin an item to a specific retailer offer or leave it to the basket optimizer. The backend validates that the selected retailer actually offers the product.
- Selected lines are quoted independently at `/api/cart/quote`; the quote respects retailer preferences and calculates delivery only for the selected subset.
- Checkout includes only selected rows. After successful payment simulation, purchased rows are removed while unselected rows remain in the draft cart.
- Saved-for-later items and wishlist selections are browser-local demo convenience features, not a synchronized customer account.


## 16. სრული დემო ნაკადი (0.8.1)

შემოწმებული სცენარი: მომხმარებელი ითხოვს ქართულ სუფრას 6 სტუმრისთვის 120 ₾ ბიუჯეტით; ლოკალური planner აბრუნებს 16 პროდუქტის სიას; ოპტიმიზებული DEMO კალათა ჯდება 114.10 ₾-ში მიწოდების ჩათვლით. მომხმარებელი პროდუქტებს ამატებს რედაქტირებად კალათაში, მონიშნავს მხოლოდ შესაძენ ხაზებს, იღებს `/api/cart/quote`-ის ხელახალ შეფასებას, ადასტურებს Checkout-ს. საწყისი 100 ₾ Mock Wallet არასაკმარისია და გადახდა იბლოკება HTTP 402-ით; 25 ₾ Mock top-up-ის შემდეგ იგივე დადასტურებული Checkout ხელახლა სრულდება Mock Sandbox-ში. წარმატებული გადახდის შემდეგ მხოლოდ შეძენილი ხაზები იშლება, ხოლო არამონიშნული პროდუქტი კალათაში რჩება. ეს სრული flow ავტომატურ ტესტშია დაფიქსირებული. ყველა ფასი და გადახდა დემოა.
