from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_required, current_user
from app.models import Notification, Project, User
from app import db
from datetime import datetime, timedelta
from flask_mail import Message
from app import mail
from config import Config

notification = Blueprint('notification', __name__)

DEFAULT_NOTIFICATION_CONTENT = '暂无详细内容，请查看关联项目了解更多信息。'

def create_notification(user_id, notification_type, title, content=None, related_type=None, related_id=None):
    notification = Notification(
        user_id=user_id,
        notification_type=notification_type,
        title=title,
        content=content if content and content.strip() else DEFAULT_NOTIFICATION_CONTENT,
        related_type=related_type,
        related_id=related_id
    )
    
    db.session.add(notification)
    db.session.commit()
    
    return notification

def send_email_notification(notification):
    try:
        user = User.query.get(notification.user_id)
        if not user or not user.email:
            return False
        
        msg = Message(
            subject=notification.title,
            recipients=[user.email],
            body=notification.content
        )
        
        mail.send(msg)
        notification.is_email_sent = True
        db.session.commit()
        return True
    except Exception as e:
        print(f"Email sending error: {e}")
        return False

def check_project_deadlines():
    today = datetime.utcnow().date()
    reminder_days = Config.SCHEDULE_REMINDER_DAYS
    
    for days in range(1, reminder_days + 1):
        target_date = today + timedelta(days=days)
        
        projects = Project.query.filter(
            Project.end_date == target_date,
            Project.status.in_([
                Config.PROJECT_STATUS['APPROVED'],
                Config.PROJECT_STATUS['MIDTERM']
            ])
        ).all()
        
        for project in projects:
            existing_notification = Notification.query.filter(
                Notification.user_id == project.user_id,
                Notification.notification_type == Config.NOTIFICATION_TYPE['PROJECT_DEADLINE'],
                Notification.related_type == 'project',
                Notification.related_id == project.id,
                Notification.created_at >= datetime.utcnow() - timedelta(hours=1)
            ).first()
            
            if not existing_notification:
                title = f'项目即将截止：{project.title}'
                content = f'您的项目「{project.title}」将于 {days} 天后（{target_date}）截止。请及时完成相关工作。'
                
                create_notification(
                    user_id=project.user_id,
                    notification_type=Config.NOTIFICATION_TYPE['PROJECT_DEADLINE'],
                    title=title,
                    content=content,
                    related_type='project',
                    related_id=project.id
                )

@notification.route('/')
@login_required
def list_notifications():
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    pagination = Notification.query.filter_by(
        user_id=current_user.id
    ).order_by(
        Notification.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    return render_template('notification/list.html', 
                         notifications=pagination.items,
                         pagination=pagination)

@notification.route('/unread')
@login_required
def unread():
    unread_notifications = Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).order_by(Notification.created_at.desc()).all()
    
    return render_template('notification/unread.html', notifications=unread_notifications)

@notification.route('/<int:notification_id>')
@login_required
def detail(notification_id):
    notification = Notification.query.get_or_404(notification_id)
    
    if notification.user_id != current_user.id and not current_user.is_admin():
        flash('您无权查看此通知', 'danger')
        return redirect(url_for('notification.list_notifications'))
    
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = datetime.utcnow()
        db.session.commit()
    
    return render_template('notification/detail.html', notification=notification)

@notification.route('/mark-read', methods=['POST'])
@login_required
def mark_read():
    notification_id = request.form.get('notification_id')
    
    if notification_id:
        notification = Notification.query.get(notification_id)
        if notification and notification.user_id == current_user.id:
            notification.is_read = True
            notification.read_at = datetime.utcnow()
            db.session.commit()
    else:
        Notification.query.filter_by(
            user_id=current_user.id,
            is_read=False
        ).update({'is_read': True, 'read_at': datetime.utcnow()})
        db.session.commit()
    
    flash('通知已标记为已读', 'success')
    return redirect(url_for('notification.list_notifications'))

@notification.route('/count')
@login_required
def unread_count():
    count = Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).count()
    
    return jsonify({'count': count})

@notification.route('/send-email/<int:notification_id>', methods=['POST'])
@login_required
def send_email(notification_id):
    if not current_user.is_admin():
        flash('只有管理员可以发送邮件通知', 'danger')
        return redirect(url_for('notification.list_notifications'))
    
    notification = Notification.query.get_or_404(notification_id)
    
    if notification.is_email_sent:
        flash('邮件已发送过', 'warning')
        return redirect(url_for('notification.detail', notification_id=notification_id))
    
    if send_email_notification(notification):
        flash('邮件发送成功', 'success')
    else:
        flash('邮件发送失败，请检查邮件配置', 'danger')
    
    return redirect(url_for('notification.detail', notification_id=notification_id))

@notification.route('/check-deadlines', methods=['POST'])
@login_required
def trigger_deadline_check():
    if not current_user.is_admin():
        flash('只有管理员可以触发截止日期检查', 'danger')
        return redirect(url_for('notification.list_notifications'))
    
    check_project_deadlines()
    flash('截止日期检查完成', 'success')
    return redirect(url_for('notification.list_notifications'))
