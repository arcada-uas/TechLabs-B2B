"""
Create the first admin account, or promote an existing user to admin.
Public registration only creates students, so use this to bootstrap.

    python -m app.create_admin --email admin@example.com --username admin
    docker compose exec fastapi-app python -m app.create_admin --email ... --username ...

Asks for a password when creating a new account.
"""
import argparse
import getpass
from passlib.context import CryptContext
from .constants import RoleEnum
from .database.database import Base, SessionLocal, engine
from .database.users_database import UserItem
# Import the other models so the tables can be created on an empty database
from .database import cases_database, simulation_database, files_database, participants_database  # noqa: F401


def main():
    parser = argparse.ArgumentParser(description="Create or promote an admin user")
    parser.add_argument("--email", required=True)
    parser.add_argument("--username", help="Required when creating a new user")
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        user = db.query(UserItem).filter(UserItem.email == args.email).first()
        if user:
            user.role = RoleEnum.admin
            db.commit()
            print(f"Existing user {user.username} is now admin")
            return

        if not args.username:
            parser.error("--username is required when creating a new user")
        if db.query(UserItem).filter(UserItem.username == args.username).first():
            parser.error(f"Username {args.username} is already taken")

        password = getpass.getpass("Password: ")
        if not password or password != getpass.getpass("Repeat password: "):
            parser.error("Passwords are empty or don't match")

        pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")
        db.add(UserItem(username=args.username, email=args.email,
                        password=pwd_context.hash(password), role=RoleEnum.admin))
        db.commit()
        print(f"Admin {args.username} created")
    finally:
        db.close()


if __name__ == "__main__":
    main()
