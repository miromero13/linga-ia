"""Reset and seed the complete local LingaIA demonstration environment."""

from datetime import date, datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.modules.auth.models import Permission, RefreshSession, Role, User, role_permissions, user_roles
from app.modules.patients.models import Patient, VitalSign
from app.modules.staff.models import Staff
from app.modules.users.service import seed_initial_rbac
from app.shared.audit import record_audit
from app.shared.models import AuditEventRecord


DEMO_ACCOUNTS = (
    {
        "email": "admin@lingaia.local",
        "display_name": "Administrador Local",
        "password": "Admin123!",
        "roles": ["Administrator"],
    },
    {
        "email": "medico.demo@lingaia.local",
        "display_name": "Dr. Mateo Salazar",
        "password": "Medico123!",
        "roles": ["Physician"],
    },
    {
        "email": "enfermeria.demo@lingaia.local",
        "display_name": "Enf. Rosa Mamani",
        "password": "Enfermeria123!",
        "roles": ["Nurse"],
    },
    {
        "email": "administrativo.demo@lingaia.local",
        "display_name": "Valeria Quispe",
        "password": "Administrativo123!",
        "roles": ["Administrative staff"],
    },
)

STAFF_SEED = (
    {
        "full_name": "Dr. Mateo Salazar",
        "position": "Médico",
        "specialty": "Medicina interna",
        "account_email": "medico.demo@lingaia.local",
    },
    {
        "full_name": "Enf. Rosa Mamani",
        "position": "Enfermera",
        "specialty": "Enfermería comunitaria",
        "account_email": "enfermeria.demo@lingaia.local",
    },
    {
        "full_name": "Valeria Quispe",
        "position": "Personal administrativo",
        "specialty": "Admisión",
        "account_email": "administrativo.demo@lingaia.local",
    },
)

PATIENT_SEED = (
    {
        "identity_type": "DNI",
        "identity_number": "LINGAIA-0001",
        "first_name": "Lucía",
        "last_name": "Huamán",
        "birth_date": date(1988, 4, 12),
        "sex": "Femenino",
        "phone": "+51 900 100 001",
        "origin": "Cusco",
        "maternal_language": "Quechua",
        "background": "Hipertensión arterial en seguimiento.",
        "vitals": {
            "temperature_c": 36.7,
            "heart_rate_bpm": 76,
            "respiratory_rate": 16,
            "systolic_bp": 122,
            "diastolic_bp": 78,
            "oxygen_saturation": 98.0,
            "notes": "Paciente estable.",
        },
    },
    {
        "identity_type": "DNI",
        "identity_number": "LINGAIA-0002",
        "first_name": "José",
        "last_name": "Condori",
        "birth_date": date(1975, 9, 28),
        "sex": "Masculino",
        "phone": "+51 900 100 002",
        "origin": "Puno",
        "maternal_language": "Aymara",
        "background": "Diabetes tipo 2. Control periódico.",
        "vitals": {
            "temperature_c": 36.4,
            "heart_rate_bpm": 82,
            "respiratory_rate": 18,
            "systolic_bp": 136,
            "diastolic_bp": 84,
            "oxygen_saturation": 97.0,
            "notes": "Reforzar seguimiento de presión arterial.",
        },
    },
    {
        "identity_type": "DNI",
        "identity_number": "LINGAIA-0003",
        "first_name": "María",
        "last_name": "Apaza",
        "birth_date": date(1996, 1, 7),
        "sex": "Femenino",
        "phone": "+51 900 100 003",
        "origin": "Arequipa",
        "maternal_language": "Castellano",
        "background": None,
        "vitals": {
            "temperature_c": 37.1,
            "heart_rate_bpm": 88,
            "respiratory_rate": 19,
            "systolic_bp": 118,
            "diastolic_bp": 74,
            "oxygen_saturation": 99.0,
            "notes": None,
        },
    },
)


def reset_application_data(db: Session) -> None:
    """Delete all application rows while preserving schema and migrations."""

    for table in (
        VitalSign,
        Patient,
        Staff,
        RefreshSession,
        user_roles,
        role_permissions,
        AuditEventRecord,
        User,
        Role,
        Permission,
    ):
        db.execute(delete(table))
    db.flush()


def seed_accounts(db: Session) -> dict[str, User]:
    roles = {role.name: role for role in db.scalars(select(Role)).all()}
    accounts: dict[str, User] = {}
    for data in DEMO_ACCOUNTS:
        user = User(
            email=data["email"],
            display_name=data["display_name"],
            password_hash=hash_password(data["password"]),
            status="active",
            roles=[roles[role_name] for role_name in data["roles"]],
        )
        db.add(user)
        db.flush()
        record_audit(
            db,
            action="user_created",
            resource=f"user:{user.id}",
            result="success",
        )
        accounts[user.email] = user
    return accounts


def seed_staff(db: Session, accounts: dict[str, User]) -> int:
    for data in STAFF_SEED:
        db.add(
            Staff(
                user_id=accounts[data["account_email"]].id,
                full_name=data["full_name"],
                position=data["position"],
                specialty=data["specialty"],
                status="active",
            )
        )
    return len(STAFF_SEED)


def seed_patients(db: Session) -> tuple[int, int]:
    recorded_at = datetime.now(timezone.utc)
    patients_created = 0
    vitals_created = 0
    for data in PATIENT_SEED:
        patient_data = {key: value for key, value in data.items() if key != "vitals"}
        patient = Patient(**patient_data)
        db.add(patient)
        db.flush()
        patients_created += 1
        db.add(VitalSign(patient_id=patient.id, recorded_at=recorded_at, **data["vitals"]))
        vitals_created += 1
    return patients_created, vitals_created


def bootstrap(db: Session) -> dict[str, int]:
    """Reset and seed the complete local application in one transaction."""

    reset_application_data(db)
    seed_initial_rbac(db, commit=False)
    accounts = seed_accounts(db)
    staff_created = seed_staff(db, accounts)
    patients_created, vitals_created = seed_patients(db)
    db.commit()
    return {
        "accounts": len(accounts),
        "staff": staff_created,
        "patients": patients_created,
        "vitals": vitals_created,
    }


def assert_local_database() -> None:
    hostname = make_url(settings.database_url).host
    if hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise RuntimeError(
            "Refusing to reset a non-local database. Set DATABASE_URL to a local PostgreSQL host."
        )


def main() -> None:
    assert_local_database()
    db = SessionLocal()
    try:
        counts = bootstrap(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    print("Local LingaIA demo reset and seeded successfully.")
    print(
        "Created: "
        f"{counts['accounts']} accounts, {counts['staff']} staff, "
        f"{counts['patients']} patients, {counts['vitals']} vital-sign records."
    )
    print("Demo credentials:")
    for account in DEMO_ACCOUNTS:
        print(f"  {account['roles'][0]}: {account['email']} / {account['password']}")
    print("Schema and Alembic migration history were preserved.")


if __name__ == "__main__":
    main()
