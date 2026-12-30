"""
Inventory and Stock Management Routes for MediStock
Handles Batch Operations, FEFO Dispatch, Expiry Tracking, and Low Stock Alerts.
"""

from datetime import date
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from routes.auth import login_required
from db import query_db, execute_db
from services.stock_service import (
    add_stock_batch, 
    dispatch_stock_fefo, 
    adjust_stock_quantity,
    get_low_stock_medicines,
    get_medicine_stock_summary
)
from services.expiry_service import get_annotated_batches, get_expiry_summary

inventory_bp = Blueprint('inventory', __name__)

@inventory_bp.route('/inventory')
@login_required
def list_batches():
    """
    Displays full batch inventory with filtering and search.
    """
    search_q = request.args.get('q', '').strip()
    status_filter = request.args.get('status', '').strip()
    medicine_filter = request.args.get('medicine_id', type=int)
    
    batches = get_annotated_batches(medicine_id=medicine_filter)
    
    # Filter search
    if search_q:
        q_lower = search_q.lower()
        batches = [b for b in batches if 
                   q_lower in b['batch_number'].lower() or 
                   q_lower in b['medicine_name'].lower() or 
                   q_lower in b['generic_name'].lower()]
                   
    # Filter status
    if status_filter:
        batches = [b for b in batches if b['status'] == status_filter]
        
    # Active medicines for dispatch / add batch dropdowns
    active_medicines = query_db("SELECT id, name, generic_name, unit, min_stock_level FROM medicines WHERE is_active = 1 ORDER BY name ASC")
    
    return render_template(
        'inventory.html',
        batches=batches,
        medicines=active_medicines,
        search_query=search_q,
        selected_status=status_filter,
        selected_medicine_id=medicine_filter
    )

@inventory_bp.route('/inventory/add-batch', methods=['GET', 'POST'])
@login_required
def add_batch():
    """
    Add a new stock batch for a medicine.
    """
    if request.method == 'POST':
        med_id = request.form.get('medicine_id', type=int)
        batch_number = request.form.get('batch_number', '').strip()
        quantity = request.form.get('quantity', type=int)
        purchase_date = request.form.get('purchase_date', '').strip()
        expiry_date = request.form.get('expiry_date', '').strip()
        purchase_price = request.form.get('purchase_price', type=float)
        selling_price = request.form.get('selling_price', type=float)
        reference_no = request.form.get('reference_no', '').strip()
        
        errors = []
        if not med_id:
            errors.append("Please select a medicine.")
        if not batch_number:
            errors.append("Batch Number is required.")
        if not quantity or quantity <= 0:
            errors.append("Quantity must be greater than zero.")
        if not purchase_date:
            errors.append("Purchase Date is required.")
        if not expiry_date:
            errors.append("Expiry Date is required.")
        if purchase_price is None or purchase_price < 0:
            errors.append("Purchase Price cannot be negative.")
        if selling_price is None or selling_price < 0:
            errors.append("Selling Price cannot be negative.")
            
        if errors:
            for err in errors:
                flash(err, 'danger')
            active_medicines = query_db("SELECT id, name, unit FROM medicines WHERE is_active = 1 ORDER BY name ASC")
            return render_template('inventory.html', medicines=active_medicines, batches=get_annotated_batches())
            
        try:
            user_id = session.get('user_id')
            add_stock_batch(
                medicine_id=med_id,
                batch_number=batch_number,
                quantity=quantity,
                purchase_date=purchase_date,
                expiry_date=expiry_date,
                purchase_price=purchase_price,
                selling_price=selling_price,
                user_id=user_id,
                reference_no=reference_no
            )
            flash(f"Batch '{batch_number}' added successfully with {quantity} units!", 'success')
            return redirect(url_for('inventory.list_batches'))
        except ValueError as ve:
            flash(str(ve), 'danger')
        except Exception as ex:
            flash(f"Error adding stock batch: {str(ex)}", 'danger')
            
    return redirect(url_for('inventory.list_batches'))

@inventory_bp.route('/inventory/dispatch', methods=['POST'])
@login_required
def dispatch_stock():
    """
    Dispatch medicine stock using FEFO (First Expiry, First Out).
    Strictly forbids dispensing expired stock.
    """
    med_id = request.form.get('medicine_id', type=int)
    quantity = request.form.get('quantity', type=int)
    reason = request.form.get('reason', '').strip() or 'Patient prescription dispensing'
    reference_no = request.form.get('reference_no', '').strip()
    user_id = session.get('user_id')
    
    if not med_id or not quantity or quantity <= 0:
        flash("Valid medicine selection and positive dispatch quantity are required.", 'danger')
        return redirect(url_for('inventory.list_batches'))
        
    try:
        result = dispatch_stock_fefo(
            medicine_id=med_id,
            requested_qty=quantity,
            reason=reason,
            reference_no=reference_no,
            user_id=user_id
        )
        batch_details_str = ", ".join([f"{d['batch_number']} ({d['deducted']} units)" for d in result['details']])
        flash(f"Successfully dispatched {result['dispatched_total']} units using FEFO order: {batch_details_str}", 'success')
    except ValueError as ve:
        flash(f"Dispatch Rejected: {str(ve)}", 'danger')
    except Exception as ex:
        flash(f"Failed to dispatch stock: {str(ex)}", 'danger')
        
    return redirect(url_for('inventory.list_batches'))

@inventory_bp.route('/inventory/adjust', methods=['POST'])
@login_required
def adjust_batch():
    """
    Adjust batch stock or record disposal of expired/damaged stock.
    """
    batch_id = request.form.get('batch_id', type=int)
    new_quantity = request.form.get('new_quantity', type=int)
    movement_type = request.form.get('movement_type', 'ADJUSTMENT')
    reason = request.form.get('reason', '').strip()
    reference_no = request.form.get('reference_no', '').strip()
    user_id = session.get('user_id')
    
    if batch_id is None or new_quantity is None or new_quantity < 0:
        flash("Invalid quantity. Quantity cannot be negative.", 'danger')
        return redirect(url_for('inventory.list_batches'))
        
    if not reason:
        flash("A reason is required for manual stock adjustments or disposals.", 'danger')
        return redirect(url_for('inventory.list_batches'))
        
    try:
        success, msg = adjust_stock_quantity(
            batch_id=batch_id,
            new_quantity=new_quantity,
            movement_type=movement_type,
            reason=reason,
            reference_no=reference_no,
            user_id=user_id
        )
        flash(msg, 'success' if success else 'info')
    except Exception as ex:
        flash(f"Adjustment failed: {str(ex)}", 'danger')
        
    return redirect(url_for('inventory.list_batches'))

@inventory_bp.route('/expiry')
@login_required
def expiry_management():
    """
    Dedicated Expiry Management view:
    Categorizes batches into Expired, Expiring in 7 days, 30 days, 60 days, and Safe.
    """
    filter_cat = request.args.get('filter', '').strip()
    batches = get_annotated_batches(category_filter=filter_cat, include_zero_qty=False)
    summary = get_expiry_summary()
    
    return render_template(
        'expiry.html',
        batches=batches,
        summary=summary,
        selected_filter=filter_cat
    )

@inventory_bp.route('/low-stock')
@login_required
def low_stock_alerts():
    """
    Dedicated Low-Stock Alert view:
    Detects medicines whose non-expired available stock is below minimum requirement.
    """
    low_stock_medicines = get_low_stock_medicines()
    active_medicines = query_db("SELECT id, name, unit FROM medicines WHERE is_active = 1 ORDER BY name ASC")
    
    return render_template(
        'low_stock.html',
        medicines=low_stock_medicines,
        all_medicines=active_medicines,
        today=date.today()
    )

@inventory_bp.route('/movements')
@login_required
def movements_history():
    """
    Stock movement history audit trail (IN, OUT, ADJUSTMENT, DISPOSAL).
    """
    movement_type = request.args.get('type', '').strip()
    
    sql = """
        SELECT sm.*, b.batch_number, b.expiry_date, m.name AS medicine_name, m.unit, u.full_name AS staff_name
        FROM stock_movements sm
        JOIN medicine_batches b ON sm.batch_id = b.id
        JOIN medicines m ON b.medicine_id = m.id
        LEFT JOIN users u ON sm.performed_by = u.id
    """
    params = []
    if movement_type:
        sql += " WHERE sm.movement_type = %s"
        params.append(movement_type)
        
    sql += " ORDER BY sm.movement_date DESC LIMIT 150"
    movements = query_db(sql, params)
    
    return render_template(
        'movements.html',
        movements=movements,
        selected_type=movement_type
    )

