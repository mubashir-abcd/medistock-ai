"""
Automated FEFO (First Expired, First Out) Dispensing Engine.
Guarantees expired & quarantined batches are strictly blocked, allocates earliest
valid expiry batches first, warns on suboptimal manual batch overrides, and
commits all deductions and bill records in a single atomic transaction.
"""

from datetime import date, datetime
from backend.db import query_all, query_one, execute, transaction
from backend.auth import log_audit
from backend.engines.alert_engine import sync_expiry_statuses_and_alerts


def process_fefo_checkout(
    branch_id,
    items,
    customer_name='Walk-in Customer',
    customer_phone='',
    doctor_name='',
    discount_pct=0.0,
    tax_pct=5.0,
    payment_method='CASH',
    payment_ref='',
    idempotency_key=None,
    user=None,
    allow_later_batch_override=False,
):
    if not items:
        raise ValueError('At least one medicine item is required for checkout.')

    discount_pct = float(discount_pct or 0.0)
    tax_pct = float(tax_pct if tax_pct is not None else 5.0)
    if not (0.0 <= discount_pct <= 100.0):
        raise ValueError('Discount percentage must be between 0 and 100.')
    if not (0.0 <= tax_pct <= 50.0):
        raise ValueError('Tax percentage must be between 0 and 50.')

    payment_method = (payment_method or 'CASH').upper()
    if payment_method not in ('CASH', 'UPI', 'CARD'):
        raise ValueError('Payment method must be CASH, UPI, or CARD.')

    today_str = date.today().strftime('%Y-%m-%d')
    warnings = []

    with transaction() as conn:
        # Check duplicate checkout via idempotency_key
        if idempotency_key:
            existing_sale = query_one(
                "SELECT * FROM sales WHERE idempotency_key = ?",
                (idempotency_key,),
                conn=conn,
            )
            if existing_sale:
                sale_items = query_all(
                    """
                    SELECT si.*, m.name AS medicine_name, b.batch_number, b.expiry_date
                    FROM sale_items si
                    JOIN medicines m ON si.medicine_id = m.id
                    JOIN medicine_batches b ON si.batch_id = b.id
                    WHERE si.sale_id = ?
                    """,
                    (existing_sale['id'],),
                    conn=conn,
                )
                return {
                    'sale': existing_sale,
                    'items': sale_items,
                    'warnings': ['Duplicate submission detected; returned existing invoice.'],
                    'duplicate_prevented': True,
                }

        # Always synchronize expiry & quarantine status before billing
        sync_expiry_statuses_and_alerts(conn)

        allocated_lines = []
        subtotal = 0.0

        for req in items:
            med_id = int(req['medicine_id'])
            qty_needed = int(req['quantity'])
            preferred_batch_id = req.get('preferred_batch_id')
            if qty_needed <= 0:
                raise ValueError('Dispense quantity must be greater than zero.')

            med = query_one("SELECT id, name, unit FROM medicines WHERE id = ? AND is_active = 1", (med_id,), conn=conn)
            if not med:
                raise ValueError(f'Medicine ID {med_id} not found or inactive.')

            # Retrieve eligible non-expired, non-quarantined batches sorted by earliest expiry first
            valid_batches = query_all(
                """
                SELECT * FROM medicine_batches
                WHERE medicine_id = ? AND branch_id = ?
                  AND available_quantity > 0
                  AND is_quarantined = 0
                  AND expiry_date >= ?
                ORDER BY expiry_date ASC, id ASC
                """,
                (med_id, int(branch_id), today_str),
                conn=conn,
            )

            if preferred_batch_id:
                pref_id = int(preferred_batch_id)
                pref_row = query_one("SELECT * FROM medicine_batches WHERE id = ?", (pref_id,), conn=conn)
                if not pref_row or pref_row['medicine_id'] != med_id or pref_row['branch_id'] != int(branch_id):
                    raise ValueError(f'Selected batch ID {pref_id} is invalid for {med["name"]} at this branch.')
                if pref_row['is_quarantined'] or str(pref_row['expiry_date'])[:10] < today_str:
                    raise ValueError(
                        f'BLOCKED: Batch {pref_row["batch_number"]} of {med["name"]} is expired/quarantined and cannot be sold.'
                    )
                if valid_batches and valid_batches[0]['id'] != pref_id:
                    earliest = valid_batches[0]
                    warn_msg = (
                        f'FEFO Warning: Selected batch {pref_row["batch_number"]} (exp {pref_row["expiry_date"]}) '
                        f'for {med["name"]} expires later than {earliest["batch_number"]} (exp {earliest["expiry_date"]}).'
                    )
                    if not allow_later_batch_override:
                        raise ValueError(warn_msg)
                    warnings.append(warn_msg)
                    # Put preferred batch first, then fallback in FEFO order
                    valid_batches = [b for b in valid_batches if b['id'] == pref_id] + [
                        b for b in valid_batches if b['id'] != pref_id
                    ]

            total_eligible = sum(int(b['available_quantity']) for b in valid_batches)
            if total_eligible < qty_needed:
                raise ValueError(
                    f'Insufficient non-expired stock for {med["name"]}. Requested: {qty_needed}, Eligible Available: {total_eligible}.'
                )

            remaining = qty_needed
            for batch in valid_batches:
                if remaining <= 0:
                    break
                take = min(remaining, int(batch['available_quantity']))
                new_qty = int(batch['available_quantity']) - take
                if new_qty < 0:
                    raise ValueError('Negative inventory protection triggered.')

                new_status = 'DEPLETED' if new_qty == 0 else batch['stock_status']
                execute(
                    "UPDATE medicine_batches SET available_quantity = ?, stock_status = ? WHERE id = ?",
                    (new_qty, new_status, batch['id']),
                    conn=conn,
                )

                unit_price = float(batch['selling_price'])
                purchase_price = float(batch['purchase_price'])
                line_total = round(take * unit_price, 2)
                subtotal += line_total

                allocated_lines.append({
                    'medicine_id': med_id,
                    'medicine_name': med['name'],
                    'batch_id': batch['id'],
                    'batch_number': batch['batch_number'],
                    'expiry_date': batch['expiry_date'],
                    'quantity': take,
                    'unit_price': unit_price,
                    'purchase_price': purchase_price,
                    'line_total': line_total,
                    'qty_after': new_qty,
                })
                remaining -= take

        subtotal = round(subtotal, 2)
        discount_amount = round(subtotal * (discount_pct / 100.0), 2)
        taxable = max(0.0, subtotal - discount_amount)
        tax_amount = round(taxable * (tax_pct / 100.0), 2)
        grand_total = round(taxable + tax_amount, 2)

        cnt_row = query_one("SELECT COUNT(*) AS cnt FROM sales", conn=conn)
        next_num = (cnt_row['cnt'] if cnt_row else 0) + 1
        invoice_no = f"INV-{datetime.now().strftime('%Y%m')}-{next_num:05d}"

        sale_id, _ = execute(
            """
            INSERT INTO sales (
                invoice_no, branch_id, customer_name, customer_phone, doctor_name,
                subtotal, discount_pct, discount_amount, tax_pct, tax_amount, grand_total,
                payment_method, payment_ref, idempotency_key, sold_by, sale_date, is_synthetic
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (
                invoice_no,
                int(branch_id),
                customer_name or 'Walk-in Customer',
                customer_phone or '',
                doctor_name or '',
                subtotal,
                discount_pct,
                discount_amount,
                tax_pct,
                tax_amount,
                grand_total,
                payment_method,
                payment_ref or '',
                idempotency_key,
                user['id'] if user else None,
                today_str,
            ),
            conn=conn,
        )

        for line in allocated_lines:
            execute(
                """
                INSERT INTO sale_items (sale_id, medicine_id, batch_id, quantity, unit_price, purchase_price, line_total)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sale_id,
                    line['medicine_id'],
                    line['batch_id'],
                    line['quantity'],
                    line['unit_price'],
                    line['purchase_price'],
                    line['line_total'],
                ),
                conn=conn,
            )
            execute(
                """
                INSERT INTO inventory_transactions
                (branch_id, medicine_id, batch_id, tx_type, quantity_delta, quantity_after, reason, reference_no, performed_by)
                VALUES (?, ?, ?, 'FEFO_SALE', ?, ?, ?, ?, ?)
                """,
                (
                    int(branch_id),
                    line['medicine_id'],
                    line['batch_id'],
                    -line['quantity'],
                    line['qty_after'],
                    f'FEFO POS Sale ({invoice_no}) from batch {line["batch_number"]}',
                    invoice_no,
                    user['id'] if user else None,
                ),
                conn=conn,
            )

        log_audit(
            'FEFO_BILL_COMPLETED',
            'sale',
            sale_id,
            f'Invoice {invoice_no} total Rs.{grand_total:.2f} ({len(allocated_lines)} batch allocations)',
            user=user,
            conn=conn,
        )

        sale = query_one(
            """
            SELECT s.*, b.name AS branch_name, u.full_name AS cashier_name
            FROM sales s
            LEFT JOIN pharmacy_branches b ON s.branch_id = b.id
            LEFT JOIN users u ON s.sold_by = u.id
            WHERE s.id = ?
            """,
            (sale_id,),
            conn=conn,
        )
        return {
            'sale': sale,
            'items': allocated_lines,
            'warnings': warnings,
            'duplicate_prevented': False,
        }
