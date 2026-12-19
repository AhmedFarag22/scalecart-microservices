"""Explicit local admin provisioning; no public role-change API."""
import os
from uuid import uuid4
from pwdlib import PasswordHash
from common.db import tx, one, execute

def main():
    email=os.environ["SEED_ADMIN_EMAIL"].lower()
    password=os.environ["SEED_ADMIN_PASSWORD"]
    if len(password)<8:
        raise ValueError("Seed password must be at least 8 characters")
    hasher=PasswordHash.recommended()
    with tx() as conn:
        existing=one(conn,"SELECT role FROM users WHERE email=:email",email=email)
        if existing:
            if existing["role"]!="admin":
                raise RuntimeError("Existing non-admin email; choose another seed admin")
            print("Admin already exists; password unchanged")
            return
        execute(conn,"INSERT INTO users(id,name,email,password_hash,role) VALUES(:id,'ScaleCart Admin',:email,:pw,'admin')",id=uuid4(),email=email,pw=hasher.hash(password))
    print("Admin provisioned")
if __name__=="__main__":
    main()
