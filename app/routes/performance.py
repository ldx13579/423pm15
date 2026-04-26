from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_required, current_user
from app.models import (
    PerformanceCycle, ScoringRule, PerformanceApplication, 
    PerformanceApplicationItem, PerformanceReview, PerformanceScore,
    PerformancePublicity, PerformancePublicityObjection, PerformanceReward,
    Achievement, User, Notification
)
from app import db
from datetime import datetime, date
from werkzeug.utils import secure_filename
import os
from config import Config

performance = Blueprint('performance', __name__)

def create_performance_notification(user_id, title, content, related_type=None, related_id=None):
    notification = Notification(
        user_id=user_id,
        notification_type=Config.NOTIFICATION_TYPE['PERFORMANCE_NOTIFICATION'],
        title=title,
        content=content if content and content.strip() else Notification.DEFAULT_CONTENT,
        related_type=related_type,
        related_id=related_id
    )
    db.session.add(notification)
    db.session.commit()
    return notification

def get_cycle_status_choices():
    return [
        ('draft', '草稿'),
        ('open', '申报中'),
        ('review', '审核中'),
        ('publicity', '公示中'),
        ('completed', '已完成'),
        ('archived', '已归档')
    ]

def get_rule_type_choices():
    return [
        ('paper', '论文'),
        ('patent', '专利'),
        ('award', '奖项'),
        ('project', '项目'),
        ('teaching', '教学'),
        ('service', '服务'),
        ('other', '其他')
    ]

def get_period_type_choices():
    return [
        ('annual', '年度'),
        ('semiannual', '半年度'),
        ('quarterly', '季度'),
        ('monthly', '月度')
    ]

@performance.route('/')
@login_required
def index():
    if current_user.is_admin() or current_user.is_secretary():
        cycles = PerformanceCycle.query.order_by(
            PerformanceCycle.year.desc(),
            PerformanceCycle.created_at.desc()
        ).all()
    else:
        cycles = PerformanceCycle.query.filter(
            PerformanceCycle.status.in_(['open', 'review', 'publicity', 'completed'])
        ).order_by(
            PerformanceCycle.year.desc()
        ).all()
    
    active_cycles = PerformanceCycle.query.filter(
        PerformanceCycle.status.in_(['open', 'review', 'publicity'])
    ).all()
    
    return render_template(
        'performance/index.html',
        cycles=cycles,
        active_cycles=active_cycles
    )

@performance.route('/cycle/create', methods=['GET', 'POST'])
@login_required
def create_cycle():
    if not current_user.is_admin() and not current_user.is_secretary():
        flash('您没有权限创建绩效周期', 'danger')
        return redirect(url_for('performance.index'))
    
    if request.method == 'POST':
        name = request.form.get('name')
        year = int(request.form.get('year', datetime.utcnow().year))
        period_type = request.form.get('period_type', 'annual')
        status = request.form.get('status', 'draft')
        description = request.form.get('description')
        
        start_date = request.form.get('start_date')
        end_date = request.form.get('end_date')
        application_start_date = request.form.get('application_start_date')
        application_end_date = request.form.get('application_end_date')
        review_start_date = request.form.get('review_start_date')
        review_end_date = request.form.get('review_end_date')
        publicity_start_date = request.form.get('publicity_start_date')
        publicity_end_date = request.form.get('publicity_end_date')
        
        if not name:
            flash('绩效周期名称不能为空', 'danger')
            return redirect(url_for('performance.create_cycle'))
        
        cycle = PerformanceCycle(
            name=name,
            year=year,
            period_type=period_type,
            status=status,
            description=description,
            created_by=current_user.id
        )
        
        if start_date:
            cycle.start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        if end_date:
            cycle.end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        if application_start_date:
            cycle.application_start_date = datetime.strptime(application_start_date, '%Y-%m-%d').date()
        if application_end_date:
            cycle.application_end_date = datetime.strptime(application_end_date, '%Y-%m-%d').date()
        if review_start_date:
            cycle.review_start_date = datetime.strptime(review_start_date, '%Y-%m-%d').date()
        if review_end_date:
            cycle.review_end_date = datetime.strptime(review_end_date, '%Y-%m-%d').date()
        if publicity_start_date:
            cycle.publicity_start_date = datetime.strptime(publicity_start_date, '%Y-%m-%d').date()
        if publicity_end_date:
            cycle.publicity_end_date = datetime.strptime(publicity_end_date, '%Y-%m-%d').date()
        
        db.session.add(cycle)
        db.session.commit()
        
        flash('绩效周期创建成功', 'success')
        return redirect(url_for('performance.cycle_detail', cycle_id=cycle.id))
    
    return render_template(
        'performance/cycle_form.html',
        cycle=None,
        status_choices=get_cycle_status_choices(),
        period_type_choices=get_period_type_choices()
    )

@performance.route('/cycle/<int:cycle_id>')
@login_required
def cycle_detail(cycle_id):
    cycle = PerformanceCycle.query.get_or_404(cycle_id)
    
    if current_user.is_admin() or current_user.is_secretary():
        applications = PerformanceApplication.query.filter_by(
            cycle_id=cycle_id
        ).order_by(PerformanceApplication.updated_at.desc()).all()
        
        rules = ScoringRule.query.filter_by(
            cycle_id=cycle_id,
            is_active=True
        ).order_by(ScoringRule.sort_order).all()
    else:
        applications = PerformanceApplication.query.filter_by(
            cycle_id=cycle_id,
            user_id=current_user.id
        ).order_by(PerformanceApplication.updated_at.desc()).all()
        
        rules = []
    
    return render_template(
        'performance/cycle_detail.html',
        cycle=cycle,
        applications=applications,
        rules=rules
    )

@performance.route('/cycle/<int:cycle_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_cycle(cycle_id):
    if not current_user.is_admin() and not current_user.is_secretary():
        flash('您没有权限编辑绩效周期', 'danger')
        return redirect(url_for('performance.index'))
    
    cycle = PerformanceCycle.query.get_or_404(cycle_id)
    
    if request.method == 'POST':
        cycle.name = request.form.get('name')
        cycle.year = int(request.form.get('year', cycle.year))
        cycle.period_type = request.form.get('period_type', cycle.period_type)
        cycle.status = request.form.get('status', cycle.status)
        cycle.description = request.form.get('description')
        
        start_date = request.form.get('start_date')
        end_date = request.form.get('end_date')
        application_start_date = request.form.get('application_start_date')
        application_end_date = request.form.get('application_end_date')
        review_start_date = request.form.get('review_start_date')
        review_end_date = request.form.get('review_end_date')
        publicity_start_date = request.form.get('publicity_start_date')
        publicity_end_date = request.form.get('publicity_end_date')
        
        if start_date:
            cycle.start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        if end_date:
            cycle.end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        if application_start_date:
            cycle.application_start_date = datetime.strptime(application_start_date, '%Y-%m-%d').date()
        if application_end_date:
            cycle.application_end_date = datetime.strptime(application_end_date, '%Y-%m-%d').date()
        if review_start_date:
            cycle.review_start_date = datetime.strptime(review_start_date, '%Y-%m-%d').date()
        if review_end_date:
            cycle.review_end_date = datetime.strptime(review_end_date, '%Y-%m-%d').date()
        if publicity_start_date:
            cycle.publicity_start_date = datetime.strptime(publicity_start_date, '%Y-%m-%d').date()
        if publicity_end_date:
            cycle.publicity_end_date = datetime.strptime(publicity_end_date, '%Y-%m-%d').date()
        
        db.session.commit()
        
        flash('绩效周期更新成功', 'success')
        return redirect(url_for('performance.cycle_detail', cycle_id=cycle.id))
    
    return render_template(
        'performance/cycle_form.html',
        cycle=cycle,
        status_choices=get_cycle_status_choices(),
        period_type_choices=get_period_type_choices()
    )

@performance.route('/cycle/<int:cycle_id>/status', methods=['POST'])
@login_required
def change_cycle_status(cycle_id):
    if not current_user.is_admin() and not current_user.is_secretary():
        flash('您没有权限修改绩效周期状态', 'danger')
        return redirect(url_for('performance.index'))
    
    cycle = PerformanceCycle.query.get_or_404(cycle_id)
    new_status = request.form.get('status')
    
    valid_statuses = ['draft', 'open', 'review', 'publicity', 'completed', 'archived']
    if new_status not in valid_statuses:
        flash('无效的状态', 'danger')
        return redirect(url_for('performance.cycle_detail', cycle_id=cycle.id))
    
    old_status = cycle.status
    cycle.status = new_status
    db.session.commit()
    
    if new_status == 'open' and old_status != 'open':
        researchers = User.query.filter_by(role=Config.ROLE['RESEARCHER']).all()
        for researcher in researchers:
            create_performance_notification(
                user_id=researcher.id,
                title=f'绩效申报已开始：{cycle.name}',
                content=f'「{cycle.name}」绩效周期已开始申报，请在 {cycle.application_end_date} 前完成绩效申报。',
                related_type='performance_cycle',
                related_id=cycle.id
            )
    
    flash('绩效周期状态已更新', 'success')
    return redirect(url_for('performance.cycle_detail', cycle_id=cycle.id))

@performance.route('/cycle/<int:cycle_id>/rule/create', methods=['GET', 'POST'])
@login_required
def create_rule(cycle_id):
    if not current_user.is_admin() and not current_user.is_secretary():
        flash('您没有权限创建评分规则', 'danger')
        return redirect(url_for('performance.index'))
    
    cycle = PerformanceCycle.query.get_or_404(cycle_id)
    
    if request.method == 'POST':
        rule_type = request.form.get('rule_type')
        category = request.form.get('category')
        sub_category = request.form.get('sub_category')
        level = request.form.get('level')
        
        base_score = float(request.form.get('base_score', 0.0))
        max_score = request.form.get('max_score')
        min_score = float(request.form.get('min_score', 0.0))
        weight = float(request.form.get('weight', 1.0))
        
        description = request.form.get('description')
        conditions = request.form.get('conditions')
        sort_order = int(request.form.get('sort_order', 0))
        
        if not rule_type:
            flash('规则类型不能为空', 'danger')
            return redirect(url_for('performance.create_rule', cycle_id=cycle_id))
        
        rule = ScoringRule(
            cycle_id=cycle_id,
            rule_type=rule_type,
            category=category,
            sub_category=sub_category,
            level=level,
            base_score=base_score,
            min_score=min_score,
            weight=weight,
            description=description,
            conditions=conditions,
            sort_order=sort_order
        )
        
        if max_score and max_score.strip():
            rule.max_score = float(max_score)
        
        db.session.add(rule)
        db.session.commit()
        
        flash('评分规则创建成功', 'success')
        return redirect(url_for('performance.cycle_detail', cycle_id=cycle_id))
    
    return render_template(
        'performance/rule_form.html',
        cycle=cycle,
        rule=None,
        rule_type_choices=get_rule_type_choices()
    )

@performance.route('/rule/<int:rule_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_rule(rule_id):
    if not current_user.is_admin() and not current_user.is_secretary():
        flash('您没有权限编辑评分规则', 'danger')
        return redirect(url_for('performance.index'))
    
    rule = ScoringRule.query.get_or_404(rule_id)
    cycle = rule.cycle
    
    if request.method == 'POST':
        rule.rule_type = request.form.get('rule_type', rule.rule_type)
        rule.category = request.form.get('category')
        rule.sub_category = request.form.get('sub_category')
        rule.level = request.form.get('level')
        
        rule.base_score = float(request.form.get('base_score', rule.base_score))
        rule.min_score = float(request.form.get('min_score', rule.min_score))
        rule.weight = float(request.form.get('weight', rule.weight))
        
        max_score = request.form.get('max_score')
        if max_score and max_score.strip():
            rule.max_score = float(max_score)
        else:
            rule.max_score = None
        
        rule.description = request.form.get('description')
        rule.conditions = request.form.get('conditions')
        rule.sort_order = int(request.form.get('sort_order', rule.sort_order))
        rule.is_active = request.form.get('is_active') == 'on'
        
        db.session.commit()
        
        flash('评分规则更新成功', 'success')
        return redirect(url_for('performance.cycle_detail', cycle_id=cycle.id))
    
    return render_template(
        'performance/rule_form.html',
        cycle=cycle,
        rule=rule,
        rule_type_choices=get_rule_type_choices()
    )

@performance.route('/rule/<int:rule_id>/delete', methods=['POST'])
@login_required
def delete_rule(rule_id):
    if not current_user.is_admin() and not current_user.is_secretary():
        flash('您没有权限删除评分规则', 'danger')
        return redirect(url_for('performance.index'))
    
    rule = ScoringRule.query.get_or_404(rule_id)
    cycle_id = rule.cycle_id
    
    if rule.application_items.count() > 0:
        flash('该规则已被使用，无法删除，请先禁用', 'danger')
        return redirect(url_for('performance.cycle_detail', cycle_id=cycle_id))
    
    db.session.delete(rule)
    db.session.commit()
    
    flash('评分规则已删除', 'success')
    return redirect(url_for('performance.cycle_detail', cycle_id=cycle_id))

@performance.route('/cycle/<int:cycle_id>/application/create', methods=['GET', 'POST'])
@login_required
def create_application(cycle_id):
    cycle = PerformanceCycle.query.get_or_404(cycle_id)
    
    if not cycle.is_application_open() and not current_user.is_admin() and not current_user.is_secretary():
        flash('当前不在申报期内', 'danger')
        return redirect(url_for('performance.cycle_detail', cycle_id=cycle_id))
    
    existing = PerformanceApplication.query.filter_by(
        cycle_id=cycle_id,
        user_id=current_user.id
    ).first()
    
    if existing:
        flash('您已创建过该周期的绩效申报', 'info')
        return redirect(url_for('performance.edit_application', application_id=existing.id))
    
    if request.method == 'POST':
        notes = request.form.get('notes')
        
        application = PerformanceApplication(
            cycle_id=cycle_id,
            user_id=current_user.id,
            status='draft',
            notes=notes
        )
        
        db.session.add(application)
        db.session.commit()
        
        flash('绩效申报已创建，请添加成果项', 'success')
        return redirect(url_for('performance.edit_application', application_id=application.id))
    
    return render_template(
        'performance/application_create.html',
        cycle=cycle
    )

@performance.route('/application/<int:application_id>')
@login_required
def application_detail(application_id):
    application = PerformanceApplication.query.get_or_404(application_id)
    
    if not current_user.is_admin() and not current_user.is_secretary() and application.user_id != current_user.id:
        flash('您没有权限查看此申报', 'danger')
        return redirect(url_for('performance.index'))
    
    items = PerformanceApplicationItem.query.filter_by(
        application_id=application_id
    ).order_by(PerformanceApplicationItem.created_at).all()
    
    reviews = PerformanceReview.query.filter_by(
        application_id=application_id
    ).order_by(PerformanceReview.reviewed_at.desc()).all()
    
    return render_template(
        'performance/application_detail.html',
        application=application,
        items=items,
        reviews=reviews
    )

@performance.route('/application/<int:application_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_application(application_id):
    application = PerformanceApplication.query.get_or_404(application_id)
    
    if not current_user.is_admin() and not current_user.is_secretary() and application.user_id != current_user.id:
        flash('您没有权限编辑此申报', 'danger')
        return redirect(url_for('performance.index'))
    
    if application.status not in ['draft', 'rejected'] and not current_user.is_admin() and not current_user.is_secretary():
        flash('该申报已提交，无法编辑', 'danger')
        return redirect(url_for('performance.application_detail', application_id=application_id))
    
    if request.method == 'POST':
        action = request.form.get('action')
        notes = request.form.get('notes')
        
        application.notes = notes
        
        if action == 'save':
            db.session.commit()
            flash('绩效申报已保存', 'success')
            return redirect(url_for('performance.edit_application', application_id=application_id))
        
        elif action == 'submit':
            items = PerformanceApplicationItem.query.filter_by(
                application_id=application_id
            ).count()
            
            if items == 0:
                flash('请至少添加一项成果', 'danger')
                return redirect(url_for('performance.edit_application', application_id=application_id))
            
            application.status = 'submitted'
            application.submitted_at = datetime.utcnow()
            application.submitted_by = current_user.id
            
            db.session.commit()
            
            create_performance_notification(
                user_id=application.user_id,
                title=f'绩效申报已提交：{application.cycle.name}',
                content=f'您的「{application.cycle.name}」绩效申报已成功提交，等待审核。',
                related_type='performance_application',
                related_id=application.id
            )
            
            flash('绩效申报已提交', 'success')
            return redirect(url_for('performance.application_detail', application_id=application_id))
    
    items = PerformanceApplicationItem.query.filter_by(
        application_id=application_id
    ).order_by(PerformanceApplicationItem.created_at).all()
    
    rules = ScoringRule.query.filter_by(
        cycle_id=application.cycle_id,
        is_active=True
    ).order_by(ScoringRule.sort_order).all()
    
    approved_achievements = Achievement.query.filter_by(
        user_id=current_user.id,
        status=Config.ACHIEVEMENT_STATUS['APPROVED']
    ).order_by(Achievement.submitted_at.desc()).all()
    
    return render_template(
        'performance/application_form.html',
        application=application,
        items=items,
        rules=rules,
        achievements=approved_achievements,
        rule_type_choices=get_rule_type_choices()
    )

@performance.route('/application/<int:application_id>/item/add', methods=['POST'])
@login_required
def add_application_item(application_id):
    application = PerformanceApplication.query.get_or_404(application_id)
    
    if not current_user.is_admin() and not current_user.is_secretary() and application.user_id != current_user.id:
        flash('您没有权限编辑此申报', 'danger')
        return redirect(url_for('performance.index'))
    
    if application.status not in ['draft', 'rejected'] and not current_user.is_admin() and not current_user.is_secretary():
        flash('该申报已提交，无法编辑', 'danger')
        return redirect(url_for('performance.application_detail', application_id=application_id))
    
    rule_type = request.form.get('item_type')
    rule_id = request.form.get('rule_id')
    achievement_id = request.form.get('achievement_id')
    
    title = request.form.get('title')
    authors = request.form.get('authors')
    publication = request.form.get('publication')
    publish_date = request.form.get('publish_date')
    description = request.form.get('description')
    declared_score = float(request.form.get('declared_score', 0.0))
    
    if not title:
        flash('成果标题不能为空', 'danger')
        return redirect(url_for('performance.edit_application', application_id=application_id))
    
    item = PerformanceApplicationItem(
        application_id=application_id,
        item_type=rule_type,
        title=title,
        authors=authors,
        publication=publication,
        description=description,
        declared_score=declared_score
    )
    
    if rule_id:
        item.rule_id = int(rule_id)
    if achievement_id:
        item.achievement_id = int(achievement_id)
    if publish_date:
        item.publish_date = datetime.strptime(publish_date, '%Y-%m-%d').date()
    
    if rule_id:
        rule = ScoringRule.query.get(rule_id)
        if rule:
            item.calculated_score = rule.calculate_score()
    
    db.session.add(item)
    db.session.commit()
    
    flash('成果项已添加', 'success')
    return redirect(url_for('performance.edit_application', application_id=application_id))

@performance.route('/item/<int:item_id>/delete', methods=['POST'])
@login_required
def delete_application_item(item_id):
    item = PerformanceApplicationItem.query.get_or_404(item_id)
    application = item.application
    
    if not current_user.is_admin() and not current_user.is_secretary() and application.user_id != current_user.id:
        flash('您没有权限编辑此申报', 'danger')
        return redirect(url_for('performance.index'))
    
    if application.status not in ['draft', 'rejected'] and not current_user.is_admin() and not current_user.is_secretary():
        flash('该申报已提交，无法编辑', 'danger')
        return redirect(url_for('performance.application_detail', application_id=application.id))
    
    application_id = application.id
    db.session.delete(item)
    db.session.commit()
    
    flash('成果项已删除', 'success')
    return redirect(url_for('performance.edit_application', application_id=application_id))

@performance.route('/application/<int:application_id>/submit', methods=['POST'])
@login_required
def submit_application(application_id):
    application = PerformanceApplication.query.get_or_404(application_id)
    
    if not current_user.is_admin() and not current_user.is_secretary() and application.user_id != current_user.id:
        flash('您没有权限编辑此申报', 'danger')
        return redirect(url_for('performance.index'))
    
    if application.status != 'draft':
        flash('该申报已提交', 'danger')
        return redirect(url_for('performance.application_detail', application_id=application_id))
    
    items = PerformanceApplicationItem.query.filter_by(
        application_id=application_id
    ).count()
    
    if items == 0:
        flash('请至少添加一项成果', 'danger')
        return redirect(url_for('performance.edit_application', application_id=application_id))
    
    application.status = 'submitted'
    application.submitted_at = datetime.utcnow()
    application.submitted_by = current_user.id
    
    db.session.commit()
    
    create_performance_notification(
        user_id=application.user_id,
        title=f'绩效申报已提交：{application.cycle.name}',
        content=f'您的「{application.cycle.name}」绩效申报已成功提交，等待审核。',
        related_type='performance_application',
        related_id=application.id
    )
    
    flash('绩效申报已提交', 'success')
    return redirect(url_for('performance.application_detail', application_id=application_id))

@performance.route('/application/<int:application_id>/review', methods=['GET', 'POST'])
@login_required
def review_application(application_id):
    if not current_user.is_admin() and not current_user.is_secretary():
        flash('您没有权限审核绩效申报', 'danger')
        return redirect(url_for('performance.index'))
    
    application = PerformanceApplication.query.get_or_404(application_id)
    
    if request.method == 'POST':
        review_result = request.form.get('review_result')
        review_comment = request.form.get('review_comment')
        score_adjustment = float(request.form.get('score_adjustment', 0.0))
        adjustment_reason = request.form.get('adjustment_reason')
        
        if not review_result:
            flash('请选择审核结果', 'danger')
            return redirect(url_for('performance.review_application', application_id=application_id))
        
        review = PerformanceReview(
            application_id=application_id,
            reviewer_id=current_user.id,
            review_result=review_result,
            review_comment=review_comment,
            score_adjustment=score_adjustment,
            adjustment_reason=adjustment_reason
        )
        
        db.session.add(review)
        
        if review_result == 'approved':
            application.status = 'approved'
            
            items = PerformanceApplicationItem.query.filter_by(
                application_id=application_id
            ).all()
            
            for item in items:
                if item.calculated_score is not None:
                    item.final_score = item.calculated_score
                else:
                    item.final_score = item.declared_score
            
            total_score = application.get_total_score() + score_adjustment
            
            score = PerformanceScore.query.filter_by(
                application_id=application_id
            ).first()
            
            if not score:
                score = PerformanceScore(
                    cycle_id=application.cycle_id,
                    user_id=application.user_id,
                    application_id=application_id,
                    total_score=total_score
                )
                db.session.add(score)
            else:
                score.total_score = total_score
            
            create_performance_notification(
                user_id=application.user_id,
                title=f'绩效申报已通过审核：{application.cycle.name}',
                content=f'恭喜！您的「{application.cycle.name}」绩效申报已通过审核。总得分：{total_score} 分。',
                related_type='performance_application',
                related_id=application.id
            )
            
        elif review_result == 'rejected':
            application.status = 'rejected'
            
            create_performance_notification(
                user_id=application.user_id,
                title=f'绩效申报审核未通过：{application.cycle.name}',
                content=f'您的「{application.cycle.name}」绩效申报未通过审核。审核意见：{review_comment or "无"}',
                related_type='performance_application',
                related_id=application.id
            )
            
        elif review_result == 'needs_modification':
            application.status = 'rejected'
            
            create_performance_notification(
                user_id=application.user_id,
                title=f'绩效申报需修改：{application.cycle.name}',
                content=f'您的「{application.cycle.name}」绩效申报需要修改。审核意见：{review_comment or "无"}',
                related_type='performance_application',
                related_id=application.id
            )
        
        db.session.commit()
        
        flash('审核完成', 'success')
        return redirect(url_for('performance.application_detail', application_id=application_id))
    
    items = PerformanceApplicationItem.query.filter_by(
        application_id=application_id
    ).order_by(PerformanceApplicationItem.created_at).all()
    
    return render_template(
        'performance/review_form.html',
        application=application,
        items=items
    )

@performance.route('/cycle/<int:cycle_id>/calculate-scores', methods=['POST'])
@login_required
def calculate_cycle_scores(cycle_id):
    if not current_user.is_admin() and not current_user.is_secretary():
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('performance.index'))
    
    cycle = PerformanceCycle.query.get_or_404(cycle_id)
    
    approved_applications = PerformanceApplication.query.filter_by(
        cycle_id=cycle_id,
        status='approved'
    ).all()
    
    for application in approved_applications:
        existing_score = PerformanceScore.query.filter_by(
            application_id=application.id
        ).first()
        
        if not existing_score:
            score = PerformanceScore(
                cycle_id=cycle_id,
                user_id=application.user_id,
                application_id=application.id
            )
            db.session.add(score)
        else:
            score = existing_score
        
        items = PerformanceApplicationItem.query.filter_by(
            application_id=application.id
        ).all()
        
        total_score = 0.0
        paper_score = 0.0
        patent_score = 0.0
        award_score = 0.0
        project_score = 0.0
        teaching_score = 0.0
        service_score = 0.0
        other_score = 0.0
        
        for item in items:
            item_score = item.final_score if item.final_score is not None else item.declared_score
            
            if item_score is None:
                item_score = 0.0
            
            total_score += item_score
            
            if item.item_type == 'paper':
                paper_score += item_score
            elif item.item_type == 'patent':
                patent_score += item_score
            elif item.item_type == 'award':
                award_score += item_score
            elif item.item_type == 'project':
                project_score += item_score
            elif item.item_type == 'teaching':
                teaching_score += item_score
            elif item.item_type == 'service':
                service_score += item_score
            else:
                other_score += item_score
        
        score.total_score = total_score
        score.paper_score = paper_score
        score.patent_score = patent_score
        score.award_score = award_score
        score.project_score = project_score
        score.teaching_score = teaching_score
        score.service_score = service_score
        score.other_score = other_score
        
        if score.score is None:
            score.score = score.total_score
    
    all_scores = PerformanceScore.query.filter_by(
        cycle_id=cycle_id
    ).order_by(PerformanceScore.total_score.desc()).all()
    
    for rank, score in enumerate(all_scores, start=1):
        score.rank = rank
        score.percentile = (len(all_scores) - rank + 1) / len(all_scores) * 100
        
        if score.percentile >= 90:
            score.grade = 'excellent'
        elif score.percentile >= 70:
            score.grade = 'good'
        elif score.percentile >= 40:
            score.grade = 'qualified'
        else:
            score.grade = 'unqualified'
    
    db.session.commit()
    
    flash('绩效评分计算完成', 'success')
    return redirect(url_for('performance.cycle_detail', cycle_id=cycle_id))

@performance.route('/cycle/<int:cycle_id>/publicity/create', methods=['POST'])
@login_required
def create_publicity(cycle_id):
    if not current_user.is_admin() and not current_user.is_secretary():
        flash('您没有权限创建公示', 'danger')
        return redirect(url_for('performance.index'))
    
    cycle = PerformanceCycle.query.get_or_404(cycle_id)
    
    existing_publicity = PerformancePublicity.query.filter_by(
        cycle_id=cycle_id
    ).first()
    
    if existing_publicity:
        flash('该周期已有公示记录', 'info')
        return redirect(url_for('performance.publicity_detail', publicity_id=existing_publicity.id))
    
    publicity_content = request.form.get('publicity_content')
    start_date = request.form.get('start_date')
    end_date = request.form.get('end_date')
    
    publicity = PerformancePublicity(
        cycle_id=cycle_id,
        status='pending',
        publicity_content=publicity_content
    )
    
    if start_date:
        publicity.start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
    if end_date:
        publicity.end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
    
    db.session.add(publicity)
    db.session.commit()
    
    flash('公示已创建', 'success')
    return redirect(url_for('performance.publicity_detail', publicity_id=publicity.id))

@performance.route('/publicity/<int:publicity_id>')
@login_required
def publicity_detail(publicity_id):
    publicity = PerformancePublicity.query.get_or_404(publicity_id)
    
    objections = PerformancePublicityObjection.query.filter_by(
        publicity_id=publicity_id
    ).order_by(PerformancePublicityObjection.created_at.desc()).all()
    
    scores = PerformanceScore.query.filter_by(
        cycle_id=publicity.cycle_id
    ).order_by(PerformanceScore.rank).all()
    
    return render_template(
        'performance/publicity_detail.html',
        publicity=publicity,
        objections=objections,
        scores=scores
    )

@performance.route('/publicity/<int:publicity_id>/publish', methods=['POST'])
@login_required
def publish_publicity(publicity_id):
    if not current_user.is_admin() and not current_user.is_secretary():
        flash('您没有权限发布公示', 'danger')
        return redirect(url_for('performance.index'))
    
    publicity = PerformancePublicity.query.get_or_404(publicity_id)
    
    publicity.status = 'public'
    
    if not publicity.start_date:
        publicity.start_date = datetime.utcnow().date()
    
    if not publicity.end_date:
        from datetime import timedelta
        publicity.end_date = publicity.start_date + timedelta(days=Config.DEFAULT_PUBLICITY_DAYS)
    
    db.session.commit()
    
    researchers = User.query.filter_by(role=Config.ROLE['RESEARCHER']).all()
    for researcher in researchers:
        create_performance_notification(
            user_id=researcher.id,
            title=f'绩效结果已公示：{publicity.cycle.name}',
            content=f'「{publicity.cycle.name}」绩效结果已开始公示，公示期至 {publicity.end_date}。如有异议，请在公示期内提交。',
            related_type='performance_publicity',
            related_id=publicity.id
        )
    
    flash('公示已发布', 'success')
    return redirect(url_for('performance.publicity_detail', publicity_id=publicity_id))

@performance.route('/publicity/<int:publicity_id>/object', methods=['POST'])
@login_required
def submit_objection(publicity_id):
    publicity = PerformancePublicity.query.get_or_404(publicity_id)
    
    if not publicity.is_active():
        flash('公示期已结束', 'danger')
        return redirect(url_for('performance.publicity_detail', publicity_id=publicity_id))
    
    content = request.form.get('content')
    target_user_id = request.form.get('target_user_id')
    
    if not content:
        flash('异议内容不能为空', 'danger')
        return redirect(url_for('performance.publicity_detail', publicity_id=publicity_id))
    
    objection = PerformancePublicityObjection(
        publicity_id=publicity_id,
        objector_id=current_user.id,
        content=content
    )
    
    if target_user_id:
        objection.target_user_id = int(target_user_id)
    
    db.session.add(objection)
    db.session.commit()
    
    flash('异议已提交', 'success')
    return redirect(url_for('performance.publicity_detail', publicity_id=publicity_id))

@performance.route('/objection/<int:objection_id>/respond', methods=['POST'])
@login_required
def respond_objection(objection_id):
    if not current_user.is_admin() and not current_user.is_secretary():
        flash('您没有权限处理异议', 'danger')
        return redirect(url_for('performance.index'))
    
    objection = PerformancePublicityObjection.query.get_or_404(objection_id)
    
    response = request.form.get('response')
    status = request.form.get('status', 'resolved')
    
    if not response:
        flash('处理意见不能为空', 'danger')
        return redirect(url_for('performance.publicity_detail', publicity_id=objection.publicity_id))
    
    objection.response = response
    objection.responder_id = current_user.id
    objection.responded_at = datetime.utcnow()
    objection.status = status
    
    db.session.commit()
    
    create_performance_notification(
        user_id=objection.objector_id,
        title=f'异议已处理：{objection.publicity.cycle.name}',
        content=f'您对「{objection.publicity.cycle.name}」绩效公示的异议已处理。处理意见：{response}',
        related_type='performance_publicity',
        related_id=objection.publicity_id
    )
    
    flash('异议已处理', 'success')
    return redirect(url_for('performance.publicity_detail', publicity_id=objection.publicity_id))

@performance.route('/cycle/<int:cycle_id>/calculate-rewards', methods=['POST'])
@login_required
def calculate_rewards(cycle_id):
    if not current_user.is_admin():
        flash('您没有权限计算奖励', 'danger')
        return redirect(url_for('performance.index'))
    
    cycle = PerformanceCycle.query.get_or_404(cycle_id)
    
    scores = PerformanceScore.query.filter_by(
        cycle_id=cycle_id
    ).all()
    
    for score in scores:
        existing_reward = PerformanceReward.query.filter_by(
            score_id=score.id
        ).first()
        
        if existing_reward:
            continue
        
        base_amount = 5000.0
        
        performance_bonus = 0.0
        if score.grade == 'excellent':
            performance_bonus = 3000.0
        elif score.grade == 'good':
            performance_bonus = 2000.0
        elif score.grade == 'qualified':
            performance_bonus = 1000.0
        
        total_amount = base_amount + performance_bonus
        tax_amount = total_amount * 0.2 if total_amount > 5000 else 0
        net_amount = total_amount - tax_amount
        
        reward = PerformanceReward(
            cycle_id=cycle_id,
            user_id=score.user_id,
            score_id=score.id,
            base_amount=base_amount,
            performance_bonus=performance_bonus,
            total_amount=total_amount,
            tax_amount=tax_amount,
            net_amount=net_amount,
            status='calculated',
            calculated_at=datetime.utcnow()
        )
        
        db.session.add(reward)
    
    db.session.commit()
    
    flash('奖励计算完成', 'success')
    return redirect(url_for('performance.rewards_list', cycle_id=cycle_id))

@performance.route('/cycle/<int:cycle_id>/rewards')
@login_required
def rewards_list(cycle_id):
    cycle = PerformanceCycle.query.get_or_404(cycle_id)
    
    if current_user.is_admin() or current_user.is_secretary():
        rewards = PerformanceReward.query.filter_by(
            cycle_id=cycle_id
        ).order_by(PerformanceReward.total_amount.desc()).all()
    else:
        rewards = PerformanceReward.query.filter_by(
            cycle_id=cycle_id,
            user_id=current_user.id
        ).all()
    
    return render_template(
        'performance/rewards_list.html',
        cycle=cycle,
        rewards=rewards
    )

@performance.route('/reward/<int:reward_id>/approve', methods=['POST'])
@login_required
def approve_reward(reward_id):
    if not current_user.is_admin():
        flash('您没有权限审批奖励', 'danger')
        return redirect(url_for('performance.index'))
    
    reward = PerformanceReward.query.get_or_404(reward_id)
    
    reward.status = 'approved'
    reward.approved_at = datetime.utcnow()
    reward.approved_by = current_user.id
    
    db.session.commit()
    
    create_performance_notification(
        user_id=reward.user_id,
        title=f'奖励津贴已审批：{reward.cycle.name}',
        content=f'您的「{reward.cycle.name}」绩效奖励已审批通过。应发金额：{reward.total_amount} 元，实发金额：{reward.net_amount} 元。',
        related_type='performance_reward',
        related_id=reward.id
    )
    
    flash('奖励已审批', 'success')
    return redirect(url_for('performance.rewards_list', cycle_id=reward.cycle_id))

@performance.route('/reward/<int:reward_id>/issue', methods=['POST'])
@login_required
def issue_reward(reward_id):
    if not current_user.is_admin():
        flash('您没有权限发放奖励', 'danger')
        return redirect(url_for('performance.index'))
    
    reward = PerformanceReward.query.get_or_404(reward_id)
    
    payment_reference = request.form.get('payment_reference')
    
    if reward.status != 'approved':
        flash('奖励尚未审批通过', 'danger')
        return redirect(url_for('performance.rewards_list', cycle_id=reward.cycle_id))
    
    reward.status = 'issued'
    reward.issued_at = datetime.utcnow()
    reward.payment_reference = payment_reference
    
    db.session.commit()
    
    create_performance_notification(
        user_id=reward.user_id,
        title=f'奖励津贴已发放：{reward.cycle.name}',
        content=f'您的「{reward.cycle.name}」绩效奖励已发放。实发金额：{reward.net_amount} 元，支付凭证号：{payment_reference or "无"}。',
        related_type='performance_reward',
        related_id=reward.id
    )
    
    flash('奖励已发放', 'success')
    return redirect(url_for('performance.rewards_list', cycle_id=reward.cycle_id))
