from functools import wraps
from flask import Blueprint, render_template, redirect, url_for, request, flash, abort, send_from_directory, jsonify
from flask_login import login_required, current_user
from extensions import db
from models import (Competition, Registration, Submission, MentorAssignment, 
                    Appeal, AwardSetting, User)
from datetime import datetime
import os
from config import Config

mentor = Blueprint('mentor', __name__)

def mentor_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_mentor():
            abort(403)
        return f(*args, **kwargs)
    return decorated_function

@mentor.route('/dashboard')
@login_required
@mentor_required
def dashboard():
    assignments = MentorAssignment.query.filter_by(
        mentor_id=current_user.id,
        is_active=True
    ).all()
    
    competition_ids = [a.competition_id for a in assignments]
    
    my_teams = Registration.query.filter(
        Registration.mentor_id == current_user.id
    ).order_by(Registration.created_at.desc()).all()
    
    active_competitions = Competition.query.filter(
        Competition.id.in_(competition_ids),
        Competition.status.in_([
            Competition.STATUS_REGISTRATION_OPEN,
            Competition.STATUS_SUBMISSION_OPEN,
            Competition.STATUS_JUDGING
        ])
    ).all()
    
    total_teams = len(my_teams)
    submitted_count = sum(1 for t in my_teams if t.submissions.filter_by(status=Submission.STATUS_SUBMITTED).first())
    
    return render_template('mentor/dashboard.html',
                         assignments=assignments,
                         my_teams=my_teams,
                         active_competitions=active_competitions,
                         total_teams=total_teams,
                         submitted_count=submitted_count)

@mentor.route('/competitions')
@login_required
@mentor_required
def competitions():
    assignments = MentorAssignment.query.filter_by(
        mentor_id=current_user.id,
        is_active=True
    ).all()
    
    return render_template('mentor/competitions.html',
                         assignments=assignments)

@mentor.route('/teams')
@login_required
@mentor_required
def teams():
    page = request.args.get('page', 1, type=int)
    competition_id = request.args.get('competition_id', None, type=int)
    status_filter = request.args.get('status', None)
    
    query = Registration.query.filter_by(mentor_id=current_user.id)
    
    if competition_id:
        query = query.filter_by(competition_id=competition_id)
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    query = query.order_by(Registration.created_at.desc())
    pagination = query.paginate(page=page, per_page=20, error_out=False)
    
    assignments = MentorAssignment.query.filter_by(
        mentor_id=current_user.id,
        is_active=True
    ).all()
    competitions = [a.competition for a in assignments]
    
    return render_template('mentor/teams.html',
                         teams=pagination.items,
                         pagination=pagination,
                         competitions=competitions,
                         competition_id=competition_id,
                         status_filter=status_filter)

@mentor.route('/team/<int:registration_id>')
@login_required
@mentor_required
def team_detail(registration_id):
    registration = Registration.query.get_or_404(registration_id)
    
    if registration.mentor_id != current_user.id:
        abort(403)
    
    submissions = registration.submissions.order_by(
        Submission.version.desc()
    ).all()
    
    return render_template('mentor/team_detail.html',
                         registration=registration,
                         submissions=submissions)

@mentor.route('/submission/<int:submission_id>/download')
@login_required
@mentor_required
def download_submission(submission_id):
    submission = Submission.query.get_or_404(submission_id)
    
    if submission.registration.mentor_id != current_user.id:
        abort(403)
    
    if not submission.file_path or not os.path.exists(submission.file_path):
        abort(404)
    
    directory = os.path.dirname(submission.file_path)
    filename = os.path.basename(submission.file_path)
    
    return send_from_directory(directory, filename, as_attachment=True)

@mentor.route('/appeals')
@login_required
@mentor_required
def appeals():
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', None)
    
    my_team_ids = [r.id for r in Registration.query.filter_by(
        mentor_id=current_user.id
    ).all()]
    
    query = Appeal.query.filter(Appeal.registration_id.in_(my_team_ids))
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    query = query.order_by(Appeal.created_at.desc())
    pagination = query.paginate(page=page, per_page=20, error_out=False)
    
    return render_template('mentor/appeals.html',
                         appeals=pagination.items,
                         pagination=pagination,
                         status_filter=status_filter)

@mentor.route('/appeal/create', methods=['GET', 'POST'])
@login_required
@mentor_required
def create_appeal():
    if request.method == 'POST':
        competition_id = request.form.get('competition_id', type=int)
        registration_id = request.form.get('registration_id', type=int)
        appeal_type = request.form.get('appeal_type')
        subject = request.form.get('subject')
        content = request.form.get('content')
        
        registration = Registration.query.get_or_404(registration_id)
        
        if registration.mentor_id != current_user.id:
            abort(403)
        
        evidence_path = None
        evidence_filename = None
        
        if 'evidence' in request.files:
            file = request.files['evidence']
            if file and file.filename:
                from werkzeug.utils import secure_filename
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
        return redirect(url_for('mentor.appeals'))
    
    my_teams = Registration.query.filter_by(
        mentor_id=current_user.id,
        status=Registration.STATUS_APPROVED
    ).all()
    
    appeal_types = [
        ('score', '评分异议'),
        ('award', '奖项异议'),
        ('process', '流程异议'),
        ('other', '其他')
    ]
    
    return render_template('mentor/appeal_form.html',
                         my_teams=my_teams,
                         appeal_types=appeal_types)

@mentor.route('/appeal/<int:appeal_id>')
@login_required
@mentor_required
def appeal_detail(appeal_id):
    appeal = Appeal.query.get_or_404(appeal_id)
    
    if appeal.registration.mentor_id != current_user.id:
        abort(403)
    
    return render_template('mentor/appeal_detail.html',
                         appeal=appeal)
