from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db, login_manager

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    real_name = db.Column(db.String(50), nullable=True)
    phone = db.Column(db.String(20), nullable=True)
    organization = db.Column(db.String(100), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    
    registrations = db.relationship('Registration', backref='user', lazy='dynamic', foreign_keys='Registration.user_id')
    judge_assignments = db.relationship('JudgeAssignment', backref='judge', lazy='dynamic')
    scores = db.relationship('Score', backref='judge', lazy='dynamic')
    created_competitions = db.relationship('Competition', backref='creator', lazy='dynamic', foreign_keys='Competition.created_by')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def is_admin(self):
        return self.role == 'admin'
    
    def is_judge(self):
        return self.role == 'judge'
    
    def is_student(self):
        return self.role == 'student'
    
    def __repr__(self):
        return f'<User {self.username}>'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class SubjectCategory(db.Model):
    __tablename__ = 'subject_categories'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(20), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=True)
    parent_id = db.Column(db.Integer, db.ForeignKey('subject_categories.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    children = db.relationship('SubjectCategory', backref=db.backref('parent', remote_side=[id]))
    competitions = db.relationship('Competition', backref='category', lazy='dynamic')
    
    def __repr__(self):
        return f'<SubjectCategory {self.name}>'

class Competition(db.Model):
    __tablename__ = 'competitions'
    
    STATUS_DRAFT = 'draft'
    STATUS_REGISTRATION_OPEN = 'registration_open'
    STATUS_REGISTRATION_CLOSED = 'registration_closed'
    STATUS_SUBMISSION_OPEN = 'submission_open'
    STATUS_SUBMISSION_CLOSED = 'submission_closed'
    STATUS_JUDGING = 'judging'
    STATUS_COMPLETED = 'completed'
    STATUS_CANCELLED = 'cancelled'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    subject_category_id = db.Column(db.Integer, db.ForeignKey('subject_categories.id'), nullable=False)
    
    registration_start = db.Column(db.DateTime, nullable=False)
    registration_end = db.Column(db.DateTime, nullable=False)
    submission_start = db.Column(db.DateTime, nullable=False)
    submission_end = db.Column(db.DateTime, nullable=False)
    judging_start = db.Column(db.DateTime, nullable=True)
    judging_end = db.Column(db.DateTime, nullable=True)
    
    status = db.Column(db.String(30), default=STATUS_DRAFT, nullable=False)
    allow_team = db.Column(db.Boolean, default=False)
    max_team_size = db.Column(db.Integer, default=1)
    max_submissions = db.Column(db.Integer, default=1)
    
    submission_requirements = db.Column(db.Text, nullable=True)
    allowed_file_types = db.Column(db.String(500), nullable=True)
    
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    registrations = db.relationship('Registration', backref='competition', lazy='dynamic', cascade='all, delete-orphan')
    awards = db.relationship('AwardSetting', backref='competition', lazy='dynamic', cascade='all, delete-orphan')
    rules = db.relationship('CompetitionRule', backref='competition', lazy='dynamic', cascade='all, delete-orphan')
    judge_assignments = db.relationship('JudgeAssignment', backref='competition', lazy='dynamic', cascade='all, delete-orphan')
    submissions = db.relationship('Submission', backref='competition', lazy='dynamic', cascade='all, delete-orphan')
    
    def get_status_display(self):
        status_map = {
            self.STATUS_DRAFT: '草稿',
            self.STATUS_REGISTRATION_OPEN: '报名中',
            self.STATUS_REGISTRATION_CLOSED: '报名结束',
            self.STATUS_SUBMISSION_OPEN: '作品提交中',
            self.STATUS_SUBMISSION_CLOSED: '提交结束',
            self.STATUS_JUDGING: '评审中',
            self.STATUS_COMPLETED: '已完成',
            self.STATUS_CANCELLED: '已取消'
        }
        return status_map.get(self.status, self.status)
    
    def is_registration_open(self):
        now = datetime.utcnow()
        return self.status == self.STATUS_REGISTRATION_OPEN and \
               self.registration_start <= now <= self.registration_end
    
    def is_submission_open(self):
        now = datetime.utcnow()
        return self.status == self.STATUS_SUBMISSION_OPEN and \
               self.submission_start <= now <= self.submission_end
    
    def __repr__(self):
        return f'<Competition {self.title}>'

class CompetitionRule(db.Model):
    __tablename__ = 'competition_rules'
    
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey('competitions.id'), nullable=False)
    rule_type = db.Column(db.String(50), nullable=False)
    content = db.Column(db.Text, nullable=False)
    sort_order = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<CompetitionRule {self.rule_type}>'

class AwardSetting(db.Model):
    __tablename__ = 'award_settings'
    
    LEVEL_SPECIAL = 'special'
    LEVEL_GOLD = 'gold'
    LEVEL_SILVER = 'silver'
    LEVEL_BRONZE = 'bronze'
    LEVEL_EXCELLENCE = 'excellence'
    
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey('competitions.id'), nullable=False)
    award_level = db.Column(db.String(30), nullable=False)
    award_name = db.Column(db.String(100), nullable=False)
    count = db.Column(db.Integer, nullable=False)
    min_score = db.Column(db.Float, nullable=True)
    sort_order = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    registrations = db.relationship('Registration', backref='award', lazy='dynamic')
    
    def get_level_display(self):
        level_map = {
            self.LEVEL_SPECIAL: '特等奖',
            self.LEVEL_GOLD: '一等奖',
            self.LEVEL_SILVER: '二等奖',
            self.LEVEL_BRONZE: '三等奖',
            self.LEVEL_EXCELLENCE: '优秀奖'
        }
        return level_map.get(self.award_level, self.award_level)
    
    def __repr__(self):
        return f'<AwardSetting {self.award_name}>'

class Registration(db.Model):
    __tablename__ = 'registrations'
    
    STATUS_PENDING = 'pending'
    STATUS_APPROVED = 'approved'
    STATUS_REJECTED = 'rejected'
    
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey('competitions.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    registration_number = db.Column(db.String(30), unique=True, nullable=True)
    
    is_team = db.Column(db.Boolean, default=False)
    team_name = db.Column(db.String(100), nullable=True)
    team_members = db.Column(db.Text, nullable=True)
    
    school = db.Column(db.String(100), nullable=True)
    major = db.Column(db.String(100), nullable=True)
    grade = db.Column(db.String(20), nullable=True)
    
    materials_path = db.Column(db.String(500), nullable=True)
    materials_filename = db.Column(db.String(200), nullable=True)
    
    status = db.Column(db.String(30), default=STATUS_PENDING, nullable=False)
    rejection_reason = db.Column(db.String(500), nullable=True)
    
    award_id = db.Column(db.Integer, db.ForeignKey('award_settings.id'), nullable=True)
    final_score = db.Column(db.Float, nullable=True)
    final_rank = db.Column(db.Integer, nullable=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    submissions = db.relationship('Submission', backref='registration', lazy='dynamic', cascade='all, delete-orphan')
    certificates = db.relationship('Certificate', backref='registration', lazy='dynamic', cascade='all, delete-orphan')
    
    def get_status_display(self):
        status_map = {
            self.STATUS_PENDING: '待审核',
            self.STATUS_APPROVED: '已通过',
            self.STATUS_REJECTED: '已拒绝'
        }
        return status_map.get(self.status, self.status)
    
    def __repr__(self):
        return f'<Registration {self.registration_number}>'

class Submission(db.Model):
    __tablename__ = 'submissions'
    
    STATUS_DRAFT = 'draft'
    STATUS_SUBMITTED = 'submitted'
    STATUS_LATE = 'late'
    
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey('competitions.id'), nullable=False)
    registration_id = db.Column(db.Integer, db.ForeignKey('registrations.id'), nullable=False)
    
    version = db.Column(db.Integer, default=1)
    title = db.Column(db.String(200), nullable=True)
    description = db.Column(db.Text, nullable=True)
    
    file_path = db.Column(db.String(500), nullable=True)
    file_name = db.Column(db.String(200), nullable=True)
    file_size = db.Column(db.BigInteger, nullable=True)
    file_hash = db.Column(db.String(64), nullable=True)
    
    resume_upload = db.Column(db.Boolean, default=False)
    upload_offset = db.Column(db.BigInteger, default=0)
    temp_file_path = db.Column(db.String(500), nullable=True)
    
    status = db.Column(db.String(30), default=STATUS_DRAFT, nullable=False)
    submitted_at = db.Column(db.DateTime, nullable=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    versions = db.relationship('SubmissionVersion', backref='submission', lazy='dynamic', cascade='all, delete-orphan')
    scores = db.relationship('Score', backref='submission', lazy='dynamic', cascade='all, delete-orphan')
    
    def get_status_display(self):
        status_map = {
            self.STATUS_DRAFT: '草稿',
            self.STATUS_SUBMITTED: '已提交',
            self.STATUS_LATE: '迟交'
        }
        return status_map.get(self.status, self.status)
    
    def __repr__(self):
        return f'<Submission {self.id} v{self.version}>'

class SubmissionVersion(db.Model):
    __tablename__ = 'submission_versions'
    
    id = db.Column(db.Integer, primary_key=True)
    submission_id = db.Column(db.Integer, db.ForeignKey('submissions.id'), nullable=False)
    version = db.Column(db.Integer, nullable=False)
    
    file_path = db.Column(db.String(500), nullable=False)
    file_name = db.Column(db.String(200), nullable=False)
    file_size = db.Column(db.BigInteger, nullable=False)
    file_hash = db.Column(db.String(64), nullable=True)
    
    title = db.Column(db.String(200), nullable=True)
    description = db.Column(db.Text, nullable=True)
    
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<SubmissionVersion {self.submission_id} v{self.version}>'

class JudgeAssignment(db.Model):
    __tablename__ = 'judge_assignments'
    
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey('competitions.id'), nullable=False)
    judge_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    assignment_type = db.Column(db.String(30), default='general')
    subject_areas = db.Column(db.String(500), nullable=True)
    
    is_active = db.Column(db.Boolean, default=True)
    assigned_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    scores = db.relationship('Score', backref='assignment', lazy='dynamic')
    
    __table_args__ = (db.UniqueConstraint('competition_id', 'judge_id'),)
    
    def __repr__(self):
        return f'<JudgeAssignment {self.competition_id}-{self.judge_id}>'

class Score(db.Model):
    __tablename__ = 'scores'
    
    id = db.Column(db.Integer, primary_key=True)
    submission_id = db.Column(db.Integer, db.ForeignKey('submissions.id'), nullable=False)
    judge_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    assignment_id = db.Column(db.Integer, db.ForeignKey('judge_assignments.id'), nullable=True)
    
    total_score = db.Column(db.Float, nullable=False)
    weighted_score = db.Column(db.Float, nullable=True)
    comments = db.Column(db.Text, nullable=True)
    
    is_blind = db.Column(db.Boolean, default=True)
    is_final = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    details = db.relationship('ScoreDetail', backref='score_entry', lazy='dynamic', cascade='all, delete-orphan')
    
    __table_args__ = (db.UniqueConstraint('submission_id', 'judge_id'),)
    
    def __repr__(self):
        return f'<Score {self.submission_id} by {self.judge_id}>'

class ScoreDetail(db.Model):
    __tablename__ = 'score_details'
    
    id = db.Column(db.Integer, primary_key=True)
    score_id = db.Column(db.Integer, db.ForeignKey('scores.id'), nullable=False)
    
    criterion_name = db.Column(db.String(100), nullable=False)
    criterion_weight = db.Column(db.Float, default=1.0)
    max_score = db.Column(db.Float, default=10.0)
    score = db.Column(db.Float, nullable=False)
    comments = db.Column(db.Text, nullable=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<ScoreDetail {self.criterion_name}>'

class Certificate(db.Model):
    __tablename__ = 'certificates'
    
    id = db.Column(db.Integer, primary_key=True)
    registration_id = db.Column(db.Integer, db.ForeignKey('registrations.id'), nullable=False)
    
    certificate_number = db.Column(db.String(50), unique=True, nullable=False)
    security_code = db.Column(db.String(32), unique=True, nullable=False)
    
    recipient_name = db.Column(db.String(100), nullable=False)
    award_name = db.Column(db.String(100), nullable=False)
    competition_title = db.Column(db.String(200), nullable=False)
    issue_date = db.Column(db.DateTime, default=datetime.utcnow)
    
    file_path = db.Column(db.String(500), nullable=True)
    qr_code_path = db.Column(db.String(500), nullable=True)
    
    download_count = db.Column(db.Integer, default=0)
    last_download_at = db.Column(db.DateTime, nullable=True)
    
    is_verified = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Certificate {self.certificate_number}>'
