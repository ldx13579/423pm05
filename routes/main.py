from flask import Blueprint, render_template, redirect, url_for, request
from flask_login import login_required, current_user
from models import Competition
from datetime import datetime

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
