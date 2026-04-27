from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from extensions import db, login_manager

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
    
    def is_mentor(self):
        return self.role == 'mentor'
    
    mentor_assignments = db.relationship('MentorAssignment', backref='mentor', lazy='dynamic', foreign_keys='MentorAssignment.mentor_id')
    mentored_registrations = db.relationship('Registration', backref='mentor', lazy='dynamic', foreign_keys='Registration.mentor_id')
    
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
    
    enable_anonymization = db.Column(db.Boolean, default=True)
    enable_appeal = db.Column(db.Boolean, default=True)
    appeal_deadline = db.Column(db.DateTime, nullable=True)
    
    enable_publicity = db.Column(db.Boolean, default=True)
    publicity_start = db.Column(db.DateTime, nullable=True)
    publicity_end = db.Column(db.DateTime, nullable=True)
    
    templates = db.relationship('CompetitionTemplate', backref='competition', lazy='dynamic', cascade='all, delete-orphan')
    appeals = db.relationship('Appeal', backref='competition', lazy='dynamic', cascade='all, delete-orphan')
    plagiarism_reports = db.relationship('PlagiarismReport', backref='competition', lazy='dynamic', cascade='all, delete-orphan')
    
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
    
    mentor_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    mentor_name = db.Column(db.String(100), nullable=True)
    
    submissions = db.relationship('Submission', backref='registration', lazy='dynamic', cascade='all, delete-orphan')
    certificates = db.relationship('Certificate', backref='registration', lazy='dynamic', cascade='all, delete-orphan')
    appeals = db.relationship('Appeal', backref='registration', lazy='dynamic', cascade='all, delete-orphan')
    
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

class MentorAssignment(db.Model):
    __tablename__ = 'mentor_assignments'
    
    id = db.Column(db.Integer, primary_key=True)
    mentor_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    competition_id = db.Column(db.Integer, db.ForeignKey('competitions.id'), nullable=False)
    
    subject_areas = db.Column(db.String(500), nullable=True)
    max_teams = db.Column(db.Integer, default=10)
    is_active = db.Column(db.Boolean, default=True)
    
    assigned_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('mentor_id', 'competition_id'),)
    
    def __repr__(self):
        return f'<MentorAssignment {self.mentor_id}-{self.competition_id}>'

class CompetitionTemplate(db.Model):
    __tablename__ = 'competition_templates'
    
    TYPE_REGISTRATION_FORM = 'registration_form'
    TYPE_COVER_PAGE = 'cover_page'
    TYPE_FORMAT_GUIDE = 'format_guide'
    TYPE_OTHER = 'other'
    
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey('competitions.id'), nullable=False)
    
    template_type = db.Column(db.String(30), nullable=False)
    template_name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    
    file_path = db.Column(db.String(500), nullable=False)
    file_name = db.Column(db.String(200), nullable=False)
    file_size = db.Column(db.BigInteger, nullable=False)
    file_type = db.Column(db.String(50), nullable=True)
    
    sort_order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    download_count = db.Column(db.Integer, default=0)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def get_type_display(self):
        type_map = {
            self.TYPE_REGISTRATION_FORM: '报名表',
            self.TYPE_COVER_PAGE: '作品封面',
            self.TYPE_FORMAT_GUIDE: '格式规范',
            self.TYPE_OTHER: '其他'
        }
        return type_map.get(self.template_type, self.template_type)
    
    def __repr__(self):
        return f'<CompetitionTemplate {self.template_name}>'

class Appeal(db.Model):
    __tablename__ = 'appeals'
    
    STATUS_PENDING = 'pending'
    STATUS_UNDER_REVIEW = 'under_review'
    STATUS_RESOLVED = 'resolved'
    STATUS_DISMISSED = 'dismissed'
    
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey('competitions.id'), nullable=False)
    registration_id = db.Column(db.Integer, db.ForeignKey('registrations.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    appeal_type = db.Column(db.String(50), nullable=False)
    subject = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    
    evidence_path = db.Column(db.String(500), nullable=True)
    evidence_filename = db.Column(db.String(200), nullable=True)
    
    status = db.Column(db.String(30), default=STATUS_PENDING, nullable=False)
    
    reviewer_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    review_notes = db.Column(db.Text, nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    
    resolution = db.Column(db.Text, nullable=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def get_status_display(self):
        status_map = {
            self.STATUS_PENDING: '待处理',
            self.STATUS_UNDER_REVIEW: '复核中',
            self.STATUS_RESOLVED: '已解决',
            self.STATUS_DISMISSED: '已驳回'
        }
        return status_map.get(self.status, self.status)
    
    def __repr__(self):
        return f'<Appeal {self.id}>'

class PlagiarismReport(db.Model):
    __tablename__ = 'plagiarism_reports'
    
    STATUS_PENDING = 'pending'
    STATUS_UNDER_INVESTIGATION = 'under_investigation'
    STATUS_CONFIRMED = 'confirmed'
    STATUS_UNFOUNDED = 'unfounded'
    
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey('competitions.id'), nullable=False)
    target_registration_id = db.Column(db.Integer, db.ForeignKey('registrations.id'), nullable=False)
    
    reporter_name = db.Column(db.String(100), nullable=True)
    reporter_email = db.Column(db.String(120), nullable=True)
    reporter_phone = db.Column(db.String(20), nullable=True)
    is_anonymous = db.Column(db.Boolean, default=False)
    
    accused_team_name = db.Column(db.String(100), nullable=True)
    description = db.Column(db.Text, nullable=False)
    evidence_details = db.Column(db.Text, nullable=True)
    
    evidence_path = db.Column(db.String(500), nullable=True)
    evidence_filename = db.Column(db.String(200), nullable=True)
    
    status = db.Column(db.String(30), default=STATUS_PENDING, nullable=False)
    
    investigator_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    investigation_notes = db.Column(db.Text, nullable=True)
    investigated_at = db.Column(db.DateTime, nullable=True)
    
    result = db.Column(db.Text, nullable=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def get_status_display(self):
        status_map = {
            self.STATUS_PENDING: '待处理',
            self.STATUS_UNDER_INVESTIGATION: '调查中',
            self.STATUS_CONFIRMED: '已确认抄袭',
            self.STATUS_UNFOUNDED: '举报不实'
        }
        return status_map.get(self.status, self.status)
    
    def __repr__(self):
        return f'<PlagiarismReport {self.id}>'
