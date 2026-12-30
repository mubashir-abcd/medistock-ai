"""
Integration and Route Tests for MediStock Flask Application
Verifies authentication lifecycle, session protection, validation, and error handling.
"""

import pytest
from app import create_app
from config import TestConfig

@pytest.fixture
def client():
    """Create a test client for the application."""
    test_app = create_app(TestConfig)
    with test_app.test_client() as client:
        yield client

def test_login_page_renders_cleanly(client):
    """Test that login page loads with 200 OK and contains brand and demo credentials."""
    response = client.get('/login')
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'MediStock' in html
    assert 'Sign In to Dashboard' in html
    assert 'admin123' in html

def test_unauthenticated_dashboard_redirects_to_login(client):
    """Test that accessing protected dashboard routes without session redirects to /login."""
    routes_to_test = ['/', '/dashboard', '/medicines', '/inventory', '/expiry', '/low-stock', '/reports']
    for route in routes_to_test:
        response = client.get(route, follow_redirects=False)
        assert response.status_code == 302, f"Route {route} did not redirect"
        assert '/login' in response.headers['Location']

def test_login_validation_empty_credentials(client):
    """Test that submitting empty credentials produces validation error."""
    response = client.post('/login', data={'username': '', 'password': ''}, follow_redirects=True)
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'Both username and password are required' in html

def test_logout_clears_session(client):
    """Test that logout terminates the session and redirects to /login."""
    with client.session_transaction() as sess:
        sess['user_id'] = 1
        sess['username'] = 'admin'
        sess['full_name'] = 'Pharmacy Admin'
        sess['role'] = 'admin'
        
    response = client.get('/logout', follow_redirects=True)
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'You have been logged out successfully' in html

def test_batch_validation_rules():
    """Verify backend business rules reject invalid batch data."""
    from services.stock_service import add_stock_batch
    
    # 1. Reject zero or negative quantity
    with pytest.raises(ValueError, match="Initial batch quantity must be greater than zero"):
        add_stock_batch(1, 'B-TEST', 0, '2026-01-01', '2027-01-01', 10, 20)

    # 2. Reject negative price
    with pytest.raises(ValueError, match="Prices cannot be negative"):
        add_stock_batch(1, 'B-TEST', 50, '2026-01-01', '2027-01-01', -5, 20)

    # 3. Reject expiry before or equal to purchase date
    with pytest.raises(ValueError, match="Expiry date must be later than the purchase date"):
        add_stock_batch(1, 'B-TEST', 50, '2026-06-01', '2026-01-01', 10, 20)

def test_dispatch_validation_rules():
    """Verify backend dispatch rules reject invalid dispatch quantities."""
    from services.stock_service import dispatch_stock_fefo
    
    # Reject zero or negative quantity
    with pytest.raises(ValueError, match="Dispatch quantity must be greater than zero"):
        dispatch_stock_fefo(1, 0, "Test dispatch")
        
    with pytest.raises(ValueError, match="Dispatch quantity must be greater than zero"):
        dispatch_stock_fefo(1, -10, "Test dispatch")

def test_adjust_validation_rules():
    """Verify adjusting stock rejects negative quantities."""
    from services.stock_service import adjust_stock_quantity
    
    with pytest.raises(ValueError, match="Stock quantity cannot be negative"):
        adjust_stock_quantity(1, -5, "ADJUSTMENT", "Test adjust")

