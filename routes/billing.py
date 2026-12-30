"""
Billing and Point of Sale (POS) Blueprint for MediStock
Handles Multi-Medicine Line Invoicing, FEFO Stock Deduction,
Configurable Taxes & Discounts, Payment Methods (Cash/UPI/Card),
and Printable PDF-Style Invoice Generation.
"""

from datetime import date, datetime
import csv
import io
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify, Response
from routes.auth import login_required
from db import query_db, execute_db, get_db
from services.stock_service import dispatch_stock_fefo

billing_bp = Blueprint('billing', __name__)

def number_to_words_inr(number):
    """Simple Indian Currency Amount in Words Converter for Receipts."""
    units = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten",
             "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"]
    tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]
    
    def convert_below_thousand(n):
        res = ""
        if n >= 100:
            res += units[n // 100] + " Hundred "
            n %= 100
        if n >= 20:
            res += tens[n // 10] + " "
            n %= 10
        if n > 0:
            res += units[n] + " "
        return res.strip()

    num = int(round(number))
    if num == 0:
        return "Zero Rupees Only"
        
    parts = []
    if num >= 10000000: # Crores
        parts.append(convert_below_thousand(num // 10000000) + " Crore")
        num %= 10000000
    if num >= 100000: # Lakhs
        parts.append(convert_below_thousand(num // 100000) + " Lakh")
        num %= 100000
    if num >= 1000: # Thousands
        parts.append(convert_below_thousand(num // 1000) + " Thousand")
        num %= 1000
    if num > 0:
        parts.append(convert_below_thousand(num))
        
    return " ".join(parts).strip() + " Rupees Only"

def get_next_invoice_number():
    """Generates sequential invoice numbers like INV-2026-0001."""
    year = date.today().year
    res = query_db("SELECT COUNT(*) AS cnt FROM bills", one=True)
    cnt = (res['cnt'] if res else 0) + 1
    return f"INV-{year}-{cnt:04d}"

@billing_bp.route('/billing/pos', methods=['GET', 'POST'])
@login_required
def pos_checkout():
    """
    Point of Sale (POS) Checkout Screen:
    Allows adding multiple medicines, automatic subtotal/discount/tax calculation,
    payment selection (Cash, UPI, Card), and FEFO stock deduction.
    """
    today_str = date.today().strftime('%Y-%m-%d')
    
    if request.method == 'POST':
        customer_name = request.form.get('customer_name', '').strip() or 'Cash Customer'
        customer_phone = request.form.get('customer_phone', '').strip()
        doctor_name = request.form.get('doctor_name', '').strip()
        payment_method = request.form.get('payment_method', 'CASH').upper()
        payment_ref = request.form.get('payment_ref', '').strip()
        
        try:
            discount_pct = float(request.form.get('discount_percentage', 0.0))
            tax_pct = float(request.form.get('tax_percentage', 5.0))
        except ValueError:
            discount_pct = 0.0
            tax_pct = 5.0
            
        medicine_ids = request.form.getlist('medicine_id[]')
        quantities = request.form.getlist('quantity[]')
        
        if not medicine_ids or len(medicine_ids) == 0:
            flash("Please add at least one medicine to the bill.", 'danger')
            return redirect(url_for('billing.pos_checkout'))
            
        # Group and parse items
        items_to_bill = []
        for mid, q_str in zip(medicine_ids, quantities):
            try:
                med_id = int(mid)
                qty = int(q_str)
                if qty <= 0:
                    continue
                items_to_bill.append({'medicine_id': med_id, 'quantity': qty})
            except (ValueError, TypeError):
                continue
                
        if not items_to_bill:
            flash("No valid medicine quantities specified.", 'danger')
            return redirect(url_for('billing.pos_checkout'))

        user_id = session.get('user_id')
        invoice_no = get_next_invoice_number()
        conn = get_db()
        
        try:
            # 1. First Pass: Validate and calculate item prices & check non-expired stock
            calculated_lines = []
            subtotal = 0.0
            
            for item in items_to_bill:
                med_id = item['medicine_id']
                req_qty = item['quantity']
                
                # Query medicine details & selling price from earliest available non-expired batch
                med_info = query_db("""
                    SELECT m.id, m.name, m.name_kn, m.unit,
                           COALESCE(SUM(b.current_quantity), 0) AS available_stock,
                           MIN(b.selling_price) AS unit_price
                    FROM medicines m
                    LEFT JOIN medicine_batches b ON m.id = b.medicine_id 
                         AND b.expiry_date >= %s 
                         AND b.current_quantity > 0
                    WHERE m.id = %s AND m.is_active = 1
                    GROUP BY m.id, m.name, m.name_kn, m.unit
                """, (today_str, med_id), one=True)
                
                if not med_info or med_info['available_stock'] < req_qty:
                    avail = med_info['available_stock'] if med_info else 0
                    name_display = f"{med_info['name']} ({med_info['name_kn']})" if med_info and med_info['name_kn'] else (med_info['name'] if med_info else 'Medicine')
                    raise ValueError(f"Insufficient non-expired stock for {name_display}! Requested: {req_qty}, Available: {avail}.")
                    
                price = float(med_info['unit_price'] or 0.0)
                line_total = round(price * req_qty, 2)
                subtotal += line_total
                
                calculated_lines.append({
                    'medicine_id': med_id,
                    'quantity': req_qty,
                    'unit_price': price,
                    'line_total': line_total,
                    'name': med_info['name']
                })
                
            # 2. Financial totals
            subtotal = round(subtotal, 2)
            discount_amount = round(subtotal * (discount_pct / 100.0), 2)
            taxable_amount = max(0.0, subtotal - discount_amount)
            tax_amount = round(taxable_amount * (tax_pct / 100.0), 2)
            grand_total = round(taxable_amount + tax_amount, 2)
            
            # 3. Insert into bills table
            insert_bill_sql = """
                INSERT INTO bills 
                (invoice_no, customer_name, customer_phone, doctor_name, subtotal, 
                 discount_percentage, discount_amount, tax_percentage, tax_amount, 
                 grand_total, payment_method, payment_ref, created_by)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            bill_id, _ = execute_db(insert_bill_sql, (
                invoice_no, customer_name, customer_phone, doctor_name, subtotal,
                discount_pct, discount_amount, tax_pct, tax_amount,
                grand_total, payment_method, payment_ref, user_id
            ), commit=False)
            
            # 4. For each line, deduct stock using FEFO and record bill_items
            for line in calculated_lines:
                dispatch_res = dispatch_stock_fefo(
                    medicine_id=line['medicine_id'],
                    requested_qty=line['quantity'],
                    reason=f"POS Sale Invoice #{invoice_no}",
                    reference_no=invoice_no,
                    user_id=user_id
                )
                
                # Insert bill_items records for the batches deducted
                for batch_deduct in dispatch_res['details']:
                    batch_id = batch_deduct['batch_id']
                    qty_deducted = batch_deduct['deducted']
                    unit_p = line['unit_price']
                    item_total = round(unit_p * qty_deducted, 2)
                    
                    execute_db("""
                        INSERT INTO bill_items (bill_id, medicine_id, batch_id, quantity, unit_price, total_price)
                        VALUES (%s, %s, %s, %s, %s, %s)
                    """, (bill_id, line['medicine_id'], batch_id, qty_deducted, unit_p, item_total), commit=False)
                    
            # Commit the full invoice and stock movement transaction
            conn.commit()
            flash(f"Invoice {invoice_no} generated successfully! Grand Total: ₹{grand_total:.2f}", 'success')
            return redirect(url_for('billing.view_invoice', bill_id=bill_id))
            
        except ValueError as ve:
            conn.rollback()
            flash(f"Billing Error: {str(ve)}", 'danger')
            return redirect(url_for('billing.pos_checkout'))
        except Exception as ex:
            conn.rollback()
            flash(f"System billing error: {str(ex)}", 'danger')
            return redirect(url_for('billing.pos_checkout'))

    # GET Request: Prepare medicine list with selling prices and Kannada names
    medicines = query_db("""
        SELECT m.id, m.name, m.name_kn, m.generic_name, m.category, m.unit, m.min_stock_level,
               COALESCE(SUM(b.current_quantity), 0) AS available_stock,
               COALESCE(MIN(b.selling_price), 0.0) AS selling_price
        FROM medicines m
        LEFT JOIN medicine_batches b ON m.id = b.medicine_id 
             AND b.expiry_date >= %s 
             AND b.current_quantity > 0
        WHERE m.is_active = 1
        GROUP BY m.id, m.name, m.name_kn, m.generic_name, m.category, m.unit, m.min_stock_level
        ORDER BY m.name ASC
    """, [today_str])
    
    suggested_inv = get_next_invoice_number()
    
    return render_template(
        'billing_pos.html',
        medicines=medicines,
        suggested_inv=suggested_inv,
        today=date.today()
    )

@billing_bp.route('/billing/invoice/<int:bill_id>')
@login_required
def view_invoice(bill_id):
    """
    Renders clean, printable PDF-style tax invoice with bilingual items & hospital header.
    """
    bill = query_db("""
        SELECT b.*, u.full_name AS staff_name
        FROM bills b
        LEFT JOIN users u ON b.created_by = u.id
        WHERE b.id = %s
    """, (bill_id,), one=True)
    
    if not bill:
        flash("Invoice not found.", 'danger')
        return redirect(url_for('billing.pos_checkout'))
        
    items = query_db("""
        SELECT bi.*, m.name AS medicine_name, m.name_kn, m.generic_name, m.unit,
               mb.batch_number, mb.expiry_date
        FROM bill_items bi
        JOIN medicines m ON bi.medicine_id = m.id
        JOIN medicine_batches mb ON bi.batch_id = mb.id
        WHERE bi.bill_id = %s
        ORDER BY bi.id ASC
    """, (bill_id,))
    
    # Calculate tax components (CGST 2.5% + SGST 2.5% for 5% GST)
    half_tax_rate = float(bill['tax_percentage']) / 2.0
    half_tax_amount = round(float(bill['tax_amount']) / 2.0, 2)
    amount_in_words = number_to_words_inr(bill['grand_total'])
    
    return render_template(
        'billing_invoice.html',
        bill=bill,
        items=items,
        half_tax_rate=half_tax_rate,
        half_tax_amount=half_tax_amount,
        amount_in_words=amount_in_words
    )

@billing_bp.route('/billing/history')
@login_required
def sales_history():
    """
    Sales History & Daily Revenue Report with filtering by date, customer, payment method.
    """
    search_q = request.args.get('q', '').strip()
    payment_method = request.args.get('payment_method', '').strip()
    date_filter = request.args.get('date', '').strip()
    
    today_str = date.today().strftime('%Y-%m-%d')
    
    # Daily metrics for KPI cards
    today_stats = query_db("""
        SELECT 
            COALESCE(SUM(grand_total), 0) AS today_revenue,
            COUNT(id) AS today_invoices,
            COALESCE(AVG(grand_total), 0) AS avg_bill_value
        FROM bills
        WHERE DATE(created_at) = %s
    """, [today_str], one=True)
    
    today_units = query_db("""
        SELECT COALESCE(SUM(bi.quantity), 0) AS units_sold
        FROM bill_items bi
        JOIN bills b ON bi.bill_id = b.id
        WHERE DATE(b.created_at) = %s
    """, [today_str], one=True)
    
    # Base history query
    sql = """
        SELECT b.*, u.full_name AS staff_name,
               (SELECT COUNT(*) FROM bill_items WHERE bill_id = b.id) AS item_count,
               (SELECT COALESCE(SUM(quantity), 0) FROM bill_items WHERE bill_id = b.id) AS total_units
        FROM bills b
        LEFT JOIN users u ON b.created_by = u.id
        WHERE 1 = 1
    """
    params = []
    
    if search_q:
        sql += " AND (b.invoice_no LIKE %s OR b.customer_name LIKE %s OR b.customer_phone LIKE %s)"
        pat = f"%{search_q}%"
        params.extend([pat, pat, pat])
        
    if payment_method:
        sql += " AND b.payment_method = %s"
        params.append(payment_method)
        
    if date_filter:
        sql += " AND DATE(b.created_at) = %s"
        params.append(date_filter)
        
    sql += " ORDER BY b.created_at DESC LIMIT 100"
    bills = query_db(sql, params)
    
    return render_template(
        'billing_history.html',
        bills=bills,
        stats={
            'today_revenue': today_stats['today_revenue'] if today_stats else 0.0,
            'today_invoices': today_stats['today_invoices'] if today_stats else 0,
            'today_units': today_units['units_sold'] if today_units else 0,
            'avg_bill_value': today_stats['avg_bill_value'] if today_stats else 0.0
        },
        search_query=search_q,
        selected_method=payment_method,
        selected_date=date_filter,
        today=today_str
    )

@billing_bp.route('/billing/export-csv')
@login_required
def export_sales_csv():
    """Downloadable sales history CSV report."""
    output = io.StringIO()
    writer = csv.writer(output)
    today_str = date.today().strftime('%Y-%m-%d')
    
    writer.writerow([
        'Invoice No', 'Date & Time', 'Customer Name', 'Customer Phone', 
        'Doctor Name', 'Subtotal (INR)', 'Discount (%)', 'Discount (INR)',
        'Tax (%)', 'Tax (INR)', 'Grand Total (INR)', 'Payment Mode', 'Reference'
    ])
    
    bills = query_db("SELECT * FROM bills ORDER BY created_at DESC")
    for b in bills:
        writer.writerow([
            b['invoice_no'], str(b['created_at']), b['customer_name'], b['customer_phone'] or '-',
            b['doctor_name'] or '-', b['subtotal'], b['discount_percentage'], b['discount_amount'],
            b['tax_percentage'], b['tax_amount'], b['grand_total'], b['payment_method'], b['payment_ref'] or '-'
        ])
        
    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment;filename=medistock_sales_report_{today_str}.csv"}
    )

