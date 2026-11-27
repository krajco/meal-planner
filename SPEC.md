# Meal Planner – Implementačná špecifikácia
## Prompt a technický podklad pre kompletnú implementáciu

**Verzia:** 1.0  
**Jazyk aplikácie:** slovenčina (sk-SK)  
**Primárny cieľ:** vytvoriť responzívnu webovú aplikáciu na plánovanie jedál, správu receptov a optimalizáciu nákupov podľa celkovej ceny.  
**Prístup k implementácii:** najskôr lokálny vývoj na Python serveri, ale od prvého dňa navrhovať aplikáciu tak, aby sa dala nasadiť na hosting bez zásadného prepisovania business logiky.

---

# 1. Úloha pre implementačného agenta

Implementuj aplikáciu **Meal Planner** podľa tejto špecifikácie. Nejde iba o statický prototyp – výsledkom má byť funkčná aplikácia s backendom, databázou, autentifikáciou, správou denných jedálničkov, receptami, nákupnými zoznamami a optimalizátorom košíkov.

Pri implementácii dodržuj tieto zásady:

1. Najskôr vytvor funkčný lokálny MVP s kompletným dátovým tokom.
2. Business logika nesmie byť previazaná s konkrétnym hostingom, filesystemom, SQLite ani konkrétnym obchodom.
3. Všetky externé integrácie musia byť za rozhraniami/adaptérmi.
4. Žiadne ceny, skladová dostupnosť, URL produktov ani poplatky nesmú byť vymyslené. Neznáme údaje musia byť explicitne označené.
5. Optimalizuj **celkovú cenu uskutočniteľného nákupu**, nie iba jednotkové ceny produktov.
6. Nikdy automaticky nepotvrdzuj objednávku ani platbu. Automatizácia sa musí zastaviť pred záväzným potvrdením.
7. Pri každej fáze pridávaj testy. Optimalizátor musí byť testovaný na deterministických vstupoch.
8. Neimplementuj neoficiálne Wolt API ako keby bolo podporované. Playwright považuj za voliteľný a krehký integračný adaptér.
9. Používateľské rozhranie musí byť responzívne, prístupné a celé v slovenčine.
10. Pred rozsiahlym refaktorom alebo výberom nekompatibilnej technológie najskôr vysvetli dôvod a navrhni kompatibilnú alternatívu.

Ak už existuje repozitár alebo zdrojový kód agenta, najskôr ho preskúmaj. Zachovaj použiteľnú existujúcu logiku generovania receptov, histórie a nákupov; nekopíruj ju bez potreby do novej implementácie.

---

# 2. Produktový cieľ a používateľský scenár

Meal Planner má používateľovi pomáhať:

- plánovať denné jedlá,
- prezerať recepty z aktuálneho aj predchádzajúcich dní,
- sledovať výživové hodnoty,
- ukladať obľúbené recepty, hodnotenia a poznámky,
- zostaviť spoločný nákupný zoznam z viacerých receptov,
- zistiť dostupné produkty a ceny v podporovaných obchodoch,
- rozdeliť nákup do jedného, dvoch alebo maximálne troch košíkov,
- vybrať najlacnejšiu rozumnú kombináciu po započítaní dopravy, minimálnej objednávky a ďalších nákladov,
- pripraviť košíky v obchodoch, ideálne aj pomocou viditeľnej Playwright automatizácie,
- uchovávať históriu jedálničkov a nákupov, aby sa recepty zbytočne neopakovali.

Aplikácia má podporovať dva samostatné používateľské účty – `patrik` a `partnerka`. Verejná registrácia sa v MVP nezapína. Účty vytvorí administrátor seed skriptom. Každý účet je automaticky naviazaný na vlastný profil.

## 2.1 Zdieľané a osobné údaje

**Zdieľané údaje:**
- katalóg receptov,
- vygenerované denné jedálničky,
- spoločná história generovania receptov,
- spoločné nákupné plány a košíky,
- všeobecná konfigurácia agenta.

**Osobné údaje:**
- prihlasovacie údaje a relácie,
- profil používateľa,
- obľúbené recepty,
- hodnotenia a poznámky k receptom,
- osobné preferencie a obmedzenia,
- adresa nákupu/doručenia a preferovaný spôsob nákupu.

Zdieľané jedálničky môžu vidieť obaja používatelia. Osobné hodnotenia a poznámky nesmú byť viditeľné druhému používateľovi, pokiaľ sa neskôr výslovne nepridá funkcia zdieľania.

---

# 3. Technologická architektúra

## 3.1 Odporúčaný technologický stack

### Backend
- Python 3.11 alebo novší, kompatibilný s cieľovým hostingom.
- FastAPI – HTTP API a server-renderovanie statického frontendu.
- Pydantic v2 – validácia requestov, response modelov a konfigurácie.
- SQLAlchemy 2.x – ORM a databázová abstrakcia.
- Alembic – databázové migrácie.
- Uvicorn – ASGI server.
- httpx – HTTP klient pre externé služby.
- defusedxml alebo štandardný bezpečný XML parser – bezpečné spracovanie XML.
- pytest – testy.
- Playwright Python – voliteľná browser automatizácia, nie jadro aplikácie.

### Frontend
Pre MVP preferuj jednoduchý, ľahko nasaditeľný frontend:
- HTML5,
- CSS3,
- TypeScript alebo moderný JavaScript,
- Vite na build a vývojový server,
- prípadne React + TypeScript, ak bude potrebná väčšia interaktivita.

Odporúčanie: použi **React + TypeScript + Vite**, ak agent dokáže udržať rozumnú štruktúru komponentov. Frontend musí komunikovať výhradne cez REST API; nesmie priamo čítať SQLite ani XML súbory.

UI komponenty majú byť vlastné alebo postavené na ľahkej knižnici. Nezavádzaj veľký dizajnový framework bez dôvodu. Ikony používaj z Lucide alebo podobnej konzistentnej knižnice.

### Databáza
- Lokálny vývoj: SQLite.
- Produkcia: databáza kompatibilná so SQLAlchemy. Preferovaná možnosť je PostgreSQL alebo spravovaná SQLite/libSQL služba, podľa možností hostingu a požadovanej perzistencie.
- Nepoužívaj SQLite súbor na ephemeral filesystem hostingu bez persistentného disku.
- Nepredpokladaj, že Cloudflare Workers/Pages Functions dokážu spustiť FastAPI priamo. Ak sa neskôr zvolí Cloudflare, backend musí zostať samostatne hostovaný ako Python ASGI služba alebo sa API cielene prepíše na Workers.
- Prístup k databáze musí byť cez repository/service vrstvu, nie cez SQL dotazy roztrúsené v endpointoch.

### XML
XML je vhodné pre prenositeľné dátové súbory receptov, import/export a konfiguračné snapshoty. Nie je vhodné na súbežné transakčné ukladanie používateľských hodnotení a nákupných stavov.

Použi:
- XML v Git repozitári pre seed dáta, receptové exporty, konfiguračné šablóny a prípadne generované snapshoty.
- SQL databázu pre používateľov, relácie, obľúbené, hodnotenia, poznámky, denné plány, cenové ponuky a nákupné plány.
- História musí mať trvalý záznam v databáze; export do XML môže byť doplnkový.

**Dôležité:** Ak sa bude zachovávať požiadavka na XML ako hlavný formát receptových dát, vytvor `RecipeRepository` rozhranie a implementácie `SqlRecipeRepository` a `XmlRecipeRepository`. Produkčný zdroj pravdy vyber konfiguráciou. Nesmie existovať situácia, keď sa rovnaké dáta nekontrolovane zapisujú do XML aj DB a postupne sa rozídu.

## 3.2 Logické vrstvy

1. **Presentation layer:** React/TypeScript UI.
2. **API layer:** FastAPI endpointy, autentifikácia, validácia a serializácia.
3. **Application services:** use cases – generovanie plánu, zostavenie nákupného zoznamu, optimalizácia, príprava košíka.
4. **Domain layer:** recepty, ingrediencie, produkty, ceny, obchody, košíky, pravidlá optimalizácie.
5. **Infrastructure layer:** SQLite/PostgreSQL, XML, filesystem, externé API, Playwright, AI provider.
6. **Background jobs:** generovanie receptov, získavanie cien, čistenie histórie, exporty.

Domain a application vrstvy nesmú importovať FastAPI, Playwright ani konkrétneho poskytovateľa AI.

## 3.3 Prenositeľnosť medzi lokálnym vývojom a hostingom

Všetky prostredia musia používať rovnakú aplikáciu a rovnaké API.

Rozdiely sa majú riešiť konfiguráciou:
- `DATABASE_URL`,
- `APP_ENV`,
- `SECRET_KEY`,
- `SESSION_COOKIE_SECURE`,
- `CORS_ORIGINS`,
- `DATA_DIR`,
- `XML_DATA_DIR`,
- `AI_PROVIDER`,
- `AI_API_KEY`,
- `WOLT_AUTOMATION_ENABLED`,
- `PLAYWRIGHT_HEADLESS`,
- `PUBLIC_BASE_URL`.

Lokálne sa môže používať `.env`; do Git repozitára patrí iba `.env.example`. Tajomstvá nesmú byť vo frontende, v XML ani v repozitári.

Vytvor Dockerfile a `docker-compose.yml`, aby bolo možné aplikáciu spustiť lokálne aj na hostingu rovnakým spôsobom. Uvicorn musí počúvať na `0.0.0.0` a porte dodanom cez premennú `PORT`.

## 3.4 Hosting – cieľový model

Preferovaný cieľ je hosting, ktorý podporuje Python ASGI aplikáciu a perzistentnú databázu. Frontend môže byť:
- servovaný priamo cez FastAPI ako statické build súbory, alebo
- samostatne hostovaný na statickom hostingu a API volané cez HTTPS.

Odporúčaná jednoduchá prvá produkčná architektúra:
- React build ako statické súbory,
- FastAPI ako samostatná Python služba,
- spravovaná SQL databáza alebo persistentný disk,
- GitHub Actions na CI, testy a plánované generovanie,
- samostatný browser worker pre Playwright, ak bude automatizácia potrebná.

Cloudflare Pages je vhodný na statický frontend. Cloudflare Pages Functions/Workers nie sú priamou náhradou Python FastAPI servera. Nepíš architektúru tak, aby lokálne fungovala na FastAPI, ale na hostingu vyžadovala kompletný prepis.

Ak sa neskôr vyberie hosting s obmedzeniami, najskôr vyhodnoť:
- či podporuje dlhšie background úlohy,
- či má persistentný filesystem,
- limity CPU/RAM,
- či je možné spúšťať Chromium,
- či umožňuje cron/job scheduling,
- či podporuje bezpečné environment secrets.

Bezplatné hostingové tarify sa menia. Nezakóduj závislosť od konkrétnej free-tier ponuky.

---

# 4. Návrh adresárovej štruktúry

```text
meal-planner/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── security.py
│   │   │   ├── logging.py
│   │   │   └── exceptions.py
│   │   ├── api/
│   │   │   ├── deps.py
│   │   │   └── v1/
│   │   │       ├── auth.py
│   │   │       ├── profiles.py
│   │   │       ├── meal_plans.py
│   │   │       ├── recipes.py
│   │   │       ├── favorites.py
│   │   │       ├── ratings.py
│   │   │       ├── shopping.py
│   │   │       ├── stores.py
│   │   │       └── admin.py
│   │   ├── domain/
│   │   │   ├── recipes/
│   │   │   ├── meal_plans/
│   │   │   ├── shopping/
│   │   │   └── users/
│   │   ├── services/
│   │   │   ├── meal_plan_service.py
│   │   │   ├── recipe_service.py
│   │   │   ├── shopping_list_service.py
│   │   │   ├── product_matching_service.py
│   │   │   ├── price_collection_service.py
│   │   │   ├── shopping_optimizer.py
│   │   │   └── cart_preparation_service.py
│   │   ├── repositories/
│   │   ├── integrations/
│   │   │   ├── stores/
│   │   │   │   ├── base.py
│   │   │   │   ├── wolt/
│   │   │   │   ├── tesco/
│   │   │   │   ├── billa/
│   │   │   │   └── lidl/
│   │   │   ├── ai/
│   │   │   └── geocoding/
│   │   ├── automation/
│   │   │   ├── playwright_worker.py
│   │   │   └── browser_session.py
│   │   └── jobs/
│   │       ├── generate_daily_plan.py
│   │       └── cleanup_history.py
│   ├── migrations/
│   ├── tests/
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   │   ├── dashboard/
│   │   │   ├── calendar/
│   │   │   ├── recipes/
│   │   │   ├── shopping/
│   │   │   ├── favorites/
│   │   │   ├── history/
│   │   │   └── settings/
│   │   ├── services/
│   │   ├── hooks/
│   │   ├── types/
│   │   └── styles/
│   ├── public/
│   ├── package.json
│   └── vite.config.ts
├── data/
│   ├── xml/
│   │   ├── recipes.xml
│   │   ├── config.xml
│   │   └── exports/
│   └── seed/
├── scripts/
│   ├── create_user.py
│   ├── import_recipes.py
│   ├── export_data.py
│   └── backup_database.py
├── .github/
│   └── workflows/
│       ├── ci.yml
│       ├── daily-meal-plan.yml
│       └── deploy.yml
├── .env.example
├── docker-compose.yml
├── README.md
└── IMPLEMENTATION_PROMPT.md
```

Uprav štruktúru podľa reálnych potrieb, ale zachovaj oddelenie frontend/backend/domain/integrations.

---

# 5. Autentifikácia a bezpečnosť

## 5.1 Účty
- Seed skript vytvorí `patrik` a `partnerka`.
- Verejná registrácia je vypnutá.
- Každý používateľ má presne jeden predvolený profil v MVP.
- Po prihlásení sa profil vyberie automaticky.
- Klient nesmie posielať ľubovoľné `profile_id` a tým získať prístup k cudziemu profilu.
- Backend vždy odvodí vlastníka dát z autentifikovanej session.

## 5.2 Heslá a sessions
- Heslá nikdy neukladaj v plaintext.
- Použi Argon2id, ak je dostupný a vhodný pre runtime; alternatívou je PBKDF2-HMAC-SHA256 cez bezpečne nastavený počet iterácií.
- Každé heslo má vlastný salt.
- Session token generuj kryptograficky bezpečným generátorom.
- V databáze ukladaj hash session tokenu, nie samotný token.
- Cookie: `HttpOnly`, `Secure` v produkcii, `SameSite=Lax` alebo prísnejšie podľa nasadenia, vhodná cesta a expirácia.
- Logout session zneplatní.
- Pridaj ochranu proti brute-force loginu, rate limiting a generické chybové hlásenia.
- Pri mutačných požiadavkách rieš CSRF/Origin kontrolu podľa zvoleného cookie modelu.
- Nepoužívaj localStorage na session tokeny.

## 5.3 Ochrana dát
- Všetky osobné endpointy kontrolujú vlastníctvo.
- Záznamy musia mať `user_id` alebo `profile_id` a backend ho kontroluje pri každom čítaní/zápise.
- Pridaj auditné logy pre prihlásenia, generovanie plánov a prípravu košíkov, ale nikdy neloguj heslá, cookies ani access tokeny.
- API kľúče ukladaj iba do environment secrets.
- Nezverejňuj presnú adresu v HTML/JS bundle, logoch ani verejnom XML.
- Verejné recepty môžu byť dostupné, osobné údaje nie.

---

# 6. Dátový model

Použi SQLAlchemy modely a Alembic migrácie. Všetky tabuľky majú mať primárny kľúč, čas vytvorenia/aktualizácie podľa potreby, indexy a vhodné FK.

## 6.1 Users
- `id`
- `username` unique
- `password_hash`
- `role` (`USER`, `ADMIN`)
- `is_active`
- `created_at`
- `updated_at`

## 6.2 Profiles
- `id`
- `user_id` unique FK users
- `display_name`
- `avatar_url` nullable
- `created_at`
- `updated_at`

## 6.3 ShoppingSettings
- `profile_id` PK/FK
- `street`
- `city`
- `district`
- `postal_code` nullable
- `country_code` default `SK`
- `latitude` nullable
- `longitude` nullable
- `purchase_mode`: `delivery`, `pickup`, `both`
- `search_radius_km` default `5`
- `preferred_stores` JSON
- `excluded_stores` JSON
- `max_stores` default `3`
- `min_net_saving_for_extra_store` default `2.00`
- `include_delivery_fee` boolean
- `include_minimum_order_cost` boolean
- `include_travel_cost` boolean
- `updated_at`

Východiskové nastavenie Patrika:
- adresa: `Gallayova, Bratislava – Dúbravka, Slovensko`,
- spôsob nákupu: `delivery`,
- vyhľadávací dosah: `5 km`,
- preferované obchody: Tesco, BILLA, Lidl, Wolt,
- vylúčený obchod: Kaufland,
- maximálne 3 obchody,
- minimálna čistá úspora na ďalší obchod: 2 €.

Adresa je zatiaľ neúplná. Nepriraďuj jej vymyslené súradnice ani PSČ. Pri reálnom zisťovaní dostupnosti doručenia bude potrebná presnejšia adresa a geokódovanie. Súradnice ukladaj až po overení.

## 6.4 Recipes
Odporúčané polia:
- `id`
- `title`
- `description`
- `meal_type` (breakfast/lunch/snack/dinner/other)
- `instructions` JSON alebo normalizované kroky
- `prep_time_minutes`
- `cook_time_minutes`
- `servings`
- `difficulty`
- `cuisine`
- `diet_tags` JSON
- `image_url` nullable
- `source`
- `is_active`
- `created_at`
- `updated_at`

Výživové hodnoty:
- calories kcal,
- protein_g,
- carbohydrates_g,
- fat_g,
- fiber_g.

## 6.5 Ingredients a RecipeIngredients
Ingrediencia musí mať normalizovaný názov a jednotku:
- `id`, `canonical_name`, `category`, `default_unit`.
- `recipe_id`, `ingredient_id`, `quantity`, `unit`, `optional`, `notes`.
- Podporuj konverziu g/kg, ml/l a kusov iba tam, kde je konverzia bezpečná.
- Nezamieňaj kusy a hmotnosť bez znalosti kusovej hmotnosti.
- Zachovaj pôvodné množstvo a zároveň normalizované množstvo.

## 6.6 MealPlans a MealPlanItems
`MealPlan`:
- `id`
- `plan_date` (jedinečný dátum plánu)
- `status` (`draft`, `published`, `archived`, `failed`)
- `generation_source` (`manual`, `scheduled`, `imported`)
- `created_at`
- `updated_at`

`MealPlanItem`:
- `id`
- `meal_plan_id`
- `recipe_id`
- `meal_type`
- `sort_order`
- `planned_servings`
- `notes` nullable.

Jeden plán obsahuje viac jedál. Podporuj raňajky, obed, olovrant a večeru. História denných plánov musí byť prehliadateľná podľa dátumu.

## 6.7 UserRecipeData
- `profile_id`
- `recipe_id`
- `is_favorite`
- `rating` 1–5 nullable
- `note` nullable
- `updated_at`
- unique `(profile_id, recipe_id)`.

## 6.8 ShoppingPlan, ShoppingListItem, ProductOffer, StoreCart
Nákupný model je detailne špecifikovaný v kapitole 10. Ukladaj snapshot cien a ponúk platných v čase optimalizácie, aby história nebola závislá od neskorších cien.

---

# 7. Recepty, generovanie a história

## 7.1 Požiadavky na denný jedálniček
Východiskové preferencie:
- 4 jednoduché recepty denne,
- prevažne rastlinná strava,
- každý denný plán má obsahovať aspoň jeden mäsový obed, ak používateľ nezmení preferencie,
- ryby, vajcia a mliečne výrobky sú povolené,
- recepty majú byť praktické a vhodné na prípravu pre 2 osoby na 2–3 dni, ak to dáva zmysel,
- uvádzaj počet porcií, množstvá, kroky, čas, náročnosť, kcal a makrá,
- uvádzaj vlákninu, ak sú údaje dostupné,
- vyhýbaj sa opakovaniu receptov podľa histórie.

Požiadavky na porcie musia byť konfigurovateľné. Nepredpokladaj, že každý recept musí mať rovnaký počet porcií.

## 7.2 Generovanie
Vytvor rozhranie `RecipeGenerationProvider`. Konkrétny AI provider je konfigurovateľný. Prompt a výsledok validuj Pydantic schémou. Neplatný výstup neopúšťaj ako publikovaný plán; zaznamenaj chybu a umožni opakovanie.

Generovanie musí:
1. načítať používateľské a globálne preferencie,
2. načítať históriu opakovaných receptov,
3. vytvoriť recepty,
4. skontrolovať povinné jedlá a výživové polia,
5. skontrolovať duplicity v rámci plánu,
6. uložiť plán ako `draft`,
7. po úspešnej validácii publikovať plán,
8. zaznamenať model, prompt verziu, čas a stav generovania.

## 7.3 História a kalendár
Dashboard má mať horizontálnu pásovú navigáciu po dňoch:
- dnešný deň zvýraznený,
- predchádzajúce dni s plánom,
- šípky pre pohyb v čase,
- výber dátumu cez kalendár.

Druhá úroveň filtrov:
- Posledné dni,
- Tento týždeň,
- Tento mesiac,
- Obľúbené.

Po výbere dňa sa zobrazí kompletný jedálniček daného dňa, nie iba názvy receptov. Recepty musia byť otvoriteľné do detailu. Umožni kopírovanie receptu zo staršieho dňa do nového plánu; kopírovanie vytvorí novú položku, nemení pôvodnú históriu.

Históriu nevymazávaj automaticky po 30 dňoch bez explicitného rozhodnutia. Pôvodne sa uvažovalo o 30-dňovej histórii, ale pre prevenciu opakovania a spätné prezeranie je vhodnejšie uchovávať plány dlhodobo. Prípadné čistenie musí byť konfigurovateľné a nesmie odstrániť obľúbené recepty ani používateľské hodnotenia.

---

# 8. Dizajn a UX – Natural Green

Použi smer **Natural Green**, kombinovaný s prehľadnosťou Minimal Clean.

## 8.1 Vizuálny jazyk
- svetlé teplé pozadie (off-white/ivory),
- biele karty,
- prírodná šalviová a tmavozelená,
- jemné zelené plochy na zvýraznenie,
- tmavý text s vysokým kontrastom,
- jemné tiene a decentné okraje,
- zaoblené rohy kariet, nie prehnane,
- fotografie jedál ako dôležitý prvok,
- minimum dekoratívnych ilustrácií, ktoré zaberajú priestor,
- konzistentné rozostupy a typografia.

Orientačná paleta:
- page background: `#F7F8F3`,
- surface: `#FFFFFF`,
- primary green: `#276B43`,
- light green: `#E5F0E3`,
- sage: `#A8BFA5`,
- text: `#202820`,
- muted text: `#687268`,
- border: `#E3E9E0`,
- warning: jemná oranžová,
- error: prístupná červená.

Farby definuj cez CSS variables, nie natvrdo v jednotlivých komponentoch. Dodrž WCAG kontrast, hlavne pri malom texte.

## 8.2 Layout desktop
- Ľavý bočný panel s logom Meal Planner.
- Navigácia: Prehľad, Recepty, Nákup, Obľúbené, História, Nastavenia.
- Dole v sidebare meno a aktívny profil.
- Hlavný obsah s pozdravom a dátumom.
- Vpravo hore tlačidlo „Generovať nový plán“.
- Hlavná oblasť: pás dátumových záložiek, denné recepty a výživové zhrnutie.
- Nákupný plán má byť viditeľný na dashboarde a výrazne ukazovať počet košíkov, celkovú cenu a úsporu.
- Tip dňa môže byť doplnkový panel.

## 8.3 Navigácia medzi dňami
Na dashboarde musí byť horizontálny date-tab systém:
- dnešný deň ako zelená aktívna záložka,
- staršie dni s dostupným plánom,
- dátum a deň v týždni,
- horizontálne posúvanie a šípky,
- kliknutím sa načíta historický plán,
- kalendár na ľubovoľný dátum.

Pod tým druhá skupina filtrov:
- Posledné dni,
- Tento týždeň,
- Tento mesiac,
- Obľúbené.

Záložky musia mať jasný aktívny stav a fungovať na dotykových zariadeniach. Nepoužívaj len malé textové odkazy.

## 8.4 Receptové karty
Každá karta:
- fotografia s jednotným pomerom strán,
- názov receptu,
- typ jedla,
- čas prípravy,
- počet porcií,
- kcal a bielkoviny (ak dostupné),
- obľúbené srdiečko,
- používateľské hodnotenie, ak existuje.

Kliknutím sa otvorí detail receptu s ingredienciami, množstvami, postupom, výživou a tlačidlom pridať do nákupného plánu.

## 8.5 Shopping UI
Nákupná obrazovka musí byť veľmi praktická:
- hore celková cena a čistá úspora,
- porovnanie jedného obchodu s odporúčanou kombináciou,
- samostatné karty košíkov podľa obchodu,
- pri každom produkte názov, balenie, potrebné množstvo, cena, jednotková cena, dostupnosť, overenie ceny a produktový odkaz,
- doprava a minimálna objednávka oddelene,
- možnosť označiť položku „mám doma“,
- možnosť manuálne zmeniť obchod alebo produkt a spustiť optimalizáciu znovu,
- tlačidlo „Pripraviť košík“ pre každý obchod,
- stav automatizácie: čaká, prebieha, pripravené, vyžaduje zásah, zlyhalo.

## 8.6 Mobil
- sidebar nahradiť spodnou navigáciou alebo vysúvacím menu,
- date tabs horizontálne scrollovateľné,
- receptové karty v jednom stĺpci alebo v kompaktnom dvojstĺpci podľa šírky,
- nákupné košíky zobraziť ako skladacie panely,
- tlačidlá dostatočne veľké pre dotyk,
- žiadne horizontálne pretekanie obsahu.

## 8.7 Prístupnosť
- sémantické HTML,
- klávesnicová navigácia,
- viditeľný focus,
- popisy ikon,
- alt text fotografií,
- farba nesmie byť jediný nositeľ stavu,
- formuláre s labelmi a zrozumiteľnými chybami.

---

# 9. Profil a miesto nákupu

Každý používateľ má vlastnú adresu a nastavenia nákupu.

Pre profil Patrik predvyplň:
- ulica: `Gallayova`,
- mesto: `Bratislava`,
- mestská časť: `Dúbravka`,
- krajina: `SK`,
- purchase mode: `delivery`,
- radius: `5 km`.

Adresu považuj za neúplnú. UI musí umožniť doplniť číslo domu, PSČ a prípadne inštrukcie k doručeniu. Nepredstieraj, že obchod doručuje iba preto, že je do 5 km.

Pri vyhľadávaní:
1. geokóduj adresu až po potvrdení používateľom,
2. vyhľadaj prevádzky v okruhu 5 km,
3. samostatne over doručovaciu zónu/availability,
4. ulož čas posledného overenia,
5. pri neznámej dostupnosti zobraz „neoverené“.

Adresa je citlivý údaj. Nezapisuj ju do verejného XML, Git histórie, klientskych logov ani verejných URL.

---

# 10. Nákupný systém – najdôležitejšia časť

Táto kapitola je kľúčová. Implementuj nákupný proces ako samostatný modul s jasnými dátovými modelmi, stavmi, algoritmom a testami.

## 10.1 Cieľ

Zo všetkých ingrediencií v zvolených receptoch zostaviť jeden konsolidovaný zoznam, získať reálne produktové ponuky v dostupných obchodoch a vytvoriť najlacnejšiu rozumnú kombináciu košíkov.

Pravidlá:
- minimálna čistá úspora pri pridaní ďalšieho obchodu: **2,00 €**,
- maximálny počet obchodov: **3**,
- default je jeden obchod,
- druhý alebo tretí obchod sa pridá iba vtedy, ak zníži celkové náklady aspoň o 2,00 € oproti najlepšiemu prípustnému riešeniu s menším počtom obchodov,
- započítavaj dopravu, poplatky, minimálnu objednávku a ďalšie známe náklady,
- nezapočítavaj vymyslené alebo neznáme poplatky ako nulu bez označenia,
- neponúkaj nedostupné produkty ako realizovateľný nákup,
- nevyberaj horšiu náhradu iba preto, že je lacnejšia,
- maximálne tri obchody aj v prípade, že rozdelenie na viac obchodov by bolo o pár centov lacnejšie.

## 10.2 Celý proces vytvorenia košíka

### Krok 1 – výber zdrojových receptov
Používateľ môže vybrať:
- aktuálny denný plán,
- viacero dní,
- vybrané recepty,
- vlastný nákupný zoznam.

Každý zdrojový recept sa prepočíta na požadovaný počet porcií. Zachovaj pôvodné množstvá a zaznamenaj faktor škálovania.

### Krok 2 – konsolidácia ingrediencií
Zlúč ingrediencie podľa canonical ingredient ID, nie iba podľa textového názvu.

Príklad:
- recept A: cibuľa 150 g,
- recept B: cibuľa 100 g,
- recept C: cibuľa 1 kus.

Tieto množstvá nemožno bez znalosti kusovej hmotnosti automaticky sčítať. Systém musí:
- zjednotiť kompatibilné jednotky,
- zachovať samostatné množstvá pri nekompatibilných jednotkách,
- prípadne použiť overený konverzný faktor,
- označiť nejednoznačné ingrediencie na manuálnu kontrolu.

Pri konsolidácii odpočítaj množstvá označené používateľom ako „mám doma“. Nikdy neodpočítavaj zásoby automaticky bez používateľského potvrdenia.

Výsledkom je `ShoppingList` so zoznamom potrebných ingrediencií a požadovaných množstiev.

### Krok 3 – produktové vyhľadávanie a matching
Pre každú ingredienciu hľadaj vhodné produkty v povolených obchodoch.

Vytvor `ProductMatcher`, ktorý porovná:
- názov a synonymá,
- kategóriu,
- značku, ak je požadovaná,
- veľkosť balenia,
- jednotku,
- zloženie a vlastnosti,
- kvalitatívne požiadavky,
- alergény alebo diétne obmedzenia.

Produktový match musí mať skóre a dôvody. Rozlišuj:
- `EXACT_MATCH`,
- `GOOD_ALTERNATIVE`,
- `WEAK_MATCH`,
- `NO_MATCH`.

Slabé zhody nesmú byť automaticky vybrané bez upozornenia.

### Krok 4 – výpočet potrebného počtu balení
Pri každej ponuke vypočítaj počet celých balení:

`packages_needed = ceil(required_quantity / package_quantity)`

`purchase_cost = packages_needed * package_price`

Zároveň vypočítaj:
- kúpené množstvo,
- spotrebované množstvo,
- zostávajúce množstvo,
- cenu za základnú jednotku (€/kg, €/l, €/ks),
- cenu spotrebovaného množstva iba ako informatívnu hodnotu.

Do ceny košíka sa započítava cena celých balení, nie iba pomerná cena spotrebovanej časti. Zvyšky možno zobraziť ako informáciu o zásobe, ale nesmú umelo znižovať cenu platby.

### Krok 5 – zber cien a dostupnosti
Každá `ProductOffer` musí obsahovať:
- store ID,
- store location ID, ak existuje,
- product ID,
- názov produktu,
- URL produktu,
- cenu,
- menu,
- veľkosť balenia,
- jednotku,
- dostupnosť,
- cenu za jednotku,
- zdroj ceny,
- čas získania,
- čas platnosti alebo expiráciu,
- stav overenia,
- prípadnú promo cenu a podmienky akcie.

Stavy ceny:
- `VERIFIED_LIVE`,
- `VERIFIED_RECENT`,
- `ESTIMATED` (len ak je to výslovne povolené, defaultne nepoužívať na finálne odporúčanie),
- `UNKNOWN`,
- `EXPIRED`.

Finálne odporúčanie musí jasne rozlišovať overené a neoverené údaje. Ak nie je možné získať cenu, zobraz „Cena neoverená“ a nevymýšľaj číslo.

### Krok 6 – náklady obchodu a doručenia
Pre každý obchod/košík zisti:
- cenu produktov,
- cenu doručenia,
- servisný/poplatkový príplatok,
- príplatok za malé objednávky,
- minimálnu hodnotu objednávky,
- prípadné zľavy,
- prípadné členské výhody len ak sú v profile výslovne nastavené.

`cart_total = products_total + delivery_fee + service_fee + small_order_fee + other_known_fees - discounts`

Ak je minimálna objednávka nedosiahnutá:
- košík je neplatný, alebo
- vypočítaj presný dodatočný náklad iba vtedy, ak existuje reálny spôsob doplnenia nákupu.
Nepridávaj fiktívne produkty len na dosiahnutie minima.

Pri neznámom poplatku nastav stav košíka `COST_INCOMPLETE`. Taký košík nesmie byť označený za definitívne najlacnejší.

### Krok 7 – generovanie kandidátnych rozdelení
Vytvor kandidátov pre 1, 2 a 3 obchody.

Optimalizátor musí nájsť kombináciu obchodov a produktových ponúk, ktorá:
- pokryje všetky povinné ingrediencie,
- rešpektuje dostupnosť,
- rešpektuje minimálne objednávky,
- rešpektuje maximálny počet obchodov,
- minimalizuje celkovú cenu.

Pri menšom počte obchodov možno použiť enumeráciu kombinácií obchodov. Pri väčšom počte produktov použi optimalizačný solver (napr. OR-Tools CP-SAT/MIP) alebo dobre testovanú vlastnú optimalizáciu.

Neimplementuj len greedy výber najlacnejšej ceny pre každú ingredienciu. Ten často vytvorí zbytočne veľa košíkov a ignoruje dopravu.

### Krok 8 – pravidlo čistého prínosu ďalšieho obchodu
Vypočítaj:
- `best_1`: najlacnejší realizovateľný nákup s jedným obchodom,
- `best_2`: najlacnejší realizovateľný nákup s najviac dvoma obchodmi,
- `best_3`: najlacnejší realizovateľný nákup s najviac tromi obchodmi.

Používaj náklady vrátane známych poplatkov.

Rozhodovanie:
1. Začni s najlepším realizovateľným variantom s jedným obchodom.
2. Ak `best_1.total - best_2.total >= 2.00`, povoľ dvoj-obchodový variant.
3. Ak bol dvoj-obchodový variant prijatý a `best_2.total - best_3.total >= 2.00`, povoľ troj-obchodový variant.
4. Inak zostaň pri predchádzajúcom variante.
5. Ak neexistuje realizovateľný variant s jedným obchodom, vyhodnoť dvoj- a troj-obchodové riešenia podľa rovnakých pravidiel, ale jasne označ, že ide o riešenie z dôvodu pokrytia dostupnosti, nie o dobrovoľnú optimalizáciu.
6. Ak je cena alebo poplatok neznámy, výsledok označ ako neúplný a nevyhlasuj ho za overene najlacnejší.

Prahová úspora sa počíta pri každom ďalšom obchode oproti aktuálne vybranému riešeniu s menším počtom obchodov. Nie oproti pôvodnému nákupu.

Príklad:
- 1 obchod: 47,00 €,
- 2 obchody: 45,00 € – úspora 2,00 €, druhý obchod sa oplatí,
- 3 obchody: 44,00 € – ďalšia úspora iba 1,00 €, tretí obchod sa nepridá.
Výsledok: 2 obchody za 45,00 €.

### Krok 9 – nákupný plán a košíky
Po optimalizácii vytvor nemenný snapshot:
- celkový zoznam potrebných ingrediencií,
- priradenie každej ingrediencie k produktu,
- obchod a konkrétnu prevádzku,
- množstvo a počet balení,
- cenu a stav overenia,
- všetky poplatky,
- výsledné košíky,
- porovnanie s baseline,
- čistú úsporu,
- dôvody rozhodnutia.

Košík musí byť možné pripraviť samostatne pre každý obchod.

### Krok 10 – manuálne úpravy
Používateľ musí vedieť:
- zmeniť produkt,
- zmeniť obchod,
- označiť ingredienciu ako „mám doma“,
- upraviť množstvo,
- vylúčiť produkt,
- povoliť alebo zakázať alternatívu,
- spustiť optimalizáciu znovu.

Manuálna zmena musí byť označená ako používateľská voľba a nesmie byť potichu prepísaná ďalším automatickým výpočtom. Ulož verziu optimalizácie a históriu zmien.

---

# 11. Nákupné doménové modely

Odporúčané entity:

## ShoppingPlan
- `id`
- `created_by_user_id`
- `profile_id`
- `status`: `draft`, `collecting_offers`, `optimizing`, `ready`, `incomplete`, `failed`, `archived`
- `source_type`: `meal_plan`, `selected_recipes`, `manual`
- `source_ids` JSON
- `currency`
- `baseline_total`
- `optimized_total`
- `net_saving`
- `selected_store_count`
- `optimization_config_snapshot` JSON
- `created_at`
- `updated_at`

## ShoppingListItem
- `id`
- `shopping_plan_id`
- `ingredient_id`
- `display_name`
- `required_quantity`
- `required_unit`
- `quantity_owned`
- `quantity_to_buy`
- `is_optional`
- `user_excluded`
- `notes`

## ProductOffer
- `id`
- `shopping_list_item_id`
- `store_id`
- `store_location_id`
- `external_product_id`
- `product_name`
- `product_url`
- `package_quantity`
- `package_unit`
- `package_price`
- `unit_price`
- `currency`
- `availability_status`
- `match_score`
- `match_type`
- `price_status`
- `price_source`
- `verified_at`
- `expires_at`
- `raw_metadata` JSON

## Store
- `id`
- `code`
- `name`
- `integration_type`
- `is_enabled`

## StoreLocation
- `id`
- `store_id`
- `external_location_id`
- `name`
- `address`
- `latitude`
- `longitude`
- `delivery_available`
- `availability_checked_at`

## StoreCart
- `id`
- `shopping_plan_id`
- `store_id`
- `store_location_id`
- `status`
- `products_total`
- `delivery_fee`
- `service_fee`
- `small_order_fee`
- `discount_total`
- `other_fees`
- `total`
- `cost_status`
- `checkout_url` nullable
- `prepared_at`

## StoreCartItem
- `id`
- `store_cart_id`
- `shopping_list_item_id`
- `product_offer_id`
- `quantity_packages`
- `package_price`
- `line_total`
- `is_user_selected`

## OptimizationRun
- `id`
- `shopping_plan_id`
- `algorithm_version`
- `input_snapshot`
- `candidate_results`
- `selected_result`
- `status`
- `started_at`
- `finished_at`
- `error_message`

Všetky ceny ukladaj ako Decimal/Numeric, nie float. Pri serializácii do JSON používaj presné desatinné hodnoty.

---

# 12. Integrácie obchodov a Wolt

## 12.1 Abstrakcia obchodov

Definuj jednotné rozhranie, napríklad:

```python
class StoreAdapter(Protocol):
    async def search_products(self, query, location): ...
    async def get_product_details(self, product_id, location): ...
    async def get_price(self, product_id, location): ...
    async def check_availability(self, product_id, location): ...
    async def get_delivery_info(self, address): ...
    async def prepare_cart(self, items, session=None): ...
```

Nie každý obchod musí podporovať všetky operácie. Každá metóda musí vedieť vrátiť `NOT_SUPPORTED` alebo `UNKNOWN`; nepredstieraj integráciu, ktorá neexistuje.

Začni s:
- Wolt,
- Tesco,
- BILLA,
- Lidl.

Kaufland je vylúčený z preferovaných obchodov.

## 12.2 Wolt – realistické očakávania

Neexistuje potvrdená všeobecne dostupná zákaznícka API operácia, ktorá by bežnej externej aplikácii umožnila ľubovoľne vyhľadávať potraviny a pridávať ich do osobného Wolt košíka. Oficiálne partnerské/merchant API nie je to isté ako zákaznícke cart API.

Preto:
- najskôr hľadaj oficiálnu podporovanú integráciu a podmienky,
- nepredpokladaj, že merchant/Drive API vie meniť zákaznícky košík,
- nepoužívaj neoficiálne interné endpointy bez jasného právneho a technického posúdenia,
- v MVP poskytuj produktové odkazy, ak sú dostupné, a manuálnu prípravu nákupu,
- Playwright implementuj ako experimentálny adaptér oddelený od jadra.

## 12.3 Playwright režim

Používateľ chce vidieť, čo automatizácia robí. Prvý prototyp preto používa **headed** režim (viditeľné okno prehliadača), nie headless.

Navrhovaný tok:
1. Používateľ v Meal Planner klikne „Pripraviť košík vo Wolte“.
2. Backend vytvorí job s konkrétnym košíkom.
3. Lokálny browser worker dostane job.
4. Otvorí podporovanú stránku v samostatnom Chromium profile.
5. Používateľ sa prihlási ručne, ak je to potrebné.
6. Automatizácia vyhľadáva produkty a pridáva ich do košíka, iba ak je taký postup technicky a zmluvne prípustný.
7. Pri nečakanej stránke, CAPTCHA, chybe prihlásenia alebo nejednoznačnom produkte sa zastaví a požiada o zásah.
8. Zobrazí súhrn pripraveného košíka.
9. Používateľ skontroluje produkty, cenu, adresu a dopravu.
10. Používateľ sám vykoná checkout a platbu.

Nikdy:
- neukladaj heslo do kódu ani logov,
- neobchádzaj CAPTCHA alebo bezpečnostné mechanizmy,
- neodosielaj objednávku automaticky,
- neukladaj platobné údaje,
- nepredstieraj úspech, ak produkt nebol potvrdene pridaný.

## 12.4 Lokálny worker verzus hosting

Playwright s viditeľným browserom je najspoľahlivejšie spúšťať na používateľovom počítači. Browser worker preto môže byť samostatný lokálny proces, ktorý sa pripája k backendu cez autentifikované API alebo bezpečný polling.

Nespúšťaj browser automatizáciu automaticky na serveri bez explicitného rozhodnutia. Cloud hosting nemusí podporovať GUI/headed browser a Chromium môže byť náročný na RAM/CPU.

Pre budúcnosť definuj `CartPreparationProvider`:
- `ManualLinkProvider`,
- `PlaywrightLocalProvider`,
- neskôr `OfficialStoreApiProvider`, ak bude podporovaný.

Frontend sa nesmie zaujímať o to, ktorý provider je použitý.

## 12.5 Stavový automat prípravy košíka
- `NOT_STARTED`
- `QUEUED`
- `BROWSER_STARTING`
- `WAITING_FOR_LOGIN`
- `SEARCHING_PRODUCTS`
- `ADDING_PRODUCTS`
- `NEEDS_USER_REVIEW`
- `READY_FOR_CHECKOUT`
- `FAILED`
- `CANCELLED`

Stav `READY_FOR_CHECKOUT` znamená, že košík je pripravený na kontrolu; neznamená objednaný alebo zaplatený nákup.

---

# 13. API návrh

Použi verzovanie `/api/v1`.

Príklady endpointov:

## Auth
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/logout`
- `GET /api/v1/auth/me`

## Profile
- `GET /api/v1/profile`
- `PATCH /api/v1/profile`
- `GET /api/v1/profile/shopping-settings`
- `PATCH /api/v1/profile/shopping-settings`

## Meal plans
- `GET /api/v1/meal-plans?from=YYYY-MM-DD&to=YYYY-MM-DD`
- `GET /api/v1/meal-plans/{id}`
- `GET /api/v1/meal-plans/by-date/{date}`
- `POST /api/v1/meal-plans/generate`
- `POST /api/v1/meal-plans/{id}/copy-recipe`

## Recipes
- `GET /api/v1/recipes`
- `GET /api/v1/recipes/{id}`
- `POST /api/v1/recipes`
- `PATCH /api/v1/recipes/{id}`

## Favorites and ratings
- `GET /api/v1/favorites`
- `PUT /api/v1/recipes/{id}/user-data`
- `DELETE /api/v1/favorites/{recipe_id}`

## Shopping
- `POST /api/v1/shopping-plans`
- `GET /api/v1/shopping-plans`
- `GET /api/v1/shopping-plans/{id}`
- `POST /api/v1/shopping-plans/{id}/collect-offers`
- `POST /api/v1/shopping-plans/{id}/optimize`
- `PATCH /api/v1/shopping-plans/{id}/items/{item_id}`
- `POST /api/v1/shopping-plans/{id}/reoptimize`
- `POST /api/v1/shopping-plans/{id}/carts/{cart_id}/prepare`
- `GET /api/v1/shopping-plans/{id}/jobs/{job_id}`

Endpointy musia validovať vstupy, kontrolovať vlastníctvo a vracať konzistentné chybové odpovede. Dlhé úlohy majú vracať job ID a stav, nie blokovať HTTP request.

---

# 14. Background jobs a plánované generovanie

Denné generovanie musí byť oddelené od web requestu.

Možnosti:
- lokálne: APScheduler alebo samostatný worker proces,
- hosting: GitHub Actions cron alebo hostingový scheduler.

GitHub Actions:
- plánované generovanie,
- manuálne `workflow_dispatch`,
- spúšťanie testov,
- build a deploy.

Čas plánovania je 18:00 Europe/Bratislava. GitHub Actions cron pracuje v UTC a nemení automaticky čas podľa letného/zimného času. Rieš to buď plánovaním s vedomou DST stratégiou, alebo externým schedulerom pracujúcim s timezone. Neuvádzaj, že jednoduchý UTC cron vždy zodpovedá 18:00 lokálne.

AI API key musí byť v GitHub Secrets alebo serverových secrets. Manuálne generovanie z webu musí ísť cez autentifikovaný backend endpoint, ktorý spustí job. GitHub token nesmie byť vo frontende. Ak sa používa GitHub workflow dispatch, token s minimálnymi oprávneniami drž iba na serveri.

Generovanie musí byť idempotentné: opakované spustenie pre rovnaký dátum nesmie vytvoriť nekontrolované duplicity.

---

# 15. Testovanie

## 15.1 Unit testy
- konverzia jednotiek,
- konsolidácia ingrediencií,
- výpočet počtu balení,
- výpočet ceny košíka,
- výpočet poplatkov,
- product matching,
- optimalizácia 1/2/3 obchodov,
- threshold 2 €,
- handling unknown prices,
- handling unavailable products.

## 15.2 Povinné testovacie scenáre optimalizátora

1. Jeden obchod je najlacnejší – vyber jeden.
2. Druhý obchod ušetrí presne 2,00 € – pridať druhý.
3. Druhý obchod ušetrí 1,99 € – nepridať druhý.
4. Tretí obchod ušetrí 2,00 € oproti vybraným dvom – pridať tretí.
5. Tretí obchod ušetrí 1,99 € – nepridať tretí.
6. Tretí obchod by znížil cenu, ale prekročil limit troch – nesmie byť vybraný.
7. Lacnejšie produkty v druhom obchode sú prevážené dopravou – druhý obchod nepridať.
8. Minimálna objednávka nie je splnená – riešenie musí byť neplatné alebo musí explicitne dopočítať reálny náklad.
9. Jedna ingrediencia nie je dostupná – označiť nákup ako incomplete alebo nájsť prijateľnú alternatívu.
10. Cena je unknown – nevyhlasovať riešenie za overene najlacnejšie.
11. Balenie je väčšie ako potrebné množstvo – účtovať celé balenie.
12. Dve receptové položky majú rovnakú ingredienciu – zlúčiť ich správne.
13. Jednotky nie sú kompatibilné – neprevádzať ich nasilu.
14. Používateľ manuálne uzamkne produkt – optimalizátor ho nesmie potichu zmeniť.
15. Žiadny obchod nepokrýva všetky ingrediencie – nájsť realizovateľnú kombináciu maximálne troch obchodov, ak existuje.

## 15.3 Integration testy
- login a logout,
- prístup používateľa k vlastným dátam,
- zákaz prístupu k dátam druhého používateľa,
- vytvorenie denného plánu,
- načítanie historického dňa,
- vytvorenie nákupného plánu z receptov,
- uloženie snapshotu cien,
- príprava samostatných košíkov.

## 15.4 Frontend testy
- navigácia medzi dňami,
- otvorenie receptu,
- označenie obľúbeného,
- úprava nákupnej položky,
- opätovná optimalizácia,
- zobrazenie stavu Playwright jobu,
- responzívne zobrazenie.

---

# 16. Logovanie, monitoring a odolnosť

- Používaj štruktúrované logy.
- Každý background job má vlastné ID.
- Pri chybe ulož bezpečný error summary a stack trace do serverových logov.
- Nepíš do logov heslá, cookies, tokeny, presné adresy ani platobné údaje.
- Externé API volania majú timeouty a obmedzené retry.
- Retry používaj iba pri idempotentných operáciách.
- Pri cenách eviduj timestamp a zdroj.
- Zlyhanie jedného obchodu nesmie zhodiť celý nákupný plán; ostatné obchody sa môžu vyhodnotiť.
- Pri neúplných dátach zobraz varovanie namiesto vymysleného výsledku.
- Zálohuj databázu a XML dáta.
- Pridaj health endpoint `/health`.

---

# 17. Implementačné fázy

Implementuj postupne a po každej fáze nechaj aplikáciu spustiteľnú.

## Fáza 1 – kostra projektu
- repository layout,
- FastAPI,
- React/Vite,
- konfigurácia `.env`,
- Docker,
- SQLite + SQLAlchemy + Alembic,
- health endpoint,
- základné testy a README.

## Fáza 2 – autentifikácia a profily
- seed účtov Patrik a partnerka,
- login/logout,
- bezpečné session cookies,
- profil,
- nákupná adresa a nastavenia,
- testy izolácie používateľských dát.

## Fáza 3 – recepty a jedálničky
- receptový katalóg,
- import/export XML,
- denný plán,
- detail receptu,
- výživové údaje,
- dátumové záložky,
- história,
- obľúbené, hodnotenia a poznámky.

## Fáza 4 – nákupný zoznam
- výber jedálničkov/receptov,
- konsolidácia ingrediencií,
- množstvá a jednotky,
- označenie „mám doma“,
- manuálne úpravy.

## Fáza 5 – produktové ponuky
- store adapter interface,
- mock/test adapter s fixture dátami,
- produktový matching,
- balenia,
- ceny,
- dostupnosť,
- náklady doručenia,
- stav overenia.

Najprv použi mock dáta v testoch, ale v UI ich jasne označ ako demo. Nikdy ich nezobrazuj ako aktuálne reálne ceny.

## Fáza 6 – optimalizátor
- algoritmus pre 1–3 obchody,
- čistá úspora 2 €,
- celkové náklady,
- minimálna objednávka,
- neznáme ceny/poplatky,
- manuálne uzamknuté položky,
- detailné testy.

## Fáza 7 – košíky a integrácie
- StoreCart model,
- link provider,
- príprava košíkov,
- Wolt/obchodné adaptéry podľa reálnych možností,
- Playwright headed worker ako experiment,
- zastavenie pred checkoutom.

## Fáza 8 – generovanie a automatizácia
- AI provider,
- manuálne generovanie,
- plánované generovanie,
- história proti opakovaniu,
- background jobs.

## Fáza 9 – produkčné nasadenie
- Docker build,
- produkčná DB,
- secrets,
- HTTPS,
- persistent storage,
- zálohy,
- CI/CD,
- health checks,
- monitoring.

---

# 18. Akceptačné kritériá MVP

MVP je hotové, keď:

1. Aplikácia sa spustí lokálne jedným zdokumentovaným postupom.
2. Dá sa prihlásiť ako Patrik aj partnerka.
3. Každý používateľ vidí vlastné osobné nastavenia a hodnotenia.
4. Obaja vidia spoločné denné jedálničky.
5. Používateľ vie prechádzať medzi dňami cez dátumové záložky a kalendár.
6. Vie otvoriť recept z minulého dňa.
7. Vie recept označiť ako obľúbený a ohodnotiť.
8. Vie vytvoriť nákupný zoznam z viacerých receptov.
9. Ingrediencie sa správne konsolidujú.
10. Systém rozlišuje celé balenia a potrebné množstvá.
11. Optimalizátor vie vyhodnotiť 1, 2 a 3 obchody.
12. Druhý obchod pridá iba pri čistej úspore aspoň 2 €.
13. Tretí obchod pridá iba pri ďalšej čistej úspore aspoň 2 €.
14. Celková cena zahŕňa známe náklady na dopravu a poplatky.
15. Neznáme ceny a poplatky sú viditeľne označené.
16. Výsledok obsahuje samostatné košíky pre jednotlivé obchody.
17. Používateľ vie manuálne upraviť produkty a spustiť optimalizáciu znova.
18. Príprava košíka nikdy automaticky nepotvrdí objednávku ani platbu.
19. Aplikácia má testy optimalizátora a autentifikácie.
20. Aplikáciu možno zabaliť do Dockeru a nasadiť na hosting podporujúci Python ASGI a perzistentnú databázu bez prepisu business logiky.

---

# 19. Pravidlá pre implementačného agenta

- Nepokúšaj sa implementovať všetky fázy naraz.
- Najskôr skontroluj repozitár a existujúci kód.
- Pred implementáciou vytvor krátky plán a zoznam súborov, ktoré pribudnú alebo sa zmenia.
- Vytváraj malé, testovateľné moduly.
- Nepíš business logiku do FastAPI endpointov ani React komponentov.
- Nepoužívaj globálne premenné na stav používateľa.
- Všetky dátumy ukladaj jednoznačne; dátum jedálnička je lokálny kalendárny dátum `Europe/Bratislava`.
- Časové značky ukladaj v UTC a zobrazuj v lokálnom časovom pásme.
- Peniaze počítaj cez Decimal/Numeric.
- Jednotky spracúvaj cez explicitnú konverznú vrstvu.
- Každá externá integrácia musí mať timeout, logovanie a graceful failure.
- Mock dáta musia byť jasne označené.
- Nesmieš tvrdiť, že Wolt alebo iný obchod je integrovaný, kým neexistuje funkčný a overený adaptér.
- Nesmieš vytvárať fiktívne produktové URL, ceny, prevádzky ani dostupnosť.
- Pri nejasnom správaní sa rozhodni konzervatívne a zaznamenaj predpoklad do dokumentácie.
- Po každej fáze spusti testy a aktualizuj README.
- Na konci každej fázy uveď: čo bolo implementované, ako to spustiť, aké testy prešli a čo zostáva.

**Prvý implementačný krok:** preskúmaj existujúci projekt. Ak je prázdny, vytvor kostru podľa kapitoly 4 a dokonči Fázu 1. Nezačínaj Wolt automatizáciou skôr, než budú hotové dátové modely nákupného zoznamu, produktových ponúk, optimalizácie a košíkov.
