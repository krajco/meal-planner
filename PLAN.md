# PLAN.md – Meal Planner, FÁZA 1 (kostra projektu)

Rozsah: iba Fáza 1 podľa kap. 17 a kap. 4 v `SPEC.md`. Projekt je prázdny (existuje iba `SPEC.md`, `CLAUDE.md`, `.claude/`). Koreň projektu je `/home/claude`; adresáre `backend/`, `frontend/`, `data/`, `scripts/`, `.github/` sa vytvárajú priamo tam (nie v `meal-planner/`).

Pravidlá platné pre všetky úlohy:
- Žiadna business logika v endpointoch ani React komponentoch (kap. 19). V Fáze 1 aj tak žiadna business logika nevzniká.
- UI texty po slovensky, farby cez CSS variables (kap. 8.1).
- Žiadne tajomstvá v kóde; iba `.env.example` ide do Gitu.
- Žiadne vymyslené ceny, URL, adresy, súradnice ani seed dáta.
- Docker sa iba píše, netestuje sa (Docker nie je spustiteľný).

## Predpoklady

1. Python 3.11+ a Node 22.22.2+ (alebo 24.15+) s npm sú dostupné. Backend používa virtuálne prostredie `backend/.venv` (ignorované v Gite).
2. `.env` sa číta z koreňa projektu (`/home/claude/.env`); `.env.example` je v koreni (kap. 3.3, kap. 4). Konfigurácia cez `pydantic-settings`.
3. `PORT` má default `8000`; uvicorn počúva na `0.0.0.0:$PORT`. Vite dev server beží na `5173` a proxuje `/api` a `/health` na `http://localhost:8000`.
4. `/health` je na koreni aplikácie (kap. 16), nie pod `/api/v1`. API prefix `/api/v1` sa pripraví ako prázdny router.
5. Základný model vo Fáze 1 = `User` a `Profile` podľa kap. 6.1 a 6.2 (bez hashovania hesiel, bez seedu účtov a bez loginu, to je Fáza 2). `Profile` obsahuje iba polia z kap. 6.2. `ShoppingSettings` (adresa) sa vo Fáze 1 nevytvára, aby sa predišlo zápisu adresy.
6. Časové značky v UTC (`DateTime(timezone=True)`), peniaze sa vo Fáze 1 nevyskytujú.
7. Súbor `IMPLEMENTATION_PROMPT.md` z kap. 4 sa nevytvára; úlohu plní `SPEC.md`.
8. `data/xml/recipes.xml` a `config.xml` sú iba prázdne platné XML kostry bez dát. Skripty v `scripts/` a `daily-meal-plan.yml`/`deploy.yml` sa vo Fáze 1 nevytvárajú. `ci.yml` áno (lacné a overiteľné lokálne), nasadenie/CD je Fáza 9.
9. Backend servuje frontend build (`frontend/dist`) iba ak adresár existuje (kap. 3.4, možnosť servovať cez FastAPI); inak funguje čisto ako API.
10. Konzervatívny výber: verzie závislostí sa pripnú ako minimálne (`>=`) a po inštalácii sa otestuje, že všetko funguje.
11. `.gitignore` používa whitelist prístup (ignoruje všetko v koreni a povoľuje iba súbory/adresáre projektu), aby domovský adresár s cudzími skrytými priečinkami (`.cache`, `.config`, `.npm`, `.npm-global`, `.ssh`, ...) nikdy neskončil v Gite. Priečinok `.claude/` a súbory `CLAUDE.md`, `SPEC.md`, `PLAN.md` sa povolia.

## Prehľad úloh a paralelizácie

| Úloha | Názov | Závisí na | Paralelne s |
|---|---|---|---|
| T1 | `.gitignore` a kostra adresárov (`data/`, `scripts/`) | – | T2, T4 |
| T2 | Backend kostra FastAPI, config, `/health`, `.env.example`, `requirements.txt` | – | T1, T4 |
| T3 | SQLAlchemy + Alembic + SQLite, modely `User`/`Profile`, migrácia | T2 | T4, T6* |
| T4 | Frontend React + TS + Vite kostra | – | T1, T2, T3 |
| T5 | Backend pytest testy | T2, T3 | T4, T6, T7 |
| T6 | Dockerfile + `docker-compose.yml` + `.dockerignore` | T2, T3, T4 (iba cesty/príkazy) | T5, T7 |
| T7 | GitHub Actions `ci.yml` | T2, T4, T5 (cesty a názvy príkazov) | T6 |
| T8 | README | T1 až T7 | – |
| T9 | Záverečné overenie celej fázy (bez zmien súborov) | T1 až T8 | – |

*T6 iba píše súbory podľa dohodnutých ciest a príkazov (uvedených nižšie), preto môže bežať paralelne aj s T3; technicky však potrebuje existujúce cesty z T2 a T4.

Navrhované vlny pre orchestrátora:
- Vlna 1 (paralelne): T1, T2, T4.
- Vlna 2 (paralelne): T3 (po T2); T6 môže štartovať po T2 a T4.
- Vlna 3 (paralelne): T5 (po T3), T7.
- Vlna 4: T8, potom T9 (tester) a review.

Žiadne dve úlohy nemenia rovnaký súbor (viď zoznamy súborov nižšie). Vlastníctvo spoločných súborov: `backend/requirements.txt` a `.env.example` patria T2; T3 do nich nezasahuje (všetky závislosti, vrátane SQLAlchemy, Alembic, pytest, httpx, defusedxml, sú už v T2).

---

## T1 – `.gitignore` a kostra adresárov

Cieľ: ochrana repozitára pred cudzími skrytými priečinkami a lokálnymi súbormi, plus prázdna kostra `data/` a `scripts/` z kap. 4.

Súbory (vytvára):
- `/home/claude/.gitignore`
- `/home/claude/data/xml/recipes.xml` (platný XML koreň `<recipes/>` s komentárom, že ide o prázdnu kostru; žiadne recepty)
- `/home/claude/data/xml/config.xml` (platný XML koreň `<config/>`, žiadne tajomstvá ani adresy)
- `/home/claude/data/xml/exports/.gitkeep`
- `/home/claude/data/seed/.gitkeep`
- `/home/claude/scripts/.gitkeep`

Požiadavky na `.gitignore`:
- Whitelist: ignoruj všetko v koreni (`/*`) a povoľ iba: `backend/`, `frontend/`, `data/`, `scripts/`, `.github/`, `.claude/`, `.gitignore`, `.env.example`, `.dockerignore`, `docker-compose.yml`, `README.md`, `SPEC.md`, `CLAUDE.md`, `PLAN.md`.
- Explicitne ignoruj: `.env`, `.env.*` (okrem `.env.example`), `.cache/`, `.config/`, `.npm/`, `.npm-global/`, `.ssh/`, `.gitconfig`, `__pycache__/`, `*.pyc`, `.venv/`, `venv/`, `.pytest_cache/`, `node_modules/`, `frontend/dist/`, `*.sqlite`, `*.sqlite3`, `*.db`, `data/*.db`, `data/db/`, `.DS_Store`, `.idea/`, `.vscode/`, `coverage/`, `*.log`.
- Pozor: z `.claude/` sa do Gitu pridáva iba `.claude/agents/` (a `.claude/skills/`, ak existuje); všetko ostatné v `.claude/` (`remote/`, `launcher-settings.json`, `*.sh`, `*.py`, `settings*.json`, tokeny) je ignorované vzorom `/.claude/*`.
- `data/xml/exports/*` ignoruj okrem `.gitkeep` (exporty môžu obsahovať osobné údaje, kap. 9).

Závislosti: žiadne.

Akceptačné kritériá:
- Po `git init` (v dočasnej kópii alebo priamo v `/home/claude`) `git status --porcelain --ignored` ukazuje `.cache`, `.config`, `.npm`, `.npm-global`, `.ssh` ako ignorované a nie ako untracked.
- `git check-ignore -v .env` je ignorované; `git check-ignore -v .env.example` NIE je ignorované.
- XML súbory sú platné.

Overenie:
```
cd /home/claude && python3 -I -c "import xml.dom.minidom as m; [m.parse(f) for f in ('data/xml/recipes.xml','data/xml/config.xml')]; print('xml ok')"
```
a v čistej dočasnej kópii (scratchpad): `git init && git add -A -n . | grep -E '^add' ` – nesmie obsahovať `.cache`, `.config`, `.npm`, `.ssh`, `.env`. (Úloha nesmie robiť `git commit`; `git init` v `/home/claude` je na rozhodnutí orchestrátora, test sa spraví v kópii.)

---

## T2 – Backend kostra: FastAPI, config, `/health`, `.env.example`

Cieľ: spustiteľná FastAPI aplikácia s konfiguráciou z prostredia a `/health` endpointom; základ vrstiev podľa kap. 3.2 a 4.

Súbory (vytvára):
- `/home/claude/backend/requirements.txt` (fastapi, uvicorn[standard], pydantic>=2, pydantic-settings, sqlalchemy>=2, alembic, httpx, defusedxml, python-dotenv podľa potreby; testovacie: pytest, pytest-asyncio iba ak je potrebný)
- `/home/claude/backend/app/__init__.py`
- `/home/claude/backend/app/main.py` (factory `create_app()` + `app`; registruje health router a prázdny `/api/v1` router; voliteľné servovanie `frontend/dist`; CORS z `CORS_ORIGINS`)
- `/home/claude/backend/app/core/__init__.py`
- `/home/claude/backend/app/core/config.py` (`Settings` cez pydantic-settings, `get_settings()` s cache; bez globálneho stavu používateľa)
- `/home/claude/backend/app/core/logging.py` (štruktúrované logy, JSON alebo key=value; nesmie logovať tajomstvá)
- `/home/claude/backend/app/core/exceptions.py` (základná trieda `AppError` + handler s konzistentným tvarom chyby)
- `/home/claude/backend/app/api/__init__.py`
- `/home/claude/backend/app/api/deps.py` (zatiaľ iba poskytovateľ `Settings`; session dependency pridá T3 vo vlastnom module, nie tu)
- `/home/claude/backend/app/api/health.py` (router so `GET /health` -> `{"status":"ok", ...}`; vracia aj `app_env`, ale nikdy tajomstvá)
- `/home/claude/backend/app/api/v1/__init__.py` (prázdny `APIRouter(prefix="/api/v1")`)
- `/home/claude/.env.example`

Premenné v `.env.example` a `Settings` (kap. 3.3, plus `PORT`): `DATABASE_URL` (default `sqlite:///./data/meal_planner.db`), `APP_ENV` (`local|test|production`), `SECRET_KEY` (iba placeholder `change-me`, v produkcii musí byť zmenený: `Settings` odmietne štart pri `APP_ENV=production` s placeholderom), `SESSION_COOKIE_SECURE`, `CORS_ORIGINS` (default `http://localhost:5173`), `DATA_DIR`, `XML_DATA_DIR`, `AI_PROVIDER` (default `none`), `AI_API_KEY` (prázdne), `WOLT_AUTOMATION_ENABLED` (`false`), `PLAYWRIGHT_HEADLESS`, `PUBLIC_BASE_URL`, `PORT` (`8000`). Každá premenná v `.env.example` má stručný komentár po slovensky; žiadne reálne hodnoty tajomstiev.

Závislosti: žiadne.

Akceptačné kritériá:
- `GET /health` vráti HTTP 200 a JSON so `status: ok`.
- Zmena `PORT`/`APP_ENV` cez prostredie sa prejaví v `Settings`.
- Chýbajúci `.env` nie je chyba (defaulty); pri `APP_ENV=production` a placeholder `SECRET_KEY` aplikácia odmietne štart s jasnou chybou.
- Domain/application vrstvy (zatiaľ neexistujú) a `core/` neimportujú nič z `fastapi` okrem `exceptions.py` handlera registrovaného v `main.py` (zachovať princíp kap. 3.2: žiadne FastAPI importy do budúcich `domain/` a `services/`).
- `.env.example` obsahuje všetkých 13 premenných (12 z kap. 3.3 + `PORT`).

Overenie:
```
cd /home/claude/backend && python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt && python -c "from app.main import app; print(app.title)" && (uvicorn app.main:app --host 0.0.0.0 --port 8000 & sleep 3; curl -sf http://localhost:8000/health; kill %1)
```

---

## T3 – SQLAlchemy + Alembic + SQLite so základným modelom

Cieľ: databázová vrstva (engine, session, deklaratívna báza), model `User` a `Profile`, prvá Alembic migrácia, repozitárny základ.

Súbory (vytvára):
- `/home/claude/backend/app/db/__init__.py`
- `/home/claude/backend/app/db/base.py` (`DeclarativeBase`, pomenovacia konvencia pre constrainty, mixin `TimestampMixin` s `created_at`/`updated_at` v UTC)
- `/home/claude/backend/app/db/session.py` (`create_engine` z `Settings.database_url`, `sessionmaker`, generátor `get_session` pre FastAPI dependency; pre SQLite zapni `PRAGMA foreign_keys=ON`; vytvorí rodičovský adresár pre súbor SQLite, ak chýba)
- `/home/claude/backend/app/db/models/__init__.py` (importuje všetky modely kvôli Alembic metadata)
- `/home/claude/backend/app/db/models/user.py` (`User`: `id`, `username` unique+index, `password_hash`, `role` (`USER`/`ADMIN`, enum), `is_active`, `created_at`, `updated_at`)
- `/home/claude/backend/app/db/models/profile.py` (`Profile`: `id`, `user_id` unique FK, `display_name`, `avatar_url` nullable, `created_at`, `updated_at`; vzťah 1:1 na `User`)
- `/home/claude/backend/app/repositories/__init__.py`
- `/home/claude/backend/app/repositories/user_repository.py` (iba `get_by_username`, `add`; prístup k DB cez repozitár, nie v endpointoch)
- `/home/claude/backend/alembic.ini`
- `/home/claude/backend/migrations/env.py` (URL z `Settings`, `render_as_batch=True` kvôli SQLite)
- `/home/claude/backend/migrations/script.py.mako`
- `/home/claude/backend/migrations/versions/0001_initial_users_profiles.py`

Pozn.: žiadny endpoint, ktorý by DB používal, sa vo Fáze 1 nepridáva; `main.py` sa nemení (T2 ho vlastní).

Závislosti: T2 (`Settings`, `requirements.txt`).

Akceptačné kritériá:
- `alembic upgrade head` na čistej SQLite DB vytvorí tabuľky `users` a `profiles`; `alembic downgrade base` ich odstráni.
- `alembic check` (alebo porovnanie autogenerate) nehlási rozdiel medzi modelmi a migráciou.
- Unikátnosť `username` a `profiles.user_id` je vynútená DB; FK funguje.
- DB súbor je mimo Gitu (T1).

Overenie:
```
cd /home/claude/backend && . .venv/bin/activate && DATABASE_URL=sqlite:////tmp/claude-0/-home-claude/8bf7bf82-cd57-5a43-9e34-3639313928ee/scratchpad/t3.db alembic upgrade head && DATABASE_URL=sqlite:////tmp/claude-0/-home-claude/8bf7bf82-cd57-5a43-9e34-3639313928ee/scratchpad/t3.db alembic check && DATABASE_URL=sqlite:////tmp/claude-0/-home-claude/8bf7bf82-cd57-5a43-9e34-3639313928ee/scratchpad/t3.db alembic downgrade base
```

---

## T4 – Frontend React + TypeScript + Vite kostra

Cieľ: buildovateľná SPA v slovenčine so štruktúrou z kap. 4, ktorá zavolá `/health` cez REST a zobrazí stav backendu. Žiadne priame čítanie DB/XML.

Súbory (vytvára; všetko pod `/home/claude/frontend/`):
- `package.json` (skripty: `dev`, `build`, `preview`, `typecheck`, `test`; závislosti react, react-dom, lucide-react; dev: vite, @vitejs/plugin-react, typescript, vitest, @testing-library/react, jsdom, @testing-library/jest-dom, @types/*)
- `package-lock.json` (vygeneruje `npm install`)
- `vite.config.ts` (proxy `/api` a `/health` na `http://localhost:8000`; konfigurácia vitest, prostredie jsdom)
- `tsconfig.json`, `tsconfig.node.json`
- `index.html` (`lang="sk"`, titulok „Meal Planner“)
- `public/favicon.svg`
- `src/main.tsx`
- `src/app/App.tsx` (sémantický layout: sidebar/navigácia s položkami Prehľad, Recepty, Nákup, Obľúbené, História, Nastavenia ako zatiaľ neaktívne zástupné položky bez funkcie, hlavička „Meal Planner“, komponent so stavom backendu; skip link a viditeľný focus)
- `src/app/App.test.tsx` (vitest: vykreslí sa nadpis; stav backendu pri mocknutom `fetch` OK aj pri chybe)
- `src/components/StatusBadge.tsx` (stav nesmie byť vyjadrený iba farbou: text + ikona)
- `src/services/api.ts` (tenký klient `getHealth()`; základná URL z `import.meta.env.VITE_API_BASE_URL`, default prázdna = rovnaký origin)
- `src/hooks/useHealth.ts`
- `src/types/health.ts`
- `src/styles/tokens.css` (CSS variables z palety kap. 8.1: `#F7F8F3`, `#FFFFFF`, `#276B43`, `#E5F0E3`, `#A8BFA5`, `#202820`, `#687268`, `#E3E9E0`, warning, error)
- `src/styles/global.css`
- `src/vite-env.d.ts`
- `src/test/setup.ts`
- Prázdne adresáre z kap. 4 pre `src/features/{dashboard,calendar,recipes,shopping,favorites,history,settings}` cez `.gitkeep`
- `/home/claude/frontend/.env.example` (iba `VITE_API_BASE_URL=` bez tajomstiev; frontend nesmie mať žiadne tajomstvá)

Závislosti: žiadne (kontrakt `GET /health` je dohodnutý v T2).

Akceptačné kritériá:
- `npm run build` prejde bez chýb a vytvorí `frontend/dist`.
- `npm run typecheck` a `npm test` prejdú.
- Responzívne: žiadne horizontálne pretekanie pri šírke 360 px (media query: sidebar sa na mobile zmení na spodnú navigáciu); dotykové ciele min. 44 px.
- Všetky texty v UI sú po slovensky; farby iba cez CSS variables.
- V bundle nie sú adresy ani tajomstvá.

Overenie:
```
cd /home/claude/frontend && npm install && npm run typecheck && npm test -- --run && npm run build
```

---

## T5 – Základné backend pytest testy

Cieľ: automatické testy Fázy 1 (health, konfigurácia, DB a migrácie).

Súbory (vytvára):
- `/home/claude/backend/pytest.ini` (testpaths=tests, `pythonpath = .`)
- `/home/claude/backend/tests/__init__.py`
- `/home/claude/backend/tests/conftest.py` (fixtúry: dočasná SQLite DB v `tmp_path`, `Settings` s `APP_ENV=test`, `TestClient`; žiadne globálne zdieľané stavy)
- `/home/claude/backend/tests/test_health.py` (200, tvar JSON, žiadne tajomstvá v odpovedi)
- `/home/claude/backend/tests/test_config.py` (defaulty, `.env.example` obsahuje všetkých 13 premenných (12 z kap. 3.3 + `PORT`) a žiadnu neprázdnu hodnotu pre `AI_API_KEY`; production + placeholder `SECRET_KEY` zlyhá; `PORT` z prostredia)
- `/home/claude/backend/tests/test_db_models.py` (vytvorenie `User` + `Profile`, unikátny `username`, unikátny `profiles.user_id`, FK na `users`, `created_at` v UTC)
- `/home/claude/backend/tests/test_migrations.py` (Alembic `upgrade head` a `downgrade base` na dočasnej DB; kontrola existencie tabuliek; test, že autogenerate nenájde rozdiely)

Závislosti: T2, T3.

Akceptačné kritériá:
- Všetky testy prechádzajú offline, bez Dockeru a bez siete.
- Testy nezapisujú do `data/` ani do reálneho `.env` (izolácia cez `tmp_path` a `monkeypatch`).
- Počet testov a výsledok sa dajú vypísať (`-q`).

Overenie:
```
cd /home/claude/backend && . .venv/bin/activate && pytest -q
```

---

## T6 – Docker a docker-compose (iba napísať, netestuje sa)

Cieľ: reprodukovateľný kontajnerový beh rovnakou aplikáciou ako lokálne (kap. 3.3).

Súbory (vytvára):
- `/home/claude/backend/Dockerfile` (multi-stage; build kontext je koreň projektu, takže compose používa `context: .` a `dockerfile: backend/Dockerfile`; stage 1 `node:*-alpine` buildne `frontend` do `dist`; stage 2 `python:3.11-slim` nainštaluje `backend/requirements.txt`, skopíruje `backend/` a `frontend/dist`; beží pod nie-root používateľom; `CMD` spustí `alembic upgrade head` a potom `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}` cez shell formu alebo entrypoint skript v rámci Dockerfile, bez nového súboru)
- `/home/claude/docker-compose.yml` (služba `app`; `env_file: .env` s `required: false` alebo dokumentovaný postup `cp .env.example .env`; `PORT` s default `8000`; mapovanie portu `${PORT:-8000}:${PORT:-8000}`; named volume pre `DATA_DIR` s SQLite (perzistencia); healthcheck na `/health`)
- `/home/claude/.dockerignore` (`.venv`, `node_modules`, `.env`, `.git`, `*.db`, `.cache`, `.config`, `.npm`, `.ssh`, `__pycache__`)

Závislosti: T2, T3, T4 (cesty a príkazy: `backend/requirements.txt`, `backend/alembic.ini`, `frontend/package.json`, `npm run build`).

Akceptačné kritériá:
- Žiadne tajomstvá v Dockerfile ani v compose; `.env` sa nekopíruje do image.
- Uvicorn počúva na `0.0.0.0` a porte z `PORT`.
- `docker-compose.yml` je platný YAML so službou `app`, healthcheckom a volume.
- V README (T8) je poznámka, že Docker nebol v tomto prostredí spustený.

Overenie (bez Dockeru):
```
cd /home/claude && python3 -c "import yaml,sys; d=yaml.safe_load(open('docker-compose.yml')); assert 'app' in d['services']; print('compose yaml ok')" ; grep -n "0.0.0.0" backend/Dockerfile ; grep -nE "SECRET|API_KEY" backend/Dockerfile docker-compose.yml || echo "no secrets"
```
Ak PyYAML nie je dostupný, použi `pip install pyyaml` vo venv backendu. Ak je `docker` dostupný, voliteľne `docker compose config`; chyba spustenia Dockeru nie je chybou úlohy.

---

## T7 – GitHub Actions CI

Cieľ: CI workflow, ktorý spustí rovnaké príkazy ako lokálne overenie.

Súbory (vytvára):
- `/home/claude/.github/workflows/ci.yml` (spúšťa sa na `push` a `pull_request`; job `backend`: Python 3.11, `pip install -r backend/requirements.txt`, `pytest -q` v `backend/`; job `frontend`: Node LTS, `npm ci`, `npm run typecheck`, `npm test -- --run`, `npm run build` vo `frontend/`; bez tajomstiev; `permissions: contents: read`)

Závislosti: T2, T4, T5 (názvy skriptov a ciest).

Akceptačné kritériá:
- Platný YAML; príkazy v jobe zodpovedajú skutočným skriptom v `package.json` a `pytest.ini`.
- Žiadne `daily-meal-plan.yml` ani `deploy.yml` (Fáza 8/9).

Overenie:
```
cd /home/claude && python3 -c "import yaml; d=yaml.safe_load(open('.github/workflows/ci.yml')); print(list(d['jobs']))"
```

---

## T8 – README

Cieľ: zdokumentovaný jediný postup lokálneho spustenia (kap. 18, bod 1) a zaznamenané predpoklady (kap. 19).

Súbory (vytvára):
- `/home/claude/README.md` (po slovensky)

Obsah:
- stručný popis, stav projektu („Fáza 1 – kostra“), čo je a nie je implementované (žiadne obchody, ceny, Wolt ani Playwright, nič sa netvári ako integrované),
- štruktúra repozitára,
- lokálny beh: `cp .env.example .env`, backend venv + `pip install`, `alembic upgrade head`, `uvicorn`, frontend `npm install`, `npm run dev`, produkčný build servovaný cez FastAPI,
- premenné prostredia (tabuľka 13 premenných),
- spustenie testov (backend, frontend),
- Docker/compose postup s poznámkou, že nebol v tomto prostredí overený,
- zoznam predpokladov z tohto plánu,
- odkaz na `SPEC.md` a zoznam ďalších fáz.

Závislosti: T1 až T7 (musí odkazovať na skutočné príkazy a súbory).

Akceptačné kritériá:
- Každý príkaz v README bol vykonateľný presne ako je napísaný (tester ich prejde).
- Žiadne tajomstvá ani adresa v texte.

Overenie: `grep -c "" /home/claude/README.md` a manuálne prejdenie príkazov v T9.

---

## T9 – Záverečné overenie Fázy 1 (bez nových súborov; spúšťa `tester`)

Cieľ: dôkaz, že kostra je spustiteľná a testy sú zelené.

Súbory: žiadne vytvárané (len čítanie; prípadné nálezy sa vracajú príslušnému implementátorovi).

Závislosti: T1 až T8.

Kroky a očakávaný výstup:
1. `cd /home/claude/backend && . .venv/bin/activate && pip install -r requirements.txt && pytest -q` -> všetky zelené, vypíš počet testov.
2. `alembic upgrade head` na čistej dočasnej DB -> OK.
3. Štart `uvicorn app.main:app --host 0.0.0.0 --port 8000` a `curl http://localhost:8000/health` -> 200.
4. `cd /home/claude/frontend && npm install && npm run typecheck && npm test -- --run && npm run build` -> OK, vypíš počet testov.
5. Štart backendu s existujúcim `frontend/dist` a `curl http://localhost:8000/` -> vráti frontend `index.html`.
6. Kontrola `.gitignore` podľa T1 (cudzie skryté priečinky ignorované).
7. Grep na tajomstvá: žiadne kľúče/heslá v repozitári; v `frontend/dist` žiadna adresa.
8. Kontrola, že `.env.example` obsahuje všetkých 13 premenných (12 z kap. 3.3 + `PORT`).

---

## Ďalšie fázy (mimo rozsahu)

Podľa kap. 17; vo Fáze 1 sa nezačínajú.
- Fáza 2 – autentifikácia a profily: seed účtov `patrik` a `partnerka`, login/logout, bezpečné session cookies (Argon2id, hash tokenu), profil, nákupná adresa a nastavenia, testy izolácie dát.
- Fáza 3 – recepty a jedálničky: receptový katalóg, import/export XML, denný plán, detail receptu, výživové údaje, dátumové záložky, história, obľúbené/hodnotenia/poznámky.
- Fáza 4 – nákupný zoznam: výber jedálničkov/receptov, konsolidácia ingrediencií, jednotky, „mám doma“, manuálne úpravy.
- Fáza 5 – produktové ponuky: rozhranie `StoreAdapter`, mock adapter s označenými demo dátami, matching, balenia, ceny, dostupnosť, náklady doručenia, stav overenia.
- Fáza 6 – optimalizátor: 1 až 3 obchody, prah 2 €, minimálna objednávka, neznáme ceny/poplatky, uzamknuté položky, detailné testy.
- Fáza 7 – košíky a integrácie: `StoreCart`, link provider, príprava košíkov, adaptéry podľa reálnych možností, Playwright headed worker ako experiment, zastavenie pred checkoutom.
- Fáza 8 – generovanie a automatizácia: AI provider, manuálne a plánované generovanie (18:00 Europe/Bratislava, DST stratégia), história proti opakovaniu, background jobs.
- Fáza 9 – produkčné nasadenie: Docker build, produkčná DB, secrets, HTTPS, persistent storage, zálohy, CI/CD (`deploy.yml`), health checks, monitoring.

## Otvorené otázky

Žiadne, ktoré by menili výsledok Fázy 1. Zvolené konzervatívne predpoklady (viď sekciu Predpoklady): Python 3.11+, backend na porte 8000, `/health` na koreni, základný model iba `User` a `Profile` bez adresy, `.env` a `.env.example` v koreni projektu, `.gitignore` ako whitelist, `ci.yml` je zahrnutý, `IMPLEMENTATION_PROMPT.md` sa nevytvára.
