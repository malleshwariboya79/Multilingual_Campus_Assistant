"""Gives an existing account the admin role.
Usage (from the backend folder):  python make_admin.py you@yourcollege.edu.in
The person must sign up first. Admin features are added in the next batch."""
import sys

from db import SessionLocal, User, init_db

if len(sys.argv) != 2:
    raise SystemExit("Usage: python make_admin.py email@college.edu")

init_db()
email = sys.argv[1].strip().lower()
db = SessionLocal()
user = db.query(User).filter_by(email=email).first()
if not user:
    raise SystemExit("No account with that email. Sign up first.")
user.role = "admin"
db.commit()
print(f"{email} is now an admin.")
