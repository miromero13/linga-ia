from pathlib import Path
import sys

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.modules.auth.models import Role, User
from app.modules.patients.models import Patient, VitalSign
from app.modules.staff.models import Staff

sys.path.insert(0, str(Path(__file__).parents[1]))
from scripts.seed_demo import bootstrap


def test_full_demo_bootstrap_is_repeatable_and_creates_all_accounts() -> None:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = session_factory()

    first = bootstrap(db)
    second = bootstrap(db)

    assert first == {
        "accounts": 4,
        "staff": 3,
        "patients": 3,
        "vitals": 3,
        "appointments": 2,
        "consultations": 1,
    }
    assert second == first
    assert db.scalar(select(func.count()).select_from(User)) == 4
    assert db.scalar(select(func.count()).select_from(Staff)) == 3
    assert db.scalar(select(func.count()).select_from(Patient)) == 3
    assert db.scalar(select(func.count()).select_from(VitalSign)) == 3

    physician = db.scalar(select(User).where(User.email == "medico.demo@lingaia.local"))
    assert physician is not None
    assert "translations:use" in {
        permission.key
        for role in physician.roles
        for permission in role.permissions
    }
    assert db.scalar(select(Role).where(Role.name == "Administrator")) is not None
    db.close()
    Base.metadata.drop_all(engine)
