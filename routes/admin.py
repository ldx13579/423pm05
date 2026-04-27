from functools import wraps
from flask import Blueprint, render_template, redirect, url_for, request, flash, abort
from flask_login import login_required, current_user
from extensions import db
from models import (Competition, SubjectCategory, AwardSetting, CompetitionRule, 
                    User, Registration, JudgeAssignment, Certificate, Score,
                    MentorAssignment, Appeal, PlagiarismReport, CompetitionTemplate,
                    Submission)
from datetime import datetime
from utils import generate_registration_number, update_competition_status
from flask import send_from_directory, jsonify
from werkzeug.utils import secure_filename
import os
import zipfile
import io
from config import Config

admin = Blueprint('admin', __name__)

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin():
            abort(403)
        return f(*args, **kwargs)
    return decorated_function

@admin.route('/dashboard')
@login_required
@admin_required
def dashboard():
    total_competitions = Competition.query.count()
    active_competitions = Competition.query.filter(
        Competition.status.in_([
            Competition.STATUS_REGISTRATION_OPEN,
            Competition.STATUS_SUBMISSION_OPEN,
            Competition.STATUS_JUDGING
        ])
    ).count()
    total_users = User.query.count()
    total_registrations = Registration.query.count()
    
    recent_competitions = Competition.query.order_by(
        Competition.created_at.desc()
    ).limit(5).all()
    
    recent_registrations = Registration.query.order_by(
        Registration.created_at.desc()
    ).limit(10).all()
    
    return render_template('admin/dashboard.html',
                         total_competitions=total_competitions,
                         active_competitions=active_competitions,
                         total_users=total_users,
                         total_registrations=total_registrations,
                         recent_competitions=recent_competitions,
                         recent_registrations=recent_registrations)

@admin.route('/competitions')
@login_required
@admin_required
def competitions():
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', None)
    
    query = Competition.query
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    query = query.order_by(Competition.created_at.desc())
    pagination = query.paginate(page=page, per_page=10, error_out=False)
    
    return render_template('admin/competitions.html',
                         competitions=pagination.items,
                         pagination=pagination,
                         status_filter=status_filter)

@admin.route('/competition/create', methods=['GET', 'POST'])
@login_required
@admin_required
def create_competition():
    categories = SubjectCategory.query.filter_by(parent_id=None).all()
    
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        subject_category_id = request.form.get('subject_category_id', type=int)
        
        registration_start = datetime.strptime(
            request.form.get('registration_start'), '%Y-%m-%dT%H:%M'
        )
        registration_end = datetime.strptime(
            request.form.get('registration_end'), '%Y-%m-%dT%H:%M'
        )
        submission_start = datetime.strptime(
            request.form.get('submission_start'), '%Y-%m-%dT%H:%M'
        )
        submission_end = datetime.strptime(
            request.form.get('submission_end'), '%Y-%m-%dT%H:%M'
        )
        
        allow_team = request.form.get('allow_team') == 'on'
        max_team_size = request.form.get('max_team_size', 1, type=int)
        max_submissions = request.form.get('max_submissions', 1, type=int)
        
        submission_requirements = request.form.get('submission_requirements')
        allowed_file_types = request.form.get('allowed_file_types')
        
        enable_anonymization = request.form.get('enable_anonymization') == 'on'
        enable_appeal = request.form.get('enable_appeal') == 'on'
        appeal_deadline_days = request.form.get('appeal_deadline_days', 3, type=int)
        
        competition = Competition(
            title=title,
            description=description,
            subject_category_id=subject_category_id,
            registration_start=registration_start,
            registration_end=registration_end,
            submission_start=submission_start,
            submission_end=submission_end,
            allow_team=allow_team,
            max_team_size=max_team_size,
            max_submissions=max_submissions,
            submission_requirements=submission_requirements,
            allowed_file_types=allowed_file_types,
            enable_anonymization=enable_anonymization,
            enable_appeal=enable_appeal,
            created_by=current_user.id
        )
        
        if enable_appeal:
            from datetime import timedelta
            competition.appeal_deadline = submission_end + timedelta(days=appeal_deadline_days)
        
        db.session.add(competition)
        db.session.commit()
        
        flash('竞赛创建成功！', 'success')
        return redirect(url_for('admin.edit_competition', competition_id=competition.id))
    
    return render_template('admin/competition_form.html',
                         competition=None,
                         categories=categories)

@admin.route('/competition/<int:competition_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_competition(competition_id):
    competition = Competition.query.get_or_404(competition_id)
    categories = SubjectCategory.query.filter_by(parent_id=None).all()
    
    if request.method == 'POST':
        competition.title = request.form.get('title', competition.title)
        competition.description = request.form.get('description', competition.description)
        competition.subject_category_id = request.form.get('subject_category_id', type=int)
        
        try:
            competition.registration_start = datetime.strptime(
                request.form.get('registration_start'), '%Y-%m-%dT%H:%M'
            )
            competition.registration_end = datetime.strptime(
                request.form.get('registration_end'), '%Y-%m-%dT%H:%M'
            )
            competition.submission_start = datetime.strptime(
                request.form.get('submission_start'), '%Y-%m-%dT%H:%M'
            )
            competition.submission_end = datetime.strptime(
                request.form.get('submission_end'), '%Y-%m-%dT%H:%M'
            )
        except ValueError:
            flash('日期格式错误', 'danger')
            return redirect(url_for('admin.edit_competition', competition_id=competition_id))
        
        competition.allow_team = request.form.get('allow_team') == 'on'
        competition.max_team_size = request.form.get('max_team_size', 1, type=int)
        competition.max_submissions = request.form.get('max_submissions', 1, type=int)
        
        competition.submission_requirements = request.form.get('submission_requirements')
        competition.allowed_file_types = request.form.get('allowed_file_types')
        
        competition.enable_anonymization = request.form.get('enable_anonymization') == 'on'
        competition.enable_appeal = request.form.get('enable_appeal') == 'on'
        
        if competition.enable_appeal:
            from datetime import timedelta
            appeal_deadline_days = request.form.get('appeal_deadline_days', 3, type=int)
            competition.appeal_deadline = competition.submission_end + timedelta(days=appeal_deadline_days)
        else:
            competition.appeal_deadline = None
        
        db.session.commit()
        flash('竞赛信息更新成功！', 'success')
        return redirect(url_for('admin.edit_competition', competition_id=competition_id))
    
    return render_template('admin/competition_form.html',
                         competition=competition,
                         categories=categories)

@admin.route('/competition/<int:competition_id>/awards', methods=['GET', 'POST'])
@login_required
@admin_required
def manage_awards(competition_id):
    competition = Competition.query.get_or_404(competition_id)
    
    if request.method == 'POST':
        award_level = request.form.get('award_level')
        award_name = request.form.get('award_name')
        count = request.form.get('count', type=int)
        min_score = request.form.get('min_score', type=float, default=None)
        sort_order = request.form.get('sort_order', 0, type=int)
        
        award = AwardSetting(
            competition_id=competition_id,
            award_level=award_level,
            award_name=award_name,
            count=count,
            min_score=min_score,
            sort_order=sort_order
        )
        
        db.session.add(award)
        db.session.commit()
        flash('奖项添加成功！', 'success')
        return redirect(url_for('admin.manage_awards', competition_id=competition_id))
    
    awards = AwardSetting.query.filter_by(
        competition_id=competition_id
    ).order_by(AwardSetting.sort_order).all()
    
    return render_template('admin/awards.html',
                         competition=competition,
                         awards=awards)

@admin.route('/award/<int:award_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_award(award_id):
    award = AwardSetting.query.get_or_404(award_id)
    competition_id = award.competition_id
    
    db.session.delete(award)
    db.session.commit()
    
    flash('奖项已删除', 'success')
    return redirect(url_for('admin.manage_awards', competition_id=competition_id))

@admin.route('/competition/<int:competition_id>/rules', methods=['GET', 'POST'])
@login_required
@admin_required
def manage_rules(competition_id):
    competition = Competition.query.get_or_404(competition_id)
    
    if request.method == 'POST':
        rule_type = request.form.get('rule_type')
        content = request.form.get('content')
        sort_order = request.form.get('sort_order', 0, type=int)
        
        rule = CompetitionRule(
            competition_id=competition_id,
            rule_type=rule_type,
            content=content,
            sort_order=sort_order
        )
        
        db.session.add(rule)
        db.session.commit()
        flash('规则添加成功！', 'success')
        return redirect(url_for('admin.manage_rules', competition_id=competition_id))
    
    rules = CompetitionRule.query.filter_by(
        competition_id=competition_id
    ).order_by(CompetitionRule.sort_order).all()
    
    return render_template('admin/rules.html',
                         competition=competition,
                         rules=rules)

@admin.route('/rule/<int:rule_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_rule(rule_id):
    rule = CompetitionRule.query.get_or_404(rule_id)
    competition_id = rule.competition_id
    
    db.session.delete(rule)
    db.session.commit()
    
    flash('规则已删除', 'success')
    return redirect(url_for('admin.manage_rules', competition_id=competition_id))

@admin.route('/competition/<int:competition_id>/status/<action>', methods=['POST'])
@login_required
@admin_required
def change_competition_status(competition_id, action):
    competition = Competition.query.get_or_404(competition_id)
    
    status_map = {
        'open_registration': Competition.STATUS_REGISTRATION_OPEN,
        'close_registration': Competition.STATUS_REGISTRATION_CLOSED,
        'open_submission': Competition.STATUS_SUBMISSION_OPEN,
        'close_submission': Competition.STATUS_SUBMISSION_CLOSED,
        'start_judging': Competition.STATUS_JUDGING,
        'complete': Competition.STATUS_COMPLETED,
        'cancel': Competition.STATUS_CANCELLED
    }
    
    if action in status_map:
        competition.status = status_map[action]
        db.session.commit()
        flash(f'竞赛状态已更新为: {competition.get_status_display()}', 'success')
    else:
        flash('无效的操作', 'danger')
    
    return redirect(url_for('admin.edit_competition', competition_id=competition_id))

@admin.route('/registrations')
@login_required
@admin_required
def registrations():
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', None)
    competition_id = request.args.get('competition_id', None, type=int)
    
    query = Registration.query
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    if competition_id:
        query = query.filter_by(competition_id=competition_id)
    
    query = query.order_by(Registration.created_at.desc())
    pagination = query.paginate(page=page, per_page=20, error_out=False)
    
    competitions = Competition.query.all()
    
    return render_template('admin/registrations.html',
                         registrations=pagination.items,
                         pagination=pagination,
                         status_filter=status_filter,
                         competition_id=competition_id,
                         competitions=competitions)

@admin.route('/registration/<int:registration_id>/review', methods=['POST'])
@login_required
@admin_required
def review_registration(registration_id):
    registration = Registration.query.get_or_404(registration_id)
    action = request.form.get('action')
    rejection_reason = request.form.get('rejection_reason')
    
    if action == 'approve':
        registration.status = Registration.STATUS_APPROVED
        registration.registration_number = generate_registration_number(registration.competition_id)
        flash('报名审核通过！参赛编号已分配', 'success')
    elif action == 'reject':
        registration.status = Registration.STATUS_REJECTED
        registration.rejection_reason = rejection_reason
        flash('报名已拒绝', 'warning')
    else:
        flash('无效的操作', 'danger')
    
    db.session.commit()
    return redirect(url_for('admin.registrations'))

@admin.route('/judges')
@login_required
@admin_required
def judges():
    page = request.args.get('page', 1, type=int)
    
    judges = User.query.filter_by(role='judge').order_by(
        User.created_at.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    
    return render_template('admin/judges.html',
                         judges=judges)

@admin.route('/judge/create', methods=['GET', 'POST'])
@login_required
@admin_required
def create_judge():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        real_name = request.form.get('real_name')
        phone = request.form.get('phone')
        organization = request.form.get('organization')
        
        if User.query.filter_by(username=username).first():
            flash('用户名已存在', 'danger')
            return redirect(url_for('admin.create_judge'))
        
        if User.query.filter_by(email=email).first():
            flash('邮箱已被注册', 'danger')
            return redirect(url_for('admin.create_judge'))
        
        judge = User(
            username=username,
            email=email,
            real_name=real_name,
            phone=phone,
            organization=organization,
            role='judge'
        )
        judge.set_password(password)
        
        db.session.add(judge)
        db.session.commit()
        
        flash('评委账号创建成功！', 'success')
        return redirect(url_for('admin.judges'))
    
    return render_template('admin/judge_form.html', judge=None)

@admin.route('/competition/<int:competition_id>/judge-assignments', methods=['GET', 'POST'])
@login_required
@admin_required
def judge_assignments(competition_id):
    competition = Competition.query.get_or_404(competition_id)
    
    if request.method == 'POST':
        judge_id = request.form.get('judge_id', type=int)
        assignment_type = request.form.get('assignment_type', 'general')
        subject_areas = request.form.get('subject_areas')
        
        if JudgeAssignment.query.filter_by(
            competition_id=competition_id, judge_id=judge_id
        ).first():
            flash('该评委已被分配到此竞赛', 'warning')
            return redirect(url_for('admin.judge_assignments', competition_id=competition_id))
        
        assignment = JudgeAssignment(
            competition_id=competition_id,
            judge_id=judge_id,
            assignment_type=assignment_type,
            subject_areas=subject_areas
        )
        
        db.session.add(assignment)
        db.session.commit()
        flash('评委分配成功！', 'success')
        return redirect(url_for('admin.judge_assignments', competition_id=competition_id))
    
    assignments = JudgeAssignment.query.filter_by(
        competition_id=competition_id
    ).all()
    
    assigned_judge_ids = [a.judge_id for a in assignments]
    available_judges = User.query.filter(
        User.role == 'judge',
        User.id.notin_(assigned_judge_ids)
    ).all()
    
    return render_template('admin/judge_assignments.html',
                         competition=competition,
                         assignments=assignments,
                         available_judges=available_judges)

@admin.route('/judge-assignment/<int:assignment_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_judge_assignment(assignment_id):
    assignment = JudgeAssignment.query.get_or_404(assignment_id)
    competition_id = assignment.competition_id
    
    db.session.delete(assignment)
    db.session.commit()
    
    flash('评委分配已取消', 'success')
    return redirect(url_for('admin.judge_assignments', competition_id=competition_id))

@admin.route('/categories')
@login_required
@admin_required
def categories():
    categories = SubjectCategory.query.filter_by(parent_id=None).all()
    
    return render_template('admin/categories.html',
                         categories=categories)

@admin.route('/category/create', methods=['GET', 'POST'])
@login_required
@admin_required
def create_category():
    if request.method == 'POST':
        name = request.form.get('name')
        code = request.form.get('code')
        description = request.form.get('description')
        parent_id = request.form.get('parent_id', type=int)
        
        if SubjectCategory.query.filter_by(code=code).first():
            flash('分类代码已存在', 'danger')
            return redirect(url_for('admin.create_category'))
        
        category = SubjectCategory(
            name=name,
            code=code,
            description=description,
            parent_id=parent_id
        )
        
        db.session.add(category)
        db.session.commit()
        
        flash('学科分类创建成功！', 'success')
        return redirect(url_for('admin.categories'))
    
    parent_categories = SubjectCategory.query.filter_by(parent_id=None).all()
    
    return render_template('admin/category_form.html',
                         category=None,
                         parent_categories=parent_categories)

@admin.route('/users')
@login_required
@admin_required
def users():
    page = request.args.get('page', 1, type=int)
    role_filter = request.args.get('role', None)
    
    query = User.query
    
    if role_filter:
        query = query.filter_by(role=role_filter)
    
    query = query.order_by(User.created_at.desc())
    pagination = query.paginate(page=page, per_page=20, error_out=False)
    
    return render_template('admin/users.html',
                         users=pagination.items,
                         pagination=pagination,
                         role_filter=role_filter)

@admin.route('/user/<int:user_id>/toggle-status', methods=['POST'])
@login_required
@admin_required
def toggle_user_status(user_id):
    user = User.query.get_or_404(user_id)
    
    if user.id == current_user.id:
        flash('不能禁用自己的账户', 'danger')
        return redirect(url_for('admin.users'))
    
    user.is_active = not user.is_active
    db.session.commit()
    
    status = '已启用' if user.is_active else '已禁用'
    flash(f'用户状态已{status}', 'success')
    return redirect(url_for('admin.users'))

@admin.route('/competition/<int:competition_id>/results')
@login_required
@admin_required
def competition_results(competition_id):
    competition = Competition.query.get_or_404(competition_id)
    
    approved_registrations = Registration.query.filter_by(
        competition_id=competition_id,
        status=Registration.STATUS_APPROVED
    ).all()
    
    results = []
    for reg in approved_registrations:
        submission = reg.submissions.filter_by(
            status=Submission.STATUS_SUBMITTED
        ).order_by(Submission.version.desc()).first()
        
        if submission:
            scores = submission.scores.all()
            total_weighted = sum(s.weighted_score or s.total_score for s in scores)
            avg_score = total_weighted / len(scores) if scores else 0
            
            results.append({
                'registration': reg,
                'submission': submission,
                'scores': scores,
                'avg_score': avg_score
            })
    
    results.sort(key=lambda x: x['avg_score'], reverse=True)
    
    for rank, result in enumerate(results, 1):
        result['rank'] = rank
        result['registration'].final_rank = rank
        result['registration'].final_score = result['avg_score']
    
    db.session.commit()
    
    return render_template('admin/results.html',
                         competition=competition,
                         results=results)

@admin.route('/competition/<int:competition_id>/generate-certificates', methods=['POST'])
@login_required
@admin_required
def generate_certificates(competition_id):
    from utils.certificate import generate_certificate_pdf
    
    competition = Competition.query.get_or_404(competition_id)
    
    if competition.status != Competition.STATUS_COMPLETED:
        flash('竞赛尚未完成，无法生成证书', 'danger')
        return redirect(url_for('admin.competition_results', competition_id=competition_id))
    
    registrations = Registration.query.filter_by(
        competition_id=competition_id,
        status=Registration.STATUS_APPROVED
    ).filter(Registration.award_id.isnot(None)).all()
    
    generated_count = 0
    for reg in registrations:
        if not reg.certificates.first():
            cert = generate_certificate_pdf(reg)
            if cert:
                db.session.add(cert)
                generated_count += 1
    
    db.session.commit()
    flash(f'已生成 {generated_count} 份证书', 'success')
    
    return redirect(url_for('admin.competition_results', competition_id=competition_id))

@admin.route('/mentors')
@login_required
@admin_required
def mentors():
    page = request.args.get('page', 1, type=int)
    
    mentors = User.query.filter_by(role='mentor').order_by(
        User.created_at.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    
    return render_template('admin/mentors.html',
                         mentors=mentors)

@admin.route('/mentor/create', methods=['GET', 'POST'])
@login_required
@admin_required
def create_mentor():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        phone = request.form.get('phone')
        real_name = request.form.get('real_name')
        school = request.form.get('school')
        department = request.form.get('department')
        
        if User.query.filter_by(username=username).first():
            flash('用户名已存在', 'danger')
            return redirect(request.url)
        
        if email and User.query.filter_by(email=email).first():
            flash('邮箱已被注册', 'danger')
            return redirect(request.url)
        
        if phone and User.query.filter_by(phone=phone).first():
            flash('手机号已被注册', 'danger')
            return redirect(request.url)
        
        mentor = User(
            username=username,
            email=email,
            phone=phone,
            real_name=real_name,
            school=school,
            department=department,
            role='mentor',
            is_active=True
        )
        mentor.set_password('123456')
        
        db.session.add(mentor)
        db.session.commit()
        
        flash('指导老师创建成功，默认密码：123456', 'success')
        return redirect(url_for('admin.mentors'))
    
    return render_template('admin/mentor_form.html')

@admin.route('/mentor/<int:user_id>/assign', methods=['GET', 'POST'])
@login_required
@admin_required
def assign_mentor(user_id):
    mentor = User.query.get_or_404(user_id)
    
    if mentor.role != 'mentor':
        abort(400)
    
    if request.method == 'POST':
        competition_ids = request.form.getlist('competition_ids')
        
        for competition_id in competition_ids:
            competition_id = int(competition_id)
            existing = MentorAssignment.query.filter_by(
                mentor_id=mentor.id,
                competition_id=competition_id
            ).first()
            
            if not existing:
                assignment = MentorAssignment(
                    mentor_id=mentor.id,
                    competition_id=competition_id
                )
                db.session.add(assignment)
        
        db.session.commit()
        flash('指导老师分配成功', 'success')
        return redirect(url_for('admin.mentors'))
    
    competitions = Competition.query.filter(
        Competition.status.notin_([
            Competition.STATUS_DRAFT,
            Competition.STATUS_COMPLETED
        ])
    ).order_by(Competition.created_at.desc()).all()
    
    assigned_comp_ids = [a.competition_id for a in mentor.mentor_assignments.filter_by(is_active=True).all()]
    
    return render_template('admin/assign_mentor.html',
                         mentor=mentor,
                         competitions=competitions,
                         assigned_comp_ids=assigned_comp_ids)

@admin.route('/appeals')
@login_required
@admin_required
def appeals():
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', None)
    
    query = Appeal.query
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    query = query.order_by(Appeal.created_at.desc())
    pagination = query.paginate(page=page, per_page=20, error_out=False)
    
    return render_template('admin/appeals.html',
                         appeals=pagination.items,
                         pagination=pagination,
                         status_filter=status_filter)

@admin.route('/appeal/<int:appeal_id>')
@login_required
@admin_required
def appeal_detail(appeal_id):
    appeal = Appeal.query.get_or_404(appeal_id)
    return render_template('admin/appeal_detail.html',
                         appeal=appeal)

@admin.route('/appeal/<int:appeal_id>/process', methods=['POST'])
@login_required
@admin_required
def process_appeal(appeal_id):
    appeal = Appeal.query.get_or_404(appeal_id)
    
    action = request.form.get('action')
    admin_note = request.form.get('admin_note')
    
    if action == 'review':
        appeal.status = Appeal.STATUS_UNDER_REVIEW
        appeal.admin_id = current_user.id
        flash('申诉已标记为审核中', 'info')
    elif action == 'resolve':
        appeal.status = Appeal.STATUS_RESOLVED
        appeal.admin_id = current_user.id
        appeal.admin_note = admin_note
        appeal.resolved_at = datetime.utcnow()
        flash('申诉已解决', 'success')
    elif action == 'dismiss':
        appeal.status = Appeal.STATUS_DISMISSED
        appeal.admin_id = current_user.id
        appeal.admin_note = admin_note
        appeal.resolved_at = datetime.utcnow()
        flash('申诉已驳回', 'warning')
    
    db.session.commit()
    return redirect(url_for('admin.appeal_detail', appeal_id=appeal_id))

@admin.route('/plagiarism-reports')
@login_required
@admin_required
def plagiarism_reports():
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', None)
    
    query = PlagiarismReport.query
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    query = query.order_by(PlagiarismReport.created_at.desc())
    pagination = query.paginate(page=page, per_page=20, error_out=False)
    
    return render_template('admin/plagiarism_reports.html',
                         reports=pagination.items,
                         pagination=pagination,
                         status_filter=status_filter)

@admin.route('/plagiarism-report/<int:report_id>')
@login_required
@admin_required
def plagiarism_report_detail(report_id):
    report = PlagiarismReport.query.get_or_404(report_id)
    return render_template('admin/plagiarism_report_detail.html',
                         report=report)

@admin.route('/plagiarism-report/<int:report_id>/process', methods=['POST'])
@login_required
@admin_required
def process_plagiarism_report(report_id):
    report = PlagiarismReport.query.get_or_404(report_id)
    
    action = request.form.get('action')
    admin_note = request.form.get('admin_note')
    
    if action == 'investigate':
        report.status = PlagiarismReport.STATUS_UNDER_INVESTIGATION
        report.admin_id = current_user.id
        flash('举报已标记为调查中', 'info')
    elif action == 'confirm':
        report.status = PlagiarismReport.STATUS_CONFIRMED
        report.admin_id = current_user.id
        report.admin_note = admin_note
        report.resolved_at = datetime.utcnow()
        
        if report.registration:
            report.registration.award_id = None
            report.registration.disqualified = True
            db.session.add(report.registration)
        
        flash('举报已确认，获奖资格已取消', 'success')
    elif action == 'unfound':
        report.status = PlagiarismReport.STATUS_UNFOUNDED
        report.admin_id = current_user.id
        report.admin_note = admin_note
        report.resolved_at = datetime.utcnow()
        flash('举报经查证不属实', 'warning')
    
    db.session.commit()
    return redirect(url_for('admin.plagiarism_report_detail', report_id=report_id))

@admin.route('/competition/<int:competition_id>/publicity', methods=['GET', 'POST'])
@login_required
@admin_required
def manage_publicity(competition_id):
    competition = Competition.query.get_or_404(competition_id)
    
    if request.method == 'POST':
        action = request.form.get('action')
        
        if action == 'start':
            publicity_days = request.form.get('publicity_days', 7, type=int)
            competition.enable_publicity = True
            competition.publicity_start = datetime.utcnow()
            from datetime import timedelta
            competition.publicity_end = datetime.utcnow() + timedelta(days=publicity_days)
            flash(f'公示期已启动，持续 {publicity_days} 天', 'success')
        elif action == 'end':
            competition.enable_publicity = False
            flash('公示期已结束', 'success')
        
        db.session.commit()
        return redirect(url_for('admin.competition_results', competition_id=competition_id))
    
    return redirect(url_for('admin.competition_results', competition_id=competition_id))

@admin.route('/templates')
@login_required
@admin_required
def templates():
    page = request.args.get('page', 1, type=int)
    competition_id = request.args.get('competition_id', None, type=int)
    
    query = CompetitionTemplate.query
    
    if competition_id:
        query = query.filter_by(competition_id=competition_id)
    
    query = query.order_by(CompetitionTemplate.created_at.desc())
    pagination = query.paginate(page=page, per_page=20, error_out=False)
    
    competitions = Competition.query.order_by(
        Competition.created_at.desc()
    ).limit(50).all()
    
    return render_template('admin/templates.html',
                         templates=pagination.items,
                         pagination=pagination,
                         competitions=competitions,
                         competition_id=competition_id)

@admin.route('/template/upload', methods=['GET', 'POST'])
@login_required
@admin_required
def upload_template():
    if request.method == 'POST':
        competition_id = request.form.get('competition_id', type=int)
        template_type = request.form.get('template_type')
        name = request.form.get('name')
        description = request.form.get('description')
        
        if 'file' not in request.files:
            flash('请选择要上传的文件', 'danger')
            return redirect(request.url)
        
        file = request.files['file']
        
        if file.filename == '':
            flash('请选择要上传的文件', 'danger')
            return redirect(request.url)
        
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        filename = f"template_{timestamp}_{filename}"
        
        template_dir = os.path.join(Config.UPLOAD_FOLDER, 'templates')
        os.makedirs(template_dir, exist_ok=True)
        file_path = os.path.join(template_dir, filename)
        file.save(file_path)
        
        template = CompetitionTemplate(
            competition_id=competition_id,
            template_type=template_type,
            name=name,
            description=description,
            file_path=file_path,
            file_name=file.filename,
            uploaded_by=current_user.id
        )
        
        db.session.add(template)
        db.session.commit()
        
        flash('模板上传成功', 'success')
        return redirect(url_for('admin.templates'))
    
    competitions = Competition.query.order_by(
        Competition.created_at.desc()
    ).limit(50).all()
    
    template_types = [
        ('registration_form', '报名表'),
        ('cover_page', '作品封面'),
        ('format_guide', '格式规范'),
        ('other', '其他')
    ]
    
    return render_template('admin/template_form.html',
                         competitions=competitions,
                         template_types=template_types)

@admin.route('/template/<int:template_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_template(template_id):
    template = CompetitionTemplate.query.get_or_404(template_id)
    
    if os.path.exists(template.file_path):
        os.remove(template.file_path)
    
    db.session.delete(template)
    db.session.commit()
    
    flash('模板已删除', 'success')
    return redirect(url_for('admin.templates'))
