"""Create the first local Administrator account interactively."""

import argparse
from getpass import getpass

from app.db.session import SessionLocal
from app.modules.users.service import DuplicateUserError, create_user, seed_initial_rbac


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a LingaIA Administrator account.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    args = parser.parse_args()
    password = getpass("Administrator password (min 8 characters): ")
    confirmation = getpass("Repeat password: ")
    if password != confirmation:
        raise SystemExit("Passwords do not match.")
    if len(password) < 8:
        raise SystemExit("Password must contain at least 8 characters.")

    db = SessionLocal()
    try:
        seed_initial_rbac(db)
        create_user(
            db,
            email=args.email,
            display_name=args.name,
            password=password,
            roles=["Administrator"],
        )
    except DuplicateUserError as exc:
        raise SystemExit("A user with this email already exists.") from exc
    finally:
        db.close()
    print(f"Administrator account created for {args.email}.")


if __name__ == "__main__":
    main()
