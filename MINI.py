"""
Database Connection and Helper Utilities for MediStock
Primary Engine: MySQL (PyMySQL)
Standby Fallback: SQLite (Used automatically if MySQL server is offline on localhost)
"""

import os
import sys
import sqlite3
from datetime import date, datetime, timedelta
import pymysql
import pymysql.cursors
from flask import g
from werkzeug.security import generate_password_hash
from config import Config

# Track connection mode
_MYSQL_AVAILABLE = None

def _get_standby_db_path():
    """Returns persistent path for standby SQLite database."""
    if getattr(sys, 'frozen', False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.abspath(os.path.dirname(__file__))
    return os.path.join(base_dir, 'medistock_standby.db')

def is_mysql_available():
    """Check if MySQL server is reachable."""
    global _MYSQL_AVAILABLE
    if _MYSQL_AVAILABLE is not None:
        return _MYSQL_AVAILABLE
    try:
        conn = pymysql.connect(
            host=Config.DB_HOST,
            port=Config.DB_PORT,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            database=Config.DB_NAME,
            connect_timeout=2
        )
        conn.close()
        _MYSQL_AVAILABLE = True
    except Exception:
        _MYSQL_AVAILABLE = False
    return _MYSQL_AVAILABLE

def get_db_connection(use_database=True):
    """Establish connection to MySQL."""
    db_name = Config.DB_NAME if use_database else None
    return pymysql.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=db_name,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
        charset='utf8mb4',
        connect_timeout=3
    )

def _init_standby_sqlite():
    """Initializes a local standby SQLite database if MySQL server is not running."""
    db_path = _get_standby_db_path()
    already_exists = os.path.exists(db_path)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    if not already_exists:
        # Create schema
        cursor.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                full_name TEXT NOT NULL,
                email TEXT,
                role TEXT DEFAULT 'admin',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS medicines (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                name_kn TEXT,
                generic_name TEXT NOT NULL,
                category TEXT NOT NULL,
                manufacturer TEXT NOT NULL,
                description TEXT,
                min_stock_level INTEGER DEFAULT 15,
                unit TEXT DEFAULT 'Tablets',
                is_active INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS medicine_batches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                medicine_id INTEGER NOT NULL,
                batch_number TEXT NOT NULL,
                initial_quantity INTEGER NOT NULL,
                current_quantity INTEGER NOT NULL,
                purchase_date DATE NOT NULL,
                expiry_date DATE NOT NULL,
                purchase_price REAL NOT NULL,
                selling_price REAL NOT NULL,
                status TEXT DEFAULT 'active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (medicine_id) REFERENCES medicines(id),
                UNIQUE(medicine_id, batch_number)
            );

            CREATE TABLE IF NOT EXISTS stock_movements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                batch_id INTEGER NOT NULL,
                movement_type TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                reason TEXT NOT NULL,
                reference_no TEXT,
                performed_by INTEGER,
                movement_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (batch_id) REFERENCES medicine_batches(id),
                FOREIGN KEY (performed_by) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS bills (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_no TEXT UNIQUE NOT NULL,
                customer_name TEXT NOT NULL DEFAULT 'Cash Customer',
                customer_phone TEXT,
                doctor_name TEXT,
                subtotal REAL NOT NULL,
                discount_percentage REAL NOT NULL DEFAULT 0.0,
                discount_amount REAL NOT NULL DEFAULT 0.0,
                tax_percentage REAL NOT NULL DEFAULT 5.0,
                tax_amount REAL NOT NULL DEFAULT 0.0,
                grand_total REAL NOT NULL,
                payment_method TEXT NOT NULL DEFAULT 'CASH',
                payment_ref TEXT,
                created_by INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (created_by) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS bill_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bill_id INTEGER NOT NULL,
                medicine_id INTEGER NOT NULL,
                batch_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                unit_price REAL NOT NULL,
                total_price REAL NOT NULL,
                FOREIGN KEY (bill_id) REFERENCES bills(id),
                FOREIGN KEY (medicine_id) REFERENCES medicines(id),
                FOREIGN KEY (batch_id) REFERENCES medicine_batches(id)
            );
        """)
        
        # Seed default admin
        admin_hash = generate_password_hash('admin123')
        cursor.execute("INSERT OR IGNORE INTO users (id, username, password_hash, full_name, email, role) VALUES (1, 'admin', ?, 'Pharmacy Administrator', 'admin@medistock.local', 'admin')", (admin_hash,))
        
        # Seed 18 medicines with authentic Kannada names
        meds = [
            (1, 'Dolo 650', 'ಡೋಲೋ 650', 'Paracetamol', 'Analgesics / Antipyretics', 'Micro Labs Ltd', 'Relief of mild to moderate pain and fever.', 50, 'Tablets'),
            (2, 'Augmentin 625 Duo', 'ಆಗ್ಮೆಂಟಿನ್ 625 ಡ್ಯುಯೊ', 'Amoxicillin + Clavulanic Acid', 'Antibiotics', 'GlaxoSmithKline', 'Broad spectrum antibiotic.', 30, 'Tablets'),
            (3, 'Azithral 500', 'ಅಜಿಥ್ರಾಲ್ 500', 'Azithromycin', 'Antibiotics', 'Alembic Pharmaceuticals', 'Macrolide antibiotic for respiratory infections.', 20, 'Tablets'),
            (4, 'Glycomet 500 SR', 'ಗ್ಲೈಕೊಮೆಟ್ 500 ಎಸ್ಆರ್', 'Metformin Hydrochloride', 'Antidiabetic', 'USV Ltd', 'Oral anti-hyperglycemic drug for Type-2 Diabetes.', 40, 'Tablets'),
            (5, 'Amlokind 5', 'ಆಮ್ಲೋಕಿಂಡ್ 5', 'Amlodipine Besylate', 'Cardiovascular', 'Mankind Pharma', 'Calcium channel blocker for hypertension.', 30, 'Tablets'),
            (6, 'Omez 20', 'ಒಮೆಜ್ 20', 'Omeprazole', 'Gastrointestinal', 'Dr. Reddy Laboratories', 'Proton pump inhibitor for acid reflux and GERD.', 25, 'Capsules'),
            (7, 'Cetzine 10', 'ಸೆಟ್ಜಿನ್ 10', 'Cetirizine Hydrochloride', 'Antihistamines', 'Dr. Reddy Laboratories', 'Non-sedating antihistamine for allergies.', 30, 'Tablets'),
            (8, 'Atorva 10', 'ಅಟೋರ್ವಾ 10', 'Atorvastatin Calcium', 'Cardiovascular', 'Zydus Cadila', 'Statin for hypercholesterolemia.', 25, 'Tablets'),
            (9, 'Brufen 400', 'ಬ್ರೂಫೆನ್ 400', 'Ibuprofen', 'NSAIDs / Analgesics', 'Abbott India', 'Anti-inflammatory and analgesic for pain relief.', 40, 'Tablets'),
            (10, 'Pan 40', 'ಪಾನ್ 40', 'Pantoprazole Sodium', 'Gastrointestinal', 'Alkem Laboratories', 'Reduces excess stomach acid.', 30, 'Tablets'),
            (11, 'Telma 40', 'ಟೆಲ್ಮಾ 40', 'Telmisartan', 'Cardiovascular', 'Glenmark Pharmaceuticals', 'Angiotensin receptor blocker for hypertension.', 25, 'Tablets'),
            (12, 'Ciplox 500', 'ಸಿಪ್ಲಾಕ್ಸ್ 500', 'Ciprofloxacin', 'Antibiotics', 'Cipla Ltd', 'Fluoroquinolone antibiotic.', 20, 'Tablets'),
            (13, 'Calcirol 60k', 'ಕ್ಯಾಲ್ಸಿರಾಲ್ 60ಕೆ', 'Cholecalciferol (Vit D3)', 'Vitamins & Supplements', 'Cadila Healthcare', 'High dose Vitamin D3 supplement.', 15, 'Sachets'),
            (14, 'Montair LC', 'ಮಾಂಟೇರ್ ಎಲ್ ಸಿ', 'Montelukast + Levocetirizine', 'Respiratory', 'Cipla Ltd', 'Dual action anti-allergy controller.', 25, 'Tablets'),
            (15, 'Shelcal 500', 'ಶೆಲ್ಕಾಲ್ 500', 'Calcium + Vitamin D3', 'Vitamins & Supplements', 'Torrent Pharma', 'Calcium supplement for bone health.', 30, 'Tablets'),
            (16, 'Candid B Cream 20g', 'ಕ್ಯಾಂಡಿಡ್ ಬಿ ಕ್ರೀಮ್ 20ಗ್ರಾಂ', 'Clotrimazole + Beclomethasone', 'Dermatology', 'Glenmark Pharmaceuticals', 'Topical antifungal cream.', 10, 'Tubes'),
            (17, 'Benadryl Cough Syrup 100ml', 'ಬೆನಾಡ್ರಿಲ್ ಸಿರಪ್ 100ಮಿಲಿ', 'Diphenhydramine + Ammonium Cl', 'Respiratory / Syrups', 'Johnson & Johnson', 'Soothes cough and throat irritation.', 15, 'Bottles'),
            (18, 'Zincovit Tablets', 'ಜಿಂಕೋವಿಟ್ ಮಾತ್ರೆಗಳು', 'Multivitamin & Minerals + Zinc', 'Vitamins & Supplements', 'Apex Laboratories', 'Comprehensive daily health supplement.', 40, 'Tablets')
        ]
        for m in meds:
            cursor.execute("INSERT OR IGNORE INTO medicines (id, name, name_kn, generic_name, category, manufacturer, description, min_stock_level, unit, is_active) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)", m)
            
        # Seed dynamic batches
        today = date.today()
        batches = [
            (1, 1, 'DL-2024-01', 100, 35, str(today - timedelta(days=180)), str(today + timedelta(days=5)), 18.50, 30.00),
            (2, 1, 'DL-2025-08', 200, 140, str(today - timedelta(days=30)), str(today + timedelta(days=450)), 19.00, 32.00),
            (3, 2, 'AUG-8812', 50, 6, str(today - timedelta(days=90)), str(today + timedelta(days=18)), 120.00, 175.50),
            (4, 3, 'AZ-9901-EX', 40, 22, str(today - timedelta(days=400)), str(today - timedelta(days=14)), 75.00, 115.00),
            (5, 3, 'AZ-9902-OK', 80, 65, str(today - timedelta(days=20)), str(today + timedelta(days=320)), 78.00, 118.00),
            (6, 4, 'GLY-7731', 60, 28, str(today - timedelta(days=200)), str(today + timedelta(days=3)), 22.00, 38.00),
            (7, 5, 'AML-5510', 100, 85, str(today - timedelta(days=40)), str(today + timedelta(days=280)), 15.00, 28.00),
            (8, 6, 'OMZ-1011', 50, 18, str(today - timedelta(days=150)), str(today + timedelta(days=25)), 32.00, 55.00),
            (9, 6, 'OMZ-1025', 100, 92, str(today - timedelta(days=10)), str(today + timedelta(days=500)), 34.00, 58.00),
            (10, 7, 'CTZ-3320', 120, 95, str(today - timedelta(days=45)), str(today + timedelta(days=360)), 12.00, 22.00),
            (11, 8, 'ATV-4412', 80, 50, str(today - timedelta(days=120)), str(today + timedelta(days=45)), 55.00, 95.00),
            (12, 9, 'BRF-6611', 150, 110, str(today - timedelta(days=60)), str(today + timedelta(days=400)), 16.00, 29.00),
            (13, 10, 'PAN-001-EX', 30, 14, str(today - timedelta(days=420)), str(today - timedelta(days=40)), 60.00, 98.00),
            (14, 10, 'PAN-002-NW', 100, 80, str(today - timedelta(days=15)), str(today + timedelta(days=380)), 62.00, 105.00),
            (15, 11, 'TLM-7801', 90, 72, str(today - timedelta(days=30)), str(today + timedelta(days=300)), 70.00, 120.00),
            (16, 12, 'CPX-4010', 40, 5, str(today - timedelta(days=80)), str(today + timedelta(days=210)), 28.00, 48.00),
            (17, 13, 'CAL-8921', 60, 45, str(today - timedelta(days=50)), str(today + timedelta(days=260)), 42.00, 68.00),
            (18, 14, 'MNT-1212', 70, 48, str(today - timedelta(days=90)), str(today + timedelta(days=50)), 85.00, 145.00),
            (19, 15, 'SHL-3419', 110, 88, str(today - timedelta(days=40)), str(today + timedelta(days=340)), 65.00, 110.00),
            (20, 16, 'CND-9022', 25, 3, str(today - timedelta(days=160)), str(today + timedelta(days=6)), 50.00, 85.00),
            (21, 17, 'BND-2210', 50, 36, str(today - timedelta(days=45)), str(today + timedelta(days=240)), 72.00, 115.00),
            (22, 18, 'ZNC-6701', 120, 95, str(today - timedelta(days=25)), str(today + timedelta(days=480)), 60.00, 105.00),
        ]
        for b in batches:
            cursor.execute("INSERT OR IGNORE INTO medicine_batches (id, medicine_id, batch_number, initial_quantity, current_quantity, purchase_date, expiry_date, purchase_price, selling_price, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')", b)
            
        # Seed initial demonstration bills
        bills = [
            (1, 'INV-2026-0001', 'Ramesh Kumar (ರಮೇಶ್ ಕುಮಾರ್)', '9876543210', 'Dr. S. K. Rao (MBBS, MD)', 320.00, 5.00, 16.00, 5.00, 15.20, 319.20, 'UPI', 'UPI-9921048821', 1, str(today - timedelta(days=2)) + ' 10:30:00'),
            (2, 'INV-2026-0002', 'Pooja Hegde (ಪೂಜಾ ಹೆಗ್ಡೆ)', '9123456780', 'Dr. Ananya Patil', 175.50, 0.00, 0.00, 5.00, 8.78, 184.28, 'CASH', None, 1, str(today - timedelta(days=1)) + ' 14:15:00'),
            (3, 'INV-2026-0003', 'Suresh Gowda (ಸುರೇಶ್ ಗೌಡ)', '9448123456', 'Dr. Manjunath (Physician)', 540.00, 10.00, 54.00, 5.00, 24.30, 510.30, 'CARD', 'CARD-TXN-4019', 1, str(today) + ' 09:45:00')
        ]
        for bill in bills:
            cursor.execute("INSERT OR IGNORE INTO bills (id, invoice_no, customer_name, customer_phone, doctor_name, subtotal, discount_percentage, discount_amount, tax_percentage, tax_amount, grand_total, payment_method, payment_ref, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", bill)

        bill_items = [
            (1, 1, 1, 1, 5, 30.00, 150.00),
            (2, 1, 5, 7, 5, 28.00, 140.00),
            (3, 1, 1, 1, 1, 30.00, 30.00),
            (4, 2, 2, 3, 1, 175.50, 175.50),
            (5, 3, 6, 8, 4, 55.00, 220.00),
            (6, 3, 10, 14, 3, 105.00, 315.00),
            (7, 3, 7, 10, 1, 22.00, 22.00)
        ]
        for item in bill_items:
            cursor.execute("INSERT OR IGNORE INTO bill_items (id, bill_id, medicine_id, batch_id, quantity, unit_price, total_price) VALUES (?, ?, ?, ?, ?, ?, ?)", item)

        conn.commit()
    conn.close()

def get_db():
    """Get per-request database connection."""
    if 'db' not in g:
        if is_mysql_available():
            g.db = get_db_connection()
            g.db_mode = 'mysql'
        else:
            _init_standby_sqlite()
            db_path = os.path.join(os.path.dirname(__file__), 'medistock_standby.db')
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            g.db = conn
            g.db_mode = 'standby'
    return g.db

def close_db(e=None):
    """Close DB connection at request end."""
    db = g.pop('db', None)
    if db is not None:
        try:
            db.close()
        except Exception:
            pass

def _adapt_query_for_sqlite(query, args):
    """Adapts MySQL specific clauses for SQLite when in standby mode."""
    q = query.replace('%s', '?')
    q = q.replace('FOR UPDATE', '')
    
    # Adapt MySQL DATE_ADD / DATEDIFF if present
    if 'DATEDIFF(b.expiry_date, ?)' in q:
        q = q.replace('DATEDIFF(b.expiry_date, ?)', '(julianday(b.expiry_date) - julianday(?))')
    if 'DATE_ADD(?, INTERVAL 7 DAY)' in q:
        q = q.replace('DATE_ADD(?, INTERVAL 7 DAY)', "date(?, '+7 day')")
    if 'DATE_ADD(?, INTERVAL 30 DAY)' in q:
        q = q.replace('DATE_ADD(?, INTERVAL 30 DAY)', "date(?, '+30 day')")
        
    return q, args

def query_db(query, args=(), one=False):
    """Execute SELECT query and return list of dicts or single dict."""
    conn = get_db()
    if g.get('db_mode') == 'standby':
        sqlite_query, sqlite_args = _adapt_query_for_sqlite(query, args)
        cursor = conn.cursor()
        cursor.execute(sqlite_query, sqlite_args)
        rows = [dict(row) for row in cursor.fetchall()]
        return (rows[0] if rows else None) if one else rows
    else:
        with conn.cursor() as cursor:
            cursor.execute(query, args)
            rv = cursor.fetchall()
            return (rv[0] if rv else None) if one else rv

def execute_db(query, args=(), commit=True):
    """Execute INSERT/UPDATE/DELETE query."""
    conn = get_db()
    if g.get('db_mode') == 'standby':
        sqlite_query, sqlite_args = _adapt_query_for_sqlite(query, args)
        cursor = conn.cursor()
        cursor.execute(sqlite_query, sqlite_args)
        last_id = cursor.lastrowid
        row_count = cursor.rowcount
        if commit:
            conn.commit()
        return last_id, row_count
    else:
        with conn.cursor() as cursor:
            cursor.execute(query, args)
            last_id = cursor.lastrowid
            row_count = cursor.rowcount
        if commit:
            conn.commit()
        return last_id, row_count

def test_db_connection():
    """Test MySQL connection."""
    try:
        conn = get_db_connection(use_database=False)
        with conn.cursor() as cursor:
            cursor.execute("SHOW DATABASES LIKE %s", (Config.DB_NAME,))
            db_exists = cursor.fetchone() is not None
        conn.close()
        if not db_exists:
            return False, f"MySQL server is running, but database '{Config.DB_NAME}' does not exist yet. Run 'python init_db.py'."
        return True, f"Successfully connected to MySQL database '{Config.DB_NAME}'."
    except Exception as ex:
        return False, f"MySQL server not reached on {Config.DB_HOST}:{Config.DB_PORT}. Standby Mode active."
