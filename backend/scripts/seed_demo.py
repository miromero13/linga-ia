"""Reset and seed the complete local LingaIA demonstration environment."""

import argparse
from datetime import date, datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.modules.auth.models import Permission, RefreshSession, Role, User, role_permissions, user_roles
from app.modules.appointments.models import Appointment
from app.modules.consultations.models import Consultation
from app.modules.patients.models import Patient, VitalSign
from app.modules.staff.models import Staff
from app.modules.users.service import seed_initial_rbac
from app.shared.audit import record_audit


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
        Consultation,
        Appointment,
        VitalSign,
        Patient,
        Staff,
        RefreshSession,
        user_roles,
        role_permissions,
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


def seed_patients(db: Session) -> tuple[int, int, list[Patient]]:
    recorded_at = datetime.now(timezone.utc)
    patients_created = 0
    vitals_created = 0
    patients: list[Patient] = []
    for data in PATIENT_SEED:
        patient_data = {key: value for key, value in data.items() if key != "vitals"}
        patient = Patient(**patient_data)
        db.add(patient)
        db.flush()
        patients_created += 1
        patients.append(patient)
        db.add(VitalSign(patient_id=patient.id, recorded_at=recorded_at, **data["vitals"]))
        vitals_created += 1
    return patients_created, vitals_created, patients


def seed_clinical_records(
    db: Session,
    patients: list[Patient],
    accounts: dict[str, User],
) -> tuple[int, int]:
    physician = db.scalar(select(Staff).where(Staff.user_id == accounts["medico.demo@lingaia.local"].id))
    nurse = db.scalar(select(Staff).where(Staff.user_id == accounts["enfermeria.demo@lingaia.local"].id))
    if physician is None or nurse is None or len(patients) < 2:
        raise RuntimeError("Demo clinical records require a physician and two patients.")
    appointment_times = (
        datetime(2030, 1, 2, 10, 0, tzinfo=timezone.utc),
        datetime(2030, 1, 2, 11, 0, tzinfo=timezone.utc),
    )
    appointments = [
        Appointment(
            patient_id=patient.id,
            physician_id=physician.id,
            nurse_id=nurse.id,
            starts_at=starts_at,
            reason=reason,
            status="scheduled",
        )
        for patient, starts_at, reason in zip(
            patients[:2], appointment_times, ("Control de hipertensión", "Control de diabetes"), strict=True
        )
    ]
    db.add_all(appointments)
    db.flush()
    appointments[0].status = "completed"
    consultation = Consultation(
        appointment_id=appointments[0].id,
        patient_id=patients[0].id,
        staff_id=physician.id,
        diagnosis="Hipertensión arterial controlada",
        prescription="Continuar tratamiento indicado y controlar la presión.",
        evolution="Paciente estable; continuar seguimiento.",
    )
    db.add(consultation)
    db.flush()
    return len(appointments), 1


def bootstrap(db: Session) -> dict[str, int]:
    """Reset and seed the complete local application in one transaction."""

    reset_application_data(db)
    seed_initial_rbac(db, commit=False)
    accounts = seed_accounts(db)
    staff_created = seed_staff(db, accounts)
    patients_created, vitals_created, patients = seed_patients(db)
    appointments_created, consultations_created = seed_clinical_records(db, patients, accounts)
    db.commit()
    for user in accounts.values():
        record_audit(action="user_created", resource=f"user:{user.id}", result="success")
    for appointment in db.scalars(select(Appointment)).all():
        record_audit(action="appointment_scheduled", resource=f"appointment:{appointment.id}", result="success")
    for consultation in db.scalars(select(Consultation)).all():
        record_audit(action="consultation_created", resource=f"consultation:{consultation.id}", result="success")
    return {
        "accounts": len(accounts),
        "staff": staff_created,
        "patients": patients_created,
        "vitals": vitals_created,
        "appointments": appointments_created,
        "consultations": consultations_created,
    }


def assert_local_database(*, allow_remote: bool = False) -> None:
    if allow_remote:
        return
    hostname = make_url(settings.database_url).host
    if hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise RuntimeError(
            "Refusing to reset a non-local database. Pass --allow-remote to confirm seeding a remote database."
        )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Reset and seed LingaIA demo data.")
    parser.add_argument(
        "--allow-remote",
        action="store_true",
        help="Allow running the destructive reset/seed against a non-local DATABASE_URL.",
    )
    args = parser.parse_args(argv)
    assert_local_database(allow_remote=args.allow_remote)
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
        f"{counts['patients']} patients, {counts['vitals']} vital-sign records, "
        f"{counts['appointments']} appointments, {counts['consultations']} consultations."
    )
    print("Demo credentials:")
    for account in DEMO_ACCOUNTS:
        print(f"  {account['roles'][0]}: {account['email']} / {account['password']}")
    print("Schema and Alembic migration history were preserved.")


if __name__ == "__main__":
    main()
