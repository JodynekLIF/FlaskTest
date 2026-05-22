# Archiver — Flask backend

Flask + SQLAlchemy 2.x + SQLite + Flask-Login. Vlevo seznam položek,
vpravo menu se sekcemi, REST API, **session-based autentizace**.

## Struktura

```
backend/
├── app.py              Flask aplikace + auth + API
├── db.py               SQLAlchemy engine, Base, SessionLocal, init_db()
├── models.py           ORM modely (User, Section, Item) + Store fasáda
├── seed.py             Naplnění úvodními daty + vytvoření uživatele
├── archiver.db         SQLite databáze (vytvoří se automaticky)
├── requirements.txt
├── templates/
│   ├── login.html      Přihlašovací stránka
│   └── index.html      Hlavní aplikace (vyžaduje přihlášení)
└── static/
    ├── css/style.css
    └── js/app.js
```

## Spuštění

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python seed.py                     # vytvoří DB + uživatele
python app.py
```

Otevři <http://127.0.0.1:5000> → přesměruje na `/login`.

### Demo přihlášení

| Uživatel | Heslo   | Role  |
|----------|---------|-------|
| `jodynek` | `jodynek` | Admin |

> **Tip:** Pro tvrdý reset stačí smazat `archiver.db` a spustit `python seed.py`.
> Pro produkční nasazení nastav `SECRET_KEY` jako proměnnou prostředí.

## Databáze

Defaultně **SQLite** v souboru `archiver.db`. Pro jinou DB stačí `DATABASE_URL`:

```bash
export DATABASE_URL="postgresql+psycopg://user:pass@host/dbname"
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
python app.py
```

### Schema

**`users`** — heslo je hashované (`werkzeug.security`)
| sloupec        | typ          |
|----------------|--------------|
| id             | INTEGER PK   |
| username       | VARCHAR(80) UNIQUE |
| name           | VARCHAR(120) |
| email          | VARCHAR(160) |
| role           | VARCHAR(40)  |
| initials       | VARCHAR(6)   |
| color          | VARCHAR(16)  |
| password_hash  | VARCHAR(256) |

**`sections`**, **`items`** — viz `models.py`.

## API

| Metoda | Endpoint           | Auth | Popis                                       |
|--------|--------------------|------|---------------------------------------------|
| GET    | `/`                | ✓    | Hlavní stránka                              |
| GET    | `/login`           | —    | Přihlašovací stránka                        |
| POST   | `/login`           | —    | Odeslání form-data (`username`, `password`) |
| GET/POST | `/logout`        | —    | Odhlášení                                   |
| POST   | `/api/login`       | —    | JSON přihlášení                             |
| POST   | `/api/logout`      | —    | JSON odhlášení                              |
| GET    | `/api/me`          | ✓    | Aktuálně přihlášený uživatel                |
| GET    | `/api/health`      | —    |                                             |
| GET    | `/api/sections`    | ✓    | Sekce + počty                               |
| GET    | `/api/items`       | ✓    | Seznam (`?section=1&status=open&q=...`)     |
| GET    | `/api/items/<id>`  | ✓    | Detail                                      |
| POST   | `/api/items`       | ✓    | Vytvořit (autor = current_user)             |
| PATCH  | `/api/items/<id>`  | ✓    | Upravit parciálně                           |
| DELETE | `/api/items/<id>`  | ✓    | Smazat                                      |
| GET    | `/api/stats`       | ✓    | Souhrn                                      |

Endpointy s `Auth ✓` vracejí `401 {"error":"unauthorized"}` při chybějící
session. Frontend (`static/js/app.js`) v takovém případě automaticky
přesměruje na `/login`.

### Příklad — JSON přihlášení

```bash
curl -c cookies.txt -X POST http://127.0.0.1:5000/api/login \
  -H "Content-Type: application/json" \
  -d '{"username":"jodynek","password":"jodynek"}'

curl -b cookies.txt http://127.0.0.1:5000/api/me
```

## Další kroky

- Registrace nových uživatelů + správa
- Migrace přes Alembic
- Granularní oprávnění (per-sekce)
- 2FA / Magic-link / OAuth providers
