from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from app.models import Achievement
from app import db
from datetime import datetime
from werkzeug.utils import secure_filename
import os
import hashlib
from config import Config

achievement = Blueprint('achievement', __name__)

def check_duplicate(achievement_data):
    title = achievement_data.get('title', '').strip()
    authors = achievement_data.get('authors', '').strip()
    
    if not title:
        return None
    
    existing = Achievement.query.filter(
        Achievement.title.ilike(f'%{title}%'),
        Achievement.status != Config.ACHIEVEMENT_STATUS['REJECTED']
    ).all()
    
    duplicates = []
    for item in existing:
        if item.id == achievement_data.get('id'):
            continue
        
        similarity = 0
        if item.title == title:
            similarity = 100
        elif title in item.title or item.title in title:
            similarity = 80
        
        if item.authors and authors:
            item_authors = set([a.strip() for a in item.authors.split(',')])
            new_authors = set([a.strip() for a in authors.split(',')])
            intersection = item_authors & new_authors
            if intersection:
                similarity = max(similarity, 70)
        
        if similarity >= 70:
            duplicates.append({
                'id': item.id,
                'title': item.title,
                'authors': item.authors,
                'type': item.get_type_display(),
                'similarity': similarity
            })
    
    return duplicates if duplicates else None

@achievement.route('/')
@login_required
def list_achievements():
    if current_user.is_admin() or current_user.is_secretary():
        achievements = Achievement.query.order_by(Achievement.submitted_at.desc()).all()
    else:
        achievements = Achievement.query.filter_by(user_id=current_user.id).order_by(Achievement.submitted_at.desc()).all()
    
    return render_template('achievement/list.html', achievements=achievements)

@achievement.route('/submit', methods=['GET', 'POST'])
@login_required
def submit():
    if request.method == 'POST':
        title = request.form.get('title')
        achievement_type = request.form.get('achievement_type')
        authors = request.form.get('authors')
        publication = request.form.get('publication')
        publish_date = request.form.get('publish_date')
        keywords = request.form.get('keywords')
        abstract = request.form.get('abstract')
        
        if not title or not achievement_type:
            flash('请填写标题和成果类型', 'danger')
            return redirect(url_for('achievement.submit'))
        
        ach = Achievement(
            title=title,
            achievement_type=achievement_type,
            user_id=current_user.id,
            authors=authors,
            publication=publication,
            keywords=keywords,
            abstract=abstract,
            status=Config.ACHIEVEMENT_STATUS['PENDING']
        )
        
        if publish_date:
            ach.publish_date = datetime.strptime(publish_date, '%Y-%m-%d').date()
        
        if 'attachment' in request.files:
            file = request.files['attachment']
            if file and file.filename:
                filename = secure_filename(file.filename)
                upload_folder = os.path.join('uploads', 'achievements', str(datetime.utcnow().strftime('%Y%m')))
                if not os.path.exists(upload_folder):
                    os.makedirs(upload_folder)
                file_path = os.path.join(upload_folder, filename)
                file.save(file_path)
                ach.attachment_path = file_path
        
        duplicates = check_duplicate({
            'title': title,
            'authors': authors,
            'type': achievement_type
        })
        
        if duplicates:
            ach.duplicate_check_result = f'检测到 {len(duplicates)} 条可能重复的成果'
            flash(f'警告：检测到 {len(duplicates)} 条可能重复的成果，请确认是否重复提交', 'warning')
        
        db.session.add(ach)
        db.session.commit()
        
        flash('成果提交成功，等待审核', 'success')
        return redirect(url_for('achievement.detail', achievement_id=ach.id))
    
    return render_template('achievement/form.html', achievement=None)

@achievement.route('/<int:achievement_id>')
@login_required
def detail(achievement_id):
    ach = Achievement.query.get_or_404(achievement_id)
    
    if not current_user.is_admin() and not current_user.is_secretary() and ach.user_id != current_user.id:
        flash('您无权查看此成果', 'danger')
        return redirect(url_for('achievement.list_achievements'))
    
    return render_template('achievement/detail.html', achievement=ach)

@achievement.route('/<int:achievement_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(achievement_id):
    ach = Achievement.query.get_or_404(achievement_id)
    
    if not current_user.is_admin() and not current_user.is_secretary() and ach.user_id != current_user.id:
        flash('您无权编辑此成果', 'danger')
        return redirect(url_for('achievement.list_achievements'))
    
    if request.method == 'POST':
        ach.title = request.form.get('title')
        ach.achievement_type = request.form.get('achievement_type')
        ach.authors = request.form.get('authors')
        ach.publication = request.form.get('publication')
        ach.keywords = request.form.get('keywords')
        ach.abstract = request.form.get('abstract')
        
        publish_date = request.form.get('publish_date')
        if publish_date:
            ach.publish_date = datetime.strptime(publish_date, '%Y-%m-%d').date()
        
        if 'attachment' in request.files:
            file = request.files['attachment']
            if file and file.filename:
                if ach.attachment_path and os.path.exists(ach.attachment_path):
                    os.remove(ach.attachment_path)
                
                filename = secure_filename(file.filename)
                upload_folder = os.path.join('uploads', 'achievements', str(datetime.utcnow().strftime('%Y%m')))
                if not os.path.exists(upload_folder):
                    os.makedirs(upload_folder)
                file_path = os.path.join(upload_folder, filename)
                file.save(file_path)
                ach.attachment_path = file_path
        
        if ach.status == Config.ACHIEVEMENT_STATUS['PENDING']:
            duplicates = check_duplicate({
                'id': ach.id,
                'title': ach.title,
                'authors': ach.authors,
                'type': ach.achievement_type
            })
            
            if duplicates:
                ach.duplicate_check_result = f'检测到 {len(duplicates)} 条可能重复的成果'
                flash(f'警告：检测到 {len(duplicates)} 条可能重复的成果', 'warning')
        
        db.session.commit()
        flash('成果更新成功', 'success')
        return redirect(url_for('achievement.detail', achievement_id=ach.id))
    
    return render_template('achievement/form.html', achievement=ach)

@achievement.route('/<int:achievement_id>/review', methods=['POST'])
@login_required
def review(achievement_id):
    if not current_user.is_admin() and not current_user.is_secretary():
        flash('您无权审核成果', 'danger')
        return redirect(url_for('achievement.list_achievements'))
    
    ach = Achievement.query.get_or_404(achievement_id)
    action = request.form.get('action')
    comment = request.form.get('comment')
    
    if ach.status != Config.ACHIEVEMENT_STATUS['PENDING']:
        flash('该成果已处理，无法再次审核', 'danger')
        return redirect(url_for('achievement.detail', achievement_id=ach.id))
    
    ach.reviewed_at = datetime.utcnow()
    ach.reviewed_by = current_user.id
    ach.review_comment = comment
    
    if action == 'approve':
        ach.status = Config.ACHIEVEMENT_STATUS['APPROVED']
        flash('成果已通过审核并入库', 'success')
    else:
        ach.status = Config.ACHIEVEMENT_STATUS['REJECTED']
        flash('成果已驳回', 'warning')
    
    db.session.commit()
    return redirect(url_for('achievement.detail', achievement_id=ach.id))

@achievement.route('/check-duplicate', methods=['POST'])
@login_required
def check_duplicate_api():
    title = request.form.get('title', '')
    authors = request.form.get('authors', '')
    achievement_type = request.form.get('achievement_type', '')
    
    duplicates = check_duplicate({
        'title': title,
        'authors': authors,
        'type': achievement_type
    })
    
    if duplicates:
        return {
            'has_duplicates': True,
            'count': len(duplicates),
            'items': duplicates
        }
    else:
        return {
            'has_duplicates': False,
            'count': 0,
            'items': []
        }
