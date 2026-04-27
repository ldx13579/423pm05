from functools import wraps
from flask import Blueprint, render_template, redirect, url_for, request, flash, abort, send_from_directory, jsonify
from flask_login import login_required, current_user
from extensions import db
from models import (Competition, Registration, Submission, JudgeAssignment, 
                    Score, ScoreDetail, AwardSetting)
from datetime import datetime
import os
from utils.anonymization import get_anonymized_submission_info

judge = Blueprint('judge', __name__)

def judge_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'judge':
            abort(403)
        return f(*args, **kwargs)
    return decorated_function

@judge.route('/dashboard')
@login_required
@judge_required
def dashboard():
    assignments = JudgeAssignment.query.filter_by(
        judge_id=current_user.id,
        is_active=True
    ).all()
    
    competition_ids = [a.competition_id for a in assignments]
    
    pending_scores = Score.query.filter(
        Score.judge_id == current_user.id,
        Score.is_final == False
    ).count()
    
    completed_scores = Score.query.filter(
        Score.judge_id == current_user.id,
        Score.is_final == True
    ).count()
    
    competitions_in_judging = Competition.query.filter(
        Competition.id.in_(competition_ids),
        Competition.status == Competition.STATUS_JUDGING
    ).all()
    
    return render_template('judge/dashboard.html',
                         assignments=assignments,
                         pending_scores=pending_scores,
                         completed_scores=completed_scores,
                         competitions_in_judging=competitions_in_judging)

@judge.route('/competitions')
@login_required
@judge_required
def competitions():
    assignments = JudgeAssignment.query.filter_by(
        judge_id=current_user.id,
        is_active=True
    ).all()
    
    competition_ids = [a.competition_id for a in assignments]
    
    competitions = Competition.query.filter(
        Competition.id.in_(competition_ids)
    ).order_by(Competition.created_at.desc()).all()
    
    return render_template('judge/competitions.html',
                         competitions=competitions,
                         assignments={a.competition_id: a for a in assignments})

@judge.route('/competition/<int:competition_id>/submissions')
@login_required
@judge_required
def submissions(competition_id):
    assignment = JudgeAssignment.query.filter_by(
        competition_id=competition_id,
        judge_id=current_user.id,
        is_active=True
    ).first_or_404()
    
    competition = assignment.competition
    
    if competition.status != Competition.STATUS_JUDGING:
        flash('该竞赛尚未进入评审阶段', 'warning')
        return redirect(url_for('judge.competitions'))
    
    approved_registrations = Registration.query.filter_by(
        competition_id=competition_id,
        status=Registration.STATUS_APPROVED
    ).all()
    
    submissions_list = []
    for reg in approved_registrations:
        submission = reg.submissions.filter_by(
            status=Submission.STATUS_SUBMITTED
        ).order_by(Submission.version.desc()).first()
        
        if submission:
            existing_score = Score.query.filter_by(
                submission_id=submission.id,
                judge_id=current_user.id
            ).first()
            
            anonymized_info = get_anonymized_submission_info(submission)
            
            submissions_list.append({
                'submission': submission,
                'registration': reg,
                'score': existing_score,
                'is_completed': existing_score.is_final if existing_score else False,
                'anonymized': anonymized_info
            })
    
    return render_template('judge/submissions.html',
                         competition=competition,
                         submissions=submissions_list)

@judge.route('/submission/<int:submission_id>/review', methods=['GET', 'POST'])
@login_required
@judge_required
def review_submission(submission_id):
    submission = Submission.query.get_or_404(submission_id)
    
    assignment = JudgeAssignment.query.filter_by(
        competition_id=submission.competition_id,
        judge_id=current_user.id,
        is_active=True
    ).first()
    
    if not assignment:
        abort(403)
    
    competition = submission.competition
    registration = submission.registration
    
    existing_score = Score.query.filter_by(
        submission_id=submission.id,
        judge_id=current_user.id
    ).first()
    
    if request.method == 'POST':
        is_final = request.form.get('is_final') == 'on'
        total_score = request.form.get('total_score', type=float)
        comments = request.form.get('comments')
        
        criterion_names = request.form.getlist('criterion_name[]')
        criterion_weights = request.form.getlist('criterion_weight[]', type=float)
        criterion_max_scores = request.form.getlist('criterion_max_score[]', type=float)
        criterion_scores = request.form.getlist('criterion_score[]', type=float)
        criterion_comments = request.form.getlist('criterion_comment[]')
        
        if existing_score:
            if existing_score.is_final:
                flash('该评分已提交，无法修改', 'danger')
                return redirect(url_for('judge.review_submission', submission_id=submission_id))
            
            existing_score.total_score = total_score
            existing_score.comments = comments
            existing_score.is_final = is_final
            
            existing_score.details.delete()
        else:
            existing_score = Score(
                submission_id=submission.id,
                judge_id=current_user.id,
                assignment_id=assignment.id,
                total_score=total_score,
                comments=comments,
                is_blind=True,
                is_final=is_final
            )
            db.session.add(existing_score)
        
        weighted_total = 0
        total_weight = 0
        
        for i, (name, weight, max_score, score, comment) in enumerate(zip(
            criterion_names, criterion_weights, criterion_max_scores, 
            criterion_scores, criterion_comments
        )):
            if name and score is not None:
                detail = ScoreDetail(
                    score_entry=existing_score,
                    criterion_name=name,
                    criterion_weight=weight,
                    max_score=max_score,
                    score=score,
                    comments=comment
                )
                db.session.add(detail)
                
                weighted_total += score * weight
                total_weight += weight
        
        if total_weight > 0:
            existing_score.weighted_score = weighted_total / total_weight
        else:
            existing_score.weighted_score = total_score
        
        db.session.commit()
        
        if is_final:
            flash('评分已提交！', 'success')
        else:
            flash('评分已保存为草稿', 'info')
        
        return redirect(url_for('judge.submissions', competition_id=competition.id))
    
    score_details = []
    if existing_score:
        score_details = existing_score.details.order_by(ScoreDetail.id).all()
    
    anonymized_info = get_anonymized_submission_info(submission)
    
    return render_template('judge/review.html',
                         submission=submission,
                         competition=competition,
                         registration=registration,
                         score=existing_score,
                         score_details=score_details,
                         anonymized=anonymized_info)

@judge.route('/submission/<int:submission_id>/download')
@login_required
@judge_required
def download_submission(submission_id):
    submission = Submission.query.get_or_404(submission_id)
    
    assignment = JudgeAssignment.query.filter_by(
        competition_id=submission.competition_id,
        judge_id=current_user.id,
        is_active=True
    ).first()
    
    if not assignment:
        abort(403)
    
    if not submission.file_path or not os.path.exists(submission.file_path):
        abort(404)
    
    directory = os.path.dirname(submission.file_path)
    filename = os.path.basename(submission.file_path)
    
    return send_from_directory(directory, filename, as_attachment=True)

@judge.route('/my-scores')
@login_required
@judge_required
def my_scores():
    page = request.args.get('page', 1, type=int)
    competition_id = request.args.get('competition_id', None, type=int)
    
    query = Score.query.filter_by(judge_id=current_user.id)
    
    if competition_id:
        query = query.join(Submission).filter(
            Submission.competition_id == competition_id
        )
    
    query = query.order_by(Score.updated_at.desc())
    pagination = query.paginate(page=page, per_page=20, error_out=False)
    
    assignments = JudgeAssignment.query.filter_by(
        judge_id=current_user.id,
        is_active=True
    ).all()
    
    competitions = [a.competition for a in assignments]
    
    return render_template('judge/my_scores.html',
                         scores=pagination.items,
                         pagination=pagination,
                         competitions=competitions,
                         competition_id=competition_id)

@judge.route('/competition/<int:competition_id>/results')
@login_required
@judge_required
def competition_results(competition_id):
    assignment = JudgeAssignment.query.filter_by(
        competition_id=competition_id,
        judge_id=current_user.id,
        is_active=True
    ).first_or_404()
    
    competition = assignment.competition
    
    if competition.status not in [Competition.STATUS_JUDGING, Competition.STATUS_COMPLETED]:
        flash('该竞赛尚未完成评审', 'warning')
        return redirect(url_for('judge.competitions'))
    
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
            all_scores = submission.scores.all()
            my_score = submission.scores.filter_by(judge_id=current_user.id).first()
            
            total_weighted = sum(s.weighted_score or s.total_score for s in all_scores)
            avg_score = total_weighted / len(all_scores) if all_scores else 0
            
            results.append({
                'registration': reg,
                'submission': submission,
                'my_score': my_score,
                'all_scores': all_scores,
                'avg_score': avg_score
            })
    
    results.sort(key=lambda x: x['avg_score'], reverse=True)
    
    for rank, result in enumerate(results, 1):
        result['rank'] = rank
    
    return render_template('judge/results.html',
                         competition=competition,
                         results=results)
