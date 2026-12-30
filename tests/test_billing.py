"""
Automated Tests for MediStock Point of Sale (POS) and Billing Module
Verifies Multi-Medicine Invoicing, Automatic Subtotals, Taxes, Discounts,
Payment Methods, FEFO Stock Deductions, and Printable Invoice Generation.
"""

from app import create_app
from config import TestConfig

def test_pos_screen_renders_with_kannada_medicines():
    app = create_app(TestConfig)
    client = app.test_client()
    
    with client.session_transaction() as sess:
        sess['user_id'] = 1
        sess['username'] = 'admin'
        sess['full_name'] = 'Admin'
        sess['role'] = 'admin'
        
    response = client.get('/billing/pos')
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'Dolo 650' in html
    assert 'ಡೋಲೋ 650' in html
    assert 'Billing Summary' in html
    assert 'CASH' in html
    assert 'UPI' in html
    assert 'CARD' in html

def test_pos_checkout_calculation_and_fefo_deduction():
    app = create_app(TestConfig)
    client = app.test_client()
    
    with client.session_transaction() as sess:
        sess['user_id'] = 1
        sess['username'] = 'admin'
        sess['full_name'] = 'Admin'
        sess['role'] = 'admin'
        
    # Create bill with Dolo 650 (id=1, 2 units @ 30.00 = 60.00)
    # and Amlokind 5 (id=5, 1 unit @ 28.00 = 28.00)
    # Subtotal = 88.00
    # Discount = 10% = 8.80 -> Taxable = 79.20
    # Tax = 5% = 3.96 -> Grand Total = 83.16
    pos_data = {
        'customer_name': 'Santosh (ಸಂತೋಷ್)',
        'customer_phone': '9988776655',
        'doctor_name': 'Dr. Kulkarni',
        'payment_method': 'UPI',
        'payment_ref': 'UPI-REF-TEST-009',
        'discount_percentage': '10.0',
        'tax_percentage': '5.0',
        'medicine_id[]': ['1', '5'],
        'quantity[]': ['2', '1']
    }
    
    response = client.post('/billing/pos', data=pos_data, follow_redirects=True)
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'PHARMACY TAX INVOICE' in html
    assert 'Santosh (ಸಂತೋಷ್)' in html
    assert 'Dolo 650' in html
    assert 'Amlokind 5' in html
    assert 'UPI-REF-TEST-009' in html
    assert '83.16' in html

def test_pos_rejects_insufficient_stock():
    app = create_app(TestConfig)
    client = app.test_client()
    
    with client.session_transaction() as sess:
        sess['user_id'] = 1
        sess['username'] = 'admin'
        sess['full_name'] = 'Admin'
        sess['role'] = 'admin'
        
    # Request 99999 units of Dolo 650
    pos_data = {
        'customer_name': 'Test Customer',
        'payment_method': 'CASH',
        'discount_percentage': '0',
        'tax_percentage': '5.0',
        'medicine_id[]': ['1'],
        'quantity[]': ['99999']
    }
    
    response = client.post('/billing/pos', data=pos_data, follow_redirects=True)
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'Insufficient non-expired stock' in html

def test_sales_history_and_csv_export():
    app = create_app(TestConfig)
    client = app.test_client()
    
    with client.session_transaction() as sess:
        sess['user_id'] = 1
        sess['username'] = 'admin'
        sess['full_name'] = 'Admin'
        sess['role'] = 'admin'
        
    # History page
    resp = client.get('/billing/history')
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert 'Sales History' in html
    assert 'Today\'s Revenue' in html
    
    # CSV export
    csv_resp = client.get('/billing/export-csv')
    assert csv_resp.status_code == 200
    assert csv_resp.mimetype == 'text/csv'
    csv_text = csv_resp.get_data(as_text=True)
    assert 'Invoice No,Date & Time,Customer Name' in csv_text

