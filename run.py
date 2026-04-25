from app import create_app, db
from app.models import User, Project, BudgetCategory, Expense, Achievement, Equipment, EquipmentReservation, EquipmentUsage, Notification
from config import Config

app = create_app()

@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'User': User,
        'Project': Project,
        'BudgetCategory': BudgetCategory,
        'Expense': Expense,
        'Achievement': Achievement,
        'Equipment': Equipment,
        'EquipmentReservation': EquipmentReservation,
        'EquipmentUsage': EquipmentUsage,
        'Notification': Notification,
        'Config': Config
    }

@app.cli.command("init-db")
def init_db():
    db.create_all()
    print("数据库初始化完成！")

@app.cli.command("create-admin")
def create_admin():
    admin = User.query.filter_by(username='admin').first()
    if not admin:
        admin = User(
            username='admin',
            email='admin@example.com',
            role=Config.ROLE['ADMIN']
        )
        admin.set_password('admin123')
        db.session.add(admin)
        
        secretary = User(
            username='secretary',
            email='secretary@example.com',
            role=Config.ROLE['SECRETARY']
        )
        secretary.set_password('secretary123')
        db.session.add(secretary)
        
        researcher = User(
            username='researcher',
            email='researcher@example.com',
            role=Config.ROLE['RESEARCHER']
        )
        researcher.set_password('researcher123')
        db.session.add(researcher)
        
        db.session.commit()
        print("测试用户创建完成！")
        print("管理员: admin / admin123")
        print("科研秘书: secretary / secretary123")
        print("科研人员: researcher / researcher123")
    else:
        print("管理员用户已存在")

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
