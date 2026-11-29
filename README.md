# Meal Planner

Webová aplikácia na plánovanie denných jedálničkov a (v neskorších fázach) prípravu nákupných košíkov. Pozadie a cieľ projektu popisuje [SPEC.md](SPEC.md), rozpis práce [PLAN.md](PLAN.md).

## Stav projektu

**Fáza 2 - autentifikácia a profily.** Dá sa spustiť, vytvoriť dva účty, prihlásiť sa a upraviť profil a nákupné nastavenia. Produktová logika stále neexistuje.

Implementované:
- z Fázy 1: backend FastAPI (`GET /health` na koreni), konfigurácia cez `.env`, SQLite + SQLAlchemy + Alembic, frontend React + TypeScript + Vite, Dockerfile a `docker-compose.yml`, GitHub Actions CI, testy,
- účty `patrik` a `partnerka` vytvorené seed skriptom (bez verejnej registrácie), hashovanie hesiel Argon2id,
- prihlásenie a odhlásenie cez HttpOnly session cookie, Origin kontrola pri mutáciách, rate limiting prihlásenia,
- profil (zobrazované meno, avatar URL) a nákupné nastavenia (adresa, inštrukcie k doručeniu, režim nákupu, obchody, limity), každý používateľ vidí a mení iba svoje dáta,
- frontend: obrazovka prihlásenia a stránka Nastavenia.

**Stále neimplementované:** recepty, jedálničky, nákupný zoznam, produktové ponuky, ceny, optimalizátor, košíky, AI generovanie. **Žiadna integrácia obchodov ani Wolt neexistuje** a nič v projekte sa netvári ako integrované. Premenné `WOLT_AUTOMATION_ENABLED`, `PLAYWRIGHT_HEADLESS` a `AI_PROVIDER` / `AI_API_KEY` sa zatiaľ nikde nepoužívajú; sú len pripravené v konfigurácii. Súradnice sa nezapisujú (geokódovanie nie je implementované), API ich vracia ako `null`.

## Štruktúra repozitára

```
backend/            FastAPI aplikácia
  app/              main.py, api/ (health, v1: auth, profile), core/ (config, logging,
                    exceptions, security), db/ (base, session, models), repositories/,
                    services/ (autentifikácia, profil, seed, rate limiter)
  migrations/       Alembic migrácie (alembic.ini je v backend/)
  tests/            pytest testy
  Dockerfile        multi-stage image (build frontendu + backend)
  requirements.txt
frontend/           React + TypeScript + Vite (src/, public/, package.json)
data/               xml/ (prázdna kostra recipes.xml, config.xml, exports/),
                    seed/ (vzor patrik_shopping_defaults.example.json; lokálny súbor v seed/local/ je mimo Gitu)
scripts/            create_user.py (seed účtov)
.github/workflows/  ci.yml
docker-compose.yml
.env.example        vzor konfigurácie
SPEC.md, PLAN.md    špecifikácia a plán
```

## Lokálne spustenie

Požiadavky: Python 3.11+ a Node 22.22.2+ (alebo 24.15+) s npm (`frontend/package.json` má `engines`, `frontend/.nvmrc` obsahuje `22.22.2`). Všetky príkazy vychádzajú z koreňa projektu. Príkazy sú v dvoch variantoch: Linux/macOS (bash) a Windows (PowerShell).

### Konfigurácia

```bash
cp .env.example .env
```

```powershell
Copy-Item .env.example .env
```

`.env` je voliteľný (premenné majú defaulty) a nepatrí do Gitu. Číta sa z koreňa projektu.

### Backend

Linux/macOS:

```bash
cd backend
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Windows (PowerShell):

```powershell
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Ak PowerShell odmietne spustiť aktivačný skript (execution policy), povoľ skripty pre aktuálnu reláciu: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned`.

Kontrola: `curl http://localhost:8000/health` (v PowerShelli `curl.exe http://localhost:8000/health`).

Predvolená SQLite databáza je `<koreň projektu>/data/meal_planner.db` (absolútna cesta, nezávislá od aktuálneho adresára, z ktorého príkazy spúšťaš). Vzniká z prázdnej `DATABASE_URL` a `DATA_DIR` (relatívny `DATA_DIR` sa vzťahuje na koreň projektu, nie na cwd); adresár sa vytvorí automaticky.

### Frontend (vývoj)

V druhom termináli, pri bežiacom backende:

```bash
cd frontend
npm install
npm run dev
```

Vite dev server beží na `http://localhost:5173` a proxuje `/api` a `/health` na `http://localhost:8000`. Príkazy sú rovnaké v bash aj PowerShelli.

Na čistú inštaláciu podľa lock súboru (ako v CI) použi `npm ci`. `frontend/package-lock.json` obsahuje voliteľné natívne balíky pre Windows (x64) aj Linux (x64), takže ten istý lock funguje na oboch systémoch.

Ak sa pri `npm run dev`, `npm test` alebo `npm run build` objaví chyba s natívnym bindingom `rolldown` (napr. `Cannot find native binding`), aktualizuj Node na 22.22.2+ (alebo 24.15+), zmaž `frontend/node_modules` (PowerShell: `Remove-Item -Recurse -Force node_modules`, bash: `rm -rf node_modules`) a spusti znova `npm install`.

### Frontend servovaný cez FastAPI

```bash
cd frontend
npm install
npm run build
```

Ak existuje `frontend/dist`, backend ho servuje na `/` (štart backendu podľa vyššie). Bez `frontend/dist` funguje backend iba ako API.

## Vytvorenie účtov

Verejná registrácia neexistuje (žiadny endpoint na vytvorenie používateľa). Účty `patrik` a `partnerka` (rola `USER`) vytvára lokálne skript `scripts/create_user.py`. Heslo sa nikdy neberie z argumentov príkazového riadku; skript prijíma iba `--username` (voliteľný zoznam, predvolene obaja). Heslo má mať aspoň 12 znakov a nesmie sa rovnať menu.

Najprv musia byť aplikované migrácie (`alembic upgrade head` v `backend/`, viď Backend) a musí byť aktívne virtuálne prostredie. Skript spúšťaj z koreňa projektu.

**Interaktívne (odporúčané, bash aj PowerShell):** skript si heslo vypýta cez `getpass` (s potvrdením, na obrazovke sa nezobrazí).

```bash
python scripts/create_user.py
```

```powershell
python scripts\create_user.py
```

**Cez premenné prostredia** `MEAL_PLANNER_PASSWORD_PATRIK` a `MEAL_PLANNER_PASSWORD_PARTNERKA` (použijú sa napr. v neinteraktívnom režime; skript ich po prečítaní odstráni z prostredia svojho procesu). Hodnotu načítaj bez zobrazenia a nastav ju iba pre toto spustenie:

```bash
read -rs -p "Heslo pre patrik: " MEAL_PLANNER_PASSWORD_PATRIK && echo
read -rs -p "Heslo pre partnerka: " MEAL_PLANNER_PASSWORD_PARTNERKA && echo
export MEAL_PLANNER_PASSWORD_PATRIK MEAL_PLANNER_PASSWORD_PARTNERKA
python scripts/create_user.py
unset MEAL_PLANNER_PASSWORD_PATRIK MEAL_PLANNER_PASSWORD_PARTNERKA
```

Vytvoriť iba jeden účet: `python scripts/create_user.py --username partnerka`. Existujúci účet sa preskočí ("už existuje"); heslo sa nikdy neprepisuje a reset hesla nie je implementovaný. Skript vypisuje iba "vytvorený" / "už existuje" (a prípadné upozornenie o adrese), nikdy heslo ani hash. Ak chýbajú tabuľky, skončí chybou s návratovým kódom 2 a pokynom spustiť `alembic upgrade head`.

**Upozornenie:** heslá nepatria do `.env`, do histórie shellu (nepíš ich do príkazov), do kódu ani do Gitu. Premenné `MEAL_PLANNER_PASSWORD_*` a `MEAL_PLANNER_SEED_*` nie sú v `.env.example` a nečíta ich aplikácia, iba seed skript.

Účet `patrik` dostane aj nákupné nastavenia s východiskami podľa SPEC kap. 6.3 (režim `delivery`, polomer 5 km, preferované obchody Tesco, BILLA, Lidl, Wolt, vylúčený Kaufland, najviac 3 obchody, minimálna čistá úspora 2.00 EUR). Účet `partnerka` riadok nastavení pri seede nemá; vznikne s neutrálnymi hodnotami pri jej prvom uložení v Nastaveniach. Nehodnotové východiská sú v kóde (`backend/app/services/seed_service.py`), adresa nie.

### Východisková adresa (lokálny súbor mimo Gitu)

Východisková nákupná adresa Patrika je osobný údaj a do Gitu sa nikdy neukladá (ani do kódu, testov, migrácií či README). Seed ju číta z lokálneho súboru, ktorý je v `.gitignore` (`data/seed/local/`), alebo z premenných prostredia. Platí to aj pre seedovanie na novom stroji.

1. Vytvor adresár:

   ```bash
   mkdir -p data/seed/local
   ```

   ```powershell
   New-Item -ItemType Directory -Force data\seed\local
   ```

2. Skopíruj vzor (v Gite je iba vzor s neutrálnymi zástupnými hodnotami):

   ```bash
   cp data/seed/patrik_shopping_defaults.example.json data/seed/local/patrik_shopping_defaults.json
   ```

   ```powershell
   Copy-Item data\seed\patrik_shopping_defaults.example.json data\seed\local\patrik_shopping_defaults.json
   ```

3. Vo vlastnom editore uprav hodnoty v skopírovanom súbore. Vzor vyzerá takto (zástupné hodnoty, nie skutočná adresa):

   ```json
   {"street": "Ulica", "city": "Mesto", "district": "Mestská časť", "country_code": "SK"}
   ```

   `street` je ulica vrátane čísla domu, `country_code` sú dve veľké písmená. Povolené sú iba kľúče `street`, `city`, `district`, `country_code`; každá hodnota má najviac 128 znakov. Neznámy kľúč, zlý typ, neplatný JSON alebo príliš dlhá hodnota skončí chybou s návratovým kódom 2 a nič sa nezapíše (ani účty); chybové správy hodnoty nikdy neobsahujú.
4. Spusti seed (`python scripts/create_user.py`, viď vyššie).

Alternatíva alebo doplnok: premenné `MEAL_PLANNER_SEED_STREET`, `MEAL_PLANNER_SEED_CITY`, `MEAL_PLANNER_SEED_DISTRICT`, `MEAL_PLANNER_SEED_COUNTRY_CODE` (každá voliteľná, majú prednosť pred súborom po poliach) a `MEAL_PLANNER_SEED_DEFAULTS_FILE` (cesta k inému súboru než predvolenému `data/seed/local/patrik_shopping_defaults.json`). Vzor `patrik_shopping_defaults.example.json` sa nikdy nenačíta automaticky, takže zástupné hodnoty sa do databázy nedostanú.

Ak lokálny súbor ani premenné chýbajú (alebo je adresa neúplná), seed vytvorí nastavenia s prázdnou adresou a vypíše "Adresa nie je nastavená; doplňte ju v Nastaveniach." (návratový kód 0). Adresu potom doplní používateľ v Nastaveniach. Východisková adresa sa seeduje iba pri vytvorení účtu `patrik`; pri opakovanom spustení sa existujúce nastavenia neprepisujú. PSČ, súradnice (nezapisujú sa vôbec) a inštrukcie k doručeniu sa nezadávajú seedom, iba v Nastaveniach (PSČ a inštrukcie).

## Prihlásenie a nastavenia

Po štarte backendu a frontendu (viď Lokálne spustenie) sa prihlás na `http://localhost:5173` (dev) alebo `http://localhost:8000` (build servovaný cez FastAPI). Stránka Nastavenia obsahuje profil (zobrazované meno, avatar URL) a nákupné nastavenia. Číslo domu sa zadáva v poli ulice. Pole "Inštrukcie k doručeniu" (`delivery_notes`, nepovinné, najviac 500 znakov, obyčajný text) slúži na poznámky pre doručenie.

### Prehľad endpointov Fázy 2

Všetko pod `/api/v1`. Odpovede z `/auth/*` a `/profile*` majú `Cache-Control: no-store`. Mutácie (`POST`, `PATCH`) vyžadujú platnú hlavičku `Origin`. Chyby majú tvar `{"error":{"code","message"}}`; chyby validácie vstupu ostávajú vo FastAPI formáte 422.

| Endpoint | Popis | Chyby |
|---|---|---|
| `POST /auth/login` | `{username, password}`, vráti `{username, role, display_name}` a nastaví cookie | 401 `invalid_credentials` (rovnaká správa pre neznáme meno, zlé heslo aj neaktívny účet), 429 `too_many_attempts` + `Retry-After`, 403 `origin_not_allowed`, 422 |
| `POST /auth/logout` | 204, zmaže session v DB a cookie (idempotentné) | 403 |
| `GET /auth/me` | aktuálny používateľ | 401 `not_authenticated` |
| `GET /profile` | `{display_name, avatar_url, updated_at}` | 401 |
| `PATCH /profile` | `display_name`, `avatar_url` (aspoň jedno pole) | 401, 403, 422 |
| `GET /profile/shopping-settings` | nákupné nastavenia (bez riadku v DB neutrálne východiská) | 401 |
| `PATCH /profile/shopping-settings` | podmnožina polí okrem `latitude`, `longitude`, `updated_at` | 401, 403, 422 |

Vlastník dát sa vždy odvodzuje zo session; `user_id` ani `profile_id` klient neposiela (ak ich pošle, dostane 422). Presné pravidlá validácie sú v `backend/app/` (schémy profilu) a v `PLAN.md` (API kontrakt Fázy 2).

## Bezpečnosť

- Heslá: Argon2id s náhodnou soľou; heslo sa neukladá, nelogguje ani nevracia. Maximálna dĺžka hesla pri prihlásení je 128 znakov. Pri neznámom mene alebo neaktívnom účte sa overenie vykoná voči fixnému dummy hashu (generická chyba, nezistí sa existencia účtu).
- Session: token je `secrets.token_urlsafe(32)`; v databáze je iba jeho SHA-256 hash (64 znakov). Platnosť je absolútna (`SESSION_TTL_HOURS`, default 168). Pri prihlásení sa zmažú expirované a predložená stará session, odhlásenie session zmaže. V session sa neukladá IP ani user agent. Auditný log (`app.audit`) obsahuje meno a IP klienta pri prihlásení a odhlásení, ale nikdy heslo, token, cookie ani nákupnú adresu.
- Cookie: názov `SESSION_COOKIE_NAME` (default `mp_session`), `HttpOnly`, `SameSite=Lax`, `Path=/api/v1`, `Max-Age` zodpovedá `SESSION_TTL_HOURS`, `Secure` podľa `SESSION_COOKIE_SECURE`. Token sa nikdy nevracia v tele odpovede. Frontend nepoužíva `localStorage`, `sessionStorage` ani `document.cookie`.
- Origin kontrola (ochrana pred CSRF): `POST`/`PATCH`/`PUT`/`DELETE` pod `/api/v1` vyžadujú hlavičku `Origin` zhodnú s `CORS_ORIGINS`, `PUBLIC_BASE_URL` alebo hlavičkou `Host`; inak 403 `origin_not_allowed`. Prehliadač ju posiela sám, pri `curl` ju pošli ručne, napr. `-H "Origin: http://localhost:8000"`.
- Rate limiting prihlásenia: po `LOGIN_MAX_ATTEMPTS` neúspešných pokusoch v okne `LOGIN_WINDOW_SECONDS` sa dané meno zablokuje na `LOGIN_LOCKOUT_SECONDS` (HTTP 429 s `Retry-After`); limit na IP adresu je 4x vyšší. **Obmedzenia:** stav je iba v pamäti procesu (reštart ho vynuluje, viac workerov ho nezdieľa) a IP sa berie z pripojenia; hlavička `X-Forwarded-For` sa nepoužíva, takže za reverzným proxy by sa všetci klienti javili ako jedna IP. Trvalý limiter a dôvera k `X-Forwarded-For` za proxy sú Fáza 9. Dočasné zablokovanie konkrétneho mena útočníkom je akceptované riziko.
- Citlivé údaje: adresa a inštrukcie k doručeniu sa neloggujú ani nedávajú do URL; odpovede majú `no-store`.
- V produkcii (`APP_ENV=production`) aplikácia odmietne štart so `SECRET_KEY=change-me` aj so `SESSION_COOKIE_SECURE=false`.
- **Známy nedostatok (vedome ponechaný):** chybové odpovede 401, 403 a 422 zatiaľ nemajú hlavičku `Cache-Control: no-store` (majú ju úspešné odpovede). Doplnenie je ponechané na neskoršiu fázu.

## Testy

```bash
# backend
cd backend && . .venv/bin/activate && pytest -q

# frontend
cd frontend && npm run typecheck && npm test -- --run && npm run build
```

PowerShell: `cd backend; .venv\Scripts\Activate.ps1; pytest -q` a `cd frontend; npm run typecheck; npm test -- --run; npm run build` (v starších verziách PowerShellu namiesto `;` použi samostatné riadky).

Rovnaké príkazy spúšťa CI (`.github/workflows/ci.yml`).

## Docker

```bash
cp .env.example .env
docker compose up --build
```

Aplikácia počúva na porte `PORT` (default 8000), dáta (SQLite a XML) sú vo volume `app_data` v `/app/data`. Pri štarte kontajnera sa spustí `alembic upgrade head` a potom uvicorn.

**Poznámka: Docker sa vo Fáze 2 nezmenil a stále nebol spustený ani overený.** Dockerfile a compose súbor boli napísané, ale nie zbuildované ani spustené. Migrácia Fázy 2 sa v kontajneri aplikuje automaticky (`alembic upgrade head`), ale image neobsahuje `scripts/create_user.py` (kopíruje iba `backend/` a `frontend/dist`), takže účty sa v kontajneri zatiaľ vytvoriť nedajú. Seed v kontajneri a produkčné nasadenie sú Fáza 9. `backend/Dockerfile` kopíruje celý adresár `data/`, ale `.dockerignore` vylučuje `data/seed/local/`, takže lokálny súbor s adresou sa do image nedostane.

## Konfiguračné premenné

Vzor je v `.env.example` (18 premenných, bez tajomstiev). Heslá ani `MEAL_PLANNER_*` premenné seedu sa sem nezapisujú.

| Premenná | Default / vzor | Popis |
|---|---|---|
| `DATABASE_URL` | (prázdne) | Pripojenie k databáze; prázdne = `<DATA_DIR>/meal_planner.db` ukotvené na koreň projektu (v Dockeri `sqlite:////app/data/meal_planner.db`) |
| `APP_ENV` | `local` | `local`, `test` alebo `production` |
| `SECRET_KEY` | `change-me` | Tajný kľúč; pri `APP_ENV=production` placeholder odmietne spustenie |
| `SESSION_COOKIE_SECURE` | `false` | Atribút `Secure` session cookie; v produkcii (`APP_ENV=production`) musí byť `true`, inak sa aplikácia nespustí |
| `CORS_ORIGINS` | `http://localhost:5173` | Povolené originy, oddelené čiarkou |
| `DATA_DIR` | `./data` | Adresár aplikačných dát |
| `XML_DATA_DIR` | `./data/xml` | Adresár XML dát |
| `AI_PROVIDER` | `none` | AI poskytovateľ (`none` = vypnuté); zatiaľ sa nepoužíva |
| `AI_API_KEY` | (prázdne) | Kľúč AI poskytovateľa; iba lokálne v `.env`, nikdy do Gitu |
| `WOLT_AUTOMATION_ENABLED` | `false` | Automatizácia Wolt; zatiaľ bez efektu |
| `PLAYWRIGHT_HEADLESS` | `true` | Playwright bez okna; zatiaľ bez efektu |
| `PUBLIC_BASE_URL` | (prázdne) | Verejná základná URL aplikácie |
| `PORT` | `8000` | Port uvicornu (v Dockeri a compose) |
| `SESSION_COOKIE_NAME` | `mp_session` | Názov session cookie (neprázdny ASCII reťazec bez medzier a znakov `; = , "`) |
| `SESSION_TTL_HOURS` | `168` | Platnosť prihlásenia v hodinách (1 až 720) |
| `LOGIN_MAX_ATTEMPTS` | `5` | Počet neúspešných prihlásení pred zablokovaním |
| `LOGIN_WINDOW_SECONDS` | `900` | Okno (s), v ktorom sa neúspešné pokusy počítajú |
| `LOGIN_LOCKOUT_SECONDS` | `900` | Dĺžka zablokovania po prekročení limitu (s) |

## Ďalšie fázy

Podľa kapitoly 17 v [SPEC.md](SPEC.md):

2. Autentifikácia a profily (seed účtov, login/logout, session cookies, nákupná adresa, izolácia dát) - **hotovo**.
3. Recepty a jedálničky (katalóg, import/export XML, denný plán, história, obľúbené).
4. Nákupný zoznam (konsolidácia ingrediencií, jednotky, "mám doma", manuálne úpravy).
5. Produktové ponuky (rozhranie adaptérov, mock adaptér s označenými demo dátami, matching, ceny, dostupnosť).
6. Optimalizátor (1 až 3 obchody, čistá úspora 2 EUR, neznáme ceny/poplatky, uzamknuté položky).
7. Košíky a integrácie (StoreCart, link provider, adaptéry podľa reálnych možností, Playwright experiment, zastavenie pred checkoutom).
8. Generovanie a automatizácia (AI provider, plánované generovanie, background jobs).
9. Produkčné nasadenie (produkčná DB, secrets, HTTPS, zálohy, CD, monitoring; tiež perzistentný rate limiting, dôvera k `X-Forwarded-For` za proxy a seed v kontajneri).

## Predpoklady (konzervatívne rozhodnutia)

- Python 3.11+ a Node 22.22.2+ (alebo 24.15+) s npm; backend používa virtuálne prostredie `backend/.venv` (ignorované v Gite).
- `.env` a `.env.example` sú v koreni projektu; konfigurácia cez pydantic-settings.
- Backend počúva na `0.0.0.0:$PORT` (default 8000); Vite dev server na 5173.
- `/health` je na koreni aplikácie; API prefix `/api/v1` obsahuje iba prihlásenie (`/auth`) a profil (`/profile`).
- Fáza 1: základný model `User` a `Profile` podľa SPEC kap. 6.1 a 6.2.
- Fáza 2: pribudli tabuľky `sessions` a `shopping_settings` (migrácia `0002`). `ShoppingSettings` má navyše nullable stĺpec `delivery_notes` nad rámec SPEC kap. 6.3; číslo domu je súčasťou `street`. `street`, `city`, `district` sú NOT NULL, prázdny reťazec znamená "nevyplnené". Súradnice sa nezapisujú.
- Neutrálne východiská nákupných nastavení (bez riadku v DB): prázdna adresa, `country_code=SK`, `purchase_mode=delivery`, polomer 5 km, prázdne zoznamy obchodov, `max_stores=3`, minimálna čistá úspora 2.00 (reťazec, `Decimal`, nikdy `float`), `include_delivery_fee` a `include_minimum_order_cost` `true`, `include_travel_cost` `false`. SPEC tieto tri príznaky neuvádza, preto sú konzervatívne.
- Seed: povolené mená iba `patrik` a `partnerka`, rola `USER`; reálna adresa Patrika je iba v SPEC kap. 6.3 a v lokálnom súbore mimo Gitu.
- Frontend nemá nové závislosti ani router; pohľady sa prepínajú stavom v `App.tsx`.
- Časové značky sa ukladajú v UTC; peniaze sa vo Fáze 1 nevyskytujú (v neskorších fázach Decimal/Numeric).
- `data/xml/recipes.xml` a `config.xml` sú prázdne platné XML kostry bez dát; `scripts/` obsahuje iba `create_user.py`; workflowy na generovanie a nasadenie sa nevytvárajú.
- Súbor `IMPLEMENTATION_PROMPT.md` z kap. 4 sa nevytvára; jeho úlohu plní `SPEC.md`.
- Backend servuje `frontend/dist` iba ak adresár existuje.
- Závislosti sú pripnuté iba ako minimálne verzie (`>=`).
- `.gitignore` je whitelist (ignoruje všetko v koreni okrem súborov projektu), aby sa cudzie skryté priečinky v domovskom adresári nedostali do Gitu.
- Žiadne ceny, produktové URL, prevádzky ani dostupnosť sa nevymýšľajú; mock dáta budú vždy jasne označené ako demo.
