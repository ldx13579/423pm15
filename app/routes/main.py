from flask import Blueprint, render_template
from flask_login import login_required, current_user
from app.models import Project, Expense, Achievement, EquipmentReservation, Notification
from datetime import datetime, timedelta
from config import Config

main = Blueprint('main', __name__)

@main.route('/')
@login_required
def index():
    user_id = current_user.id
    
    if current_user.is_admin() or current_user.is_secretary():
        pending_expenses = Expense.query.filter_by(
            status=Config.EXPENSE_STATUS['PENDING']
        ).count()
        
        pending_achievements = Achievement.query.filter_by(
            status=Config.ACHIEVEMENT_STATUS['PENDING']
        ).count()
        
        projects = Project.query.order_by(Project.created_at.desc()).limit(5).all()
        
        today = datetime.utcnow().date()
        upcoming_reservations = EquipmentReservation.query.filter(
            EquipmentReservation.status == 'reserved',
            EquipmentReservation.start_time >= today,
            EquipmentReservation.start_time < today + timedelta(days=7)
        ).count()
    else:
        pending_expenses = Expense.query.filter_by(
            user_id=user_id,
            status=Config.EXPENSE_STATUS['PENDING']
        ).count()
        
        pending_achievements = Achievement.query.filter_by(
            user_id=user_id,
            status=Config.ACHIEVEMENT_STATUS['PENDING']
        ).count()
        
        projects = Project.query.filter_by(
            user_id=user_id
        ).order_by(Project.created_at.desc()).limit(5).all()
        
        today = datetime.utcnow().date()
        upcoming_reservations = EquipmentReservation.query.filter(
            EquipmentReservation.user_id == user_id,
            EquipmentReservation.status == 'reserved',
            EquipmentReservation.start_time >= today,
            EquipmentReservation.start_time < today + timedelta(days=7)
        ).count()
    
    unread_notifications = Notification.query.filter_by(
        user_id=user_id,
        is_read=False
    ).count()
    
    active_projects = Project.query.filter(
        Project.user_id == user_id,
        Project.status.in_([
            Config.PROJECT_STATUS['APPROVED'],
            Config.PROJECT_STATUS['MIDTERM']
        ])
    ).count()
    
    return render_template('main/index.html',
                         pending_expenses=pending_expenses,
                         pending_achievements=pending_achievements,
                         projects=projects,
                         upcoming_reservations=upcoming_reservations,
                         unread_notifications=unread_notifications,
                         active_projects=active_projects)
