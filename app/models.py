from datetime import datetime
from app import db
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from config import Config

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    password_version = db.Column(db.Integer, default=1)
    role = db.Column(db.String(20), default=Config.ROLE['RESEARCHER'])
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    projects = db.relationship('Project', backref='researcher', lazy='dynamic')
    expenses = db.relationship('Expense', backref='submitter', lazy='dynamic')
    achievements = db.relationship('Achievement', backref='author', lazy='dynamic')
    notifications = db.relationship('Notification', backref='recipient', lazy='dynamic')
    equipment_reservations = db.relationship('EquipmentReservation', backref='reserver', lazy='dynamic')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
        if self.password_version is None:
            self.password_version = 1
        else:
            self.password_version += 1
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def is_admin(self):
        return self.role == Config.ROLE['ADMIN']
    
    def is_secretary(self):
        return self.role == Config.ROLE['SECRETARY']
    
    def is_researcher(self):
        return self.role == Config.ROLE['RESEARCHER']

class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(db.String(20), default=Config.PROJECT_STATUS['DECLARATION'])
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    total_budget = db.Column(db.Float, default=0.0)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    documents = db.relationship('ProjectDocument', backref='project', lazy='dynamic', cascade='all, delete-orphan')
    budgets = db.relationship('BudgetCategory', backref='project', lazy='dynamic', cascade='all, delete-orphan')
    expenses = db.relationship('Expense', backref='project', lazy='dynamic')
    
    def get_status_display(self):
        status_map = {
            Config.PROJECT_STATUS['DECLARATION']: '申报中',
            Config.PROJECT_STATUS['APPROVED']: '已立项',
            Config.PROJECT_STATUS['MIDTERM']: '中期检查',
            Config.PROJECT_STATUS['COMPLETED']: '已结题',
            Config.PROJECT_STATUS['REJECTED']: '已驳回'
        }
        return status_map.get(self.status, self.status)
    
    def is_near_deadline(self):
        if self.end_date:
            from datetime import timedelta
            days_remaining = (self.end_date - datetime.utcnow().date()).days
            return days_remaining <= Config.SCHEDULE_REMINDER_DAYS and days_remaining >= 0
        return False

class ProjectDocument(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    document_type = db.Column(db.String(50))
    stage = db.Column(db.String(20))
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))

class BudgetCategory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    category_name = db.Column(db.String(100), nullable=False)
    total_amount = db.Column(db.Float, default=0.0)
    used_amount = db.Column(db.Float, default=0.0)
    frozen_amount = db.Column(db.Float, default=0.0)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    expenses = db.relationship('Expense', backref='category', lazy='dynamic')
    
    def get_remaining(self):
        return self.total_amount - self.used_amount - self.frozen_amount
    
    def can_spend(self, amount):
        return self.get_remaining() >= amount
    
    def freeze_amount(self, amount):
        if self.can_spend(amount):
            self.frozen_amount += amount
            return True
        return False
    
    def unfreeze_amount(self, amount):
        if self.frozen_amount >= amount:
            self.frozen_amount -= amount
            return True
        return False
    
    def spend_amount(self, amount):
        if self.frozen_amount >= amount:
            self.frozen_amount -= amount
            self.used_amount += amount
            return True
        elif self.can_spend(amount):
            self.used_amount += amount
            return True
        return False

class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('budget_category.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    amount = db.Column(db.Float, nullable=False)
    description = db.Column(db.String(500))
    invoice_path = db.Column(db.String(500))
    status = db.Column(db.String(20), default=Config.EXPENSE_STATUS['PENDING'])
    
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)
    reviewed_at = db.Column(db.DateTime)
    reviewed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    review_comment = db.Column(db.String(500))
    
    def get_status_display(self):
        status_map = {
            Config.EXPENSE_STATUS['PENDING']: '待审批',
            Config.EXPENSE_STATUS['APPROVED']: '已批准',
            Config.EXPENSE_STATUS['REJECTED']: '已驳回'
        }
        return status_map.get(self.status, self.status)

class Achievement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    achievement_type = db.Column(db.String(20), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    authors = db.Column(db.String(500))
    publication = db.Column(db.String(200))
    publish_date = db.Column(db.Date)
    keywords = db.Column(db.String(500))
    abstract = db.Column(db.Text)
    
    attachment_path = db.Column(db.String(500))
    
    status = db.Column(db.String(20), default=Config.ACHIEVEMENT_STATUS['PENDING'])
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)
    reviewed_at = db.Column(db.DateTime)
    reviewed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    review_comment = db.Column(db.String(500))
    
    duplicate_check_result = db.Column(db.Text)
    
    def get_status_display(self):
        status_map = {
            Config.ACHIEVEMENT_STATUS['PENDING']: '待审核',
            Config.ACHIEVEMENT_STATUS['APPROVED']: '已通过',
            Config.ACHIEVEMENT_STATUS['REJECTED']: '已驳回'
        }
        return status_map.get(self.status, self.status)
    
    def get_type_display(self):
        type_map = {
            'paper': '论文',
            'patent': '专利',
            'award': '奖项'
        }
        return type_map.get(self.achievement_type, self.achievement_type)

class Equipment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    model = db.Column(db.String(100))
    location = db.Column(db.String(200))
    description = db.Column(db.Text)
    
    equipment_code = db.Column(db.String(50), unique=True)
    qr_code_path = db.Column(db.String(500))
    
    min_reservation_minutes = db.Column(db.Integer, default=30)
    max_reservation_days = db.Column(db.Integer, default=7)
    
    permission_level = db.Column(db.String(20), default='researcher')
    is_available = db.Column(db.Boolean, default=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    reservations = db.relationship('EquipmentReservation', backref='equipment', lazy='dynamic')
    usage_records = db.relationship('EquipmentUsage', backref='equipment', lazy='dynamic')

class EquipmentReservation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    equipment_id = db.Column(db.Integer, db.ForeignKey('equipment.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    
    purpose = db.Column(db.String(500))
    status = db.Column(db.String(20), default='reserved')
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    usage = db.relationship('EquipmentUsage', backref='reservation', uselist=False)
    
    def get_status_display(self):
        status_map = {
            'reserved': '已预约',
            'in_use': '使用中',
            'completed': '已完成',
            'cancelled': '已取消'
        }
        return status_map.get(self.status, self.status)

class EquipmentUsage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    equipment_id = db.Column(db.Integer, db.ForeignKey('equipment.id'), nullable=False)
    reservation_id = db.Column(db.Integer, db.ForeignKey('equipment_reservation.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime)
    
    actual_minutes = db.Column(db.Integer)
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Notification(db.Model):
    DEFAULT_CONTENT = '暂无详细内容，请查看关联项目了解更多信息。'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    notification_type = db.Column(db.String(50), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, default=DEFAULT_CONTENT)
    
    related_type = db.Column(db.String(50))
    related_id = db.Column(db.Integer)
    
    is_read = db.Column(db.Boolean, default=False)
    is_email_sent = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    read_at = db.Column(db.DateTime)
    
    def get_safe_content(self):
        if self.content and self.content.strip():
            return self.content
        return self.DEFAULT_CONTENT
    
    def get_type_display(self):
        type_map = {
            Config.NOTIFICATION_TYPE['PROJECT_DEADLINE']: '项目截止提醒',
            Config.NOTIFICATION_TYPE['EXPENSE_PENDING']: '报销待审批',
            Config.NOTIFICATION_TYPE['ACHIEVEMENT_RESULT']: '成果审核结果',
            Config.NOTIFICATION_TYPE['EQUIPMENT_RESERVATION']: '设备预约通知'
        }
        return type_map.get(self.notification_type, self.notification_type)
