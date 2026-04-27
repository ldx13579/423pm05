from flask import Blueprint, render_template, redirect, url_for, request, flash, send_from_directory, abort
from flask_login import login_required, current_user
from models import Competition, Registration, CompetitionTemplate, PlagiarismReport
from extensions import db
from datetime import datetime
from werkzeug.utils import secure_filename
import os
import zipfile
import io
from config import Config

main = Blueprint('main', __name__)

@main.route('/')
def index():
    active_competitions = Competition.query.filter(
        Competition.status.in_([
            Competition.STATUS_REGISTRATION_OPEN,
            Competition.STATUS_SUBMISSION_OPEN,
            Competition.STATUS_JUDGING
        ])
    ).order_by(Competition.created_at.desc()).limit(6).all()
    
    recent_competitions = Competition.query.filter(
        Competition.status == Competition.STATUS_COMPLETED
    ).order_by(Competition.updated_at.desc()).limit(6).all()
    
    return render_template('main/index.html', 
                         active_competitions=active_competitions,
                         recent_competitions=recent_competitions)

@main.route('/dashboard')
@login_required
def dashboard():
    if current_user.is_admin():
        return redirect(url_for('admin.dashboard'))
    elif current_user.is_judge():
        return redirect(url_for('judge.dashboard'))
    elif current_user.is_mentor():
        return redirect(url_for('mentor.dashboard'))
    else:
        return redirect(url_for('student.dashboard'))

@main.route('/competitions')
def competitions():
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', None)
    
    query = Competition.query
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    query = query.order_by(Competition.created_at.desc())
    pagination = query.paginate(page=page, per_page=12, error_out=False)
    
    return render_template('main/competitions.html',
                         competitions=pagination.items,
                         pagination=pagination,
                         status_filter=status_filter)

@main.route('/competition/<int:competition_id>')
def competition_detail(competition_id):
    competition = Competition.query.get_or_404(competition_id)
    
    return render_template('main/competition_detail.html',
                         competition=competition)

@main.route('/publicity')
def publicity_list():
    page = request.args.get('page', 1, type=int)
    
    public_competitions = Competition.query.filter(
        Competition.enable_publicity == True,
        Competition.publicity_start <= datetime.utcnow()
    ).order_by(Competition.publicity_start.desc())
    
    pagination = public_competitions.paginate(page=page, per_page=12, error_out=False)
    
    return render_template('main/publicity_list.html',
                         competitions=pagination.items,
                         pagination=pagination)

@main.route('/publicity/<int:competition_id>')
def publicity_detail(competition_id):
    competition = Competition.query.get_or_404(competition_id)
    
    if not competition.enable_publicity:
        abort(404)
    
    if not competition.publicity_start or competition.publicity_start > datetime.utcnow():
        abort(404)
    
    awarded_registrations = Registration.query.filter(
        Registration.competition_id == competition_id,
        Registration.award_id.isnot(None),
        Registration.disqualified != True
    ).order_by(Registration.final_rank).all()
    
    return render_template('main/publicity_detail.html',
                         competition=competition,
                         awarded_registrations=awarded_registrations)

@main.route('/publicity/<int:competition_id>/report', methods=['GET', 'POST'])
def report_plagiarism(competition_id):
    competition = Competition.query.get_or_404(competition_id)
    
    if not competition.enable_publicity:
        abort(404)
    
    if request.method == 'POST':
        registration_id = request.form.get('registration_id', type=int)
        reporter_name = request.form.get('reporter_name')
        reporter_contact = request.form.get('reporter_contact')
        description = request.form.get('description')
        
        evidence_path = None
        evidence_filename = None
        
        if 'evidence' in request.files:
            file = request.files['evidence']
            if file and file.filename:
                filename = secure_filename(file.filename)
                timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
                filename = f"report_{timestamp}_{filename}"
                report_dir = os.path.join(Config.UPLOAD_FOLDER, 'reports')
                os.makedirs(report_dir, exist_ok=True)
                evidence_path = os.path.join(report_dir, filename)
                file.save(evidence_path)
                evidence_filename = file.filename
        
        report = PlagiarismReport(
            competition_id=competition_id,
            registration_id=registration_id,
            reporter_name=reporter_name,
            reporter_contact=reporter_contact,
            description=description,
            evidence_path=evidence_path,
            evidence_filename=evidence_filename,
            status=PlagiarismReport.STATUS_PENDING
        )
        
        db.session.add(report)
        db.session.commit()
        
        flash('举报已提交，感谢您的监督', 'success')
        return redirect(url_for('main.publicity_detail', competition_id=competition_id))
    
    awarded_registrations = Registration.query.filter(
        Registration.competition_id == competition_id,
        Registration.award_id.isnot(None),
        Registration.disqualified != True
    ).order_by(Registration.final_rank).all()
    
    return render_template('main/report_plagiarism.html',
                         competition=competition,
                         awarded_registrations=awarded_registrations)

@main.route('/templates')
def template_downloads():
    page = request.args.get('page', 1, type=int)
    competition_id = request.args.get('competition_id', None, type=int)
    
    query = CompetitionTemplate.query.filter_by(is_active=True)
    
    if competition_id:
        query = query.filter(
            (CompetitionTemplate.competition_id == competition_id) |
            (CompetitionTemplate.competition_id.is_(None))
        )
    else:
        query = query.filter(
            (CompetitionTemplate.competition_id.is_(None))
        )
    
    query = query.order_by(CompetitionTemplate.created_at.desc())
    pagination = query.paginate(page=page, per_page=20, error_out=False)
    
    competitions = Competition.query.order_by(
        Competition.created_at.desc()
    ).limit(50).all()
    
    return render_template('main/templates.html',
                         templates=pagination.items,
                         pagination=pagination,
                         competitions=competitions,
                         competition_id=competition_id)

@main.route('/template/<int:template_id>/download')
def download_template(template_id):
    template = CompetitionTemplate.query.get_or_404(template_id)
    
    if not template.is_active:
        abort(404)
    
    if not template.file_path or not os.path.exists(template.file_path):
        abort(404)
    
    template.download_count += 1
    db.session.commit()
    
    directory = os.path.dirname(template.file_path)
    filename = os.path.basename(template.file_path)
    
    return send_from_directory(directory, filename, as_attachment=True)

@main.route('/templates/download-bundle')
def download_template_bundle():
    competition_id = request.args.get('competition_id', None, type=int)
    
    query = CompetitionTemplate.query.filter_by(is_active=True)
    
    if competition_id:
        query = query.filter(
            (CompetitionTemplate.competition_id == competition_id) |
            (CompetitionTemplate.competition_id.is_(None))
        )
    else:
        query = query.filter(CompetitionTemplate.competition_id.is_(None))
    
    templates = query.all()
    
    if not templates:
        flash('没有可下载的模板', 'warning')
        return redirect(url_for('main.template_downloads'))
    
    memory_file = io.BytesIO()
    
    with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zf:
        for template in templates:
            if template.file_path and os.path.exists(template.file_path):
                arcname = f"{template.template_type}/{template.file_name}"
                zf.write(template.file_path, arcname=arcname)
                
                template.download_count += 1
        
        readme_content = """=== 竞赛模板包 ===
        
包含的模板：
"""
        for template in templates:
            readme_content += f"- {template.name}: {template.file_name}\n"
            if template.description:
                readme_content += f"  说明: {template.description}\n"
        
        zf.writestr('README.txt', readme_content)
        
        db.session.commit()
    
    memory_file.seek(0)
    
    from flask import send_file
    timestamp = datetime.now().strftime('%Y%m%d')
    filename = f"competition_templates_{timestamp}.zip"
    
    return send_file(
        memory_file,
        mimetype='application/zip',
        as_attachment=True,
        download_name=filename
    )
