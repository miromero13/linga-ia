# Local PostgreSQL setup

Sprint 1 uses PostgreSQL locally. The database is named `lingaia` and is owned by the local PostgreSQL role `ilseromero`.

The database was created and migrated with:

```bash
createdb -h localhost -U ilseromero lingaia
cd backend
.venv/bin/alembic upgrade head
.venv/bin/python scripts/create_admin.py --email admin@example.com --name "Local Administrator"
```

The last command creates the first Administrator interactively. Create `backend/.env` with:

```dotenv
APP_TITLE=LingaIA Backend
APP_VERSION=0.1.0
FRONTEND_ORIGIN=http://localhost:5173
APP_ENV=development

DATABASE_URL=postgresql+psycopg://ilseromero@localhost:5432/lingaia

JWT_SECRET_KEY=replace-with-a-long-random-secret
JWT_ISSUER=lingaia
JWT_AUDIENCE=lingaia-client
ACCESS_TOKEN_MINUTES=15
REFRESH_TOKEN_DAYS=7
REFRESH_COOKIE_NAME=lingaia_refresh_token
SECURE_COOKIES=false

GOOGLE_TRANSLATE_API_KEY=
WHISPER_MODEL_ID=
MMS_MODEL_ID=
```

`JWT_SECRET_KEY` must be replaced with a random value of at least 32 characters. `APP_ENV=development` keeps local cookies usable over HTTP; staging and production require `SECURE_COOKIES=true`.

`DATABASE_URL` is a SQLAlchemy URL. It uses the `psycopg` PostgreSQL driver, connects to the local PostgreSQL server on port `5432`, authenticates as `ilseromero`, and selects the `lingaia` database. If the local PostgreSQL role has a password, use this form instead:

```dotenv
DATABASE_URL=postgresql+psycopg://ilseromero:<password>@localhost:5432/lingaia
```
