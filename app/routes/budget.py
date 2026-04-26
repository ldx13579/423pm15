from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_required, current_user
from app.models import Project, BudgetCategory, Expense
from app import db
from datetime import datetime
from werkzeug.utils import secure_filename
import os
from config import Config

budget = Blueprint('budget', __name__)

@budget.route('/')
@login_required
def list_expenses():
    if current_user.is_admin() or current_user.is_secretary():
        expenses = Expense.query.order_by(Expense.submitted_at.desc()).all()
    else:
        expenses = Expense.query.filter_by(user_id=current_user.id).order_by(Expense.submitted_at.desc()).all()
    
    return render_template('budget/list.html', expenses=expenses)

@budget.route('/submit', methods=['GET', 'POST'])
@login_required
def submit_expense():
    if request.method == 'POST':
        project_id = request.form.get('project_id')
        category_id = request.form.get('category_id')
        amount = float(request.form.get('amount', 0))
        description = request.form.get('description')
        
        project = Project.query.get(project_id)
        category = BudgetCategory.query.get(category_id)
        
        if not project or not category:
            flash('无效的项目或预算科目', 'danger')
            return redirect(url_for('budget.submit_expense'))
        
        if project.user_id != current_user.id and not current_user.is_admin() and not current_user.is_secretary():
            flash('您无权为该项目提交报销', 'danger')
            return redirect(url_for('budget.submit_expense'))
        
        if category.project_id != int(project_id):
            flash('预算科目不属于该项目', 'danger')
            return redirect(url_for('budget.submit_expense'))
        
        if not category.can_spend(amount):
            flash(f'预算不足！该科目剩余可用金额：{category.get_remaining():.2f} 元', 'danger')
            return redirect(url_for('budget.submit_expense'))
        
        if not category.freeze_amount(amount):
            flash('无法冻结预算金额', 'danger')
            return redirect(url_for('budget.submit_expense'))
        
        expense = Expense(
            project_id=project_id,
            category_id=category_id,
            user_id=current_user.id,
            amount=amount,
            description=description,
            status=Config.EXPENSE_STATUS['PENDING']
        )
        
        if 'invoice' in request.files:
            file = request.files['invoice']
            if file and file.filename:
                filename = secure_filename(file.filename)
                upload_folder = os.path.join('uploads', 'expenses', str(datetime.utcnow().strftime('%Y%m')))
                if not os.path.exists(upload_folder):
                    os.makedirs(upload_folder)
                file_path = os.path.join(upload_folder, filename)
                file.save(file_path)
                expense.invoice_path = file_path
        
        db.session.add(expense)
        db.session.commit()
        
        flash('报销单提交成功，已冻结对应预算额度', 'success')
        return redirect(url_for('budget.detail', expense_id=expense.id))
    
    if current_user.is_admin() or current_user.is_secretary():
        projects = Project.query.all()
    else:
        projects = Project.query.filter_by(user_id=current_user.id).all()
    
    return render_template('budget/form.html', expense=None, projects=projects)

@budget.route('/<int:expense_id>')
@login_required
def detail(expense_id):
    expense = Expense.query.get_or_404(expense_id)
    
    if not current_user.is_admin() and not current_user.is_secretary() and expense.user_id != current_user.id:
        flash('您无权查看此报销单', 'danger')
        return redirect(url_for('budget.list_expenses'))
    
    return render_template('budget/detail.html', expense=expense)

@budget.route('/<int:expense_id>/review', methods=['POST'])
@login_required
def review(expense_id):
    if not current_user.is_admin() and not current_user.is_secretary():
        flash('您无权审批报销单', 'danger')
        return redirect(url_for('budget.list_expenses'))
    
    expense = Expense.query.get_or_404(expense_id)
    action = request.form.get('action')
    comment = request.form.get('comment')
    
    if expense.status != Config.EXPENSE_STATUS['PENDING']:
        flash('该报销单已处理，无法再次审批', 'danger')
        return redirect(url_for('budget.detail', expense_id=expense.id))
    
    category = BudgetCategory.query.get(expense.category_id)
    
    expense.reviewed_at = datetime.utcnow()
    expense.reviewed_by = current_user.id
    expense.review_comment = comment
    
    try:
        if action == 'approve':
            expense.status = Config.EXPENSE_STATUS['APPROVED']
            if category.spend_amount(expense.amount):
                flash('报销单已批准，预算已扣除', 'success')
            else:
                if category.frozen_amount >= expense.amount:
                    category.frozen_amount -= expense.amount
                    category.used_amount += expense.amount
                    flash('报销单已批准，预算已扣除（强制修正）', 'warning')
                else:
                    db.session.rollback()
                    flash('报销单批准失败：预算冻结金额不足，请检查数据一致性', 'danger')
                    return redirect(url_for('budget.detail', expense_id=expense.id))
        else:
            expense.status = Config.EXPENSE_STATUS['REJECTED']
            if category.unfreeze_amount(expense.amount):
                flash('报销单已驳回，预算已解冻', 'warning')
            else:
                if category.used_amount >= expense.amount:
                    category.used_amount -= expense.amount
                    flash('报销单已驳回，预算已从已使用金额中退回（强制修正）', 'warning')
                elif category.frozen_amount < expense.amount:
                    max_possible = category.frozen_amount + category.used_amount
                    if max_possible >= expense.amount:
                        needed = expense.amount - category.frozen_amount
                        if category.used_amount >= needed:
                            category.used_amount -= needed
                            category.frozen_amount = 0
                        else:
                            category.frozen_amount = 0
                            category.used_amount = 0
                        flash('报销单已驳回，预算已修正（数据不一致已修复）', 'warning')
                    else:
                        category.frozen_amount = max(0, category.frozen_amount - expense.amount)
                        flash('报销单已驳回，但预算数据存在不一致，请联系管理员核查', 'danger')
                else:
                    flash('报销单已驳回，但预算解冻失败，请检查', 'warning')
        
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        flash(f'操作失败：{str(e)}', 'danger')
        return redirect(url_for('budget.detail', expense_id=expense.id))
    
    return redirect(url_for('budget.detail', expense_id=expense.id))

@budget.route('/project/<int:project_id>/budget')
@login_required
def project_budget(project_id):
    project = Project.query.get_or_404(project_id)
    
    if not current_user.is_admin() and not current_user.is_secretary() and project.user_id != current_user.id:
        flash('您无权查看此项目的预算', 'danger')
        return redirect(url_for('project.list_projects'))
    
    categories = BudgetCategory.query.filter_by(project_id=project_id).all()
    
    return render_template('budget/project_budget.html', project=project, categories=categories)

@budget.route('/project/<int:project_id>/add-category', methods=['POST'])
@login_required
def add_category(project_id):
    project = Project.query.get_or_404(project_id)
    
    if not current_user.is_admin() and not current_user.is_secretary() and project.user_id != current_user.id:
        flash('您无权修改此项目的预算', 'danger')
        return redirect(url_for('budget.project_budget', project_id=project_id))
    
    category_name = request.form.get('category_name')
    total_amount = float(request.form.get('total_amount', 0))
    
    if not category_name or total_amount <= 0:
        flash('请输入有效的预算科目名称和金额', 'danger')
        return redirect(url_for('budget.project_budget', project_id=project_id))
    
    category = BudgetCategory(
        project_id=project_id,
        category_name=category_name,
        total_amount=total_amount
    )
    
    db.session.add(category)
    db.session.commit()
    
    flash('预算科目添加成功', 'success')
    return redirect(url_for('budget.project_budget', project_id=project_id))

@budget.route('/category/<int:category_id>/edit', methods=['POST'])
@login_required
def edit_category(category_id):
    category = BudgetCategory.query.get_or_404(category_id)
    project = category.project
    
    if not current_user.is_admin() and not current_user.is_secretary() and project.user_id != current_user.id:
        flash('您无权修改此预算科目', 'danger')
        return redirect(url_for('budget.project_budget', project_id=project.id))
    
    category.category_name = request.form.get('category_name')
    new_total = float(request.form.get('total_amount', 0))
    
    if new_total < category.used_amount + category.frozen_amount:
        flash(f'预算金额不能小于已使用和已冻结的总和（{category.used_amount + category.frozen_amount:.2f} 元）', 'danger')
        return redirect(url_for('budget.project_budget', project_id=project.id))
    
    category.total_amount = new_total
    db.session.commit()
    
    flash('预算科目更新成功', 'success')
    return redirect(url_for('budget.project_budget', project_id=project.id))

@budget.route('/category/<int:category_id>/delete', methods=['POST'])
@login_required
def delete_category(category_id):
    category = BudgetCategory.query.get_or_404(category_id)
    project = category.project
    project_id = project.id
    
    if not current_user.is_admin() and not current_user.is_secretary():
        flash('只有管理员或科研秘书可以删除预算科目', 'danger')
        return redirect(url_for('budget.project_budget', project_id=project_id))
    
    if category.used_amount > 0 or category.frozen_amount > 0:
        flash('该预算科目已有使用记录，无法删除', 'danger')
        return redirect(url_for('budget.project_budget', project_id=project_id))
    
    db.session.delete(category)
    db.session.commit()
    
    flash('预算科目已删除', 'success')
    return redirect(url_for('budget.project_budget', project_id=project_id))
