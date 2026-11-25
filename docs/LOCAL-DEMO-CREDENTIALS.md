# Local Demo Credentials

These accounts are created by `backend/scripts/seed_demo.py` for local development only.

> Do not use these credentials outside the local development database. Change or remove them before any shared, staging, or production deployment.

| Role | Email | Password |
|---|---|---|
| Administrator | `admin@lingaia.local` | `Admin123!` |
| Physician | `medico.demo@lingaia.local` | `Medico123!` |
| Nurse | `enfermeria.demo@lingaia.local` | `Enfermeria123!` |
| Administrative staff | `administrativo.demo@lingaia.local` | `Administrativo123!` |

## Recreate the local environment

From the repository root:

```bash
cd backend
.venv/bin/alembic upgrade head
.venv/bin/python scripts/seed_demo.py
```

The seeder resets application data while preserving the database schema and Alembic migration history. It creates the accounts above, three staff profiles, three patients, and three vital-sign records.
