import os
from datetime import timedelta

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'research-management-system-secret-key-2024'
    
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(os.path.abspath(os.path.dirname(__file__)), 'research.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    MAIL_SERVER = os.environ.get('MAIL_SERVER') or 'smtp.example.com'
    MAIL_PORT = int(os.environ.get('MAIL_PORT') or 587)
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'true').lower() in ['true', '1', 'on']
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME') or 'noreply@example.com'
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD') or ''
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER') or 'noreply@example.com'
    
    UPLOAD_FOLDER = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'uploads')
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024
    
    PROJECT_STATUS = {
        'DECLARATION': 'declaration',
        'APPROVED': 'approved',
        'MIDTERM': 'midterm',
        'COMPLETED': 'completed',
        'REJECTED': 'rejected'
    }
    
    EXPENSE_STATUS = {
        'PENDING': 'pending',
        'APPROVED': 'approved',
        'REJECTED': 'rejected'
    }
    
    ACHIEVEMENT_STATUS = {
        'PENDING': 'pending',
        'APPROVED': 'approved',
        'REJECTED': 'rejected'
    }
    
    NOTIFICATION_TYPE = {
        'PROJECT_DEADLINE': 'project_deadline',
        'EXPENSE_PENDING': 'expense_pending',
        'ACHIEVEMENT_RESULT': 'achievement_result',
        'EQUIPMENT_RESERVATION': 'equipment_reservation'
    }
    
    ROLE = {
        'ADMIN': 'admin',
        'SECRETARY': 'secretary',
        'RESEARCHER': 'researcher'
    }
    
    SCHEDULE_REMINDER_DAYS = 7
