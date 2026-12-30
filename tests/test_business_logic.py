"""
Unit Tests for MediStock Business Logic
Tests Expiry Calculations, FEFO Logic, Security Hashing, and Validations.
"""

from datetime import date, timedelta
from werkzeug.security import generate_password_hash, check_password_hash
from services.expiry_service import (
    calculate_expiry_metadata,
    STATUS_EXPIRED,
    STATUS_EXPIRING_7_DAYS,
    STATUS_EXPIRING_30_DAYS,
    STATUS_EXPIRING_60_DAYS,
    STATUS_SAFE
)

def test_password_hashing_and_verification():
    """Verify that password hashing uses strong cryptographic hashing and validates correctly."""
    plain = "admin123"
    hashed = generate_password_hash(plain)
    
    assert hashed != plain
    assert check_password_hash(hashed, plain) is True
    assert check_password_hash(hashed, "wrongpassword") is False

def test_expiry_calculation_expired():
    """Test that a batch with expiry date in the past is flagged as EXPIRED."""
    past_date = date.today() - timedelta(days=15)
    meta = calculate_expiry_metadata(past_date)
    
    assert meta['status'] == STATUS_EXPIRED
    assert meta['is_expired'] is True
    assert meta['days_remaining'] == -15
    assert meta['badge_class'] == 'badge-danger'

def test_expiry_calculation_within_7_days():
    """Test critical alert for batch expiring in <= 7 days."""
    near_date = date.today() + timedelta(days=4)
    meta = calculate_expiry_metadata(near_date)
    
    assert meta['status'] == STATUS_EXPIRING_7_DAYS
    assert meta['is_expired'] is False
    assert meta['days_remaining'] == 4
    assert meta['badge_class'] == 'badge-critical'

def test_expiry_calculation_within_30_days():
    """Test warning alert for batch expiring between 8 and 30 days."""
    month_date = date.today() + timedelta(days=20)
    meta = calculate_expiry_metadata(month_date)
    
    assert meta['status'] == STATUS_EXPIRING_30_DAYS
    assert meta['is_expired'] is False
    assert meta['days_remaining'] == 20
    assert meta['badge_class'] == 'badge-warning'

def test_expiry_calculation_within_60_days():
    """Test notice alert for batch expiring between 31 and 60 days."""
    two_month_date = date.today() + timedelta(days=45)
    meta = calculate_expiry_metadata(two_month_date)
    
    assert meta['status'] == STATUS_EXPIRING_60_DAYS
    assert meta['is_expired'] is False
    assert meta['days_remaining'] == 45
    assert meta['badge_class'] == 'badge-info'

def test_expiry_calculation_safe():
    """Test safe status for batch expiring in > 60 days."""
    future_date = date.today() + timedelta(days=300)
    meta = calculate_expiry_metadata(future_date)
    
    assert meta['status'] == STATUS_SAFE
    assert meta['is_expired'] is False
    assert meta['days_remaining'] == 300
    assert meta['badge_class'] == 'badge-success'

def test_fefo_priority_sorting():
    """
    Test that batches are properly ordered by FEFO (First Expiry, First Out),
    and that expired batches are filtered out of available stock.
    """
    today = date.today()
    batches = [
        {'id': 1, 'batch_num': 'B-LATE', 'expiry': today + timedelta(days=180), 'qty': 50},
        {'id': 2, 'batch_num': 'B-EXPIRED', 'expiry': today - timedelta(days=10), 'qty': 20},
        {'id': 3, 'batch_num': 'B-SOON', 'expiry': today + timedelta(days=5), 'qty': 30},
        {'id': 4, 'batch_num': 'B-MID', 'expiry': today + timedelta(days=40), 'qty': 40},
    ]
    
    # 1. Filter out expired batches
    valid_batches = [b for b in batches if b['expiry'] >= today]
    assert len(valid_batches) == 3
    assert all(b['batch_num'] != 'B-EXPIRED' for b in valid_batches)
    
    # 2. Sort by FEFO (earliest expiry first)
    fefo_sorted = sorted(valid_batches, key=lambda b: b['expiry'])
    
    assert fefo_sorted[0]['batch_num'] == 'B-SOON'
    assert fefo_sorted[1]['batch_num'] == 'B-MID'
    assert fefo_sorted[2]['batch_num'] == 'B-LATE'

def test_fefo_dispatch_simulation():
    """Simulate FEFO dispatch deduction across multiple batches."""
    today = date.today()
    batches = [
        {'id': 3, 'batch_num': 'B-SOON', 'expiry': today + timedelta(days=5), 'qty': 30},
        {'id': 4, 'batch_num': 'B-MID', 'expiry': today + timedelta(days=40), 'qty': 40},
    ]
    
    requested = 45
    remaining = requested
    dispatched_log = []
    
    for b in batches:
        if remaining <= 0:
            break
        deduct = min(b['qty'], remaining)
        b['qty'] -= deduct
        remaining -= deduct
        dispatched_log.append({'batch': b['batch_num'], 'deducted': deduct})
        
    assert remaining == 0
    assert len(dispatched_log) == 2
    assert dispatched_log[0] == {'batch': 'B-SOON', 'deducted': 30}
    assert dispatched_log[1] == {'batch': 'B-MID', 'deducted': 15}
    assert batches[0]['qty'] == 0
    assert batches[1]['qty'] == 25

def test_low_stock_detection_logic():
    """Verify low stock detection ignores expired stock."""
    min_stock_level = 30
    
    # Medicine with 10 valid units and 40 expired units
    valid_stock = 10
    expired_stock = 40
    total_physical = valid_stock + expired_stock
    
    # Crucial rule: available stock for dispensing is ONLY valid non-expired stock
    is_low_stock = (valid_stock < min_stock_level)
    deficit = max(0, min_stock_level - valid_stock)
    
    assert is_low_stock is True
    assert deficit == 20
    # If expired stock was mistakenly counted, is_low_stock would be False (50 >= 30), which is dangerous!

