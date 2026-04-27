from flask import Blueprint, render_template, redirect, url_for, request, flash, abort
from flask_login import login_required, current_user
from extensions import db
from models import Competition, Registration, SubjectCategory, AwardSetting
from datetime import datetime

competition = Blueprint('competition', __name__)

@competition.route('/list')
def list_competitions():
    page = request.args.get('page', 1, type=int)
    category_filter = request.args.get('category', None, type=int)
    status_filter = request.args.get('status', None)
    
    query = Competition.query
    
    if category_filter:
        category = SubjectCategory.query.get(category_filter)
        if category:
            if category.children:
                child_ids = [c.id for c in category.children] + [category.id]
                query = query.filter(Competition.subject_category_id.in_(child_ids))
            else:
                query = query.filter_by(subject_category_id=category_filter)
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    query = query.order_by(Competition.created_at.desc())
    pagination = query.paginate(page=page, per_page=12, error_out=False)
    
    categories = SubjectCategory.query.filter_by(parent_id=None).all()
    
    return render_template('competition/list.html',
                         competitions=pagination.items,
                         pagination=pagination,
                         categories=categories,
                         category_filter=category_filter,
                         status_filter=status_filter)

@competition.route('/<int:competition_id>')
def detail(competition_id):
    competition = Competition.query.get_or_404(competition_id)
    
    category = competition.category
    rules = competition.rules.order_by(CompetitionRule.sort_order).all()
    awards = competition.awards.order_by(AwardSetting.sort_order).all()
    
    is_registered = False
    my_registration = None
    
    if current_user.is_authenticated:
        my_registration = Registration.query.filter_by(
            user_id=current_user.id,
            competition_id=competition_id
        ).first()
        is_registered = my_registration is not None
    
    return render_template('competition/detail.html',
                         competition=competition,
                         category=category,
                         rules=rules,
                         awards=awards,
                         is_registered=is_registered,
                         my_registration=my_registration)

@competition.route('/<int:competition_id>/rules')
def rules(competition_id):
    competition = Competition.query.get_or_404(competition_id)
    rules = competition.rules.order_by(CompetitionRule.sort_order).all()
    
    return render_template('competition/rules.html',
                         competition=competition,
                         rules=rules)

@competition.route('/<int:competition_id>/awards')
def awards(competition_id):
    competition = Competition.query.get_or_404(competition_id)
    awards = competition.awards.order_by(AwardSetting.sort_order).all()
    
    return render_template('competition/awards.html',
                         competition=competition,
                         awards=awards)

@competition.route('/<int:competition_id>/winners')
def winners(competition_id):
    competition = Competition.query.get_or_404(competition_id)
    
    if competition.status != Competition.STATUS_COMPLETED:
        flash('该竞赛尚未完成，获奖名单暂未公示', 'info')
        return redirect(url_for('competition.detail', competition_id=competition_id))
    
    winners = Registration.query.filter_by(
        competition_id=competition_id,
        status=Registration.STATUS_APPROVED
    ).filter(
        Registration.award_id.isnot(None)
    ).order_by(Registration.final_rank).all()
    
    award_groups = {}
    for winner in winners:
        if winner.award:
            award_name = winner.award.award_name
            if award_name not in award_groups:
                award_groups[award_name] = []
            award_groups[award_name].append(winner)
    
    return render_template('competition/winners.html',
                         competition=competition,
                         winners=winners,
                         award_groups=award_groups)
