from functools import wraps
from flask import Blueprint, render_template, redirect, url_for, request, flash, abort, send_from_directory, jsonify
from flask_login import login_required, current_user
from extensions import db
from models import Competition, Registration, Submission, SubmissionVersion, AwardSetting, Appeal
from datetime import datetime
from werkzeug.utils import secure_filename
import os
import hashlib
from config import Config

student = Blueprint('student', __name__)

def student_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'student':
            abort(403)
        return f(*args, **kwargs)
    return decorated_function

def allowed_file(filename, file_type='document'):
    if '.' not in filename:
        return False
    ext = filename.rsplit('.', 1)[1].lower()
    allowed_exts = Config.ALLOWED_EXTENSIONS.get(file_type, set())
    return ext in allowed_exts

def get_file_hash(file_path):
    sha256_hash = hashlib.sha256()
    with open(file_path, 'rb') as f:
        for byte_block in iter(lambda: f.read(4096), b''):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()

@student.route('/dashboard')
@login_required
@student_required
def dashboard():
    my_registrations = Registration.query.filter_by(
        user_id=current_user.id
    ).order_by(Registration.created_at.desc()).all()
    
    active_competitions = Competition.query.filter(
        Competition.status == Competition.STATUS_REGISTRATION_OPEN
    ).order_by(Competition.registration_end).limit(5).all()
    
    return render_template('student/dashboard.html',
                         my_registrations=my_registrations,
                         active_competitions=active_competitions)

@student.route('/competitions')
@login_required
@student_required
def competitions():
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', None)
    
    query = Competition.query
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    query = query.order_by(Competition.created_at.desc())
    pagination = query.paginate(page=page, per_page=12, error_out=False)
    
    my_registration_ids = {
        r.competition_id for r in Registration.query.filter_by(user_id=current_user.id).all()
    }
    
    return render_template('student/competitions.html',
                         competitions=pagination.items,
                         pagination=pagination,
                         status_filter=status_filter,
                         my_registration_ids=my_registration_ids)

@student.route('/competition/<int:competition_id>/register', methods=['GET', 'POST'])
@login_required
@student_required
def register_competition(competition_id):
    competition = Competition.query.get_or_404(competition_id)
    
    if not competition.is_registration_open():
        flash('该竞赛当前不在报名时间范围内', 'danger')
        return redirect(url_for('student.competitions'))
    
    existing_registration = Registration.query.filter_by(
        user_id=current_user.id,
        competition_id=competition_id
    ).first()
    
    if existing_registration:
        flash('您已经报名过此竞赛', 'warning')
        return redirect(url_for('student.my_registrations'))
    
    if request.method == 'POST':
        is_team = request.form.get('is_team') == 'on'
        team_name = request.form.get('team_name')
        team_members = request.form.get('team_members')
        school = request.form.get('school')
        major = request.form.get('major')
        grade = request.form.get('grade')
        mentor_id = request.form.get('mentor_id', type=int)
        mentor_name = request.form.get('mentor_name')
        
        materials_path = None
        materials_filename = None
        
        if 'materials' in request.files:
            file = request.files['materials']
            if file and file.filename:
                if allowed_file(file.filename, 'document'):
                    filename = secure_filename(file.filename)
                    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
                    filename = f"{timestamp}_{filename}"
                    materials_path = os.path.join(Config.UPLOAD_FOLDER, 'materials', str(competition_id))
                    os.makedirs(materials_path, exist_ok=True)
                    materials_path = os.path.join(materials_path, filename)
                    file.save(materials_path)
                    materials_filename = file.filename
                else:
                    flash('不支持的文件格式，请上传PDF、Word或图片文件', 'danger')
                    return redirect(request.url)
        
        registration = Registration(
            competition_id=competition_id,
            user_id=current_user.id,
            is_team=is_team,
            team_name=team_name,
            team_members=team_members,
            school=school,
            major=major,
            grade=grade,
            mentor_id=mentor_id,
            mentor_name=mentor_name,
            materials_path=materials_path,
            materials_filename=materials_filename,
            status=Registration.STATUS_PENDING
        )
        
        db.session.add(registration)
        db.session.commit()
        
        flash('报名提交成功，请等待审核', 'success')
        return redirect(url_for('student.my_registrations'))
    
    from models import MentorAssignment, User
    
    mentor_assignments = MentorAssignment.query.filter_by(
        competition_id=competition_id,
        is_active=True
    ).all()
    
    mentors = []
    for assignment in mentor_assignments:
        if assignment.mentor:
            mentors.append(assignment.mentor)
    
    return render_template('student/register.html',
                         competition=competition,
                         mentors=mentors)

@student.route('/my-registrations')
@login_required
@student_required
def my_registrations():
    page = request.args.get('page', 1, type=int)
    
    registrations = Registration.query.filter_by(
        user_id=current_user.id
    ).order_by(Registration.created_at.desc()).paginate(
        page=page, per_page=10, error_out=False
    )
    
    return render_template('student/my_registrations.html',
                         registrations=registrations)

@student.route('/registration/<int:registration_id>')
@login_required
@student_required
def registration_detail(registration_id):
    registration = Registration.query.get_or_404(registration_id)
    
    if registration.user_id != current_user.id:
        abort(403)
    
    submissions = registration.submissions.order_by(
        Submission.version.desc()
    ).all()
    
    return render_template('student/registration_detail.html',
                         registration=registration,
                         submissions=submissions)

@student.route('/registration/<int:registration_id>/submit', methods=['GET', 'POST'])
@login_required
@student_required
def submit_work(registration_id):
    registration = Registration.query.get_or_404(registration_id)
    
    if registration.user_id != current_user.id:
        abort(403)
    
    if registration.status != Registration.STATUS_APPROVED:
        flash('您的报名尚未通过审核，无法提交作品', 'danger')
        return redirect(url_for('student.registration_detail', registration_id=registration_id))
    
    competition = registration.competition
    
    if not competition.is_submission_open():
        now = datetime.utcnow()
        if now < competition.submission_start:
            flash('作品提交尚未开始', 'warning')
        elif now > competition.submission_end:
            flash('作品提交已截止', 'danger')
        return redirect(url_for('student.registration_detail', registration_id=registration_id))
    
    existing_submissions = registration.submissions.count()
    if existing_submissions >= competition.max_submissions:
        flash(f'已达到最大提交次数 ({competition.max_submissions} 次)', 'danger')
        return redirect(url_for('student.registration_detail', registration_id=registration_id))
    
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        
        if 'work_file' not in request.files:
            flash('请选择要上传的文件', 'danger')
            return redirect(request.url)
        
        file = request.files['work_file']
        
        if file.filename == '':
            flash('请选择要上传的文件', 'danger')
            return redirect(request.url)
        
        if competition.allowed_file_types:
            allowed_types = competition.allowed_file_types.split(',')
            file_ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else ''
            if file_ext not in [t.strip().lower() for t in allowed_types]:
                flash(f'不支持的文件格式。允许的格式: {competition.allowed_file_types}', 'danger')
                return redirect(request.url)
        else:
            if not allowed_file(file.filename, 'other'):
                flash('不支持的文件格式', 'danger')
                return redirect(request.url)
        
        latest_submission = registration.submissions.order_by(
            Submission.version.desc()
        ).first()
        
        if latest_submission and latest_submission.status == Submission.STATUS_DRAFT:
            submission = latest_submission
            new_version = submission.version
        else:
            new_version = (latest_submission.version + 1) if latest_submission else 1
            submission = Submission(
                competition_id=competition.id,
                registration_id=registration.id,
                version=new_version
            )
        
        submission.title = title
        submission.description = description
        submission.status = Submission.STATUS_SUBMITTED
        submission.submitted_at = datetime.utcnow()
        
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        filename = f"reg_{registration.id}_v{new_version}_{timestamp}_{filename}"
        
        submission_dir = os.path.join(Config.UPLOAD_FOLDER, 'submissions', str(competition.id))
        os.makedirs(submission_dir, exist_ok=True)
        file_path = os.path.join(submission_dir, filename)
        file.save(file_path)
        
        if competition.enable_anonymization:
            from utils.anonymization import sanitize_uploaded_file
            sanitize_success, sanitize_msg = sanitize_uploaded_file(file_path, file.filename)
        
        submission.file_path = file_path
        submission.file_name = file.filename
        submission.file_size = os.path.getsize(file_path)
        submission.file_hash = get_file_hash(file_path)
        
        submission_version = SubmissionVersion(
            submission=submission,
            version=new_version,
            file_path=file_path,
            file_name=file.filename,
            file_size=submission.file_size,
            file_hash=submission.file_hash,
            title=title,
            description=description
        )
        
        db.session.add(submission)
        db.session.add(submission_version)
        db.session.commit()
        
        flash('作品提交成功！', 'success')
        return redirect(url_for('student.registration_detail', registration_id=registration_id))
    
    latest_submission = registration.submissions.order_by(
        Submission.version.desc()
    ).first()
    
    return render_template('student/submit_work.html',
                         registration=registration,
                         competition=competition,
                         latest_submission=latest_submission)

@student.route('/submission/<int:submission_id>/resume-upload', methods=['POST'])
@login_required
@student_required
def resume_upload(submission_id):
    submission = Submission.query.get_or_404(submission_id)
    
    if submission.registration.user_id != current_user.id:
        abort(403)
    
    if request.method == 'POST':
        chunk = request.files.get('chunk')
        chunk_index = request.form.get('chunk_index', type=int)
        total_chunks = request.form.get('total_chunks', type=int)
        file_name = request.form.get('file_name')
        file_size = request.form.get('file_size', type=int)
        
        temp_dir = os.path.join(Config.TEMP_FOLDER, f"upload_{submission.id}")
        os.makedirs(temp_dir, exist_ok=True)
        
        chunk_path = os.path.join(temp_dir, f"chunk_{chunk_index}")
        chunk.save(chunk_path)
        
        submission.resume_upload = True
        submission.upload_offset = chunk_index + 1
        submission.temp_file_path = temp_dir
        
        db.session.commit()
        
        if chunk_index + 1 == total_chunks:
            final_path = os.path.join(
                Config.UPLOAD_FOLDER, 
                'submissions', 
                str(submission.competition_id),
                f"reg_{submission.registration_id}_v{submission.version}_{file_name}"
            )
            
            os.makedirs(os.path.dirname(final_path), exist_ok=True)
            
            with open(final_path, 'wb') as final_file:
                for i in range(total_chunks):
                    chunk_path = os.path.join(temp_dir, f"chunk_{i}")
                    with open(chunk_path, 'rb') as chunk_file:
                        final_file.write(chunk_file.read())
                    os.remove(chunk_path)
            
            os.rmdir(temp_dir)
            
            submission.file_path = final_path
            submission.file_name = file_name
            submission.file_size = file_size
            submission.file_hash = get_file_hash(final_path)
            submission.resume_upload = False
            submission.upload_offset = 0
            submission.temp_file_path = None
            submission.status = Submission.STATUS_SUBMITTED
            submission.submitted_at = datetime.utcnow()
            
            submission_version = SubmissionVersion(
                submission=submission,
                version=submission.version,
                file_path=final_path,
                file_name=file_name,
                file_size=file_size,
                file_hash=submission.file_hash,
                title=submission.title,
                description=submission.description
            )
            
            db.session.add(submission_version)
            db.session.commit()
            
            return jsonify({'status': 'complete', 'message': '上传完成'})
        
        return jsonify({
            'status': 'in_progress',
            'next_chunk': chunk_index + 1,
            'total_chunks': total_chunks
        })
    
    return jsonify({'error': 'Invalid request'}), 400

@student.route('/submission/<int:submission_id>/download')
@login_required
@student_required
def download_submission(submission_id):
    submission = Submission.query.get_or_404(submission_id)
    
    if submission.registration.user_id != current_user.id:
        abort(403)
    
    if not submission.file_path or not os.path.exists(submission.file_path):
        abort(404)
    
    directory = os.path.dirname(submission.file_path)
    filename = os.path.basename(submission.file_path)
    
    return send_from_directory(directory, filename, as_attachment=True)

@student.route('/certificates')
@login_required
@student_required
def certificates():
    from models import Certificate
    
    certificates = Certificate.query.join(Registration).filter(
        Registration.user_id == current_user.id
    ).order_by(Certificate.created_at.desc()).all()
    
    return render_template('student/certificates.html',
                         certificates=certificates)

@student.route('/certificate/<int:certificate_id>/download')
@login_required
@student_required
def download_certificate(certificate_id):
    from models import Certificate
    
    certificate = Certificate.query.get_or_404(certificate_id)
    
    if certificate.registration.user_id != current_user.id:
        abort(403)
    
    if not certificate.file_path or not os.path.exists(certificate.file_path):
        abort(404)
    
    certificate.download_count += 1
    certificate.last_download_at = datetime.utcnow()
    db.session.commit()
    
    directory = os.path.dirname(certificate.file_path)
    filename = os.path.basename(certificate.file_path)
    
    return send_from_directory(directory, filename, as_attachment=True)

@student.route('/appeals')
@login_required
@student_required
def appeals():
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', None)
    
    query = Appeal.query.filter_by(user_id=current_user.id)
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    query = query.order_by(Appeal.created_at.desc())
    pagination = query.paginate(page=page, per_page=20, error_out=False)
    
    return render_template('student/appeals.html',
                         appeals=pagination.items,
                         pagination=pagination,
                         status_filter=status_filter)

@student.route('/appeal/create', methods=['GET', 'POST'])
@login_required
@student_required
def create_appeal():
    if request.method == 'POST':
        competition_id = request.form.get('competition_id', type=int)
        registration_id = request.form.get('registration_id', type=int)
        appeal_type = request.form.get('appeal_type')
        subject = request.form.get('subject')
        content = request.form.get('content')
        
        registration = Registration.query.get_or_404(registration_id)
        
        if registration.user_id != current_user.id:
            abort(403)
        
        evidence_path = None
        evidence_filename = None
        
        if 'evidence' in request.files:
            file = request.files['evidence']
            if file and file.filename:
                if allowed_file(file.filename, 'document'):
                    filename = secure_filename(file.filename)
                    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
                    filename = f"appeal_{timestamp}_{filename}"
                    appeal_dir = os.path.join(Config.UPLOAD_FOLDER, 'appeals')
                    os.makedirs(appeal_dir, exist_ok=True)
                    evidence_path = os.path.join(appeal_dir, filename)
                    file.save(evidence_path)
                    evidence_filename = file.filename
        
        appeal = Appeal(
            competition_id=competition_id,
            registration_id=registration_id,
            user_id=current_user.id,
            appeal_type=appeal_type,
            subject=subject,
            content=content,
            evidence_path=evidence_path,
            evidence_filename=evidence_filename,
            status=Appeal.STATUS_PENDING
        )
        
        db.session.add(appeal)
        db.session.commit()
        
        flash('申诉已提交，请等待管理员审核', 'success')
        return redirect(url_for('student.appeals'))
    
    my_registrations = Registration.query.filter_by(
        user_id=current_user.id,
        status=Registration.STATUS_APPROVED
    ).all()
    
    appeal_types = [
        ('score', '评分异议'),
        ('award', '奖项异议'),
        ('process', '流程异议'),
        ('other', '其他')
    ]
    
    return render_template('student/appeal_form.html',
                         my_registrations=my_registrations,
                         appeal_types=appeal_types)

@student.route('/appeal/<int:appeal_id>')
@login_required
@student_required
def appeal_detail(appeal_id):
    appeal = Appeal.query.get_or_404(appeal_id)
    
    if appeal.user_id != current_user.id:
        abort(403)
    
    return render_template('student/appeal_detail.html',
                         appeal=appeal)
