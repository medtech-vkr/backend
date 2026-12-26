import os
import sys
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cryptography.fernet import Fernet
from passlib.context import CryptContext
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.main import Base, User

engine=create_engine(os.environ["DATABASE_URL"])
pwd=CryptContext(schemes=["bcrypt"],deprecated="auto")
f=Fernet(os.environ["ENCRYPTION_KEY"].encode())
login=os.environ["ADMIN_LOGIN"]
password=os.environ["ADMIN_PASSWORD"]
role=os.environ.get("ADMIN_ROLE", "admin")
with Session(engine) as s:
    if s.query(User).filter_by(login=login).first(): raise SystemExit("admin already exists")
    s.add(User(id=uuid4(),login=login,password_hash=pwd.hash(password),first_name_enc=f.encrypt(os.environ.get("ADMIN_FIRST_NAME","Test").encode()).decode(),last_name_enc=f.encrypt(os.environ.get("ADMIN_LAST_NAME","Administrator").encode()).decode(),workplace_enc=f.encrypt(os.environ.get("ADMIN_WORKPLACE","MVP").encode()).decode(),role=role))
    s.commit()
print("admin created")
