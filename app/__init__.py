from flask import Flask, session, redirect, url_for, flash, request, g
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager, current_user, logout_user, login_user
from flask_mail import Mail
from config import Config
import os
from functools import wraps

db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
mail = Mail()

def check_password_version(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if current_user.is_authenticated:
            if 'password_version' not in session:
                logout_user()
                session.clear()
                flash('您的登录状态已过期，请重新登录', 'warning')
                return redirect(url_for('auth.login'))
            
            session_version = session.get('password_version')
            if session_version is None or current_user.password_version != session_version:
                logout_user()
                session.clear()
                flash('您的密码已在其他设备上修改，请重新登录', 'warning')
                return redirect(url_for('auth.login'))
        
        return f(*args, **kwargs)
    return decorated_function

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    if not os.path.exists(app.config['UPLOAD_FOLDER']):
        os.makedirs(app.config['UPLOAD_FOLDER'])
    
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    mail.init_app(app)
    
    login_manager.login_view = 'auth.login'
    login_manager.login_message = '请先登录后再访问此页面'
    
    from app.routes.auth import auth
    from app.routes.project import project
    from app.routes.budget import budget
    from app.routes.achievement import achievement
    from app.routes.equipment import equipment
    from app.routes.notification import notification
    from app.routes.main import main
    from app.routes.performance import performance
    
    for bp in [auth, project, budget, achievement, equipment, notification, main, performance]:
        bp.before_request(check_password_version)
    
    app.register_blueprint(auth, url_prefix='/auth')
    app.register_blueprint(project, url_prefix='/project')
    app.register_blueprint(budget, url_prefix='/budget')
    app.register_blueprint(achievement, url_prefix='/achievement')
    app.register_blueprint(equipment, url_prefix='/equipment')
    app.register_blueprint(notification, url_prefix='/notification')
    app.register_blueprint(performance, url_prefix='/performance')
    app.register_blueprint(main)
    
    with app.app_context():
        db.create_all()
        
    return app

from app.models import User

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))
