"""
Reports and Analytics Routes for MediStock
Generates Inventory, Low Stock, Expiry, and Movement reports with CSV Export.
"""

import csv
import io
from datetime import date, datetime
from flask import Blueprint, render_template, request, Response
from routes.auth import login_required
from db import query_db
from services.stock_service import get_medicine_stock_summary, get_low_stock_medicines
from services.expiry_service import get_annotated_batches, get_expiry_summary

reports_bp = Blueprint('reports', __name__)

@reports_bp.route('/reports')
@login_required
def index():
    """
    Renders reports central view with tabbed access to all 5 reports.
    """
    tab = request.args.get('tab', 'inventory').strip()
    
    # 1. Complete inventory summary
    inventory_data = get_medicine_stock_summary()
    
    # 2. Low-stock medicines
    low_stock_data = get_low_stock_medicines()
    
    # 3. Expired batches
    expired_data = get_annotated_batches(category_filter='EXPIRED')
    
    # 4. Upcoming expiry batches (within 60 days)
    upcoming_data = get_annotated_batches(category_filter='UPCOMING_ALL')
    
    # 5. Stock movements
    movements_data = query_db("""
        SELECT sm.*, b.batch_number, m.name AS medicine_name, u.full_name AS staff_name
        FROM stock_movements sm
        JOIN medicine_batches b ON sm.batch_id = b.id
        JOIN medicines m ON b.medicine_id = m.id
        LEFT JOIN users u ON sm.performed_by = u.id
        ORDER BY sm.movement_date DESC
        LIMIT 100
    """)
    
    return render_template(
        'reports.html',
        active_tab=tab,
        inventory_data=inventory_data,
        low_stock_data=low_stock_data,
        expired_data=expired_data,
        upcoming_data=upcoming_data,
        movements_data=movements_data,
        generated_date=datetime.now().strftime('%d %b %Y, %I:%M %p')
    )

@reports_bp.route('/reports/export-csv')
@login_required
def export_csv():
    """
    Generates and streams a downloadable CSV report based on the requested report type.
    """
    report_type = request.args.get('type', 'inventory')
    output = io.StringIO()
    writer = csv.writer(output)
    today_str = date.today().strftime('%Y-%m-%d')
    filename = f"medistock_{report_type}_report_{today_str}.csv"
    
    if report_type == 'inventory':
        writer.writerow(['Medicine ID', 'Medicine Name', 'Generic Name', 'Category', 'Manufacturer', 'Unit', 'Min Stock Level', 'Physical Stock', 'Available Stock (Non-Expired)', 'Status'])
        medicines = get_medicine_stock_summary()
        for m in medicines:
            status = 'LOW STOCK' if m['is_low_stock'] else 'SUFFICIENT'
            writer.writerow([
                m['id'], m['name'], m['generic_name'], m['category'], m['manufacturer'],
                m['unit'], m['min_stock_level'], m['total_physical_stock'], m['available_stock'], status
            ])
            
    elif report_type == 'low_stock':
        writer.writerow(['Medicine ID', 'Medicine Name', 'Generic Name', 'Category', 'Available Stock', 'Min Required Stock', 'Deficit Required', 'Unit'])
        low_meds = get_low_stock_medicines()
        for m in low_meds:
            writer.writerow([
                m['id'], m['name'], m['generic_name'], m['category'],
                m['available_stock'], m['min_stock_level'], m['deficit'], m['unit']
            ])
            
    elif report_type == 'expired':
        writer.writerow(['Batch ID', 'Medicine Name', 'Batch Number', 'Current Quantity', 'Expiry Date', 'Days Overdue', 'Purchase Price (INR)', 'Unit Loss Value (INR)'])
        expired = get_annotated_batches(category_filter='EXPIRED')
        for b in expired:
            loss = float(b['purchase_price']) * int(b['current_quantity'])
            writer.writerow([
                b['id'], b['medicine_name'], b['batch_number'], b['current_quantity'],
                str(b['expiry_date']), abs(b['days_remaining']), b['purchase_price'], f"{loss:.2f}"
            ])
            
    elif report_type == 'upcoming_expiry':
        writer.writerow(['Batch ID', 'Medicine Name', 'Batch Number', 'Current Quantity', 'Expiry Date', 'Days Remaining', 'Urgency Status', 'Selling Price (INR)'])
        upcoming = get_annotated_batches(category_filter='UPCOMING_ALL')
        for b in upcoming:
            writer.writerow([
                b['id'], b['medicine_name'], b['batch_number'], b['current_quantity'],
                str(b['expiry_date']), b['days_remaining'], b['label'], b['selling_price']
            ])
            
    elif report_type == 'movements':
        writer.writerow(['Movement ID', 'Date & Time', 'Medicine Name', 'Batch Number', 'Type', 'Quantity', 'Reason', 'Reference No', 'Staff User'])
        movements = query_db("""
            SELECT sm.*, b.batch_number, m.name AS medicine_name, u.full_name AS staff_name
            FROM stock_movements sm
            JOIN medicine_batches b ON sm.batch_id = b.id
            JOIN medicines m ON b.medicine_id = m.id
            LEFT JOIN users u ON sm.performed_by = u.id
            ORDER BY sm.movement_date DESC
        """)
        for m in movements:
            writer.writerow([
                m['id'], str(m['movement_date']), m['medicine_name'], m['batch_number'],
                m['movement_type'], m['quantity'], m['reason'], m['reference_no'] or '-', m['staff_name'] or 'System'
            ])
    else:
        writer.writerow(['Error: Unknown report type.'])
        
    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment;filename={filename}"}
    )

