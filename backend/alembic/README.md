# Database migrations

Run from `backend/` after activating the virtual environment:

```bash
alembic upgrade head
alembic revision --autogenerate -m "describe change"
```

Sprint 0 registers the migration infrastructure only. Domain tables are added with the corresponding sprint feature.
