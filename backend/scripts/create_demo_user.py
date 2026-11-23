"""Create one idempotent non-administrator demo account for local testing."""

import argparse
from getpass import getpass

from app.db.session import SessionLocal
from app.modules.users.repository import get_user_by_email
from app.modules.users.service import DuplicateUserError, create_user, seed_initial_rbac


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a local LingaIA demo account.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--role", default="Nurse", choices=["Physician", "Nurse", "Administrative staff", "Patient"])
    args = parser.parse_args()

    password = getpass("Demo user password (min 8 characters): ")
    confirmation = getpass("Repeat password: ")
    if password != confirmation:
        raise SystemExit("Passwords do not match.")
    if len(password) < 8:
        raise SystemExit("Password must contain at least 8 characters.")

    db = SessionLocal()
    try:
        seed_initial_rbac(db)
        if get_user_by_email(db, args.email) is not None:
            raise SystemExit(f"A user with email {args.email} already exists.")
        create_user(
            db,
            email=args.email,
            display_name=args.name,
            password=password,
            roles=[args.role],
        )
    except DuplicateUserError as exc:
        raise SystemExit(f"A user with email {args.email} already exists.") from exc
    finally:
        db.close()

    print(f"Demo {args.role} account created for {args.email}.")


if __name__ == "__main__":
    main()
