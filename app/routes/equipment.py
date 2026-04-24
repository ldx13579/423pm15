from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_required, current_user
from app.models import Equipment, EquipmentReservation, EquipmentUsage, Notification
from app import db
from datetime import datetime, timedelta
from werkzeug.utils import secure_filename
import os
import json
from config import Config

equipment = Blueprint('equipment', __name__)

def check_permission(user, equipment_item):
    if user.is_admin():
        return True
    
    permission_level = equipment_item.permission_level
    if permission_level == 'researcher':
        return True
    elif permission_level == 'secretary' and (user.is_secretary() or user.is_admin()):
        return True
    elif permission_level == 'admin' and user.is_admin():
        return True
    
    return False

def check_time_conflict(equipment_id, start_time, end_time, exclude_reservation_id=None):
    conflict_reservations = EquipmentReservation.query.filter(
        EquipmentReservation.equipment_id == equipment_id,
        EquipmentReservation.status.in_(['reserved', 'in_use']),
        EquipmentReservation.start_time < end_time,
        EquipmentReservation.end_time > start_time
    )
    
    if exclude_reservation_id:
        conflict_reservations = conflict_reservations.filter(
            EquipmentReservation.id != exclude_reservation_id
        )
    
    return conflict_reservations.first() is not None

@equipment.route('/')
@login_required
def list_equipment():
    equipments = Equipment.query.order_by(Equipment.created_at.desc()).all()
    
    equipment_list = []
    for eq in equipments:
        can_reserve = check_permission(current_user, eq)
        equipment_list.append({
            'equipment': eq,
            'can_reserve': can_reserve
        })
    
    return render_template('equipment/list.html', equipment_list=equipment_list)

@equipment.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    if not current_user.is_admin():
        flash('只有管理员可以添加设备', 'danger')
        return redirect(url_for('equipment.list_equipment'))
    
    if request.method == 'POST':
        name = request.form.get('name')
        model = request.form.get('model')
        location = request.form.get('location')
        description = request.form.get('description')
        equipment_code = request.form.get('equipment_code')
        min_reservation_minutes = int(request.form.get('min_reservation_minutes', 30))
        max_reservation_days = int(request.form.get('max_reservation_days', 7))
        permission_level = request.form.get('permission_level', 'researcher')
        
        if not name:
            flash('设备名称不能为空', 'danger')
            return redirect(url_for('equipment.create'))
        
        eq = Equipment(
            name=name,
            model=model,
            location=location,
            description=description,
            equipment_code=equipment_code,
            min_reservation_minutes=min_reservation_minutes,
            max_reservation_days=max_reservation_days,
            permission_level=permission_level
        )
        
        db.session.add(eq)
        db.session.commit()
        
        flash('设备添加成功', 'success')
        return redirect(url_for('equipment.detail', equipment_id=eq.id))
    
    return render_template('equipment/form.html', equipment=None)

@equipment.route('/<int:equipment_id>')
@login_required
def detail(equipment_id):
    eq = Equipment.query.get_or_404(equipment_id)
    can_reserve = check_permission(current_user, eq)
    
    now = datetime.utcnow()
    upcoming_reservations = EquipmentReservation.query.filter(
        EquipmentReservation.equipment_id == equipment_id,
        EquipmentReservation.status.in_(['reserved', 'in_use']),
        EquipmentReservation.end_time > now
    ).order_by(EquipmentReservation.start_time).all()
    
    recent_usage = EquipmentUsage.query.filter_by(
        equipment_id=equipment_id
    ).order_by(EquipmentUsage.start_time.desc()).limit(10).all()
    
    return render_template('equipment/detail.html', 
                         equipment=eq,
                         can_reserve=can_reserve,
                         upcoming_reservations=upcoming_reservations,
                         recent_usage=recent_usage)

@equipment.route('/<int:equipment_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(equipment_id):
    if not current_user.is_admin():
        flash('只有管理员可以编辑设备', 'danger')
        return redirect(url_for('equipment.list_equipment'))
    
    eq = Equipment.query.get_or_404(equipment_id)
    
    if request.method == 'POST':
        eq.name = request.form.get('name')
        eq.model = request.form.get('model')
        eq.location = request.form.get('location')
        eq.description = request.form.get('description')
        eq.equipment_code = request.form.get('equipment_code')
        eq.min_reservation_minutes = int(request.form.get('min_reservation_minutes', 30))
        eq.max_reservation_days = int(request.form.get('max_reservation_days', 7))
        eq.permission_level = request.form.get('permission_level', 'researcher')
        eq.is_available = request.form.get('is_available') == 'on'
        
        db.session.commit()
        flash('设备信息更新成功', 'success')
        return redirect(url_for('equipment.detail', equipment_id=eq.id))
    
    return render_template('equipment/form.html', equipment=eq)

@equipment.route('/<int:equipment_id>/reserve', methods=['GET', 'POST'])
@login_required
def reserve(equipment_id):
    eq = Equipment.query.get_or_404(equipment_id)
    
    if not check_permission(current_user, eq):
        flash('您没有预约此设备的权限', 'danger')
        return redirect(url_for('equipment.detail', equipment_id=equipment_id))
    
    if not eq.is_available:
        flash('该设备当前不可预约', 'danger')
        return redirect(url_for('equipment.detail', equipment_id=equipment_id))
    
    if request.method == 'POST':
        start_date = request.form.get('start_date')
        start_time = request.form.get('start_time')
        end_date = request.form.get('end_date')
        end_time = request.form.get('end_time')
        purpose = request.form.get('purpose')
        
        try:
            start_datetime = datetime.strptime(f'{start_date} {start_time}', '%Y-%m-%d %H:%M')
            end_datetime = datetime.strptime(f'{end_date} {end_time}', '%Y-%m-%d %H:%M')
        except ValueError:
            flash('请输入有效的日期和时间', 'danger')
            return redirect(url_for('equipment.reserve', equipment_id=equipment_id))
        
        if end_datetime <= start_datetime:
            flash('结束时间必须晚于开始时间', 'danger')
            return redirect(url_for('equipment.reserve', equipment_id=equipment_id))
        
        duration_minutes = int((end_datetime - start_datetime).total_seconds() / 60)
        if duration_minutes < eq.min_reservation_minutes:
            flash(f'预约时长不能少于 {eq.min_reservation_minutes} 分钟', 'danger')
            return redirect(url_for('equipment.reserve', equipment_id=equipment_id))
        
        max_duration_minutes = eq.max_reservation_days * 24 * 60
        if duration_minutes > max_duration_minutes:
            flash(f'预约时长不能超过 {eq.max_reservation_days} 天', 'danger')
            return redirect(url_for('equipment.reserve', equipment_id=equipment_id))
        
        try:
            db.session.begin_nested()
            
            conflict = check_time_conflict(equipment_id, start_datetime, end_datetime)
            if conflict:
                db.session.rollback()
                flash('该时间段已被预约，请选择其他时间', 'danger')
                return redirect(url_for('equipment.reserve', equipment_id=equipment_id))
            
            reservation = EquipmentReservation(
                equipment_id=equipment_id,
                user_id=current_user.id,
                start_time=start_datetime,
                end_time=end_datetime,
                purpose=purpose,
                status='reserved'
            )
            
            db.session.add(reservation)
            db.session.flush()
            
            conflict_after = check_time_conflict(equipment_id, start_datetime, end_datetime, exclude_reservation_id=reservation.id)
            if conflict_after:
                db.session.rollback()
                flash('该时间段已被其他用户预约，请选择其他时间', 'danger')
                return redirect(url_for('equipment.reserve', equipment_id=equipment_id))
            
            db.session.commit()
            
            notification = Notification(
                user_id=current_user.id,
                notification_type=Config.NOTIFICATION_TYPE['EQUIPMENT_RESERVATION'],
                title=f'设备预约成功：{eq.name}',
                content=f'您已成功预约设备「{eq.name}」，预约时间：{start_datetime.strftime("%Y-%m-%d %H:%M")} 至 {end_datetime.strftime("%Y-%m-%d %H:%M")}。请按时使用设备。',
                related_type='equipment_reservation',
                related_id=reservation.id
            )
            db.session.add(notification)
            db.session.commit()
            
            flash('设备预约成功', 'success')
            return redirect(url_for('equipment.reservation_detail', reservation_id=reservation.id))
            
        except Exception as e:
            db.session.rollback()
            flash(f'预约失败：{str(e)}', 'danger')
            return redirect(url_for('equipment.reserve', equipment_id=equipment_id))
    
    return render_template('equipment/reserve.html', equipment=eq)

@equipment.route('/reservations')
@login_required
def list_reservations():
    if current_user.is_admin() or current_user.is_secretary():
        reservations = EquipmentReservation.query.order_by(EquipmentReservation.created_at.desc()).all()
    else:
        reservations = EquipmentReservation.query.filter_by(
            user_id=current_user.id
        ).order_by(EquipmentReservation.created_at.desc()).all()
    
    return render_template('equipment/reservations.html', reservations=reservations)

@equipment.route('/reservation/<int:reservation_id>')
@login_required
def reservation_detail(reservation_id):
    reservation = EquipmentReservation.query.get_or_404(reservation_id)
    
    if not current_user.is_admin() and not current_user.is_secretary() and reservation.user_id != current_user.id:
        flash('您无权查看此预约', 'danger')
        return redirect(url_for('equipment.list_reservations'))
    
    return render_template('equipment/reservation_detail.html', reservation=reservation)

@equipment.route('/reservation/<int:reservation_id>/cancel', methods=['POST'])
@login_required
def cancel_reservation(reservation_id):
    reservation = EquipmentReservation.query.get_or_404(reservation_id)
    
    if not current_user.is_admin() and not current_user.is_secretary() and reservation.user_id != current_user.id:
        flash('您无权取消此预约', 'danger')
        return redirect(url_for('equipment.list_reservations'))
    
    if reservation.status not in ['reserved']:
        flash('只能取消待执行的预约', 'danger')
        return redirect(url_for('equipment.reservation_detail', reservation_id=reservation_id))
    
    reservation.status = 'cancelled'
    db.session.commit()
    
    notification = Notification(
        user_id=reservation.user_id,
        notification_type=Config.NOTIFICATION_TYPE['EQUIPMENT_RESERVATION'],
        title=f'设备预约已取消：{reservation.equipment.name}',
        content=f'您预约的设备「{reservation.equipment.name}」已被取消。原预约时间：{reservation.start_time.strftime("%Y-%m-%d %H:%M")} 至 {reservation.end_time.strftime("%Y-%m-%d %H:%M")}。',
        related_type='equipment_reservation',
        related_id=reservation.id
    )
    db.session.add(notification)
    db.session.commit()
    
    flash('预约已取消', 'success')
    return redirect(url_for('equipment.reservation_detail', reservation_id=reservation_id))

@equipment.route('/<int:equipment_id>/start', methods=['POST'])
@login_required
def start_usage(equipment_id):
    eq = Equipment.query.get_or_404(equipment_id)
    
    if not check_permission(current_user, eq):
        flash('您没有使用此设备的权限', 'danger')
        return redirect(url_for('equipment.detail', equipment_id=equipment_id))
    
    reservation_id = request.form.get('reservation_id')
    reservation = None
    
    if reservation_id:
        reservation = EquipmentReservation.query.get(reservation_id)
        if reservation and reservation.user_id != current_user.id and not current_user.is_admin():
            flash('您不是该预约的用户', 'danger')
            return redirect(url_for('equipment.detail', equipment_id=equipment_id))
        
        if reservation and reservation.status != 'reserved':
            flash('该预约状态不正确', 'danger')
            return redirect(url_for('equipment.detail', equipment_id=equipment_id))
        
        if reservation:
            reservation.status = 'in_use'
    
    usage = EquipmentUsage(
        equipment_id=equipment_id,
        reservation_id=reservation_id if reservation else None,
        user_id=current_user.id,
        start_time=datetime.utcnow()
    )
    
    db.session.add(usage)
    db.session.commit()
    
    flash('设备已启动，开始计时', 'success')
    return redirect(url_for('equipment.usage_detail', usage_id=usage.id))

@equipment.route('/usage/<int:usage_id>')
@login_required
def usage_detail(usage_id):
    usage = EquipmentUsage.query.get_or_404(usage_id)
    
    if not current_user.is_admin() and not current_user.is_secretary() and usage.user_id != current_user.id:
        flash('您无权查看此使用记录', 'danger')
        return redirect(url_for('equipment.list_equipment'))
    
    return render_template('equipment/usage_detail.html', usage=usage)

@equipment.route('/usage/<int:usage_id>/end', methods=['POST'])
@login_required
def end_usage(usage_id):
    usage = EquipmentUsage.query.get_or_404(usage_id)
    
    if not current_user.is_admin() and not current_user.is_secretary() and usage.user_id != current_user.id:
        flash('您无权结束此使用', 'danger')
        return redirect(url_for('equipment.usage_detail', usage_id=usage_id))
    
    if usage.end_time:
        flash('此使用已经结束', 'danger')
        return redirect(url_for('equipment.usage_detail', usage_id=usage_id))
    
    usage.end_time = datetime.utcnow()
    usage.actual_minutes = int((usage.end_time - usage.start_time).total_seconds() / 60)
    usage.notes = request.form.get('notes')
    
    if usage.reservation:
        usage.reservation.status = 'completed'
    
    db.session.commit()
    
    flash(f'设备使用结束，实际使用时长：{usage.actual_minutes} 分钟', 'success')
    return redirect(url_for('equipment.usage_detail', usage_id=usage.id))

@equipment.route('/calendar/<int:equipment_id>')
@login_required
def calendar(equipment_id):
    eq = Equipment.query.get_or_404(equipment_id)
    
    start_date = request.args.get('start', datetime.utcnow().strftime('%Y-%m-%d'))
    end_date = request.args.get('end', (datetime.utcnow() + timedelta(days=30)).strftime('%Y-%m-%d'))
    
    try:
        start = datetime.strptime(start_date, '%Y-%m-%d')
        end = datetime.strptime(end_date, '%Y-%m-%d')
    except ValueError:
        start = datetime.utcnow()
        end = datetime.utcnow() + timedelta(days=30)
    
    reservations = EquipmentReservation.query.filter(
        EquipmentReservation.equipment_id == equipment_id,
        EquipmentReservation.status.in_(['reserved', 'in_use']),
        EquipmentReservation.start_time < end,
        EquipmentReservation.end_time > start
    ).all()
    
    events = []
    for res in reservations:
        events.append({
            'id': res.id,
            'title': f'{res.reserver.username} - {res.purpose[:20] if res.purpose else "已预约"}',
            'start': res.start_time.isoformat(),
            'end': res.end_time.isoformat(),
            'status': res.status
        })
    
    return jsonify(events)
