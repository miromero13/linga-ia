"""Seed idempotent demo data for Sprint 1 without touching administrator accounts."""

from datetime import date, datetime, timezone

from sqlalchemy import select

from app.db.session import SessionLocal
from app.modules.patients.models import Patient, VitalSign
from app.modules.staff.models import Staff


STAFF_SEED = (
    {
        "full_name": "Dra. Valeria Quispe",
        "position": "Médica",
        "specialty": "Medicina familiar",
    },
    {
        "full_name": "Enf. Rosa Mamani",
        "position": "Enfermera",
        "specialty": "Enfermería comunitaria",
    },
    {
        "full_name": "Dr. Mateo Salazar",
        "position": "Médico",
        "specialty": "Medicina interna",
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


def seed_staff(db) -> int:
    created = 0
    for data in STAFF_SEED:
        existing = db.scalar(select(Staff).where(Staff.full_name == data["full_name"]))
        if existing is not None:
            continue
        db.add(Staff(**data))
        created += 1
    return created


def seed_patients(db) -> tuple[int, int]:
    patients_created = 0
    vitals_created = 0
    recorded_at = datetime.now(timezone.utc)

    for data in PATIENT_SEED:
        patient_data = {key: value for key, value in data.items() if key != "vitals"}
        patient = db.scalar(
            select(Patient).where(
                Patient.identity_type == patient_data["identity_type"],
                Patient.identity_number == patient_data["identity_number"],
            )
        )
        if patient is None:
            patient = Patient(**patient_data)
            db.add(patient)
            db.flush()
            patients_created += 1

        vital_data = data["vitals"]
        existing_vital = db.scalar(
            select(VitalSign).where(
                VitalSign.patient_id == patient.id,
                VitalSign.notes == vital_data["notes"],
            )
        )
        if existing_vital is None:
            db.add(VitalSign(patient_id=patient.id, recorded_at=recorded_at, **vital_data))
            vitals_created += 1

    return patients_created, vitals_created


def main() -> None:
    db = SessionLocal()
    try:
        staff_created = seed_staff(db)
        patients_created, vitals_created = seed_patients(db)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    print(
        "Demo data seeded successfully: "
        f"{staff_created} staff, {patients_created} patients, {vitals_created} vital-sign records."
    )
    print("Administrator accounts were not created or modified.")


if __name__ == "__main__":
    main()
