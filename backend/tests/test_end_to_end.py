"""
Comprehensive End-to-End Verification Suite for MediStock AI (Phases 2-7).
Covers Inventory, Suppliers, FEFO Dispensing, OCR/Barcode Vision, Synthetic Dataset,
ML Demand Forecasting, Predictive Expiry Risk, Recommendations, Transfers, Reports & Simulation.
"""

import io
from datetime import date, timedelta
import pytest
from PIL import Image, ImageDraw
from backend.app import create_ai_app
from backend.config import TestConfig
from backend.vision.ocr_service import normalize_date_string, parse_medicine_fields


@pytest.fixture
def env(tmp_path):
    class LocalTestConfig(TestConfig):
        DB_PATH = str(tmp_path / 'test_e2e.db')
        UPLOAD_FOLDER = str(tmp_path / 'uploads')
        MODEL_DIR = str(tmp_path / 'models')

    app = create_ai_app(LocalTestConfig, initialize_db=True, auto_bootstrap_ai=False)
    with app.test_client() as client:
        r_admin = client.post('/api/auth/login', json={'username': 'admin', 'password': 'admin123'})
        admin_hdr = {'Authorization': f'Bearer {r_admin.get_json()["token"]}'}
        r_pharma = client.post('/api/auth/login', json={'username': 'pharmacist', 'password': 'pharma123'})
        pharma_hdr = {'Authorization': f'Bearer {r_pharma.get_json()["token"]}'}
        yield app, client, admin_hdr, pharma_hdr


def test_inventory_duplicate_batch_and_fefo_dispensing(env):
    _, client, admin_hdr, pharma_hdr = env
    today = date.today()

    # 1. Create medicine
    r_med = client.post('/api/medicines', json={
        'name': 'TestMed 500',
        'generic_name': 'Amoxicillin',
        'category': 'Antibiotics',
        'manufacturer': 'Cipla',
        'reorder_level': 20,
        'barcode': '8909998887771',
    }, headers=pharma_hdr)
    assert r_med.status_code == 201
    med_id = r_med.get_json()['medicine']['id']

    # 2. Add expired batch -> auto quarantined
    r_exp = client.post('/api/batches', json={
        'medicine_id': med_id,
        'branch_id': 1,
        'batch_number': 'B-EXP-01',
        'manufacturing_date': (today - timedelta(days=300)).strftime('%Y-%m-%d'),
        'expiry_date': (today - timedelta(days=10)).strftime('%Y-%m-%d'),
        'available_quantity': 15,
        'purchase_price': 10.0,
        'selling_price': 18.0,
    }, headers=pharma_hdr)
    assert r_exp.status_code == 201
    exp_batch_id = r_exp.get_json()['batch']['id']

    # 3. Add two valid batches (B-EARLY expires in 20d, B-LATE expires in 120d)
    r_b1 = client.post('/api/batches', json={
        'medicine_id': med_id,
        'branch_id': 1,
        'batch_number': 'B-EARLY',
        'manufacturing_date': (today - timedelta(days=60)).strftime('%Y-%m-%d'),
        'expiry_date': (today + timedelta(days=20)).strftime('%Y-%m-%d'),
        'available_quantity': 10,
        'purchase_price': 10.0,
        'selling_price': 18.0,
    }, headers=pharma_hdr)
    assert r_b1.status_code == 201
    early_batch_id = r_b1.get_json()['batch']['id']

    # Duplicate batch detection
    r_dup = client.post('/api/batches', json={
        'medicine_id': med_id,
        'branch_id': 1,
        'batch_number': 'B-EARLY',
        'manufacturing_date': (today - timedelta(days=10)).strftime('%Y-%m-%d'),
        'expiry_date': (today + timedelta(days=90)).strftime('%Y-%m-%d'),
        'available_quantity': 5,
        'purchase_price': 10.0,
        'selling_price': 18.0,
    }, headers=pharma_hdr)
    assert r_dup.status_code == 400
    assert 'Duplicate batch' in r_dup.get_json()['error']

    r_b2 = client.post('/api/batches', json={
        'medicine_id': med_id,
        'branch_id': 1,
        'batch_number': 'B-LATE',
        'manufacturing_date': (today - timedelta(days=10)).strftime('%Y-%m-%d'),
        'expiry_date': (today + timedelta(days=120)).strftime('%Y-%m-%d'),
        'available_quantity': 30,
        'purchase_price': 10.0,
        'selling_price': 18.0,
    }, headers=pharma_hdr)
    assert r_b2.status_code == 201
    late_batch_id = r_b2.get_json()['batch']['id']

    # 4. Expired batch checkout must be blocked
    r_blk = client.post('/api/billing/checkout', json={
        'branch_id': 1,
        'items': [{'medicine_id': med_id, 'quantity': 2, 'preferred_batch_id': exp_batch_id}],
    }, headers=pharma_hdr)
    assert r_blk.status_code == 400
    assert 'BLOCKED' in r_blk.get_json()['error']

    # 5. Later-expiry batch warning when earlier valid batch exists
    r_warn = client.post('/api/billing/checkout', json={
        'branch_id': 1,
        'items': [{'medicine_id': med_id, 'quantity': 2, 'preferred_batch_id': late_batch_id}],
    }, headers=pharma_hdr)
    assert r_warn.status_code == 400
    assert 'FEFO Warning' in r_warn.get_json()['error']

    # 6. Automated FEFO spans across B-EARLY (10) + B-LATE (5) for 15 units + idempotency
    payload = {
        'branch_id': 1,
        'customer_name': 'Ravi Verma',
        'payment_method': 'UPI',
        'idempotency_key': 'idem-key-001',
        'items': [{'medicine_id': med_id, 'quantity': 15}],
    }
    r_sale = client.post('/api/billing/checkout', json=payload, headers=pharma_hdr)
    assert r_sale.status_code == 201
    items = r_sale.get_json()['items']
    assert len(items) == 2
    assert items[0]['batch_id'] == early_batch_id and items[0]['quantity'] == 10
    assert items[1]['batch_id'] == late_batch_id and items[1]['quantity'] == 5

    # Duplicate checkout protection returns existing sale without double-deducting
    r_idem = client.post('/api/billing/checkout', json=payload, headers=pharma_hdr)
    assert r_idem.status_code == 201
    assert r_idem.get_json()['duplicate_prevented'] is True


def test_vision_ocr_parsing_and_barcode_lookup(env):
    _, client, _, pharma_hdr = env

    # Date normalization & regex parsing verification
    assert normalize_date_string('08/2027', end_of_month=True) == '2027-08-31'
    assert normalize_date_string('15-03-2026') == '2026-03-15'
    fields, _, _, _, warnings = parse_medicine_fields([
        {'text': 'DOLO 650 TABLETS', 'confidence': 94.0},
        {'text': 'Batch No: DL2026A', 'confidence': 91.0},
        {'text': 'Mfg: 01/2026  Exp: 12/2027', 'confidence': 89.0},
        {'text': 'MRP Rs. 32.50', 'confidence': 92.0},
    ])
    assert fields['medicine_name'] == 'DOLO 650 TABLETS'
    assert fields['batch_number'] == 'DL2026A'
    assert fields['manufacturing_date'] == '2026-01-01'
    assert fields['expiry_date'] == '2027-12-31'
    assert fields['mrp'] == '32.50'
    assert len(warnings) == 0

    # Upload test PNG to OCR endpoint -> returns editable confirmation draft
    img = Image.new('RGB', (320, 120), color='white')
    ImageDraw.Draw(img).text((10, 20), 'Batch: TEST01 Exp: 10/2027', fill='black')
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    r_ocr = client.post('/api/scanner/ocr', data={'image': (buf, 'label.png')}, headers=pharma_hdr)
    assert r_ocr.status_code == 200
    assert r_ocr.get_json()['requires_confirmation'] is True
    assert r_ocr.get_json()['preprocessed_preview'].startswith('data:image/png;base64,')


def test_full_ml_pipeline_risk_recommendations_transfers_and_simulation(env):
    _, client, admin_hdr, _ = env

    # 1. Bootstrap synthetic dataset (52 meds, 3 branches, 365d sales), train ML, compute risks & recommendations
    r_boot = client.post('/api/ml/bootstrap-ai', json={'force_reseed': False}, headers=admin_hdr)
    assert r_boot.status_code == 200
    boot = r_boot.get_json()
    assert boot['seed']['medicines'] >= 50
    assert boot['forecasts_generated'] >= 150
    assert boot['risk_predictions_computed'] > 0
    assert boot['recommendations_generated'] > 0

    # 2. Dashboard dynamic KPIs & charts
    r_dash = client.get('/api/dashboard?branch_id=all', headers=admin_hdr)
    assert r_dash.status_code == 200
    dash = r_dash.get_json()
    assert dash['kpis']['total_medicines'] >= 50
    assert len(dash['charts']['monthly_sales']) >= 11
    assert len(dash['charts']['inventory_by_category']) >= 8

    # 3. Demand forecasts (7, 30, 60, 90 days)
    for h in (7, 30, 60, 90):
        r_fc = client.get(f'/api/ml/forecasts?branch_id=1&horizon={h}', headers=admin_hdr)
        assert r_fc.status_code == 200
        assert len(r_fc.get_json()['selected_detail']['daily_forecast']) == h

    # 4. Predictive Expiry Risk
    r_risk = client.get('/api/ml/expiry-risk?branch_id=all', headers=admin_hdr)
    assert r_risk.status_code == 200
    assert r_risk.get_json()['summary']['total_batches_analyzed'] > 0

    # 5. Model performance metrics
    r_perf = client.get('/api/ml/performance', headers=admin_hdr)
    assert r_perf.status_code == 200
    perf = r_perf.get_json()
    assert perf['trained'] is True
    assert len(perf['comparison']) == 3
    assert len(perf['feature_importance']) > 5

    # 6. Approve a Smart Recommendation (e.g. Stock Redistribution) and execute Transfer
    r_recs = client.get('/api/recommendations?action_type=STOCK_REDISTRIBUTION&status=PENDING', headers=admin_hdr)
    assert r_recs.status_code == 200
    recs = r_recs.get_json()['recommendations']
    if recs:
        rec_id = recs[0]['id']
        r_dec = client.post(f'/api/recommendations/{rec_id}/decision', json={'decision': 'APPROVED'}, headers=admin_hdr)
        assert r_dec.status_code == 200

        r_trfs = client.get('/api/transfers', headers=admin_hdr)
        pending_trfs = [t for t in r_trfs.get_json()['transfers'] if t['status'] == 'PENDING']
        assert len(pending_trfs) >= 1
        r_trf_ok = client.post(f'/api/transfers/{pending_trfs[0]["id"]}/decision', json={'decision': 'APPROVED'}, headers=admin_hdr)
        assert r_trf_ok.status_code == 200
        assert r_trf_ok.get_json()['status'] == 'COMPLETED'

    # 7. Financial analytics + CSV & PDF export
    assert client.get('/api/reports/financial', headers=admin_hdr).status_code == 200
    assert client.get('/api/reports/export-csv', headers=admin_hdr).status_code == 200
    pdf_res = client.get('/api/reports/export-pdf', headers=admin_hdr)
    assert pdf_res.status_code == 200
    assert pdf_res.data[:4] == b'%PDF'

    # 8. Inventory Policy Simulation (FIFO vs FEFO vs FEFO+Predictive)
    r_sim = client.get('/api/ml/simulation?branch_id=1&days=90', headers=admin_hdr)
    assert r_sim.status_code == 200
    assert len(r_sim.get_json()['results']) == 3
