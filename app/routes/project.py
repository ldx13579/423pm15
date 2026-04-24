from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from app.models import Project, ProjectDocument
from app import db
from datetime import datetime
from werkzeug.utils import secure_filename
import os
from config import Config

project = Blueprint('project', __name__)

@project.route('/')
@login_required
def list_projects():
    if current_user.is_admin() or current_user.is_secretary():
        projects = Project.query.order_by(Project.created_at.desc()).all()
    else:
        projects = Project.query.filter_by(user_id=current_user.id).order_by(Project.created_at.desc()).all()
    
    return render_template('project/list.html', projects=projects)

@project.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        start_date = request.form.get('start_date')
        end_date = request.form.get('end_date')
        total_budget = float(request.form.get('total_budget', 0))
        
        project = Project(
            title=title,
            description=description,
            user_id=current_user.id,
            total_budget=total_budget,
            status=Config.PROJECT_STATUS['DECLARATION']
        )
        
        if start_date:
            project.start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        if end_date:
            project.end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        
        db.session.add(project)
        db.session.commit()
        
        if 'documents' in request.files:
            files = request.files.getlist('documents')
            for file in files:
                if file and file.filename:
                    filename = secure_filename(file.filename)
                    upload_folder = os.path.join('uploads', 'projects', str(project.id))
                    if not os.path.exists(upload_folder):
                        os.makedirs(upload_folder)
                    file_path = os.path.join(upload_folder, filename)
                    file.save(file_path)
                    
                    doc = ProjectDocument(
                        project_id=project.id,
                        filename=filename,
                        file_path=file_path,
                        document_type='declaration',
                        stage=Config.PROJECT_STATUS['DECLARATION'],
                        user_id=current_user.id
                    )
                    db.session.add(doc)
            
            db.session.commit()
        
        flash('项目申报成功！', 'success')
        return redirect(url_for('project.detail', project_id=project.id))
    
    return render_template('project/form.html', project=None)

@project.route('/<int:project_id>')
@login_required
def detail(project_id):
    project = Project.query.get_or_404(project_id)
    
    if not current_user.is_admin() and not current_user.is_secretary() and project.user_id != current_user.id:
        flash('您无权查看此项目', 'danger')
        return redirect(url_for('project.list_projects'))
    
    documents = ProjectDocument.query.filter_by(project_id=project_id).order_by(ProjectDocument.uploaded_at.desc()).all()
    
    return render_template('project/detail.html', project=project, documents=documents)

@project.route('/<int:project_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(project_id):
    project = Project.query.get_or_404(project_id)
    
    if not current_user.is_admin() and not current_user.is_secretary() and project.user_id != current_user.id:
        flash('您无权编辑此项目', 'danger')
        return redirect(url_for('project.list_projects'))
    
    if request.method == 'POST':
        project.title = request.form.get('title')
        project.description = request.form.get('description')
        
        start_date = request.form.get('start_date')
        end_date = request.form.get('end_date')
        project.total_budget = float(request.form.get('total_budget', 0))
        
        if start_date:
            project.start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        if end_date:
            project.end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        
        if 'documents' in request.files:
            files = request.files.getlist('documents')
            for file in files:
                if file and file.filename:
                    filename = secure_filename(file.filename)
                    upload_folder = os.path.join('uploads', 'projects', str(project.id))
                    if not os.path.exists(upload_folder):
                        os.makedirs(upload_folder)
                    file_path = os.path.join(upload_folder, filename)
                    file.save(file_path)
                    
                    doc = ProjectDocument(
                        project_id=project.id,
                        filename=filename,
                        file_path=file_path,
                        document_type='additional',
                        stage=project.status,
                        user_id=current_user.id
                    )
                    db.session.add(doc)
        
        db.session.commit()
        flash('项目更新成功！', 'success')
        return redirect(url_for('project.detail', project_id=project.id))
    
    return render_template('project/form.html', project=project)

@project.route('/<int:project_id>/status', methods=['POST'])
@login_required
def change_status(project_id):
    if not current_user.is_admin() and not current_user.is_secretary():
        flash('您无权修改项目状态', 'danger')
        return redirect(url_for('project.list_projects'))
    
    project = Project.query.get_or_404(project_id)
    new_status = request.form.get('status')
    
    valid_transitions = {
        Config.PROJECT_STATUS['DECLARATION']: [Config.PROJECT_STATUS['APPROVED'], Config.PROJECT_STATUS['REJECTED']],
        Config.PROJECT_STATUS['APPROVED']: [Config.PROJECT_STATUS['MIDTERM']],
        Config.PROJECT_STATUS['MIDTERM']: [Config.PROJECT_STATUS['COMPLETED']],
    }
    
    if new_status in valid_transitions.get(project.status, []):
        project.status = new_status
        db.session.commit()
        flash(f'项目状态已更新为：{project.get_status_display()}', 'success')
    else:
        flash('无效的状态转换', 'danger')
    
    return redirect(url_for('project.detail', project_id=project.id))

@project.route('/<int:project_id>/document/<int:doc_id>/delete', methods=['POST'])
@login_required
def delete_document(project_id, doc_id):
    doc = ProjectDocument.query.get_or_404(doc_id)
    
    if not current_user.is_admin() and not current_user.is_secretary() and doc.user_id != current_user.id:
        flash('您无权删除此文档', 'danger')
        return redirect(url_for('project.detail', project_id=project_id))
    
    if os.path.exists(doc.file_path):
        os.remove(doc.file_path)
    
    db.session.delete(doc)
    db.session.commit()
    flash('文档已删除', 'success')
    
    return redirect(url_for('project.detail', project_id=project_id))
