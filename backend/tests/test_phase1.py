"""
Phase 1 Verification Tests:
- Normalized 16-table schema creation & foreign key constraints
- Demo accounts (Admin & Pharmacist) & branches seeding
- Password hashing, token auth, RBAC enforcement & audit logging
"""

import pytest
from backend.app import create_ai_app
from backend.config import TestConfig
from backend.db import create_connection


@pytest.fixture
def client(tmp_path):
    class LocalTestConfig(TestConfig):
        DB_PATH = str(tmp_path / 'test_phase1.db')
        UPLOAD_FOLDER = str(tmp_path / 'uploads')
        MODEL_DIR = str(tmp_path / 'models')

    app = create_ai_app(LocalTestConfig, initialize_db=True)
    with app.test_client() as test_client:
        yield test_client, LocalTestConfig.DB_PATH


def test_schema_tables_and_seed_data(client):
    test_client, db_path = client
    conn = create_connection(db_path)
    tables = {
        r['name']
        for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    expected = {
        'pharmacy_branches', 'users', 'suppliers', 'medicines', 'medicine_batches',
        'sales', 'sale_items', 'inventory_transactions', 'purchase_orders',
        'expiry_alerts', 'demand_forecasts', 'risk_predictions', 'recommendations',
        'stock_transfers', 'supplier_returns', 'audit_logs',
    }
    assert expected.issubset(tables)
    conn.close()

    res = test_client.get('/api/health')
    assert res.status_code == 200
    payload = res.get_json()
    assert payload['counts']['branches'] == 3
    assert payload['counts']['users'] == 2


def test_auth_login_rbac_and_user_management(client):
    test_client, _ = client

    # Unauthenticated protected route fails
    assert test_client.get('/api/branches').status_code == 401

    # Login as Pharmacist
    r_pharma = test_client.post('/api/auth/login', json={'username': 'pharmacist', 'password': 'pharma123'})
    assert r_pharma.status_code == 200
    pharma_token = r_pharma.get_json()['token']
    assert r_pharma.get_json()['user']['role'] == 'pharmacist'

    # Pharmacist cannot access admin-only user management or audit logs
    r_forbid = test_client.get('/api/users', headers={'Authorization': f'Bearer {pharma_token}'})
    assert r_forbid.status_code == 403
    r_forbid_audit = test_client.get('/api/audit-logs', headers={'Authorization': f'Bearer {pharma_token}'})
    assert r_forbid_audit.status_code == 403

    # Login as Admin
    r_admin = test_client.post('/api/auth/login', json={'username': 'admin', 'password': 'admin123'})
    assert r_admin.status_code == 200
    admin_token = r_admin.get_json()['token']
    headers = {'Authorization': f'Bearer {admin_token}'}

    # Admin can create user and inspect audit logs
    r_create = test_client.post('/api/users', json={
        'username': 'pharma2',
        'password': 'password123',
        'full_name': 'Kiran Rao',
        'role': 'pharmacist',
        'branch_id': 2,
    }, headers=headers)
    assert r_create.status_code == 201
    assert r_create.get_json()['user']['username'] == 'pharma2'

    r_logs = test_client.get('/api/audit-logs', headers=headers)
    assert r_logs.status_code == 200
    actions = [x['action'] for x in r_logs.get_json()['audit_logs']]
    assert 'USER_CREATED' in actions
    assert 'LOGIN_SUCCESS' in actions


def test_public_user_registration(client):
    test_client, _ = client

    # Public branch list works without auth
    r_br = test_client.get('/api/auth/branches')
    assert r_br.status_code == 200
    branches = r_br.get_json()['branches']
    assert len(branches) == 3

    # Self-registration always forces pharmacist role even if admin is supplied
    r_reg = test_client.post('/api/auth/register', json={
        'full_name': 'Asha Nair',
        'username': 'asha.nair',
        'email': 'asha@example.com',
        'password': 'securePassword1',
        'role': 'admin',
        'branch_id': branches[1]['id'],
    })
    assert r_reg.status_code == 201
    reg_data = r_reg.get_json()
    assert reg_data['user']['role'] == 'pharmacist'
    assert reg_data['user']['branch_id'] == branches[1]['id']
    assert reg_data['token']

    # Issued token works immediately on /api/auth/me
    r_me = test_client.get('/api/auth/me', headers={'Authorization': f"Bearer {reg_data['token']}"})
    assert r_me.status_code == 200
    assert r_me.get_json()['user']['username'] == 'asha.nair'

    # Case-insensitive duplicate username rejected
    r_dup = test_client.post('/api/auth/register', json={
        'full_name': 'Duplicate',
        'username': 'Asha.Nair',
        'password': 'securePassword2',
    })
    assert r_dup.status_code == 409

    # Short password rejected
    r_short = test_client.post('/api/auth/register', json={
        'full_name': 'Short Pass',
        'username': 'shorty',
        'password': '123',
    })
    assert r_short.status_code == 400
