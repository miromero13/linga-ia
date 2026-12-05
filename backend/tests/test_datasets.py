from collections.abc import Generator
import importlib.util
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import get_db
from app.modules.auth.models import Role, User
from app.modules.datasets.models import Dataset, DatasetExample
from app.modules.datasets.router import router


@pytest.fixture
def datasets_api() -> Generator[tuple[TestClient, sessionmaker[Session], dict[str, str]], None, None]:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    db = factory()
    administrator = Role(name="Administrator", description="Admin")
    staff = Role(name="Administrative staff", description="Staff")
    physician = Role(name="Physician", description="Doctor")
    users = [
        User(email="admin@example.com", display_name="Admin", password_hash="unused", roles=[administrator]),
        User(email="staff@example.com", display_name="Staff", password_hash="unused", roles=[staff]),
        User(email="doctor@example.com", display_name="Doctor", password_hash="unused", roles=[physician]),
        User(email="inactive@example.com", display_name="Inactive", password_hash="unused", status="inactive", roles=[administrator]),
    ]
    db.add_all(users)
    db.commit()
    tokens = {}
    for user in users:
        db.refresh(user)
        tokens[user.display_name] = create_access_token(user.id, [])[0]
    db.close()
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        yield client, factory, tokens
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_list_and_import_persists_examples_and_counts(datasets_api):
    client, factory, tokens = datasets_api
    admin = auth(tokens["Admin"])
    assert client.get("/datasets", headers=admin).json() == {"items": []}
    response = client.post("/datasets", headers=admin, json={
        "language": "qu", "filename": r"C:\uploads\Quechua data.csv",
        "csv_text": '\ufeffaudio_path;texto_origen;texto_espanol\n;  Ñuqaqa  wasi  ;"Yo digo; casa"\n"file:///private/audio.wav";“Allin p’unchay”;“Good morning”\n',
    })
    assert response.status_code == 201, response.text
    summary = response.json()
    assert summary["name"] == "Quechua data"
    assert summary["language"] == "qu"
    assert summary["phrase_count"] == 2
    assert summary["word_count"] == 4
    assert summary["status"] == "simulated"
    assert summary["created_at"]
    assert client.get("/datasets", headers=admin).json() == {"items": [summary]}
    db = factory()
    dataset = db.scalar(select(Dataset))
    examples = db.scalars(select(DatasetExample).order_by(DatasetExample.id)).all()
    assert dataset.id == summary["id"]
    assert [(row.source_text, row.spanish_text, row.audio_path) for row in examples] == [
        ("Ñuqaqa  wasi", "Yo digo; casa", ""),
        ("“Allin p’unchay”", "“Good morning”", "file:///private/audio.wav"),
    ]
    db.close()


@pytest.mark.parametrize("language", ["qu", "gn", "ay"])
def test_all_supported_languages_are_accepted(datasets_api, language):
    client, _, tokens = datasets_api
    result = client.post("/datasets", headers=auth(tokens["Admin"]), json={
        "language": language, "filename": "corpus.csv", "csv_text": "texto_origen,texto_espanol\nsource,spanish\n",
    })
    assert result.status_code == 201
    assert result.json()["language"] == language


@pytest.mark.parametrize("csv_text", [
    "texto_origen,texto_espanol\nsource\n",  # malformed row
    "texto_origen,texto_espanol\n,spanish\n",
    "texto_origen,texto_espanol\nsource,\n",
    "texto_origen,texto_espanol,texto_origen\na,b,c\n",
    "texto_origen,texto_espanol,extra\na,b,c\n",
    "texto_origen\na\n",
    'texto_origen,texto_espanol\n"unclosed,spanish\n',
])
def test_invalid_csv_is_rejected_without_mutating_list_or_counts(datasets_api, csv_text):
    client, factory, tokens = datasets_api
    admin = auth(tokens["Admin"])
    created = client.post("/datasets", headers=admin, json={"language": "gn", "filename": "ok.csv", "csv_text": "texto_origen,texto_espanol\na,b\n"})
    assert created.status_code == 201
    before = client.get("/datasets", headers=admin).json()
    rejected = client.post("/datasets", headers=admin, json={"language": "gn", "filename": "bad.csv", "csv_text": csv_text})
    assert rejected.status_code == 422, rejected.text
    assert rejected.json()["detail"]
    assert client.get("/datasets", headers=admin).json() == before
    db = factory()
    assert db.scalar(select(func.count()).select_from(Dataset)) == 1
    assert db.scalar(select(func.count()).select_from(DatasetExample)) == 1
    db.close()


@pytest.mark.parametrize("body", [
    {"language": "es", "filename": "x.csv", "csv_text": "texto_origen,texto_espanol\na,b"},
    {"language": "qu", "filename": "x.txt", "csv_text": "texto_origen,texto_espanol\na,b"},
    {"language": "qu", "filename": "x" * 161 + ".csv", "csv_text": "texto_origen,texto_espanol\na,b"},
    {"language": "qu", "filename": "x.csv", "csv_text": "texto_origen,texto_espanol\n" + "a" * 4001 + ",b\n"},
    {"language": "qu", "filename": "x.csv", "csv_text": "texto_origen,texto_espanol\n" + "a," + "b" * 4001 + "\n"},
    {"language": "qu", "filename": "x.csv", "csv_text": "texto_origen,texto_espanol,audio_path\na,b," + "x" * 1001 + "\n"},
    {"language": "qu", "filename": "x.csv", "csv_text": "texto_origen,texto_espanol\n" + "a,b\n" * 5001},
    {"language": "qu", "filename": "x.csv", "csv_text": "a" * (2 * 1024 * 1024 + 1)},
])
def test_bounds_are_rejected_atomically(datasets_api, body):
    client, factory, tokens = datasets_api
    response = client.post("/datasets", headers=auth(tokens["Admin"]), json=body)
    assert response.status_code == 422, response.text
    assert client.get("/datasets", headers=auth(tokens["Admin"])).json() == {"items": []}
    db = factory()
    assert db.scalar(select(func.count()).select_from(Dataset)) == 0
    db.close()


def test_authorization_requires_active_exact_administrator_for_both_endpoints(datasets_api):
    client, factory, tokens = datasets_api
    for role in ("Staff", "Doctor", "Inactive"):
        for method in ("get", "post"):
            response = getattr(client, method)("/datasets", headers=auth(tokens[role]), json={"language": "qu", "filename": "a.csv", "csv_text": "texto_origen,texto_espanol\na,b\n"}) if method == "post" else client.get("/datasets", headers=auth(tokens[role]))
            assert response.status_code in (401, 403), (role, method, response.text)
    assert client.get("/datasets").status_code == 401
    db = factory()
    assert db.scalar(select(func.count()).select_from(Dataset)) == 0
    db.close()


def test_blank_records_are_ignored_and_multiline_quoted_content_is_preserved(datasets_api):
    client, _, tokens = datasets_api
    response = client.post("/datasets", headers=auth(tokens["Admin"]), json={"language": "ay", "filename": "../safe.csv", "csv_text": 'texto_origen,texto_espanol\n,,\n"a\n b","c\nd"\n'})
    assert response.status_code == 201, response.text
    assert response.json()["name"] == "safe"
    assert response.json()["phrase_count"] == 1
    assert response.json()["word_count"] == 2


def test_migration_creates_and_drops_only_dataset_tables():
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import inspect

    path = Path(__file__).parents[1] / "alembic" / "versions" / "0016_admin_datasets.py"
    spec = importlib.util.spec_from_file_location("migration_0016", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()
        assert {"datasets", "dataset_examples"}.issubset(set(inspect(connection).get_table_names()))
        with Operations.context(context):
            migration.downgrade()
        assert not ({"datasets", "dataset_examples"} & set(inspect(connection).get_table_names()))
    engine.dispose()
