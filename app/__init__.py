from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from flask_mail import Mail
from config import Config
import os

db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
mail = Mail()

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
    
    app.register_blueprint(auth, url_prefix='/auth')
    app.register_blueprint(project, url_prefix='/project')
    app.register_blueprint(budget, url_prefix='/budget')
    app.register_blueprint(achievement, url_prefix='/achievement')
    app.register_blueprint(equipment, url_prefix='/equipment')
    app.register_blueprint(notification, url_prefix='/notification')
    app.register_blueprint(main)
    
    with app.app_context():
        db.create_all()
        
    return app

from app.models import User

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))
