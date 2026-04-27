# -*- coding: utf-8 -*-
from extensions import db, login_manager

print("[OK] extensions.py import successful")
print(f"  db object: {db}")
print(f"  login_manager object: {login_manager}")

from models import User, Competition

print("\n[OK] models.py import successful")
print(f"  User model: {User}")
print(f"  Competition model: {Competition}")

from app import create_app

print("\n[OK] app.py import successful")
print(f"  create_app function: {create_app}")

app = create_app('development')

print("\n[OK] create_app() executed successfully")
print(f"  Flask app: {app}")

with app.app_context():
    print("\n[OK] Application context activated")
    
    from routes.main import main
    print("  [OK] routes/main.py imported")
    
    from routes.auth import auth
    print("  [OK] routes/auth.py imported")
    
    from routes.admin import admin
    print("  [OK] routes/admin.py imported")
    
    from routes.student import student
    print("  [OK] routes/student.py imported")
    
    from routes.judge import judge
    print("  [OK] routes/judge.py imported")
    
    from routes.mentor import mentor
    print("  [OK] routes/mentor.py imported")
    
    from routes.competition import competition
    print("  [OK] routes/competition.py imported")
    
    print("\n" + "="*50)
    print("ALL IMPORT TESTS PASSED!")
    print("="*50)
