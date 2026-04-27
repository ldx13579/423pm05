from datetime import datetime
import hashlib
import uuid
import os
from extensions import db
from models import Registration, Competition

def generate_registration_number(competition_id):
    now = datetime.now()
    year = now.strftime('%Y')
    
    count = Registration.query.filter_by(
        competition_id=competition_id
    ).count()
    
    sequence = str(count + 1).zfill(5)
    
    return f"CMP{year}{competition_id:04d}{sequence}"

def generate_certificate_number(competition_id, registration_id):
    now = datetime.now()
    year = now.strftime('%Y')
    month = now.strftime('%m')
    
    unique_id = hashlib.md5(f"{competition_id}{registration_id}{uuid.uuid4()}".encode()).hexdigest()[:8].upper()
    
    return f"CERT{year}{month}{unique_id}"

def generate_security_code():
    return hashlib.sha256(uuid.uuid4().bytes).hexdigest()[:16].upper()

def update_competition_status(competition):
    now = datetime.utcnow()
    
    if competition.status == Competition.STATUS_DRAFT:
        return
    
    if competition.status == Competition.STATUS_REGISTRATION_OPEN:
        if now > competition.registration_end:
            competition.status = Competition.STATUS_REGISTRATION_CLOSED
            db.session.commit()
    
    if competition.status == Competition.STATUS_SUBMISSION_OPEN:
        if now > competition.submission_end:
            competition.status = Competition.STATUS_SUBMISSION_CLOSED
            db.session.commit()

def get_allowed_extensions(file_type='document'):
    from config import Config
    return Config.ALLOWED_EXTENSIONS.get(file_type, set())

def format_file_size(size_bytes):
    if size_bytes == 0:
        return '0 B'
    
    units = ['B', 'KB', 'MB', 'GB', 'TB']
    i = 0
    
    while size_bytes >= 1024 and i < len(units) - 1:
        size_bytes /= 1024.0
        i += 1
    
    return f"{size_bytes:.2f} {units[i]}"
