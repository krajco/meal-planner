# PLAN.md – Meal Planner, FÁZA 2 (autentifikácia a profily)

Rozsah: iba Fáza 2 podľa kap. 17 v `SPEC.md` (plus kap. 2.1, 5, 6.1 až 6.3, 9, 13 sekcie Auth a Profile, 15.3, 16, 18 body 2 a 3, 19). Fáza 1 (kostra) je hotová a schválená; jej plán je v `PLAN_FAZA1.md`. Koreň projektu je `/home/claude`.

Rozhodnutia používateľa zapracované do tohto plánu:
- Rozhodnutie 1: `ShoppingSettings` dostane nullable stĺpec `delivery_notes` (inštrukcie k doručeniu); číslo domu ostáva súčasťou poľa `street`.
- Rozhodnutie 2: východisková adresa Patrika nesmie byť v kóde ani v Git histórii; seed ju číta z lokálneho súboru mimo Gitu a/alebo z premenných prostredia; v Gite je iba vzor s neutrálnymi hodnotami.
- Overovanie, že reálna adresa nie je v repozitári: `PLAN.md` ju zámerne neobsahuje. Pred overením agent vytvorí MIMO repozitára (v scratchpade) súbor `addr_patterns.txt` s fixnými reťazcami, jeden na riadok: názov ulice a názov mestskej časti z `SPEC.md` kap. 6.3 (aj variant bez diakritiky), a nastaví `export ADDR_PATTERNS=<cesta k tomu súboru>`. Príkazy `grep ... -F -f "$ADDR_PATTERNS"` v pláne ho používajú. Súbor sa nikdy nepridáva do repozitára.

Čo už existuje a NErobí sa znova: modely `User` a `Profile` (`backend/app/db/models/`), migrácia `0001`, `UserRepository` (`get_by_username`, `add`), `Settings`/`get_settings()`/`settings_dep`, `core/logging.py` (JSON logy, maskuje kľúče obsahujúce `password`, `secret`, `token`, `cookie`, `address`), `core/exceptions.py` (`AppError`, tvar `{"error":{"code","message"}}`), `db/session.py` (`get_session`, `build_engine`), `UtcDateTime` a `TimestampMixin` v `db/base.py`, `/health`, prázdny router `/api/v1`, frontend kostra (`App.tsx`, `StatusBadge`, `useHealth`, `tokens.css`, `global.css`), Phase 1 testy (`conftest.py` s fixtúrami `settings`, `engine`, `session`, `client`).

Pravidlá platné pre všetky úlohy:
- Žiadna business logika v endpointoch ani React komponentoch (kap. 19). Router iba: validácia vstupu, volanie služby, mapovanie chýb na HTTP, cookie. Logika je v `services/` (bez importov `fastapi`) a prístup k DB iba cez `repositories/`.
- Žiadne globálne premenné na stav používateľa. Stav rate limiteru sa drží v `app.state` (inštancia na aplikáciu), nie v module.
- UI texty po slovensky, farby cez CSS variables, formuláre s labelmi, farba nie je jediný nositeľ stavu (kap. 8.7).
- Heslá sa nikdy nedostanú do kódu, testovacích literálov, logov, `.env.example`, README ani Gitu. Testy generujú heslá za behu (`secrets.token_urlsafe`), nikdy nie literály.
- Žiadne vymyslené súradnice, PSČ, ceny, URL ani dostupnosť. Docker sa nemení (okrem nevyhnutných ciest; vo Fáze 2 žiadne).
- Nikto nerobí `git commit`; zmeny iba v súboroch uvedených pri úlohe.
- Reálna východisková adresa Patrika sa NESMIE objaviť v žiadnom novom súbore v Gite (kód, testy, migrácie, README, `.env.example`, fixtúry, snapshoty, komentáre). Existuje iba v lokálnom súbore mimo Gitu (predpoklad 9). Testy a príklady používajú vymyslené neutrálne hodnoty ("Ulica", "Mesto", "Mestská časť"). `SPEC.md` ju už obsahuje a nemení sa.

## API kontrakt Fázy 2 (záväzný pre backend aj frontend)

Všetko pod `/api/v1`. Všetky odpovede z `/auth/*` a `/profile*` majú hlavičku `Cache-Control: no-store`. Mutácie (`POST`, `PATCH`) vyžadujú platnú hlavičku `Origin` (viď T7). Chyby majú tvar `{"error":{"code","message"}}` (chyby validácie vstupu ostávajú vo FastAPI formáte 422).

| Endpoint | Telo požiadavky | Úspech | Chyby |
|---|---|---|---|
| `POST /auth/login` | `{username, password}` (1..64 / 1..128 znakov, žiadne ďalšie polia) | 200 `Me`, nastaví cookie | 401 `invalid_credentials` (generické; rovnaké pre neznáme meno, zlé heslo aj neaktívny účet), 429 `too_many_attempts` + `Retry-After`, 403 `origin_not_allowed`, 422 |
| `POST /auth/logout` | – | 204, zmaže session v DB a cookie (idempotentné, aj bez session) | 403 `origin_not_allowed` |
| `GET /auth/me` | – | 200 `Me` | 401 `not_authenticated` |
| `GET /profile` | – | 200 `{display_name, avatar_url \| null, updated_at}` | 401 |
| `PATCH /profile` | podmnožina `{display_name (1..128, orezané), avatar_url (null alebo http/https URL do 512 znakov)}`, aspoň jedno pole, `extra=forbid` (`profile_id`, `user_id` -> 422) | 200 profil | 401, 403, 422 |
| `GET /profile/shopping-settings` | – | 200 `ShoppingSettings` (ak riadok neexistuje, vráti neutrálne východiskové hodnoty bez zápisu do DB, `updated_at: null`, `delivery_notes: null`) | 401 |
| `PATCH /profile/shopping-settings` | podmnožina polí z `ShoppingSettings` okrem `latitude`, `longitude`, `updated_at` (tie -> 422, `extra=forbid`); `delivery_notes` je povolené (string alebo `null`); upsert riadku vlastníka | 200 `ShoppingSettings` | 401, 403, 422 |

`Me` = `{username, role ("USER"|"ADMIN"), display_name}` (bez `id`, bez tokenu).

`ShoppingSettings` = `{street (vrátane čísla domu), city, district, postal_code | null, country_code, latitude | null, longitude | null, delivery_notes | null, purchase_mode ("delivery"|"pickup"|"both"), search_radius_km (číslo), preferred_stores (string[]), excluded_stores (string[]), max_stores (int), min_net_saving_for_extra_store (string, napr. "2.00"), include_delivery_fee, include_minimum_order_cost, include_travel_cost (bool), updated_at | null}`.

Validácia `ShoppingSettings` pri PATCH: `purchase_mode` z enumu; `search_radius_km` v rozsahu 0.5 až 50; `max_stores` 1 až 3; `min_net_saving_for_extra_store` desatinný reťazec (`Decimal`, nezáporný, najviac 2 desatinné miesta, nikdy `float`); `country_code` dve veľké písmená; `postal_code` null alebo orezaný reťazec do 16 znakov (bez vymýšľania formátu); `street`/`city`/`district` do 128 znakov; `delivery_notes` null alebo reťazec orezaný, najviac 500 znakov (po orezaní prázdny reťazec sa uloží ako `null`; riadiace znaky okrem nového riadku sa odmietnu; je to obyčajný text, nikdy HTML); `preferred_stores`/`excluded_stores` najviac 20 položiek, každá 1..64 znakov po orezaní, bez duplicít (bez ohľadu na veľkosť písmen) a zoznamy sa nesmú prekrývať. Vlastník dát je VŽDY odvodený zo session (kap. 5.1); klient `profile_id`/`user_id` neposiela a ak ich pošle, dostane 422.

Cookie: názov z `SESSION_COOKIE_NAME` (default `mp_session`), `HttpOnly`, `Secure` podľa `SESSION_COOKIE_SECURE`, `SameSite=Lax`, `Path=/api/v1`, `Max-Age` = `SESSION_TTL_HOURS` v sekundách. Token sa nikdy nevracia v tele odpovede.

## Predpoklady

1. Python 3.13 je v prostredí, projekt cieli na 3.11+ (žiadna syntax ani knižnica len pre 3.12+). Node 22.22.2+ s npm; `backend/.venv` existuje.
2. Hashovanie hesiel: `argon2-cffi` s `PasswordHasher` (Argon2id, náhodný salt na každé heslo, parametre z knižnice; `check_needs_rehash` sa pri úspešnom logine použije na prehashovanie). Max. dĺžka hesla 128 znakov (ochrana pred DoS).
3. Session token: `secrets.token_urlsafe(32)`; v DB sa ukladá iba SHA-256 hex digest (`token_hash`, 64 znakov, unikátny index). Žiadny sliding expiry: expirácia je absolútna (`SESSION_TTL_HOURS`, default 168 = 7 dní). Logout riadok v `sessions` zmaže. Pri logine sa zmažú expirované session daného používateľa a prípadná predložená stará session (ochrana pred session fixation). Pre session sa neukladá IP ani user agent (súkromie).
4. Nové premenné prostredia (všetky s bezpečným defaultom, bez tajomstiev): `SESSION_COOKIE_NAME=mp_session`, `SESSION_TTL_HOURS=168` (povolený rozsah 1 až 720), `LOGIN_MAX_ATTEMPTS=5`, `LOGIN_WINDOW_SECONDS=900`, `LOGIN_LOCKOUT_SECONDS=900`. `.env.example` bude mať 18 premenných. Heslá seed účtov ani seed premenné adresy (`MEAL_PLANNER_SEED_*`, predpoklad 9) NIE sú v `Settings` ani v `.env.example`.
5. Rate limiting: v pamäti procesu (inštancia na `app.state`, injektovateľné hodiny kvôli testom), kľúče: (a) malé písmená `username`, (b) IP klienta z `request.client.host` (`X-Forwarded-For` sa NEdôveruje; riešenie za reverzným proxy je Fáza 9). Po `LOGIN_MAX_ATTEMPTS` neúspešných pokusoch v okne `LOGIN_WINDOW_SECONDS` sa daný kľúč zablokuje na `LOGIN_LOCKOUT_SECONDS` (HTTP 429, hlavička `Retry-After`); limit na IP je 4x vyšší. Úspešný login počítadlo daného používateľa vynuluje. Obmedzenie (reštart procesu nuluje stav, viac workerov nezdieľa stav) je zdokumentované v README; trvalé úložisko je Fáza 9. Zablokovanie konkrétneho mena útočníkom je akceptované riziko (iba 2 účty, dočasné).
6. Konštantný čas: pri neznámom mene alebo neaktívnom účte sa vykoná overenie voči fixnému dummy hashu, aby sa nedala zistiť existencia účtu z časov odpovede.
7. CSRF model: cookie `SameSite=Lax` + povinná hlavička `Origin` pri `POST`/`PATCH`/`PUT`/`DELETE` pod `/api/v1` (aj login). Povolené sú originy z `CORS_ORIGINS` + `PUBLIC_BASE_URL` (ak je nastavená) + origin zhodný s hlavičkou `Host` požiadavky (aplikácia servovaná cez FastAPI). Chýbajúci alebo cudzí `Origin` -> 403 `origin_not_allowed`. Prehliadače `Origin` pri týchto metódach posielajú vždy; `curl` musí `Origin` poslať ručne.
8. Seed (účty): `scripts/create_user.py` je tenké CLI nad `app/services/seed_service.py`. Povolené mená sú iba `patrik` a `partnerka` (pevný zoznam), obe s rolou `USER` (najnižšie oprávnenia; admin funkcie neexistujú), `display_name` „Patrik“ a „Partnerka“. Heslo sa berie iba z (a) premennej prostredia `MEAL_PLANNER_PASSWORD_PATRIK` / `MEAL_PLANNER_PASSWORD_PARTNERKA` (po prečítaní sa odstráni z `os.environ`) alebo (b) interaktívne cez `getpass` s potvrdením. Heslo NIE JE argument príkazového riadku (história shellu). Minimálna dĺžka 12 znakov, nesmie sa rovnať používateľskému menu. Existujúci účet sa preskočí (žiadne prepisovanie hesla; reset hesla je mimo rozsahu). Skript nikdy nevypíše heslo ani hash. Skript potrebuje už aplikované migrácie (inak jasná chyba „spusti alembic upgrade head“). Verejná registrácia neexistuje: žiadny `/auth/register` ani iný endpoint na vytvorenie používateľa.
9. Seed profil a adresa (ROZHODNUTIE 2): každý účet dostane `Profile`. Riadok `ShoppingSettings` dostane pri seede iba `patrik`.
   - Nehodnotové východiská (SPEC kap. 6.3) sú konštanta v `seed_service.py` a neobsahujú adresu: `purchase_mode=delivery`, `search_radius_km=5`, `preferred_stores=["Tesco","BILLA","Lidl","Wolt"]`, `excluded_stores=["Kaufland"]`, `max_stores=3`, `min_net_saving_for_extra_store=2.00`, `country_code="SK"`, `postal_code=NULL`, `latitude=NULL`, `longitude=NULL`, `delivery_notes=NULL`, príznaky `include_*` podľa predpokladu 10.
   - Adresa (`street`, `city`, `district`, voliteľne `country_code`) sa NEnachádza v kóde ani v Git histórii. Seed ju načíta po poliach v tomto poradí priority: (a) premenné prostredia `MEAL_PLANNER_SEED_STREET`, `MEAL_PLANNER_SEED_CITY`, `MEAL_PLANNER_SEED_DISTRICT`, `MEAL_PLANNER_SEED_COUNTRY_CODE` (každá voliteľná; prednosť pred súborom); (b) lokálny JSON súbor `data/seed/local/patrik_shopping_defaults.json` (cestu možno prepísať premennou `MEAL_PLANNER_SEED_DEFAULTS_FILE`). Adresár `data/seed/local/` je v `.gitignore` (riadok `data/seed/local/` pridáva T9). Premenné `MEAL_PLANNER_SEED_*` sa čítajú iba v seede (nie sú v `Settings`, `.env.example` ani v Dockeri; počet 18 sa nemení).
   - V Gite je dokumentovaný vzor `data/seed/patrik_shopping_defaults.example.json` s neutrálnymi zástupnými hodnotami: `{"street": "Ulica", "city": "Mesto", "district": "Mestská časť", "country_code": "SK"}`. Seed vzor NIKDY nenačíta automaticky (zástupné hodnoty sa nesmú dostať do DB).
   - Povolené kľúče súboru: `street`, `city`, `district`, `country_code`. Neznáme kľúče, nesprávne typy, neplatný JSON alebo hodnoty porušujúce limity (128 znakov; `country_code` dve veľké písmená) -> jasná chyba, návratový kód 2, nič sa nezapíše (ani účty), správa nikdy nevypíše hodnoty.
   - Ak lokálny súbor ani premenné chýbajú, seed vytvorí `ShoppingSettings` len s nehodnotou adresy (`street=""`, `city=""`, `district=""`; „prázdne = nevyplnené“) a ostatnými predvolenými hodnotami vyššie a vypíše upozornenie „Adresa nie je nastavená; doplňte ju v Nastaveniach.“ (návratový kód 0). Čiastočne zadaná adresa (napr. iba mesto) sa uloží a chýbajúce polia ostanú prázdne; upozornenie sa vypíše, kým je `street`, `city` alebo `district` prázdne.
   - Hodnoty adresy sa nikdy nevypisujú (stdout, stderr, logy, chybové hlášky). `partnerka` riadok nemá; dostane neutrálne hodnoty pri prvom PATCH. Adresa nie je vo frontende, migrácii, testoch ani README.
   - Existujúci riadok `ShoppingSettings` sa pri opakovanom seede nemení (idempotencia; neprepisuje to, čo používateľ upravil v Nastaveniach).
10. Neutrálne východiskové hodnoty `ShoppingSettings`: `street=""`, `city=""`, `district=""`, `delivery_notes=NULL`, `country_code="SK"`, `purchase_mode=delivery`, `search_radius_km=5`, `preferred_stores=[]`, `excluded_stores=[]`, `max_stores=3`, `min_net_saving_for_extra_store=2.00`, `include_delivery_fee=true`, `include_minimum_order_cost=true`, `include_travel_cost=false` (kap. 18 bod 14 hovorí, že cena zahŕňa známe dopravné poplatky; SPEC pre tieto príznaky hodnoty neuvádza, preto sú konzervatívne a platia aj pre Patrika). `street`, `city`, `district` sú NOT NULL, prázdny reťazec znamená „nevyplnené“ (SPEC ich neoznačuje ako nullable).
11. Súradnice: `latitude`/`longitude` existujú v tabuľke (kap. 6.3), ale vo Fáze 2 ich nikto nezapisuje (geokódovanie je mimo rozsahu a SPEC hovorí „súradnice ukladaj až po overení“); API ich vracia ako `null` a PATCH ich odmietne. Pre súradnice a `search_radius_km` sa používa `Float` (nie sú to peniaze); `min_net_saving_for_extra_store` je `Numeric(10,2)`/`Decimal` bez prechodu cez `float`, v JSON ako reťazec.
12. Adresa a `delivery_notes` sú citlivé údaje (kap. 9, 16): neloguje sa (logger maskuje kľúče s `address`; ostatné polia ako `street`, `city`, `district`, `delivery_notes` sa do logov vôbec nedávajú), nie je v bundle, XML ani URL; odpovede majú `no-store`.
13. Zmeny `password_hash` formátu: `users.password_hash` (String(255)) stačí pre Argon2id reťazec; stĺpec sa nemení.
13a. Rozhodnutie 1 (používateľ): `ShoppingSettings` dostane nový nullable stĺpec `delivery_notes` (`Text`, bez defaultu, `NULL`) nad rámec tabuľky v kap. 6.3; číslo domu ostáva súčasťou `street` (žiadny samostatný stĺpec). Stĺpec vzniká v migrácii `0002` spolu s tabuľkou. Seed ho nenastavuje.
14. Frontend: žiadne nové závislosti (bez `react-router`); prepínanie pohľadov stavom v `App.tsx`. Žiadny `localStorage`/`sessionStorage`/`document.cookie`/IndexedDB; autentifikácia je iba HttpOnly cookie, ktorú JavaScript nevidí. Fetch používa `credentials: "same-origin"` (ak je `VITE_API_BASE_URL` nastavená na iný origin, `"include"`). Stav relácie sa pri štarte zistí cez `GET /auth/me`.
15. Docker sa nemení. `backend/Dockerfile` kopíruje iba `backend/` a `frontend/dist`, preto `scripts/create_user.py` nie je v image; v README sa uvedie, že seed vo Fáze 2 sa spúšťa lokálne a podpora v kontajneri je Fáza 9. Migrácia `0002` sa v kontajneri aplikuje automaticky (existujúci `alembic upgrade head`).
16. `APP_ENV=production` s `SESSION_COOKIE_SECURE=false` aplikácia odmietne spustiť (rozšírenie existujúcej kontroly placeholderu `SECRET_KEY`; kap. 5.2 „Secure v produkcii“).
17. Stav `frontend/package-lock.json`: pri plánovaní sa v lock súbore našli záznamy `@rolldown/binding-win32-x64-msvc` aj `-linux-x64-gnu` (verzia 1.2.19) a `lightningcss-win32-x64-msvc`. T1 preto začína presnou diagnostikou, čo (ak vôbec niečo) chýba (napr. tranzitívne voliteľné balíky wasm32 binding-u, polia `resolved`/`integrity`), a mení lock iba ak overenie nájde reálnu chybu. Ak sa chyba na Linuxe nedá reprodukovať, T1 to výslovne nahlási a spraví preventívnu opravu, ktorú overí skriptom a simulovanou inštaláciou pre `win32`.

## Prehľad úloh a paralelizácie

| Úloha | Názov | Závisí na | Paralelne s |
|---|---|---|---|
| T1 | Oprava `package-lock.json` (Windows + Linux), `engines`, `.nvmrc` | – | všetko ostatné |
| T2 | Konfigurácia, závislosti, `.env.example` | – | T1, T4, T13 |
| T3 | Základy: hashovanie, token, rate limiter, `services/`+`schemas/` balíky | T2 | T4, T13, T14, T15 |
| T4 | Modely `UserSession` a `ShoppingSettings` (vrátane `delivery_notes`), migrácia 0002, repozitáre | – | T1, T2, T3, T13 |
| T5 | Služba autentifikácie (`auth_service`) | T3, T4 | T6, T9, T16 |
| T6 | Služba profilu (`profile_service`) a schémy profilu | T3, T4 | T5, T9, T16 |
| T7 | API: `deps.py`, cookie helper, router `/auth`, registrácia | T2, T3, T5 | T6, T9, T16 |
| T8 | API: router `/profile`, registrácia | T6, T7 | T9, T10, T16 |
| T9 | Seed služba, `scripts/create_user.py`, lokálny súbor s adresou mimo Gitu, vzor, `.gitignore` | T3, T4 | T5, T6, T7, T8, T16 |
| T10 | Integračné testy: fixtúry, login/logout/me, cookie, hash tokenu | T7 (a T9 nie) | T8, T9, T16 |
| T11 | Integračné testy: brute-force, Origin/CSRF, generické chyby | T10 | T12 |
| T12 | Integračné testy: profil, nákupné nastavenia, izolácia používateľov | T8, T10 | T11 |
| T13 | Frontend: HTTP klient, typy, auth stav (`AuthProvider`, `useAuth`) | – | T1, T2, T3, T4 |
| T14 | Frontend: obrazovka prihlásenia | T13 | T15, T3..T12 |
| T15 | Frontend: stránka Nastavenia (profil + nákup) | T13 | T14 |
| T16 | Frontend: integrácia do `App.tsx` + úprava testov | T14, T15 | T5..T12 |
| T17 | README | T1..T16 | – |
| T18 | Záverečné overenie celej fázy (tester, bez nových súborov) | T1..T17 | – |

Navrhované vlny pre orchestrátora:
- Vlna 1 (paralelne): T1, T2, T4, T13.
- Vlna 2 (paralelne): T3 (po T2), T14, T15 (po T13).
- Vlna 3 (paralelne): T5, T6, T9 (po T3 a T4), T16 (po T14 a T15).
- Vlna 4: T7 (po T5).
- Vlna 5 (paralelne): T8 (po T6 a T7), T10 (po T7).
- Vlna 6 (paralelne): T11, T12 (po T10; T12 aj po T8).
- Vlna 7: T17, potom T18 (tester) a review.

Vlastníctvo spoločných súborov (v celej fáze ich mení iba uvedená úloha, ostatné úlohy do nich nezasahujú):

| Súbor | Vlastník |
|---|---|
| `backend/requirements.txt` | T2 |
| `backend/app/core/config.py` | T2 |
| `.env.example` | T2 |
| `backend/tests/test_config.py` | T2 |
| `backend/app/services/__init__.py`, `backend/app/services/errors.py`, `backend/app/schemas/__init__.py` | T3 |
| `backend/app/db/models/__init__.py` | T4 |
| `backend/app/api/deps.py` | T7 |
| `backend/app/api/v1/__init__.py` | T7 (registrácia `auth`), potom T8 (registrácia `profile`; sekvenčne, T8 po T7) |
| `backend/app/main.py` | nikto (nemení sa; limiter sa vytvára lazy v `deps.py` na `app.state`) |
| `backend/tests/conftest.py` | T10 (T11 a T12 ho iba používajú) |
| `frontend/package.json`, `frontend/package-lock.json`, `frontend/.nvmrc` | T1 (ostatné frontend úlohy nepridávajú závislosti) |
| `frontend/src/services/api.ts`, `frontend/src/hooks/useHealth.ts`, `frontend/src/components/StatusBadge.tsx` | nikto (nemenia sa) |
| `frontend/src/app/App.tsx`, `frontend/src/app/App.test.tsx`, `frontend/src/styles/global.css`, `frontend/src/main.tsx` | T16 |
| `README.md` | T17 |
| `.gitignore` | T9 (jediná zmena: pridať riadok `data/seed/local/` s krátkym komentárom; nič iné sa nemení; v `.gitignore` už je `!/data/` a pravidlá `data/*.db`, `data/db/`, takže nový riadok je doplnok) |
| `data/seed/patrik_shopping_defaults.example.json` | T9 |
| `PLAN.md` | iba plánovač |

Nemenia sa vôbec: `backend/app/main.py`, `core/exceptions.py`, `core/logging.py`, `db/session.py`, `db/base.py`, `db/models/user.py`, `db/models/profile.py`, `repositories/user_repository.py`, migrácia `0001`, `Dockerfile`, `docker-compose.yml`, `ci.yml`, `SPEC.md`. (`.gitignore` mení iba T9, viď tabuľku vyššie.)

---

## T1 – Oprava `package-lock.json` pre Windows (x64) aj Linux, `engines`, `.nvmrc`

Cieľ: `npm ci` v `frontend/` prejde na Windows x64 aj Linux x64 (npm bug 4828: lock vygenerovaný na jednej platforme neobsahuje všetky voliteľné natívne balíky rolldown/lightningcss). Súčasne (nálezy z review Fázy 1) `engines.node` = `^22.22.2 || ^24.15.0 || >=26.0.0` a `.nvmrc` = `22.22.2`. Nič iné sa nemení (žiadne zmeny verzií existujúcich závislostí, žiadne nové závislosti, žiadne iné skripty).

Súbory (mení):
- `/home/claude/frontend/package-lock.json`
- `/home/claude/frontend/package.json` (iba pole `engines`; `packages[""].engines` v locku sa musí zhodovať)
- `/home/claude/frontend/.nvmrc` (obsah `22.22.2` a koncový newline)

Závislosti: žiadne.

Postup (všetko realizovateľné na Linuxe; pomocné súbory a pracovné kópie iba v scratchpade, nie v repozitári):
1. Záloha: skopíruj `package.json` a `package-lock.json` do scratchpadu (`.../scratchpad/lock_before/`).
2. Diagnostika pomocou overovacieho skriptu (python3 `-I` alebo node, uložený v scratchpade, nie v repozitári), ktorý zo `package-lock.json` zistí: (a) pre každý balík s `optionalDependencies` (rolldown, lightningcss a pod.) či každý cieľ existuje v `packages` s `version`, `resolved` a `integrity`; (b) či existujú záznamy `@rolldown/binding-win32-x64-msvc`, `@rolldown/binding-linux-x64-gnu`, `lightningcss-win32-x64-msvc`, `lightningcss-linux-x64-gnu`; (c) či existujú tranzitívne závislosti wasm32 binding-u (`@emnapi/core`, `@emnapi/runtime`, `@napi-rs/wasm-runtime`, `@emnapi/wasi-threads`, `@tybys/wasm-util`). Vypíš, čo chýba.
3. Simulácia cudzej platformy bez zásahu do `frontend/`: v novej prázdnej kópii (`.../scratchpad/lock_sim_win/`, len `package.json` + `package-lock.json`) spusti `npm ci --os=win32 --cpu=x64 --ignore-scripts` a over, že vznikol `node_modules/@rolldown/binding-win32-x64-msvc`; zopakuj v ďalšej kópii s `--os=linux --cpu=x64 --libc=glibc` a over `node_modules/@rolldown/binding-linux-x64-gnu`. Chybová hláška typu „Missing: … from lock file“ je presne symptóm, ktorý sa má odstrániť.
4. Ak niečo chýba: oprava v tomto poradí preferencie. (A) V pracovnej kópii v scratchpade `npm install --package-lock-only --ignore-scripts --os=win32 --cpu=x64`, potom `--os=linux --cpu=x64 --libc=glibc` (prípadne aj `--os=darwin`), a skontroluj, že záznamy z oboch behov sú v locku spolu. (B) Ak (A) záznamy nedoplní, pridaj chýbajúce voliteľné balíky explicitne (`npm install --package-lock-only --no-save --include=optional <balík>@<presne verzia z lock-u>` v pracovnej kópii), bez zápisu do `dependencies`/`devDependencies` v `package.json`. (C) Posledná možnosť, regenerácia od nuly (`rm package-lock.json` + `npm install --package-lock-only`), iba ak sa verzie existujúcich balíkov nezmenia (porovnaj mapu `meno -> verzia` pred/po); inak ju nepoužiť.
5. Výsledný `package-lock.json` skopíruj do `frontend/`, uprav `engines` v `package.json` a `.nvmrc`, a ak ich nezmenil `npm`, ručne zosúlaď `packages[""].engines` v locku.
6. Ak diagnostika v kroku 2 a 3 nenájde žiadnu chybu, napíš to do výstupu a zmeň iba `engines` a `.nvmrc` (+ zodpovedajúce pole v locku).

Akceptačné kritériá:
- Overovací skript: žiadny chýbajúci voliteľný cieľ, všetky záznamy majú `resolved` a `integrity`; prítomné sú všetky štyri kľúčové balíky z kroku 2b.
- Mapa `meno -> verzia` všetkých pôvodných balíkov je po oprave nezmenená (iba pridané záznamy sú povolené).
- Simulovaný `npm ci` pre `win32/x64` aj `linux/x64` prejde a nainštaluje príslušný `@rolldown/binding-*`.
- Reálny `npm ci` v `frontend/` na Linuxe prejde; `npm run typecheck`, `npm test -- --run`, `npm run build` prejdú.
- `package.json`: `"engines": {"node": "^22.22.2 || ^24.15.0 || >=26.0.0"}`; `.nvmrc`: `22.22.2`. `git diff` nad `package.json` ukazuje iba riadok `engines`.

Overenie:
```
cd /home/claude/frontend && npm ci && npm run typecheck && npm test -- --run && npm run build
node -e "const p=require('./package.json');console.log(p.engines.node)" && cat .nvmrc
```
plus simulácie z kroku 3 (príkazy a ich výstup priloží implementátor) a výstup overovacieho skriptu.

Očakávaný výstup: stručná správa čo bolo chybné (alebo že nič), ktorá z metód A/B/C bola použitá, výstup overenia.

---

## T2 – Konfigurácia, závislosti, `.env.example`

Cieľ: nové nastavenia pre session a rate limiting, závislosť `argon2-cffi`, aktualizovaný `.env.example` a test konfigurácie.

Súbory (mení):
- `/home/claude/backend/requirements.txt` (pridať `argon2-cffi>=23.1`)
- `/home/claude/backend/app/core/config.py` (nové polia, validácie, pomocné vlastnosti)
- `/home/claude/.env.example` (5 nových premenných, stručný komentár po slovensky, bez tajomstiev; spolu 18; bez `MEAL_PLANNER_SEED_*` a bez hesiel)
- `/home/claude/backend/tests/test_config.py` (aktualizovať počet 13 -> 18 a množinu `EXPECTED_VARS`; nové testy)

Podrobnosti:
- Nové polia `Settings`: `session_cookie_name: str = "mp_session"` (neprázdny, bez medzier a bodkočiarok), `session_ttl_hours: int = 168` (1..720), `login_max_attempts: int = 5` (>=1), `login_window_seconds: int = 900` (>=1), `login_lockout_seconds: int = 900` (>=1).
- Nová vlastnosť `allowed_origins` (množina normalizovaných originov `scheme://host[:port]` z `cors_origins_list` a `public_base_url`, ak je neprázdna).
- Nový validátor: `app_env == "production"` a `session_cookie_secure is False` -> `ValueError` s jasnou slovenskou správou (predpoklad 16).
- Existujúce testy, ktoré vytvárajú `production` nastavenie (`test_production_with_real_secret_ok`), sa upravia tak, aby posielali aj `session_cookie_secure=True`.

Závislosti: žiadne.

Akceptačné kritériá:
- Defaulty sedia s predpokladom 4; neplatné hodnoty (TTL 0, negatívne pokusy) zlyhajú validáciou.
- `.env.example` má presne 18 premenných, `AI_API_KEY` je prázdny, žiadna premenná nenesie heslo ani tajomstvo (okrem placeholderu `SECRET_KEY=change-me`), nie je tam žiadna adresa.
- `allowed_origins` obsahuje `http://localhost:5173` a pri nastavenej `PUBLIC_BASE_URL` aj ju (bez koncového `/`).
- Production bez `SESSION_COOKIE_SECURE=true` odmietne štart.

Overenie:
```
cd /home/claude/backend && . .venv/bin/activate && pip install -r requirements.txt && python -c "import argon2; print(argon2.__version__)" && pytest -q tests/test_config.py
```

Očakávaný výstup: všetky testy v `test_config.py` zelené, vypísaný počet.

---

## T3 – Základy: hashovanie hesiel, session token, rate limiter, balíky

Cieľ: čisté (bez FastAPI) stavebné bloky bezpečnosti a prázdne balíky `services/` a `schemas/`.

Súbory (vytvára):
- `/home/claude/backend/app/services/__init__.py`
- `/home/claude/backend/app/services/errors.py` (doménové výnimky bez FastAPI: `AuthenticationFailed`, `RateLimited` s `retry_after_seconds`, `NotFound`, `ValidationFailed`; routery ich mapujú na `AppError`)
- `/home/claude/backend/app/schemas/__init__.py` (prázdny)
- `/home/claude/backend/app/core/security.py` (`hash_password`, `verify_password` (vracia bool, nikdy nevyhodí pri poškodenom hashi), `password_needs_rehash`, `verify_dummy_password` (konštantný čas pre neznáme meno), `generate_session_token`, `hash_session_token` (SHA-256 hex), `constant_time_equals`; Argon2id cez `argon2.PasswordHasher`; nelogovať nič)
- `/home/claude/backend/app/services/login_rate_limiter.py` (`LoginRateLimiter(max_attempts, window_seconds, lockout_seconds, clock=time.monotonic)`; metódy `check(key) -> None | raises RateLimited`, `register_failure(key)`, `register_success(key)`; vlastné dvojice kľúčov (username, ip); vlákno-bezpečné (`threading.Lock`); bez modulového stavu, pamäť sa čistí od expirovaných záznamov)
- `/home/claude/backend/tests/test_security.py`
- `/home/claude/backend/tests/test_login_rate_limiter.py`

Závislosti: T2.

Akceptačné kritériá:
- Hash začína `$argon2id$`; dva hashe rovnakého hesla sú rôzne (vlastný salt); správne heslo prejde, nesprávne zlyhá, prázdny alebo poškodený hash vráti `False`.
- Hash tokenu je 64-znakový hex, deterministický, a nerovná sa tokenu; dva vygenerované tokeny sa líšia a majú >= 32 bajtov entropie.
- Limiter: po N zlyhaniach v okne blokuje na čas lockoutu a `retry_after_seconds` je kladné; po uplynutí lockoutu (injektované hodiny) pustí; `register_success` vynuluje; samostatné kľúče sa neovplyvňujú; nepoužíva `time.sleep`.
- Testy nemajú žiadny literál hesla (generované za behu).

Overenie:
```
cd /home/claude/backend && . .venv/bin/activate && pytest -q tests/test_security.py tests/test_login_rate_limiter.py && grep -rn "fastapi" app/core/security.py app/services/ || echo "no fastapi in services/security"
```

Očakávaný výstup: zelené testy (počet), potvrdenie, že `services/` a `core/security.py` neimportujú `fastapi`.

---

## T4 – Modely `UserSession` a `ShoppingSettings` (vrátane `delivery_notes`), migrácia 0002, repozitáre

Cieľ: databázová vrstva pre session a nákupné nastavenia podľa kap. 6.3 a 5.2, rozšírená o stĺpec `delivery_notes` (rozhodnutie 1, predpoklad 13a).

Súbory (vytvára / mení):
- `/home/claude/backend/app/db/models/user_session.py` (nový; trieda `UserSession`, tabuľka `sessions`: `id` PK, `user_id` FK `users.id` `ondelete=CASCADE` s indexom, `token_hash` `String(64)` unikátny, `created_at`, `expires_at` (oba `UtcDateTime`); žiadny stĺpec pre surový token)
- `/home/claude/backend/app/db/models/shopping_settings.py` (nový; `ShoppingSettings`, tabuľka `shopping_settings`, PK aj FK `profile_id` -> `profiles.id` `CASCADE`; stĺpce presne podľa kap. 6.3 vrátane `updated_at` (s `onupdate`) a východiskov z predpokladov 10 a 11; NOVÝ stĺpec `delivery_notes` `Text`, `nullable=True`, bez defaultu (číslo domu ostáva v `street`, žiadny nový stĺpec pre číslo); `purchase_mode` ako `Enum(PurchaseMode, native_enum=False, create_constraint=True)` s hodnotami `delivery|pickup|both`; `preferred_stores`/`excluded_stores` `JSON`, NOT NULL; `min_net_saving_for_extra_store` `Numeric(10,2)` s `Decimal` bez straty presnosti aj v SQLite (bez varovaní o Decimal; implementátor zvolí `TypeDecorator` alebo filter, ale nikdy `float`); CHECK `search_radius_km > 0` a `max_stores >= 1`)
- `/home/claude/backend/app/db/models/__init__.py` (mení: pridať export oboch modelov a `PurchaseMode`)
- `/home/claude/backend/migrations/versions/0002_sessions_and_shopping_settings.py` (`down_revision = "0001"`; iba schéma (vrátane stĺpca `delivery_notes`), ŽIADNE dáta, žiadna adresa; `downgrade` tabuľky odstráni; v SQLite používa `batch_alter_table` tam, kde treba)
- `/home/claude/backend/app/repositories/session_repository.py` (`add`, `get_active_by_token_hash(token_hash, now)` s načítaním `User`, `delete_by_token_hash`, `delete_expired_for_user(user_id, now)`)
- `/home/claude/backend/app/repositories/profile_repository.py` (`get_by_user_id(user_id)`, `add`)
- `/home/claude/backend/app/repositories/shopping_settings_repository.py` (`get_by_profile_id(profile_id)`, `add`)
- `/home/claude/backend/tests/test_models_phase2.py` (unikátnosť `token_hash`, kaskáda mazania používateľa/profilu, FK, CHECK obmedzenia, `Decimal("2.00")` roundtrip, JSON zoznamy, `profile_id` ako PK, UTC čas; `delivery_notes`: predvolene `None`, uloží a načíta viacriadkový text, `None` sa uloží ako NULL; testovacie adresy sú neutrálne ("Ulica 1", "Mesto"))
- `/home/claude/backend/tests/test_migration_0002.py` (upgrade head vytvorí `sessions` a `shopping_settings`; stĺpec `delivery_notes` existuje, je typu text a `nullable`; downgrade na `0001` ich odstráni a `users`/`profiles` ostanú; downgrade na `base`; `compare_metadata` nehlási rozdiel; v čistej DB po migrácii je `shopping_settings` prázdna)

Nemení `models/user.py`, `models/profile.py`, `user_repository.py`, `0001`, `tests/test_migrations.py`.

Závislosti: žiadne (Fáza 1).

Akceptačné kritériá:
- `alembic upgrade head` a `alembic check` na čistej SQLite prejdú; `alembic downgrade 0001` a `alembic downgrade base` prejdú.
- `shopping_settings.delivery_notes` existuje ako nullable text; `alembic check` nehlási rozdiel medzi modelom a migráciou.
- Repozitáre neobsahujú business logiku (iba dotazy); `get_active_by_token_hash` nevráti expirovanú session.
- Mazanie používateľa zmaže jeho session (kaskáda, s `PRAGMA foreign_keys=ON`).
- Migrácia ani testy neobsahujú reálnu adresu.

Overenie:
```
cd /home/claude/backend && . .venv/bin/activate && S=/tmp/claude-0/-home-claude/8bf7bf82-cd57-5a43-9e34-3639313928ee/scratchpad && rm -f $S/t4.db && DATABASE_URL=sqlite:///$S/t4.db alembic upgrade head && DATABASE_URL=sqlite:///$S/t4.db alembic check && DATABASE_URL=sqlite:///$S/t4.db alembic downgrade 0001 && DATABASE_URL=sqlite:///$S/t4.db alembic upgrade head && pytest -q tests/test_models_phase2.py tests/test_migration_0002.py tests/test_migrations.py tests/test_db_models.py
```

Očakávaný výstup: migrácie prechádzajú oboma smermi, testy zelené (počet).

---

## T5 – Služba autentifikácie

Cieľ: celá logika prihlásenia mimo FastAPI (kap. 5.2): overenie hesla, rate limiting, vydanie, overenie a zrušenie session, auditné logy.

Súbory (vytvára):
- `/home/claude/backend/app/services/auth_service.py`
- `/home/claude/backend/tests/test_auth_service.py`

Správanie `AuthService(session, settings, rate_limiter, clock)` (bez `fastapi`; DB iba cez repozitáre):
- `login(username, password, client_ip, current_token=None) -> IssuedSession` (obsahuje surový token iba pre router, `expires_at`, `User` a `Profile`/`display_name`): najprv `rate_limiter.check` pre (username malými písmenami) a IP; neznáme meno a neaktívny účet vykonajú dummy overenie a vyhodia rovnaké `AuthenticationFailed` ako zlé heslo; pri úspechu: prípadné prehashovanie (`password_needs_rehash`), vynulovanie počítadla, zmazanie expirovaných session používateľa a predloženej starej session, vytvorenie novej (`token_hash` = SHA-256, `expires_at = now + SESSION_TTL_HOURS`), `commit`.
- `authenticate_token(token) -> CurrentUser | None` (aktívny používateľ, neexpirovaná session; neaktívny používateľ -> `None`).
- `logout(token)`: zmaže riadok session (idempotentné).
- Auditné logy (kap. 5.3) cez `logging.getLogger("app.audit")`: `login_success`, `login_failed` (dôvod iba ako kód: `bad_credentials`/`locked`), `logout`. Polia: `username` (orezané na 64 znakov, bez riadiacich znakov kvôli log injection), `client_ip`; NIKDY heslo, token, hash ani cookie.

Závislosti: T3, T4.

Akceptačné kritériá:
- Správny login vytvorí práve jeden riadok `sessions` s `token_hash` != token; zlý login nevytvorí nič.
- Neznáme meno, zlé heslo a neaktívny účet vyhodia identickú výnimku s identickou správou.
- Po N chybách je ďalší pokus (aj so správnym heslom) `RateLimited`.
- Expirovaná session (injektované hodiny) neautentifikuje; po `logout` token neautentifikuje.
- `caplog` neobsahuje heslo ani token ani `token_hash` (test s heslami generovanými za behu).
- Úspešný login so starým hashom s nižšími parametrami ho prehashuje na aktuálne parametre.

Overenie:
```
cd /home/claude/backend && . .venv/bin/activate && pytest -q tests/test_auth_service.py && grep -n "fastapi" app/services/auth_service.py || echo "no fastapi"
```

Očakávaný výstup: zelené testy (počet).

---

## T6 – Služba profilu a schémy profilu

Cieľ: logika čítania a úpravy profilu a nákupných nastavení vlastníka (kap. 5.1, 6.3, 9) a pydantic schémy s validáciou z API kontraktu, vrátane `delivery_notes` (rozhodnutie 1).

Súbory (vytvára):
- `/home/claude/backend/app/schemas/profile.py` (`ProfileOut`, `ProfileUpdate`, `ShoppingSettingsOut`, `ShoppingSettingsUpdate`; `model_config = ConfigDict(extra="forbid")` pri vstupných schémach; `Decimal` ako reťazec s 2 desatinnými miestami na výstupe; validácie podľa kontraktu; žiadne `profile_id`/`user_id`/`latitude`/`longitude` vo vstupných schémach; `delivery_notes: str | None` na vstupe aj výstupe, validácia: orezanie, max 500 znakov, prázdny reťazec po orezaní -> `None`, riadiace znaky okrem `\n` zakázané; `street` je jedno pole vrátane čísla domu)
- `/home/claude/backend/app/services/profile_service.py` (`ProfileService(session)`; `get_profile(user_id)`, `update_profile(user_id, data)`, `get_shopping_settings(user_id)` (neutrálne východiská z predpokladu 10 vrátane `delivery_notes=None`, ak riadok neexistuje, bez zápisu), `update_shopping_settings(user_id, data)` (upsert; mení iba poslané polia, vrátane explicitného `delivery_notes: null`, ktorým sa text zmaže; kontrola prekrytia `preferred`/`excluded` sa robí nad výsledným stavom, nie len nad poslanými poľami); vlastník sa vždy určuje z `user_id`, ktorý dodá router zo session; neexistujúci profil -> `NotFound`; `delivery_notes` sa nikdy nelogujú)
- `/home/claude/backend/tests/test_profile_service.py`
- `/home/claude/backend/tests/test_profile_schemas.py`

Závislosti: T3, T4.

Akceptačné kritériá:
- Služba nemá parameter `profile_id`; dve rôzne `user_id` nikdy nevidia ani nemenia dáta toho druhého (test s dvoma používateľmi v tej istej DB, vrátane `delivery_notes`).
- Neznáme polia, `latitude`, `longitude`, `profile_id`, `user_id`, `updated_at` v PATCH telo -> chyba validácie.
- Hranice: `max_stores` 0 a 4 zlyhajú, 1 až 3 prejdú; `search_radius_km` 0.4 a 51 zlyhajú; `min_net_saving` `"-1"`, `"2.001"`, `"abc"` zlyhajú, `"2.5"` sa uloží ako `Decimal("2.50")` a vráti sa `"2.50"`; duplicity a prekrytie zoznamov obchodov zlyhajú; `avatar_url` so schémou `javascript:` zlyhá.
- `delivery_notes`: 500 znakov prejde, 501 zlyhá; `"  text  "` sa uloží ako `"text"`; `""` a `"   "` -> `None`; `null` zmaže existujúcu hodnotu; riadiaci znak (napr. `\x00`) zlyhá; viacriadkový text s `\n` prejde; chýbajúce pole v PATCH hodnotu nezmení.
- PATCH jedného poľa nezmení ostatné polia; prázdne telo zlyhá.
- Testovacie hodnoty adresy sú neutrálne ("Ulica 1", "Mesto"), nie reálna adresa.

Overenie:
```
cd /home/claude/backend && . .venv/bin/activate && pytest -q tests/test_profile_service.py tests/test_profile_schemas.py && grep -n "fastapi" app/services/profile_service.py || echo "no fastapi"
```

Očakávaný výstup: zelené testy (počet).

---

## T7 – API: závislosti, cookie, router `/auth`

Cieľ: HTTP vrstva autentifikácie (tenká): login, logout, `GET /auth/me`, aktuálny používateľ zo session, Origin kontrola, cookie, `no-store`.

Súbory (vytvára / mení):
- `/home/claude/backend/app/api/deps.py` (mení; zachovať `settings_dep`; pridať: `get_db` (preexport `get_session`), `get_login_rate_limiter(request)` (lazy vytvorí a uloží do `request.app.state`, konfigurácia z `settings_dep`), `require_same_origin` (pri `POST`/`PATCH`/`PUT`/`DELETE` kontroluje `Origin` voči `settings.allowed_origins` a hlavičke `Host`; porušenie -> `AppError` 403 `origin_not_allowed` so všeobecnou správou), `no_store` (nastaví `Cache-Control: no-store`), `get_current_user` (prečíta cookie `SESSION_COOKIE_NAME`, zavolá `AuthService.authenticate_token`, inak `AppError` 401 `not_authenticated`); `get_client_ip(request)` z `request.client.host` bez dôvery k `X-Forwarded-For`)
- `/home/claude/backend/app/api/session_cookie.py` (nový; `set_session_cookie(response, token, settings)` a `clear_session_cookie(response, settings)`: `HttpOnly`, `Secure=settings.session_cookie_secure`, `SameSite=lax`, `Path=/api/v1`, `Max-Age`)
- `/home/claude/backend/app/schemas/auth.py` (nový; `LoginRequest` (`extra=forbid`, dĺžky podľa kontraktu), `MeResponse`)
- `/home/claude/backend/app/api/v1/auth.py` (nový; router `/auth` so závislosťami `require_same_origin` a `no_store`; mapovanie `AuthenticationFailed` -> 401 `invalid_credentials` s generickou správou „Nesprávne používateľské meno alebo heslo.“, `RateLimited` -> 429 `too_many_attempts` + `Retry-After`)
- `/home/claude/backend/app/api/v1/__init__.py` (mení; `router.include_router(auth.router)`)

Nepridáva žiadny endpoint na registráciu ani zoznam používateľov. `main.py` sa nemení.

Závislosti: T2, T3, T5.

Akceptačné kritériá:
- Správanie presne podľa API kontraktu (tabuľka vyššie), vrátane 204 na logout bez session a vymazania cookie (rovnaký `Path`).
- Surový token sa nevyskytuje v tele žiadnej odpovede ani v logoch.
- `GET /auth/me` s expirovanou, zmazanou alebo cudzou cookie -> 401.
- Žiadna business logika v routeri (iba volanie `AuthService`, mapovanie chýb, cookie).
- Existujúce testy Fázy 1 (`/health`) ostávajú zelené.

Overenie:
```
cd /home/claude/backend && . .venv/bin/activate && python -c "from app.main import app; print([r.path for r in app.routes if r.path.startswith('/api/v1')])" && pytest -q
```
(zoznam ciest musí obsahovať `/api/v1/auth/login`, `/api/v1/auth/logout`, `/api/v1/auth/me` a žiadnu cestu s `register`; podrobné testy HTTP správania sú v T10 a T11.)

Očakávaný výstup: aplikácia sa importuje, pôvodné testy zelené, výpis ciest.

---

## T8 – API: router `/profile`

Cieľ: endpointy `GET/PATCH /profile` a `GET/PATCH /profile/shopping-settings`, vlastník vždy zo session; kontrakt `ShoppingSettings` zahŕňa `delivery_notes` (rozhodnutie 1).

Súbory (vytvára / mení):
- `/home/claude/backend/app/api/v1/profile.py` (nový; router `/profile` so závislosťami `require_same_origin` a `no_store`; všetky 4 endpointy vyžadujú `get_current_user`; do služby sa posiela iba `current_user.id`; žiadny parameter `profile_id` ani v ceste, ani v query, ani v tele; `response_model` pre nákupné nastavenia je `ShoppingSettingsOut` s poľom `delivery_notes` (string alebo `null`); PATCH telo je `ShoppingSettingsUpdate`, kde `delivery_notes` je povolené a `latitude`/`longitude`/`updated_at` -> 422; mapovanie `NotFound`/`ValidationFailed` na `AppError`; žiadne logovanie tela požiadavky ani adresy)
- `/home/claude/backend/app/api/v1/__init__.py` (mení; pridať `router.include_router(profile.router)`; spúšťa sa až po T7)

Závislosti: T6, T7.

Akceptačné kritériá:
- Cesty a tvary podľa API kontraktu; `GET /profile/shopping-settings` pre používateľa bez riadku vráti neutrálne východiská (vrátane `delivery_notes: null`) a nezapíše nič do DB.
- `PATCH /profile/shopping-settings` s `{"delivery_notes": "text"}` vráti 200 a v odpovedi `delivery_notes` s hodnotou; `{"delivery_notes": null}` hodnotu zmaže; 501 znakov -> 422.
- Query parameter `profile_id` je ignorovaný (nemá vplyv na vlastníka).
- Bez cookie všetky 4 endpointy vrátia 401.

Overenie:
```
cd /home/claude/backend && . .venv/bin/activate && python -c "from app.main import app; print(sorted(r.path for r in app.routes if '/profile' in r.path))" && pytest -q
```

Očakávaný výstup: cesty `/api/v1/profile` a `/api/v1/profile/shopping-settings`, pôvodné testy zelené.

---

## T9 – Seed služba, `scripts/create_user.py`, adresa z lokálneho súboru mimo Gitu, `.gitignore`

Cieľ: vytvorenie účtov `patrik` a `partnerka` bez toho, aby sa heslo dostalo do kódu, logov alebo Gitu (kap. 2, 5.1, 6.3, 9), a zároveň bez toho, aby sa reálna východisková adresa Patrika dostala do kódu alebo Git histórie (rozhodnutie 2, predpoklad 9). T9 je vo Fáze 2 jediným vlastníkom `.gitignore`.

Súbory (vytvára / mení):
- `/home/claude/backend/app/services/seed_service.py` (nový; `create_account(session, username, password, address_defaults=None) -> CreateResult` (`created`/`exists`): validácia mena voči pevnému zoznamu a hesla (min. 12 znakov, rôzne od mena, max. 128), Argon2id hash cez `core/security.py`, vytvorenie `User` (rola `USER`, aktívny) + `Profile` (`display_name`) v jednej transakcii; pre `patrik` aj `ShoppingSettings` z konštanty nehodnotových východísk (predpoklad 9) a zo vstupného `address_defaults` (`street`/`city`/`district`/`country_code`; `None` -> prázdna adresa); existujúci účet ani jeho nastavenia sa nemenia. Ďalej `load_address_defaults(environ, file_path=None) -> AddressDefaults` (čistá funkcia bez FastAPI: čítanie `MEAL_PLANNER_SEED_STREET|CITY|DISTRICT|COUNTRY_CODE` s prednosťou pred súborom, potom JSON súbor z `MEAL_PLANNER_SEED_DEFAULTS_FILE` alebo predvolenej cesty `<koreň repozitára>/data/seed/local/patrik_shopping_defaults.json`; chýbajúci súbor nie je chyba; validácia povolených kľúčov a limitov podľa predpokladu 9; chyby sú výnimky bez hodnôt v správe; `AddressDefaults.is_complete` na rozhodnutie o upozornení). V module NIE JE žiadna reálna adresa ani jej fragment; ani v komentároch, docstringoch či chybových hláškach.)
- `/home/claude/scripts/create_user.py` (nový; CLI; `argparse` s voliteľným zoznamom `--username` (default obaja); heslo iba z `MEAL_PLANNER_PASSWORD_<MENO_VEĽKÝMI>` alebo cez `getpass` s potvrdením; premenná sa po prečítaní odstráni z `os.environ`; pridá `backend/` do `sys.path` podľa `__file__`; použije `get_settings().database_url`; adresu načíta cez `load_address_defaults` (iba pre `patrik`); chybný lokálny súbor -> návratový kód 2 pred akýmkoľvek zápisom; ak adresa chýba alebo je neúplná, vypíše na stdout upozornenie „Adresa nie je nastavená; doplňte ju v Nastaveniach.“ (bez hodnôt) a skončí s kódom 0; kontrola, že tabuľky existujú, inak jasná chyba a návratový kód 2; v neinteraktívnom režime bez premennej chyba s návratovým kódom 2 (vypíše iba názov chýbajúcej premennej); výstup iba „vytvorený“ / „už existuje“ + prípadné upozornenie; hodnoty adresy sa nikdy nevypisujú; `main(argv, environ, getpass_fn)` je volateľné z testov)
- `/home/claude/data/seed/patrik_shopping_defaults.example.json` (nový, v Gite; vzor presne s neutrálnymi zástupnými hodnotami `{"street": "Ulica", "city": "Mesto", "district": "Mestská časť", "country_code": "SK"}`; JSON nepodporuje komentáre, preto dokumentáciu nesie README (T17) a docstring `seed_service.py`; žiadna reálna adresa)
- `/home/claude/.gitignore` (mení; JEDINÁ zmena: pridať na koniec alebo k existujúcim `data/` pravidlám riadok `data/seed/local/` s komentárom `# Lokálne seed hodnoty s osobnými údajmi (adresa), nikdy do Gitu`; nič iné sa nemení ani nepremazáva)
- `/home/claude/backend/tests/test_seed.py` (nový; testy služby a CLI vrátane subprocessu s dočasnou DB, premenné prostredia s heslami generovanými za behu, kontrola stdout/stderr/`caplog`, DB obsahuje `$argon2id$`, nie heslo; testy adresy pozri nižšie)

Nevytvára sa žiadny súbor `data/seed/local/*` v repozitári; testy si lokálny súbor vyrábajú v `tmp_path` a cestu odovzdajú cez `MEAL_PLANNER_SEED_DEFAULTS_FILE` alebo parameter.

Závislosti: T3, T4.

Akceptačné kritériá:
- Po seede existujú `patrik` a `partnerka`, každý s jedným `Profile`; iba `patrik` má `ShoppingSettings` s nehodnotovými východiskami z predpokladu 9 (`purchase_mode=delivery`, `search_radius_km=5`, `preferred_stores=["Tesco","BILLA","Lidl","Wolt"]`, `excluded_stores=["Kaufland"]`, `max_stores=3`, `min_net_saving_for_extra_store=2.00`) a `postal_code`, `latitude`, `longitude`, `delivery_notes` sú `NULL`.
- Testy adresy (všetky s vymyslenými neutrálnymi hodnotami, napr. "Testovacia ulica", "Testovacie mesto", "Testovacia časť"; nikdy reálna adresa):
  - lokálny JSON v `tmp_path` -> adresa v `ShoppingSettings` patrika zodpovedá súboru a upozornenie sa nevypíše;
  - premenné `MEAL_PLANNER_SEED_*` majú prednosť pred súborom po poliach;
  - chýbajúci súbor aj premenné -> `ShoppingSettings` patrika má `street == ""`, `city == ""`, `district == ""`, ostatné predvolené hodnoty sú správne, stdout obsahuje upozornenie „Adresa nie je nastavená; doplňte ju v Nastaveniach.“, návratový kód 0;
  - neplatný JSON, neznámy kľúč, nesprávny typ, príliš dlhá hodnota, `country_code` malými písmenami -> návratový kód 2, nič sa nezapíše (ani účty), a hodnoty z chybného súboru sa nevyskytujú v stdout/stderr;
  - hodnoty adresy sa nevyskytujú v stdout, stderr ani `caplog` ani pri úspechu;
  - vzor `data/seed/patrik_shopping_defaults.example.json` sa nenačíta automaticky (test: bez lokálneho súboru nie sú v DB hodnoty "Ulica"/"Mesto"); vzor je platný JSON s povolenými kľúčmi a prejde validáciou `load_address_defaults` po explicitnom odovzdaní cesty.
- Druhé spustenie je idempotentné (nič sa nezmení, hash ostane rovnaký, existujúce nastavenia sa neprepíšu ani keď sa lokálny súbor medzitým zmenil, návratový kód 0).
- Heslo sa nevyskytuje v stdout, stderr, logoch, DB ani v zozname argumentov procesu; `--password` argument neexistuje.
- Kratšie než 12 znakov, rovnaké ako meno, nezhodné potvrdenie, meno mimo zoznamu: chyba, nič sa nezapíše.
- Žiadny endpoint ani skript na verejnú registráciu.
- Skript ani služba nezapisujú nič do `data/` v repozitári počas testov (testy používajú `tmp_path`).
- `.gitignore` obsahuje riadok `data/seed/local/`; `git check-ignore data/seed/local/patrik_shopping_defaults.json` ho potvrdí ako ignorovaný a `git check-ignore data/seed/patrik_shopping_defaults.example.json` ho NEoznačí za ignorovaný (vzor je v Gite). Test v `test_seed.py` to overí čítaním `.gitignore` (bez závislosti na `git`) a kontrolou, že vzor nezodpovedá žiadnemu ignore pravidlu `data/seed/local/`.
- Zákaz reálnej adresy: `grep -rniF -f "$ADDR_PATTERNS" backend scripts data/seed frontend/src README.md .env.example` nenájde nič (SPEC.md je vyňatý). Pozn.: vzor používa "Mestská časť", nie názov skutočnej časti; `$ADDR_PATTERNS` je vysvetlená v úvode plánu.

Overenie:
```
cd /home/claude/backend && . .venv/bin/activate && pytest -q tests/test_seed.py && cd /home/claude && grep -rn "password" scripts/create_user.py | grep -vi "getpass\|environ\|MEAL_PLANNER_PASSWORD\|hash\|def \|#" || echo "no password literals"
cd /home/claude && grep -rniF -f "$ADDR_PATTERNS" backend scripts data/seed .env.example .gitignore || echo "no real address"
cd /home/claude && grep -n "data/seed/local" .gitignore
```

Očakávaný výstup: zelené testy (počet), potvrdenie, že v skripte nie sú literály hesiel, že v repozitári mimo `SPEC.md` nie je reálna adresa a že `.gitignore` obsahuje `data/seed/local/`.

---

## T10 – Integračné testy: fixtúry, login/logout/me, cookie, hash tokenu

Cieľ: základ integračných testov Fázy 2 (kap. 15.3: login a logout, prístup k vlastným dátam) a spoločné fixtúry pre T11 a T12.

Súbory (mení / vytvára):
- `/home/claude/backend/tests/conftest.py` (mení; pôvodné fixtúry a ich správanie zachovať; pridať: `api_app`/`api_client` (aplikácia z `create_app()`, DB z `tmp_path` s `Base.metadata.create_all`, prekrytie `get_session` aj `settings_dep`, výchozie hlavičky klienta s povoleným `Origin`), `make_user(username, display_name=None, role=USER, active=True) -> (User, plain_password)` s heslom generovaným za behu, vytvorí aj `Profile`; `login(client, username, password)` helper; fixtúra `secure_settings` (variant s `session_cookie_secure=True`); fixtúra, ktorá čistí `get_settings` cache; žiadne zdieľané globálne stavy, nový `LoginRateLimiter` na každú aplikáciu)
- `/home/claude/backend/tests/test_auth_api.py` (login úspech/neúspech; `me` pred a po logine; logout zneplatní session (opätovné použitie rovnakej cookie -> 401); expirovaná session -> 401; session neaktívneho používateľa -> 401; opakovaný login zruší starú session; dva používatelia súčasne s oddelenými session; chýbajúce/prázdne polia -> 422; endpoint na registráciu neexistuje (`POST /api/v1/auth/register`, `/users` -> 404/405); odpovede majú `Cache-Control: no-store`)
- `/home/claude/backend/tests/test_session_cookie_and_storage.py` (atribúty `Set-Cookie`: `HttpOnly`, `SameSite=lax`, `Path=/api/v1`, `Max-Age` zodpovedá TTL, `Secure` iba pri `session_cookie_secure=True`; hodnota cookie sa nenachádza v tele odpovede; v tabuľke `sessions` je iba SHA-256 hex tokenu (nie token), `expires_at` zodpovedá TTL; token v DB nenájdený `LIKE` hľadaním; logout zmaže riadok; zmazanie cookie pri logout)

Závislosti: T7 (a tým T2, T3, T5). Nezávisí od T8 ani T9.

Akceptačné kritériá:
- Všetky testy prechádzajú offline, v izolovanej `tmp_path` DB; nič sa nezapisuje do `data/` ani do `.env`.
- Žiadny literál hesla v testoch ani v `conftest.py` (generované `secrets.token_urlsafe`).
- Pôvodné fixtúry (`settings`, `engine`, `session`, `client`) fungujú rovnako ako predtým a testy Fázy 1 ostávajú zelené.

Overenie:
```
cd /home/claude/backend && . .venv/bin/activate && pytest -q tests/test_auth_api.py tests/test_session_cookie_and_storage.py && pytest -q
```

Očakávaný výstup: zelené testy (počet nových aj celkový).

---

## T11 – Integračné testy: brute-force, Origin/CSRF, generické chyby

Cieľ: dôkaz ochrán z kap. 5.2 na úrovni HTTP.

Súbory (vytvára):
- `/home/claude/backend/tests/test_auth_bruteforce_api.py` (N chybných pokusov -> 429 s `Retry-After`; správne heslo počas lockoutu stále 429; po uplynutí lockoutu (injektované hodiny cez `app.state`) login prejde; samostatný limit na IP; blokovanie jedného mena neblokuje druhé meno; úspešný login vynuluje počítadlo; správy 401 pre neznáme meno, zlé heslo a neaktívny účet sú bajt po bajte rovnaké a majú rovnaký status; v odpovedi nikdy nie je „neexistuje“, „heslo je nesprávne“ ani meno poslané klientom)
- `/home/claude/backend/tests/test_csrf_origin_api.py` (POST login, POST logout a PATCH `/profile*` bez `Origin` -> 403 `origin_not_allowed`; s cudzím `Origin` -> 403; s povoleným `Origin` z `CORS_ORIGINS` a s `Origin` zhodným s `Host` prejde; `GET` nevyžaduje `Origin`; 403 neprezrádza zoznam povolených originov; mutácia s platnou cookie a cudzím `Origin` nezmení dáta; `PUBLIC_BASE_URL` sa pridá medzi povolené originy)
- `/home/claude/backend/tests/test_auth_logging.py` (`caplog`: audit udalosti `login_success`/`login_failed`/`logout` existujú; v logoch nie je heslo, token, hash tokenu ani `Set-Cookie`; meno s riadiacimi znakmi (`\n`) je v logu sanitizované)

Závislosti: T10 (fixtúry v `conftest.py`; T11 `conftest.py` nemení). Paralelne s T12.

Akceptačné kritériá: všetky testy zelené, žiadny `time.sleep` (hodiny sú injektované), žiadny literál hesla.

Overenie:
```
cd /home/claude/backend && . .venv/bin/activate && pytest -q tests/test_auth_bruteforce_api.py tests/test_csrf_origin_api.py tests/test_auth_logging.py
```

Očakávaný výstup: zelené testy (počet).

---

## T12 – Integračné testy: profil, nákupné nastavenia, izolácia používateľov

Cieľ: kap. 15.3 „prístup k vlastným dátam“ a „zákaz prístupu k dátam druhého používateľa“; kap. 18 bod 3; kontrakt `ShoppingSettings` vrátane `delivery_notes` (rozhodnutie 1).

Súbory (vytvára):
- `/home/claude/backend/tests/test_profile_api.py` (GET/PATCH `/profile`: čítanie, zmena `display_name`, validácia, `avatar_url`; GET/PATCH `/profile/shopping-settings`: neutrálne východiská pre používateľa bez riadku (vrátane `delivery_notes: null` a žiadny zápis do DB po GET), upsert, čiastočný PATCH, hranice validácie z kontraktu, `latitude`/`longitude`/`profile_id`/`user_id` v tele -> 422, `Decimal` ako reťazec `"2.50"`; `delivery_notes`: uloženie a následné GET vráti rovnaký text, viacriadkový text prejde, 500 znakov prejde a 501 -> 422, `"  "` sa uloží ako `null`, `null` hodnotu zmaže, PATCH iného poľa `delivery_notes` nezmení, riadiaci znak -> 422, číslo domu v `street` (napr. `"Ulica 12"`) sa uloží a vráti nezmenené; odpovede majú `no-store`; všetky 4 endpointy bez cookie -> 401; všetky adresné hodnoty v testoch sú vymyslené neutrálne, nie reálna adresa)
- `/home/claude/backend/tests/test_data_isolation_api.py` (dvaja používatelia, každý s vlastným profilom a nastaveniami: A nikdy nevidí údaje B (hodnoty z B, vrátane `delivery_notes`, sa nevyskytujú v odpovediach A); PATCH od A zmení iba A (overené priamo v DB aj cez session B); `?profile_id=<id B>` v query, v ceste a v tele nemá vplyv alebo je odmietnutý; manipulácia s `Origin` ani cookie B v zákazníkovi A neposkytne prístup; po logout A sa session B nezruší; seedované nastavenia Patrika (z `seed_service` s neutrálnou testovacou adresou odovzdanou cez `address_defaults`, nikdy reálnou) vidí iba `patrik`, `partnerka` vidí neutrálne východiská; seed bez adresy dáva patrikovi prázdne `street`/`city`/`district` cez API; po zmazaní session je prístup odmietnutý)

Závislosti: T8, T10, T9 (iba pre seedovaný scenár, import `seed_service`). Paralelne s T11.

Akceptačné kritériá: všetky testy zelené; každý test izolácie je konštruovaný tak, aby by zlyhal, ak by router použil klientom dodané ID (test najprv overí, že druhý používateľ dáta naozaj má); v testoch sa nevyskytuje reálna adresa podľa SPEC 6.3 (overuje sa cez `$ADDR_PATTERNS`).

Overenie:
```
cd /home/claude/backend && . .venv/bin/activate && pytest -q tests/test_profile_api.py tests/test_data_isolation_api.py && pytest -q && grep -rniF -f "$ADDR_PATTERNS" tests || echo "no real address in tests"
```

Očakávaný výstup: zelené testy (počet nových aj celkový).

---

## T13 – Frontend: HTTP klient, typy, stav prihlásenia

Cieľ: základ pre prihlásenie a nastavenia bez ukladania čohokoľvek v prehliadači.

Súbory (vytvára; všetko pod `/home/claude/frontend/src/`):
- `types/auth.ts` (`Me`, `LoginRequest`, `AuthStatus = "loading" | "authenticated" | "anonymous"`)
- `types/profile.ts` (`Profile`, `ProfileUpdate`, `ShoppingSettings`, `ShoppingSettingsUpdate`, `PurchaseMode`; `min_net_saving_for_extra_store` ako `string`; `delivery_notes: string | null`)
- `services/http.ts` (tenký `fetch` wrapper: základ z `import.meta.env.VITE_API_BASE_URL`, `credentials`, hlavička `Content-Type: application/json` iba pri tele, mapovanie chýb na `ApiError {status, code, message, retryAfterSeconds?, fieldErrors?}`; nikdy neloguje telo požiadavky; `Origin` posiela prehliadač sám)
- `services/authApi.ts` (`login`, `logout`, `getMe`)
- `services/profileApi.ts` (`getProfile`, `updateProfile`, `getShoppingSettings`, `updateShoppingSettings`)
- `features/auth/AuthProvider.tsx` (React kontext; stav `status`, `user`; pri štarte `getMe()`; `login()` vracia výsledok (úspech alebo chybová správa po slovensky: 401 „Nesprávne používateľské meno alebo heslo.“, 429 „Príliš veľa pokusov. Skúste to znova o N minút.“, sieťová chyba „Server nie je dostupný. Skúste to neskôr.“); `logout()`; každé 401 z ľubovoľného API volania prepne stav na `anonymous`; heslo sa neuchováva v stave)
- `hooks/useAuth.ts`
- `services/authApi.test.ts`, `features/auth/AuthProvider.test.tsx` (mockovaný `fetch`; vrátane kontroly, že `localStorage` a `sessionStorage` ostali prázdne a že `fetch` dostal správne `credentials`)

Závislosti: žiadne (kontrakt je v tejto kapitole).

Akceptačné kritériá:
- `npm run typecheck` a `npm test -- --run` prejdú.
- V `src/` sa nevyskytuje `localStorage`, `sessionStorage`, `document.cookie`, `indexedDB` (test to overí čítaním zdrojov).
- Žiadne `console.*` volania s údajmi z formulárov alebo odpovedí.

Overenie:
```
cd /home/claude/frontend && npm run typecheck && npm test -- --run
```

Očakávaný výstup: zelené testy (počet).

---

## T14 – Frontend: obrazovka prihlásenia

Cieľ: prístupná prihlasovacia obrazovka po slovensky.

Súbory (vytvára; pod `/home/claude/frontend/src/`):
- `features/auth/LoginPage.tsx`
- `features/auth/LoginPage.css` (iba CSS variables z `tokens.css`, žiadne pevné farby; importuje sa z komponentu)
- `features/auth/LoginPage.test.tsx`

Požiadavky: nadpis „Prihlásenie“; polia „Používateľské meno“ (`autocomplete="username"`) a „Heslo“ (`type="password"`, `autocomplete="current-password"`) s viditeľnými `<label>`; tlačidlo „Prihlásiť sa“ (deaktivované a s textom „Prihlasovanie…“ počas volania); chyba v oblasti `role="alert"` s ikonou a textom (nie len farba), `aria-invalid`/`aria-describedby` na poliach; po chybe sa heslo vymaže a fokus ide na pole hesla; pri 429 sa zobrazí správa s časom z `Retry-After`; žiadny odkaz na registráciu ani „zabudnuté heslo“; dotykové ciele min. 44 px; žiadne horizontálne pretekanie pri 360 px; Enter odošle formulár. Komponent sám nevolá `fetch`, používa `useAuth()`.

Závislosti: T13. Paralelne s T15.

Akceptačné kritériá:
- Testy: vykreslenie s labelmi (`getByLabelText`), úspešný login, 401 správa, 429 správa, stav načítavania, heslo sa po chybe vymaže, po úspechu `localStorage`/`sessionStorage` ostávajú prázdne.
- `npm run typecheck` a `npm test -- --run` prejdú.

Overenie:
```
cd /home/claude/frontend && npm run typecheck && npm test -- --run
```

Očakávaný výstup: zelené testy (počet).

---

## T15 – Frontend: stránka Nastavenia (profil + nákupná adresa a nastavenia)

Cieľ: stránka Nastavenia po slovensky s dvoma formulármi (kap. 8.7, 9, 13), vrátane poľa „Inštrukcie k doručeniu“ (rozhodnutie 1).

Súbory (vytvára; pod `/home/claude/frontend/src/`):
- `features/settings/SettingsPage.tsx`
- `features/settings/ProfileForm.tsx` (pole „Zobrazované meno“; avatar sa vo Fáze 2 v UI needituje)
- `features/settings/ShoppingSettingsForm.tsx` (polia: ulica a číslo domu (jedno pole `street`), mesto, mestská časť, PSČ (voliteľné), krajina (kód), inštrukcie k doručeniu (`delivery_notes`), spôsob nákupu (select: „Doručenie“, „Osobný odber“, „Oboje“), dosah v km, preferované obchody a vylúčené obchody (textové pole s čiarkou oddelenými názvami), maximálny počet obchodov (1 až 3), minimálna čistá úspora na ďalší obchod v € (reťazec, akceptuje čiarku aj bodku, na odoslanie sa normalizuje na bodku, bez `float` aritmetiky), tri začiarkavacie polia pre započítanie poplatku za doručenie, minimálnej objednávky a nákladov na cestu)
- `features/settings/settings.css` (CSS variables)
- `features/settings/SettingsPage.test.tsx`, `features/settings/ShoppingSettingsForm.test.tsx`

Požiadavky: nepevne zapísané žiadne východiskové hodnoty adresy (všetko z API); informačný text „Adresa je zatiaľ neúplná. Doplňte číslo domu a PSČ. Súradnice sa nezisťujú; dostupnosť doručenia sa overí samostatne.“ (bez tvrdenia, že obchod doručuje); súradnice sa nezobrazujú ako údaj; úspech „Uložené“ a chyby v `role="status"`/`role="alert"` s textom a ikonou; chyby validácie z 422 priradené k poliam; `<fieldset>`/`<legend>` pre skupiny; zmena sa odosiela ako PATCH iba zmenených polí; naposledy uložené cez `Intl.DateTimeFormat` v `Europe/Bratislava`; žiadne `console.*` s hodnotami adresy; `useAuth` sa používa iba na odhlásenie pri 401.

Pole „Inštrukcie k doručeniu“ (`delivery_notes`):
- `<textarea>` s viditeľným `<label>` „Inštrukcie k doručeniu“ (prístupné cez `getByLabelText("Inštrukcie k doručeniu")`), `maxLength={500}`, `rows` aspoň 3, `autocomplete="off"`; krátky pomocný text cez `aria-describedby`, napr. „Voliteľné, napríklad poschodie alebo kód od brány. Najviac 500 znakov.“, a živý počítadlo znakov (text, nie len farba; napr. „123 / 500“).
- Prázdne pole sa odošle ako `null` (nie prázdny reťazec); pri ponechaní nezmeneného poľa sa v PATCH neposiela; zobrazuje sa ako obyčajný text (žiadne `dangerouslySetInnerHTML`); hodnota sa nikam nelogujie, nedáva do URL ani do `localStorage`.
- Chyba 422 pre `delivery_notes` sa zobrazí pri poli (`aria-invalid`, `aria-describedby` na chybu, text s ikonou).

Závislosti: T13. Paralelne s T14.

Akceptačné kritériá:
- Testy: načítanie a zobrazenie hodnôt z mockovaného API (vrátane `delivery_notes` s textom aj `null`), úprava a uloženie (kontrola presného tela PATCH), chyba 422 pri poli (aj pri `delivery_notes`), chyba siete, čiarka v sume „2,50“ -> `"2.50"`, všetky polia dosiahnuteľné cez `getByLabelText`, `localStorage`/`sessionStorage` prázdne.
- Testy `delivery_notes`: úprava textu odošle PATCH s presne `{"delivery_notes": "<text>"}`; vymazanie textu odošle `{"delivery_notes": null}`; bez zmeny sa pole v PATCH nenachádza; počítadlo znakov sa aktualizuje; text s `<b>` sa zobrazí ako text, nie ako HTML; testovacie hodnoty sú neutrálne ("Ulica 1", "Mesto"), nie reálna adresa.
- V zdrojoch `frontend/src` sa nevyskytuje reálna adresa podľa SPEC 6.3 ani iná konkrétna adresa.
- `npm run typecheck` a `npm test -- --run` prejdú.

Overenie:
```
cd /home/claude/frontend && npm run typecheck && npm test -- --run && grep -rniF -f "$ADDR_PATTERNS" src || echo "no address in frontend"
```

Očakávaný výstup: zelené testy (počet).

---

## T16 – Frontend: integrácia do `App.tsx`

Cieľ: aplikácia sa pri štarte opýta na session; neprihlásený vidí iba prihlásenie, prihlásený vidí kostru s aktívnou položkou Nastavenia a tlačidlom Odhlásiť sa.

Súbory (mení):
- `/home/claude/frontend/src/app/App.tsx` (obalí `AuthProvider`; `loading` -> text „Načítavanie…“ v `role="status"`; `anonymous` -> `LoginPage`; `authenticated` -> existujúci layout, kde „Nastavenia“ je aktívna položka (ostatné ostávajú neaktívne zástupné), hlavička zobrazuje „Prihlásený: <display_name>“ a tlačidlo „Odhlásiť sa“, stav backendu (`StatusBadge`) ostáva na stránke Prehľad; prepínanie Prehľad/Nastavenia stavom, bez routera; skip link a focus ostávajú)
- `/home/claude/frontend/src/app/App.test.tsx` (upraviť pôvodné 3 testy na nový tok s mockom `/auth/me`; pridať: anonymný stav ukáže prihlásenie, prihlásený ukáže navigáciu a Nastavenia, odhlásenie zavolá `POST /auth/logout` a vráti prihlásenie, 401 počas používania vráti prihlásenie)
- `/home/claude/frontend/src/styles/global.css` (iba nevyhnutné doplnky pre hlavičku s používateľom, napr. spacing; farby cez variables)
- `/home/claude/frontend/src/main.tsx` (iba ak je nutné importovať nový CSS súbor; inak nezmenené)

Závislosti: T14, T15.

Akceptačné kritériá:
- `npm run typecheck`, `npm test -- --run`, `npm run build` prejdú.
- V `frontend/dist` sa nenachádza reálna adresa podľa SPEC 6.3, `localStorage`, `sessionStorage` ani `document.cookie` (grep).
- Pôvodný test, že sa zobrazí „Backend funguje“ / „Backend nie je dostupný“, ostáva v nejakej podobe (po prihlásení).
- Responzívne: žiadne horizontálne pretekanie pri 360 px, dotykové ciele min. 44 px.

Overenie:
```
cd /home/claude/frontend && npm run typecheck && npm test -- --run && npm run build && grep -rlE "localStorage|sessionStorage|document\.cookie" dist; grep -rlF -f "$ADDR_PATTERNS" dist; echo "dist check done"
```

Očakávaný výstup: zelené testy (celkový počet), build OK, `dist clean`.

---

## T17 – README

Cieľ: aktualizovaná dokumentácia Fázy 2 (kap. 18 bod 1 a 2: dá sa spustiť a prihlásiť).

Súbory (mení):
- `/home/claude/README.md` (po slovensky; zachovať štruktúru z Fázy 1)

Obsah:
- Stav projektu „Fáza 2 – autentifikácia a profily“; zoznam implementovaného a stále neimplementovaného (nič z obchodov, Woltu, nákupu).
- Tabuľka premenných rozšírená na 18 (`SESSION_COOKIE_NAME`, `SESSION_TTL_HOURS`, `LOGIN_MAX_ATTEMPTS`, `LOGIN_WINDOW_SECONDS`, `LOGIN_LOCKOUT_SECONDS`); `SESSION_COOKIE_SECURE` už „používa sa“; poznámka, že v produkcii musí byť `true`.
- Postup „Vytvorenie účtov“: `alembic upgrade head`, potom z koreňa `python backend/...` presne podľa implementovaného CLI (overené v T18) s heslami cez premenné prostredia pri jednom spustení (v príklade sa heslá negenerujú ani nezapisujú; ukáže sa iba spôsob zadania, napr. interaktívne alebo `read -s`), s varovaním: heslá nepatria do `.env`, histórie shellu ani Gitu; verejná registrácia neexistuje; reset hesla nie je implementovaný.
- Podsekcia „Východisková adresa (lokálny súbor mimo Gitu)“ (rozhodnutie 2): vysvetlí, že adresa sa do Gitu nikdy neukladá; krok za krokom (príkazy presne podľa implementácie T9): (1) `mkdir -p data/seed/local`, (2) skopírovať vzor `cp data/seed/patrik_shopping_defaults.example.json data/seed/local/patrik_shopping_defaults.json`, (3) upraviť hodnoty `street` (ulica a číslo domu), `city`, `district`, `country_code` vo vlastnom editore (v README iba zástupné hodnoty "Ulica", "Mesto", "Mestská časť", nie reálna adresa), (4) spustiť seed; alternatíva premennými `MEAL_PLANNER_SEED_STREET`, `MEAL_PLANNER_SEED_CITY`, `MEAL_PLANNER_SEED_DISTRICT`, `MEAL_PLANNER_SEED_COUNTRY_CODE` (prednosť pred súborom) a `MEAL_PLANNER_SEED_DEFAULTS_FILE` (iná cesta); `data/seed/local/` je v `.gitignore`, vzor sa nikdy nenačíta automaticky; ak súbor ani premenné chýbajú, seed vytvorí nastavenia s prázdnou adresou a vypíše upozornenie „Adresa nie je nastavená; doplňte ju v Nastaveniach.“ (adresu potom doplní používateľ v UI); platí pre seedovanie na novom stroji; PSČ, súradnice a inštrukcie k doručeniu sa zadávajú iba v Nastaveniach.
- Poznámka k polu „Inštrukcie k doručeniu“ (`delivery_notes`) v prehľade endpointov a UI; číslo domu sa zadáva v poli ulice.
- Sekcia Bezpečnosť: Argon2id, hash tokenu v DB, atribúty cookie, Origin kontrola, rate limiting a jeho obmedzenia (v pamäti procesu, za proxy sa IP z `X-Forwarded-For` nepoužíva, riešenie Fáza 9), žiadny `localStorage`; adresa a inštrukcie sú citlivé údaje, neloguje sa.
- Prehľad endpointov Fázy 2.
- Poznámka k Dockeru: nezmenený a stále neoverený; `scripts/create_user.py` nie je v image (Fáza 9).
- Poznámka k `npm ci` (lock obsahuje voliteľné balíky pre Windows aj Linux) a k novému `engines`/`.nvmrc`.
- Predpoklady Fázy 2 (skrátene z tohto plánu) a upravená sekcia „Ďalšie fázy“ (Fáza 2 hotová).
- Žiadne heslá, hash-e ani reálne adresy v texte (východiská Patrika sú „zo SPEC kap. 6.3“ a lokálneho súboru; README neopakuje názov ulice ani mestskej časti).

Závislosti: T1 až T16 (musí odkazovať na skutočné príkazy a súbory).

Akceptačné kritériá: každý príkaz v README je vykonateľný presne ako je napísaný (tester ich prejde v T18); README neobsahuje literály hesiel ani reálnu adresu; návod na lokálny súbor je úplný a zodpovedá vzoru a implementácii T9.

Overenie: `grep -n "SESSION_TTL_HOURS\|create_user\|seed/local" /home/claude/README.md`, `grep -niF -f "$ADDR_PATTERNS" /home/claude/README.md || echo "no real address"` a manuálne prejdenie príkazov v T18.

---

## T18 – Záverečné overenie Fázy 2 (bez nových súborov; spúšťa `tester`)

Cieľ: dôkaz, že fáza je spustiteľná, bezpečná v rozsahu zadania a testy sú zelené.

Súbory: žiadne vytvárané ani menené v repozitári (pracovné DB, cookie jar, dočasný lokálny seed súbor a pod. iba v scratchpade; po skončení ich zmaž). Nálezy sa vracajú príslušnému implementátorovi.

Závislosti: T1 až T17.

Kroky a očakávaný výstup (heslá pre ručné scenáre sa generujú v shelli za behu do premenných prostredia, nevypisujú sa a nezapisujú sa do súborov v repozitári; adresa pre ručný scenár je vymyslená neutrálna a súbor s ňou je v scratchpade, cesta cez `MEAL_PLANNER_SEED_DEFAULTS_FILE`):
1. `cd /home/claude/backend && . .venv/bin/activate && pip install -r requirements.txt && pytest -q` -> všetko zelené, vypíš počet testov (nové aj celkové).
2. Migrácie na čistej dočasnej DB: `alembic upgrade head`, `alembic check`, `alembic downgrade 0001`, `alembic upgrade head`, `alembic downgrade base`; v `shopping_settings` existuje nullable `delivery_notes`.
3. Seed na dočasnej DB podľa README: bez premenných v neinteraktívnom režime -> návratový kód 2; s premennými hesiel a BEZ lokálneho súboru adresy -> vytvorené oba účty, upozornenie „Adresa nie je nastavená; doplňte ju v Nastaveniach.“, kód 0, patrik má cez API prázdne `street`/`city`/`district`; seed s neutrálnym lokálnym súborom v scratchpade (cez `MEAL_PLANNER_SEED_DEFAULTS_FILE`) -> adresa v API zodpovedá súboru a upozornenie sa nevypíše; chybný súbor -> kód 2 a nič zapísané; druhé spustenie idempotentné; v DB `password_hash` začína `$argon2id$`; v stdout/stderr nie je heslo ani hodnoty adresy.
4. Živý test cez `uvicorn` na dočasnej DB a `curl` (s hlavičkou `Origin`): login `patrik` -> 200 a `Set-Cookie` s `HttpOnly`, `SameSite=lax`, `Path=/api/v1`, `Max-Age` (bez `Secure` pri defaulte; so `SESSION_COOKIE_SECURE=true` s `Secure`); `GET /auth/me`; `GET /profile/shopping-settings` pre Patrika vráti seedované hodnoty (`latitude`, `longitude`, `postal_code`, `delivery_notes` sú `null`); `PATCH /profile/shopping-settings` s `delivery_notes` ho uloží a GET ho vráti; login `partnerka` -> vlastné dáta, nevidí údaje ani `delivery_notes` Patrika; PATCH jedného používateľa nezmení druhého; bez `Origin` -> 403; zlé heslo -> 401 generická správa; 5 zlých pokusov -> 429 s `Retry-After`; logout -> 204 a následné `me` so starou cookie -> 401; v DB (`sqlite3` alebo Python `-I`) je v `sessions` iba 64-znakový hash, hodnota cookie sa v DB nenachádza.
5. Overenie, že neexistuje cesta na registráciu (`/api/v1/auth/register` -> 404/405) a že `openapi.json` neobsahuje žiadny endpoint na vytvorenie používateľa.
6. `cd /home/claude/frontend && npm ci && npm run typecheck && npm test -- --run && npm run build` -> OK, vypíš počet testov. Simulácia `npm ci` pre `win32/x64` a `linux/x64` v kópiách v scratchpade podľa T1; kontrola `engines` a `.nvmrc`.
7. Štart backendu s existujúcim `frontend/dist` a `curl http://localhost:8000/` -> `index.html`; `/health` -> 200.
8. Grep na tajomstvá, heslá a adresu v repozitári (bez `.venv`, `node_modules`, `dist`): žiadne literály hesiel v `backend/`, `scripts/`, `frontend/src`, `README.md`, `.env.example`; `.env.example` má 18 premenných a `AI_API_KEY` prázdny a žiadnu `MEAL_PLANNER_*` premennú; `grep -rniF -f "$ADDR_PATTERNS"` nad `backend/`, `scripts/`, `frontend/src`, `frontend/dist`, `data/seed/`, `migrations`, `README.md`, `.env.example`, `.gitignore` nenájde nič (iba `SPEC.md` ju smie obsahovať; `PLAN.md` ju neobsahuje); v `frontend/src` a `frontend/dist` nie je `localStorage`, `sessionStorage`; v logoch zo živého testu (stderr uvicornu) nie je heslo ani cookie hodnota ani `Set-Cookie` ani hodnoty adresy a `delivery_notes`.
9. `git check-ignore` na kópii alebo kontrola `.gitignore`: `scripts/create_user.py`, `data/seed/patrik_shopping_defaults.example.json`, `backend/app/**` a `frontend/src/**` NIE sú ignorované; `.env`, `*.db` a `data/seed/local/patrik_shopping_defaults.json` SÚ ignorované; v `/home/claude/data/` nevznikla žiadna `*.db` ani `data/seed/local/`.
10. Overenie, že žiadna úloha nezasiahla súbory mimo svojho zoznamu (porovnanie s tabuľkou vlastníctva: `main.py`, `Dockerfile`, `docker-compose.yml`, `ci.yml`, `user.py`, `profile.py`, `0001`, `SPEC.md` sú nezmenené podľa časov úpravy/porovnania so zálohou, ak je k dispozícii; `.gitignore` sa zmenil iba pridaním riadku `data/seed/local/` (a komentára) a mení ho iba T9).

---

## Ďalšie fázy (mimo rozsahu)

Podľa kap. 17; vo Fáze 2 sa nezačínajú. Fáza 3 – recepty a jedálničky (vrátane osobných obľúbených, hodnotení a poznámok s kontrolou vlastníctva, ktoré využijú `get_current_user` z tejto fázy); Fáza 4 – nákupný zoznam; Fáza 5 – produktové ponuky; Fáza 6 – optimalizátor; Fáza 7 – košíky a integrácie; Fáza 8 – generovanie a automatizácia; Fáza 9 – produkčné nasadenie (vrátane perzistentného rate limitingu, dôvery k `X-Forwarded-For` za proxy, seedu v kontajneri). Geokódovanie a zápis súradníc sú mimo Fázy 2.

## Zaznamenané rozhodnutia používateľa

1. Číslo domu a inštrukcie k doručeniu: pridáva sa nullable stĺpec `delivery_notes` do `ShoppingSettings` (T4 model a migrácia 0002, T6 schémy a služba, T8 API kontrakt, T12 testy, T15 UI pole „Inštrukcie k doručeniu“). Číslo domu ostáva súčasťou poľa `street`; samostatný stĺpec sa nepridáva.
2. Východisková adresa Patrika: nesmie byť v kóde ani v Git histórii. Seed ju číta z lokálneho súboru `data/seed/local/patrik_shopping_defaults.json` (v `.gitignore`) a/alebo z premenných `MEAL_PLANNER_SEED_*`; v Gite je iba vzor `data/seed/patrik_shopping_defaults.example.json` s neutrálnymi hodnotami. Bez lokálneho súboru seed vytvorí `ShoppingSettings` s prázdnou adresou a vypíše upozornenie. `SPEC.md` sa nemení. Vlastníctvo `.gitignore` vo Fáze 2: T9.

## Otvorené otázky

Žiadne.
