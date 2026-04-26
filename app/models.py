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

class PerformanceCycle(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    year = db.Column(db.Integer, nullable=False)
    period_type = db.Column(db.String(20), default='annual')
    
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    application_start_date = db.Column(db.Date)
    application_end_date = db.Column(db.Date)
    review_start_date = db.Column(db.Date)
    review_end_date = db.Column(db.Date)
    publicity_start_date = db.Column(db.Date)
    publicity_end_date = db.Column(db.Date)
    
    status = db.Column(db.String(20), default='draft')
    description = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    rules = db.relationship('ScoringRule', backref='cycle', lazy='dynamic', cascade='all, delete-orphan')
    applications = db.relationship('PerformanceApplication', backref='cycle', lazy='dynamic', cascade='all, delete-orphan')
    scores = db.relationship('PerformanceScore', backref='cycle', lazy='dynamic', cascade='all, delete-orphan')
    publicity = db.relationship('PerformancePublicity', backref='cycle', uselist=False, cascade='all, delete-orphan')
    rewards = db.relationship('PerformanceReward', backref='cycle', lazy='dynamic', cascade='all, delete-orphan')
    
    def get_status_display(self):
        from config import Config
        status_map = {
            'draft': '草稿',
            'open': '申报中',
            'review': '审核中',
            'publicity': '公示中',
            'completed': '已完成',
            'archived': '已归档'
        }
        return status_map.get(self.status, self.status)
    
    def get_period_type_display(self):
        type_map = {
            'annual': '年度',
            'semiannual': '半年度',
            'quarterly': '季度',
            'monthly': '月度'
        }
        return type_map.get(self.period_type, self.period_type)
    
    def is_application_open(self):
        if not self.application_start_date or not self.application_end_date:
            return False
        today = datetime.utcnow().date()
        return self.application_start_date <= today <= self.application_end_date
    
    def is_review_open(self):
        if not self.review_start_date or not self.review_end_date:
            return False
        today = datetime.utcnow().date()
        return self.review_start_date <= today <= self.review_end_date
    
    def is_publicity_open(self):
        if not self.publicity_start_date or not self.publicity_end_date:
            return False
        today = datetime.utcnow().date()
        return self.publicity_start_date <= today <= self.publicity_end_date

class ScoringRule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    cycle_id = db.Column(db.Integer, db.ForeignKey('performance_cycle.id'), nullable=False)
    
    rule_type = db.Column(db.String(20), nullable=False)
    category = db.Column(db.String(100))
    sub_category = db.Column(db.String(100))
    level = db.Column(db.String(100))
    
    base_score = db.Column(db.Float, default=0.0)
    max_score = db.Column(db.Float)
    min_score = db.Column(db.Float, default=0.0)
    weight = db.Column(db.Float, default=1.0)
    
    description = db.Column(db.Text)
    conditions = db.Column(db.Text)
    
    is_active = db.Column(db.Boolean, default=True)
    sort_order = db.Column(db.Integer, default=0)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    application_items = db.relationship('PerformanceApplicationItem', backref='rule', lazy='dynamic')
    
    def get_rule_type_display(self):
        from config import Config
        type_map = {
            'paper': '论文',
            'patent': '专利',
            'award': '奖项',
            'project': '项目',
            'teaching': '教学',
            'service': '服务',
            'other': '其他'
        }
        return type_map.get(self.rule_type, self.rule_type)
    
    def calculate_score(self, *args, **kwargs):
        score = self.base_score
        if self.max_score and score > self.max_score:
            score = self.max_score
        if self.min_score and score < self.min_score:
            score = self.min_score
        return score * self.weight

class PerformanceApplication(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    cycle_id = db.Column(db.Integer, db.ForeignKey('performance_cycle.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    status = db.Column(db.String(20), default='draft')
    submitted_at = db.Column(db.DateTime)
    submitted_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    notes = db.Column(db.Text)
    admin_notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    items = db.relationship('PerformanceApplicationItem', backref='application', lazy='dynamic', cascade='all, delete-orphan')
    reviews = db.relationship('PerformanceReview', backref='application', lazy='dynamic', cascade='all, delete-orphan')
    score = db.relationship('PerformanceScore', backref='application', uselist=False, cascade='all, delete-orphan')
    
    def get_status_display(self):
        from config import Config
        status_map = {
            'draft': '草稿',
            'submitted': '已提交',
            'under_review': '审核中',
            'approved': '已通过',
            'rejected': '已驳回',
            'publicity': '公示中'
        }
        return status_map.get(self.status, self.status)
    
    def get_total_score(self):
        total = 0.0
        for item in self.items:
            if item.final_score is not None:
                total += item.final_score
            elif item.calculated_score is not None:
                total += item.calculated_score
        return total
    
    def can_edit(self):
        return self.status in ['draft', 'rejected']
    
    def can_submit(self):
        return self.status == 'draft'

class PerformanceApplicationItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey('performance_application.id'), nullable=False)
    rule_id = db.Column(db.Integer, db.ForeignKey('scoring_rule.id'))
    achievement_id = db.Column(db.Integer, db.ForeignKey('achievement.id'))
    
    item_type = db.Column(db.String(20))
    title = db.Column(db.String(500), nullable=False)
    authors = db.Column(db.String(500))
    publication = db.Column(db.String(200))
    publish_date = db.Column(db.Date)
    
    description = db.Column(db.Text)
    evidence_path = db.Column(db.String(500))
    
    declared_score = db.Column(db.Float, default=0.0)
    calculated_score = db.Column(db.Float)
    final_score = db.Column(db.Float)
    
    is_approved = db.Column(db.Boolean)
    score_comment = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def get_item_type_display(self):
        from config import Config
        type_map = {
            'paper': '论文',
            'patent': '专利',
            'award': '奖项',
            'project': '项目',
            'teaching': '教学',
            'service': '服务',
            'other': '其他'
        }
        return type_map.get(self.item_type, self.item_type)

class PerformanceReview(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey('performance_application.id'), nullable=False)
    reviewer_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    review_result = db.Column(db.String(20), default='pending')
    review_comment = db.Column(db.Text)
    
    score_adjustment = db.Column(db.Float, default=0.0)
    adjustment_reason = db.Column(db.Text)
    
    reviewed_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    reviewer = db.relationship('User', backref='performance_reviews', foreign_keys=[reviewer_id])
    
    def get_review_result_display(self):
        from config import Config
        result_map = {
            'pending': '待审核',
            'approved': '通过',
            'rejected': '驳回',
            'needs_modification': '需修改'
        }
        return result_map.get(self.review_result, self.review_result)

class PerformanceScore(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    cycle_id = db.Column(db.Integer, db.ForeignKey('performance_cycle.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    application_id = db.Column(db.Integer, db.ForeignKey('performance_application.id'))
    
    total_score = db.Column(db.Float, default=0.0)
    paper_score = db.Column(db.Float, default=0.0)
    patent_score = db.Column(db.Float, default=0.0)
    award_score = db.Column(db.Float, default=0.0)
    project_score = db.Column(db.Float, default=0.0)
    teaching_score = db.Column(db.Float, default=0.0)
    service_score = db.Column(db.Float, default=0.0)
    other_score = db.Column(db.Float, default=0.0)
    
    rank = db.Column(db.Integer)
    percentile = db.Column(db.Float)
    grade = db.Column(db.String(20))
    
    calculation_note = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    user = db.relationship('User', backref='performance_scores', foreign_keys=[user_id])
    reward = db.relationship('PerformanceReward', backref='score', uselist=False)
    
    def get_grade_display(self):
        grade_map = {
            'excellent': '优秀',
            'good': '良好',
            'qualified': '合格',
            'unqualified': '不合格'
        }
        return grade_map.get(self.grade, self.grade)

class PerformancePublicity(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    cycle_id = db.Column(db.Integer, db.ForeignKey('performance_cycle.id'), nullable=False)
    
    status = db.Column(db.String(20), default='pending')
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    
    publicity_content = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    objections = db.relationship('PerformancePublicityObjection', backref='publicity', lazy='dynamic', cascade='all, delete-orphan')
    
    def get_status_display(self):
        from config import Config
        status_map = {
            'pending': '待公示',
            'public': '公示中',
            'objected': '有异议',
            'resolved': '已解决'
        }
        return status_map.get(self.status, self.status)
    
    def is_active(self):
        if not self.start_date or not self.end_date:
            return False
        today = datetime.utcnow().date()
        return self.start_date <= today <= self.end_date and self.status == 'public'

class PerformancePublicityObjection(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    publicity_id = db.Column(db.Integer, db.ForeignKey('performance_publicity.id'), nullable=False)
    objector_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    target_user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    content = db.Column(db.Text, nullable=False)
    evidence_path = db.Column(db.String(500))
    
    status = db.Column(db.String(20), default='pending')
    response = db.Column(db.Text)
    responder_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    responded_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    objector = db.relationship('User', backref='publicity_objections', foreign_keys=[objector_id])
    target_user = db.relationship('User', backref='objection_targets', foreign_keys=[target_user_id])
    
    def get_status_display(self):
        status_map = {
            'pending': '待处理',
            'investigating': '调查中',
            'resolved': '已解决',
            'dismissed': '驳回'
        }
        return status_map.get(self.status, self.status)

class PerformanceReward(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    cycle_id = db.Column(db.Integer, db.ForeignKey('performance_cycle.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    score_id = db.Column(db.Integer, db.ForeignKey('performance_score.id'))
    
    base_amount = db.Column(db.Float, default=0.0)
    performance_bonus = db.Column(db.Float, default=0.0)
    special_award = db.Column(db.Float, default=0.0)
    deduction = db.Column(db.Float, default=0.0)
    total_amount = db.Column(db.Float, default=0.0)
    
    tax_amount = db.Column(db.Float, default=0.0)
    net_amount = db.Column(db.Float, default=0.0)
    
    status = db.Column(db.String(20), default='pending')
    
    calculated_at = db.Column(db.DateTime)
    approved_at = db.Column(db.DateTime)
    approved_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    issued_at = db.Column(db.DateTime)
    
    payment_reference = db.Column(db.String(100))
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    user = db.relationship('User', backref='performance_rewards', foreign_keys=[user_id])
    
    def get_status_display(self):
        from config import Config
        status_map = {
            'pending': '待计算',
            'calculated': '已计算',
            'approved': '已审批',
            'issued': '已发放',
            'cancelled': '已取消'
        }
        return status_map.get(self.status, self.status)
    
    def calculate_total(self):
        self.total_amount = (
            self.base_amount + 
            self.performance_bonus + 
            self.special_award - 
            self.deduction
        )
        return self.total_amount

class SystemConfig(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    config_key = db.Column(db.String(100), unique=True, nullable=False)
    config_value = db.Column(db.Text, nullable=False)
    config_type = db.Column(db.String(20), default='string')
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    @staticmethod
    def get(key, default=None):
        config = SystemConfig.query.filter_by(config_key=key).first()
        if config is None:
            return default
        if config.config_type == 'int':
            return int(config.config_value)
        elif config.config_type == 'float':
            return float(config.config_value)
        elif config.config_type == 'bool':
            return config.config_value.lower() in ('true', '1', 'yes')
        return config.config_value

    @staticmethod
    def set(key, value, config_type='string', description=None):
        config = SystemConfig.query.filter_by(config_key=key).first()
        if config is None:
            config = SystemConfig(config_key=key)
        config.config_value = str(value)
        config.config_type = config_type
        if description:
            config.description = description
        db.session.add(config)
        db.session.commit()
        return config

    @staticmethod
    def get_all():
        configs = SystemConfig.query.order_by(SystemConfig.config_key).all()
        return {c.config_key: c for c in configs}

class RewardConfig:
    BASE_AMOUNT = 'reward.base_amount'
    EXCELLENT_BONUS = 'reward.bonus.excellent'
    GOOD_BONUS = 'reward.bonus.good'
    QUALIFIED_BONUS = 'reward.bonus.qualified'
    TAX_THRESHOLD = 'reward.tax.threshold'
    TAX_RATE = 'reward.tax.rate'

    DEFAULTS = {
        BASE_AMOUNT: (5000.0, 'float', '绩效奖励基础金额（元）'),
        EXCELLENT_BONUS: (3000.0, 'float', '优秀绩效奖金（元）'),
        GOOD_BONUS: (2000.0, 'float', '良好绩效奖金（元）'),
        QUALIFIED_BONUS: (1000.0, 'float', '合格绩效奖金（元）'),
        TAX_THRESHOLD: (5000.0, 'float', '计税起征点（元）'),
        TAX_RATE: (0.2, 'float', '税率（小数）'),
    }

    @staticmethod
    def initialize_defaults():
        for key, (value, config_type, description) in RewardConfig.DEFAULTS.items():
            existing = SystemConfig.query.filter_by(config_key=key).first()
            if not existing:
                SystemConfig.set(key, value, config_type, description)

    @staticmethod
    def get_base_amount():
        return SystemConfig.get(RewardConfig.BASE_AMOUNT, RewardConfig.DEFAULTS[RewardConfig.BASE_AMOUNT][0])

    @staticmethod
    def get_bonus_by_grade(grade):
        bonus_map = {
            'excellent': SystemConfig.get(RewardConfig.EXCELLENT_BONUS, RewardConfig.DEFAULTS[RewardConfig.EXCELLENT_BONUS][0]),
            'good': SystemConfig.get(RewardConfig.GOOD_BONUS, RewardConfig.DEFAULTS[RewardConfig.GOOD_BONUS][0]),
            'qualified': SystemConfig.get(RewardConfig.QUALIFIED_BONUS, RewardConfig.DEFAULTS[RewardConfig.QUALIFIED_BONUS][0]),
            'unqualified': 0.0,
        }
        return bonus_map.get(grade, 0.0)

    @staticmethod
    def calculate_tax(total_amount):
        threshold = SystemConfig.get(RewardConfig.TAX_THRESHOLD, RewardConfig.DEFAULTS[RewardConfig.TAX_THRESHOLD][0])
        rate = SystemConfig.get(RewardConfig.TAX_RATE, RewardConfig.DEFAULTS[RewardConfig.TAX_RATE][0])
        if total_amount > threshold:
            return total_amount * rate
        return 0.0
