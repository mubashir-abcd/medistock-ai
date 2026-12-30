"""
Financial Analytics & Downloadable CSV / PDF Reports Routes (Phase 6).
Clearly separates actual realized financial outcomes from predicted future losses/savings.
"""

import csv
import io
from datetime import date
from flask import Blueprint, request, jsonify, Response
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from backend.db import query_all, query_one, transaction
from backend.auth import require_auth, require_role
from backend.engines.alert_engine import sync_expiry_statuses_and_alerts

reports_bp = Blueprint('ai_reports', __name__, url_prefix='/api/reports')


@reports_bp.route('/financial', methods=['GET'])
@require_role('admin', 'pharmacist')
def financial_analytics():
    branch_id = request.args.get('branch_id')
    b_filter = "AND b.branch_id = ?" if branch_id and branch_id != 'all' else ""
    s_filter = "AND s.branch_id = ?" if branch_id and branch_id != 'all' else ""
    params = [int(branch_id)] if branch_id and branch_id != 'all' else []

    with transaction() as conn:
        sync_expiry_statuses_and_alerts(conn)

    inv_summary = query_one(
        f"""
        SELECT
            ROUND(COALESCE(SUM(CASE WHEN b.is_quarantined = 0 AND b.expiry_date >= date('now') THEN b.available_quantity * b.purchase_price ELSE 0 END), 0), 2) AS total_inventory_cost_value,
            ROUND(COALESCE(SUM(CASE WHEN b.is_quarantined = 0 AND b.expiry_date >= date('now') THEN b.available_quantity * b.selling_price ELSE 0 END), 0), 2) AS total_inventory_retail_value,
            ROUND(COALESCE(SUM(CASE WHEN b.expiry_date < date('now') THEN b.available_quantity * b.purchase_price ELSE 0 END), 0), 2) AS actual_expired_stock_loss
        FROM medicine_batches b
        WHERE b.available_quantity > 0 {b_filter}
        """,
        params,
    )

    pred_loss = query_one(
        f"""
        SELECT ROUND(COALESCE(SUM(CASE WHEN rp.days_remaining >= 0 THEN rp.potential_financial_loss ELSE 0 END), 0), 2) AS predicted_expiry_loss
        FROM risk_predictions rp
        JOIN medicine_batches b ON rp.batch_id = b.id
        WHERE 1=1 {b_filter}
        """,
        params,
    )['predicted_expiry_loss']

    rec_breakdown = query_one(
        f"""
        SELECT
            ROUND(COALESCE(SUM(CASE WHEN action_type = 'SUPPLIER_RETURN' AND status IN ('PENDING', 'APPROVED') THEN estimated_recoverable_value ELSE 0 END), 0), 2) AS supplier_return_potential,
            ROUND(COALESCE(SUM(CASE WHEN action_type = 'STOCK_REDISTRIBUTION' AND status IN ('PENDING', 'APPROVED') THEN estimated_recoverable_value ELSE 0 END), 0), 2) AS redistribution_potential
        FROM recommendations b
        WHERE 1=1 {b_filter}
        """,
        params,
    )

    realized_recovery = {
        'completed_returns_credit': query_one("SELECT ROUND(COALESCE(SUM(estimated_credit), 0), 2) AS v FROM supplier_returns WHERE status = 'COMPLETED'")['v'],
        'completed_transfers_saved': query_one("SELECT ROUND(COALESCE(SUM(estimated_wastage_avoided), 0), 2) AS v FROM stock_transfers WHERE status = 'COMPLETED'")['v'],
    }

    medicine_profitability = query_all(
        f"""
        SELECT m.name AS medicine_name, m.category,
               COALESCE(SUM(si.quantity), 0) AS units_sold,
               ROUND(COALESCE(SUM(si.line_total), 0), 2) AS revenue,
               ROUND(COALESCE(SUM(si.quantity * si.purchase_price), 0), 2) AS cost_of_goods,
               ROUND(COALESCE(SUM(si.line_total - si.quantity * si.purchase_price), 0), 2) AS gross_profit
        FROM sale_items si
        JOIN sales s ON si.sale_id = s.id
        JOIN medicines m ON si.medicine_id = m.id
        WHERE 1=1 {s_filter}
        GROUP BY m.id
        ORDER BY gross_profit DESC
        LIMIT 15
        """,
        params,
    )

    category_risk = query_all(
        f"""
        SELECT m.category,
               COUNT(DISTINCT rp.batch_id) AS batches_at_risk,
               ROUND(COALESCE(SUM(rp.predicted_unsold_qty), 0), 1) AS predicted_unsold_units,
               ROUND(COALESCE(SUM(rp.potential_financial_loss), 0), 2) AS potential_loss
        FROM risk_predictions rp
        JOIN medicine_batches b ON rp.batch_id = b.id
        JOIN medicines m ON b.medicine_id = m.id
        WHERE rp.potential_financial_loss > 0 {b_filter}
        GROUP BY m.category
        ORDER BY potential_loss DESC
        """,
        params,
    )

    return jsonify({
        'actual_outcomes': {
            'total_inventory_cost_value': inv_summary['total_inventory_cost_value'],
            'total_inventory_retail_value': inv_summary['total_inventory_retail_value'],
            'actual_expired_stock_loss': inv_summary['actual_expired_stock_loss'],
            **realized_recovery,
        },
        'predicted_outcomes': {
            'predicted_expiry_losses': pred_loss,
            'potential_supplier_return_value': rec_breakdown['supplier_return_potential'],
            'potential_redistribution_value': rec_breakdown['redistribution_potential'],
            'total_potential_recoverable_value': round(
                float(rec_breakdown['supplier_return_potential']) + float(rec_breakdown['redistribution_potential']), 2
            ),
        },
        'medicine_profitability': medicine_profitability,
        'high_risk_categories': category_risk,
    })


@reports_bp.route('/export-csv', methods=['GET'])
@require_auth
def export_financial_csv():
    rows = query_all(
        """
        SELECT m.name AS medicine_name, m.category, br.name AS branch_name,
               b.batch_number, b.expiry_date, b.available_quantity, b.purchase_price,
               COALESCE(rp.predicted_unsold_qty, 0) AS predicted_unsold_qty,
               COALESCE(rp.expiry_risk_pct, 0) AS expiry_risk_pct,
               COALESCE(rp.risk_level, 'N/A') AS risk_level,
               COALESCE(rp.potential_financial_loss, 0) AS potential_financial_loss
        FROM medicine_batches b
        JOIN medicines m ON b.medicine_id = m.id
        JOIN pharmacy_branches br ON b.branch_id = br.id
        LEFT JOIN risk_predictions rp ON b.id = rp.batch_id
        WHERE b.available_quantity > 0
        ORDER BY potential_financial_loss DESC
        """
    )
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow([
        'Medicine', 'Category', 'Branch', 'Batch #', 'Expiry Date',
        'Available Qty', 'Purchase Price', 'Predicted Unsold', 'Expiry Risk %', 'Risk Level', 'Potential Loss (INR)',
    ])
    for r in rows:
        w.writerow([
            r['medicine_name'], r['category'], r['branch_name'], r['batch_number'], r['expiry_date'],
            r['available_quantity'], r['purchase_price'], r['predicted_unsold_qty'],
            r['expiry_risk_pct'], r['risk_level'], r['potential_financial_loss'],
        ])
    return Response(
        out.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': f'attachment; filename=medistock_ai_risk_report_{date.today()}.csv'},
    )


@reports_bp.route('/export-pdf', methods=['GET'])
@require_auth
def export_financial_pdf():
    rows = query_all(
        """
        SELECT m.name AS medicine_name, br.code AS branch_code, b.batch_number, b.expiry_date,
               b.available_quantity, COALESCE(rp.predicted_unsold_qty, 0) AS unsold,
               COALESCE(rp.expiry_risk_pct, 0) AS risk_pct,
               COALESCE(rp.risk_level, 'N/A') AS risk_level,
               COALESCE(rp.potential_financial_loss, 0) AS loss
        FROM medicine_batches b
        JOIN medicines m ON b.medicine_id = m.id
        JOIN pharmacy_branches br ON b.branch_id = br.id
        LEFT JOIN risk_predictions rp ON b.id = rp.batch_id
        WHERE b.available_quantity > 0
        ORDER BY loss DESC
        LIMIT 30
        """
    )

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), topMargin=28, bottomMargin=28)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"MediStock AI - Predictive Expiry & Financial Risk Report ({date.today()})", styles['Title']),
        Paragraph("Top 30 inventory batches ordered by predicted financial loss exposure.", styles['Normal']),
        Spacer(1, 12),
    ]

    table_data = [['Medicine', 'Branch', 'Batch #', 'Expiry', 'Qty', 'Pred. Unsold', 'Risk %', 'Level', 'Loss (INR)']]
    for r in rows:
        table_data.append([
            r['medicine_name'][:26], r['branch_code'], r['batch_number'], r['expiry_date'],
            str(r['available_quantity']), str(r['unsold']), f"{r['risk_pct']}%", r['risk_level'], f"{r['loss']:.2f}",
        ])

    tbl = Table(table_data, repeatRows=1)
    tbl.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0F766E')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8FAFC')]),
    ]))
    elements.append(tbl)
    doc.build(elements)

    pdf_bytes = buf.getvalue()
    return Response(
        pdf_bytes,
        mimetype='application/pdf',
        headers={'Content-Disposition': f'attachment; filename=medistock_ai_report_{date.today()}.pdf'},
    )
