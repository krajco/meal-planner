# Meal Planner

Webová aplikácia na plánovanie denných jedálničkov a (v neskorších fázach) prípravu nákupných košíkov. Pozadie a cieľ projektu popisuje [SPEC.md](SPEC.md), rozpis práce [PLAN.md](PLAN.md).

## Stav projektu

**Fáza 1 - kostra projektu.** Aplikácia je spustiteľná, ale zatiaľ nerobí nič z produktovej logiky.

Implementované:
- backend FastAPI s endpointom `GET /health` (na koreni, nie pod `/api/v1`) a prázdnym routerom `/api/v1`,
- konfigurácia cez premenné prostredia / `.env` (pydantic-settings),
- SQLite + SQLAlchemy + Alembic, základné modely `User` a `Profile` a počiatočná migrácia,
- frontend React + TypeScript + Vite (kostra) a jeho servovanie cez FastAPI, ak existuje `frontend/dist`,
- Dockerfile a `docker-compose.yml`, GitHub Actions CI (`.github/workflows/ci.yml`),
- základné testy (backend pytest, frontend vitest).

**Neimplementované:** prihlasovanie a účty, recepty, jedálničky, nákupný zoznam, produktové ponuky, ceny, optimalizátor, košíky, AI generovanie. **Žiadna integrácia obchodov ani Wolt neexistuje** a nič v projekte sa netvári ako integrované. Premenné `WOLT_AUTOMATION_ENABLED`, `PLAYWRIGHT_HEADLESS` a `AI_PROVIDER` / `AI_API_KEY` sa zatiaľ nikde nepoužívajú; sú len pripravené v konfigurácii.

## Štruktúra repozitára

```
backend/            FastAPI aplikácia
  app/              main.py, api/ (health, v1), core/ (config, logging, exceptions),
                    db/ (base, session, models), repositories/
  migrations/       Alembic migrácie (alembic.ini je v backend/)
  tests/            pytest testy
  Dockerfile        multi-stage image (build frontendu + backend)
  requirements.txt
frontend/           React + TypeScript + Vite (src/, public/, package.json)
data/               xml/ (prázdna kostra recipes.xml, config.xml, exports/), seed/
scripts/            zatiaľ prázdne
.github/workflows/  ci.yml
docker-compose.yml
.env.example        vzor konfigurácie
SPEC.md, PLAN.md    špecifikácia a plán
```

## Lokálne spustenie

Požiadavky: Python 3.11+ a Node 22.22.2+ (alebo 24.15+) s npm. Všetky príkazy vychádzajú z koreňa projektu.

### Konfigurácia

```bash
cp .env.example .env
```

`.env` je voliteľný (premenné majú defaulty) a nepatrí do Gitu. Číta sa z koreňa projektu.

### Backend

```bash
cd backend
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Kontrola: `curl http://localhost:8000/health`.

Predvolená SQLite databáza je `<koreň projektu>/data/meal_planner.db` (absolútna cesta, nezávislá od aktuálneho adresára, z ktorého príkazy spúšťaš). Vzniká z prázdnej `DATABASE_URL` a `DATA_DIR` (relatívny `DATA_DIR` sa vzťahuje na koreň projektu, nie na cwd); adresár sa vytvorí automaticky.

### Frontend (vývoj)

V druhom termináli, pri bežiacom backende:

```bash
cd frontend
npm install
npm run dev
```

Vite dev server beží na `http://localhost:5173` a proxuje `/api` a `/health` na `http://localhost:8000`.

### Frontend servovaný cez FastAPI

```bash
cd frontend
npm install
npm run build
```

Ak existuje `frontend/dist`, backend ho servuje na `/` (štart backendu podľa vyššie). Bez `frontend/dist` funguje backend iba ako API.

## Testy

```bash
# backend
cd backend && . .venv/bin/activate && pytest -q

# frontend
cd frontend && npm run typecheck && npm test -- --run && npm run build
```

Rovnaké príkazy spúšťa CI (`.github/workflows/ci.yml`).

## Docker

```bash
cp .env.example .env
docker compose up --build
```

Aplikácia počúva na porte `PORT` (default 8000), dáta (SQLite a XML) sú vo volume `app_data` v `/app/data`. Pri štarte kontajnera sa spustí `alembic upgrade head` a potom uvicorn.

**Poznámka: Docker nebol v tomto prostredí spustený ani overený.** Dockerfile a compose súbor boli napísané, ale nie zbuildované ani spustené.

## Konfiguračné premenné

Vzor je v `.env.example`.

| Premenná | Default / vzor | Popis |
|---|---|---|
| `DATABASE_URL` | (prázdne) | Pripojenie k databáze; prázdne = `<DATA_DIR>/meal_planner.db` ukotvené na koreň projektu (v Dockeri `sqlite:////app/data/meal_planner.db`) |
| `APP_ENV` | `local` | `local`, `test` alebo `production` |
| `SECRET_KEY` | `change-me` | Tajný kľúč; pri `APP_ENV=production` placeholder odmietne spustenie |
| `SESSION_COOKIE_SECURE` | `false` | Cookie iba cez HTTPS (v produkcii `true`); zatiaľ sa nepoužíva |
| `CORS_ORIGINS` | `http://localhost:5173` | Povolené originy, oddelené čiarkou |
| `DATA_DIR` | `./data` | Adresár aplikačných dát |
| `XML_DATA_DIR` | `./data/xml` | Adresár XML dát |
| `AI_PROVIDER` | `none` | AI poskytovateľ (`none` = vypnuté); zatiaľ sa nepoužíva |
| `AI_API_KEY` | (prázdne) | Kľúč AI poskytovateľa; iba lokálne v `.env`, nikdy do Gitu |
| `WOLT_AUTOMATION_ENABLED` | `false` | Automatizácia Wolt; zatiaľ bez efektu |
| `PLAYWRIGHT_HEADLESS` | `true` | Playwright bez okna; zatiaľ bez efektu |
| `PUBLIC_BASE_URL` | (prázdne) | Verejná základná URL aplikácie |
| `PORT` | `8000` | Port uvicornu (v Dockeri a compose) |

## Ďalšie fázy

Podľa kapitoly 17 v [SPEC.md](SPEC.md):

2. Autentifikácia a profily (seed účtov, login/logout, session cookies, nákupná adresa, izolácia dát).
3. Recepty a jedálničky (katalóg, import/export XML, denný plán, história, obľúbené).
4. Nákupný zoznam (konsolidácia ingrediencií, jednotky, "mám doma", manuálne úpravy).
5. Produktové ponuky (rozhranie adaptérov, mock adaptér s označenými demo dátami, matching, ceny, dostupnosť).
6. Optimalizátor (1 až 3 obchody, čistá úspora 2 EUR, neznáme ceny/poplatky, uzamknuté položky).
7. Košíky a integrácie (StoreCart, link provider, adaptéry podľa reálnych možností, Playwright experiment, zastavenie pred checkoutom).
8. Generovanie a automatizácia (AI provider, plánované generovanie, background jobs).
9. Produkčné nasadenie (produkčná DB, secrets, HTTPS, zálohy, CD, monitoring).

## Predpoklady (konzervatívne rozhodnutia)

- Python 3.11+ a Node 22.22.2+ (alebo 24.15+) s npm; backend používa virtuálne prostredie `backend/.venv` (ignorované v Gite).
- `.env` a `.env.example` sú v koreni projektu; konfigurácia cez pydantic-settings.
- Backend počúva na `0.0.0.0:$PORT` (default 8000); Vite dev server na 5173.
- `/health` je na koreni aplikácie; API prefix `/api/v1` je zatiaľ prázdny router.
- Základný model vo Fáze 1 je iba `User` a `Profile` podľa SPEC kap. 6.1 a 6.2, bez hashovania hesiel, seedu účtov a loginu (Fáza 2). Nákupná adresa (`ShoppingSettings`) sa nevytvára.
- Časové značky sa ukladajú v UTC; peniaze sa vo Fáze 1 nevyskytujú (v neskorších fázach Decimal/Numeric).
- `data/xml/recipes.xml` a `config.xml` sú prázdne platné XML kostry bez dát; `scripts/` je prázdny; workflowy na generovanie a nasadenie sa nevytvárajú.
- Súbor `IMPLEMENTATION_PROMPT.md` z kap. 4 sa nevytvára; jeho úlohu plní `SPEC.md`.
- Backend servuje `frontend/dist` iba ak adresár existuje.
- Závislosti sú pripnuté iba ako minimálne verzie (`>=`).
- `.gitignore` je whitelist (ignoruje všetko v koreni okrem súborov projektu), aby sa cudzie skryté priečinky v domovskom adresári nedostali do Gitu.
- Žiadne ceny, produktové URL, prevádzky ani dostupnosť sa nevymýšľajú; mock dáta budú vždy jasne označené ako demo.
