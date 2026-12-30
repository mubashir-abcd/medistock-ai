-- ============================================================================
-- MediStock AI: Normalized Relational Database Schema (SQLite / MySQL Ready)
-- 16 Normalized Tables with Primary Keys, Foreign Keys, Checks & Indexes
-- ============================================================================

PRAGMA foreign_keys = ON;

-- 1. Pharmacy Branches
CREATE TABLE IF NOT EXISTS pharmacy_branches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    city TEXT NOT NULL,
    address TEXT,
    phone TEXT,
    demand_profile TEXT NOT NULL DEFAULT 'MEDIUM' CHECK (demand_profile IN ('HIGH', 'MEDIUM', 'LOW')),
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Users (Role-Based Access: Admin & Pharmacist)
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    email TEXT,
    role TEXT NOT NULL CHECK (role IN ('admin', 'pharmacist')),
    branch_id INTEGER,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (branch_id) REFERENCES pharmacy_branches(id) ON DELETE SET NULL
);

-- 3. Suppliers
CREATE TABLE IF NOT EXISTS suppliers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    contact_person TEXT,
    phone TEXT,
    email TEXT,
    address TEXT,
    lead_time_days INTEGER NOT NULL DEFAULT 5 CHECK (lead_time_days >= 0),
    return_window_days INTEGER NOT NULL DEFAULT 45 CHECK (return_window_days >= 0),
    return_policy_notes TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 4. Medicines Master Catalog
CREATE TABLE IF NOT EXISTS medicines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    generic_name TEXT NOT NULL,
    category TEXT NOT NULL,
    manufacturer TEXT NOT NULL,
    dosage_form TEXT NOT NULL DEFAULT 'Tablets',
    unit TEXT NOT NULL DEFAULT 'Tablets',
    storage_requirements TEXT NOT NULL DEFAULT 'Room Temperature (15-25C)',
    reorder_level INTEGER NOT NULL DEFAULT 30 CHECK (reorder_level >= 0),
    barcode TEXT UNIQUE,
    description TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 5. Medicine Batches (Multi-Branch, Batch-Level Expiry & Pricing)
CREATE TABLE IF NOT EXISTS medicine_batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    medicine_id INTEGER NOT NULL,
    branch_id INTEGER NOT NULL,
    supplier_id INTEGER,
    batch_number TEXT NOT NULL,
    batch_barcode TEXT UNIQUE,
    manufacturing_date DATE NOT NULL,
    expiry_date DATE NOT NULL,
    initial_quantity INTEGER NOT NULL CHECK (initial_quantity >= 0),
    available_quantity INTEGER NOT NULL CHECK (available_quantity >= 0),
    purchase_price REAL NOT NULL CHECK (purchase_price >= 0),
    selling_price REAL NOT NULL CHECK (selling_price >= 0),
    stock_status TEXT NOT NULL DEFAULT 'ACTIVE'
        CHECK (stock_status IN ('ACTIVE', 'LOW_STOCK', 'NEAR_EXPIRY', 'QUARANTINED', 'EXPIRED', 'DEPLETED')),
    is_quarantined INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (medicine_id) REFERENCES medicines(id) ON DELETE RESTRICT,
    FOREIGN KEY (branch_id) REFERENCES pharmacy_branches(id) ON DELETE RESTRICT,
    FOREIGN KEY (supplier_id) REFERENCES suppliers(id) ON DELETE SET NULL,
    UNIQUE (medicine_id, branch_id, batch_number)
);

-- 6. Sales / Billing Header
CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_no TEXT UNIQUE NOT NULL,
    branch_id INTEGER NOT NULL,
    customer_name TEXT NOT NULL DEFAULT 'Walk-in Customer',
    customer_phone TEXT,
    doctor_name TEXT,
    subtotal REAL NOT NULL CHECK (subtotal >= 0),
    discount_pct REAL NOT NULL DEFAULT 0.0 CHECK (discount_pct >= 0 AND discount_pct <= 100),
    discount_amount REAL NOT NULL DEFAULT 0.0 CHECK (discount_amount >= 0),
    tax_pct REAL NOT NULL DEFAULT 5.0 CHECK (tax_pct >= 0 AND tax_pct <= 50),
    tax_amount REAL NOT NULL DEFAULT 0.0 CHECK (tax_amount >= 0),
    grand_total REAL NOT NULL CHECK (grand_total >= 0),
    payment_method TEXT NOT NULL DEFAULT 'CASH' CHECK (payment_method IN ('CASH', 'UPI', 'CARD')),
    payment_ref TEXT,
    idempotency_key TEXT UNIQUE,
    sold_by INTEGER,
    sale_date DATE NOT NULL,
    is_synthetic INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (branch_id) REFERENCES pharmacy_branches(id) ON DELETE RESTRICT,
    FOREIGN KEY (sold_by) REFERENCES users(id) ON DELETE SET NULL
);

-- 7. Sale Items (Batch-Level Dispensing Traceability)
CREATE TABLE IF NOT EXISTS sale_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id INTEGER NOT NULL,
    medicine_id INTEGER NOT NULL,
    batch_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price REAL NOT NULL CHECK (unit_price >= 0),
    purchase_price REAL NOT NULL CHECK (purchase_price >= 0),
    line_total REAL NOT NULL CHECK (line_total >= 0),
    FOREIGN KEY (sale_id) REFERENCES sales(id) ON DELETE CASCADE,
    FOREIGN KEY (medicine_id) REFERENCES medicines(id) ON DELETE RESTRICT,
    FOREIGN KEY (batch_id) REFERENCES medicine_batches(id) ON DELETE RESTRICT
);

-- 8. Inventory Transactions (Immutable Ledger)
CREATE TABLE IF NOT EXISTS inventory_transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    branch_id INTEGER NOT NULL,
    medicine_id INTEGER NOT NULL,
    batch_id INTEGER NOT NULL,
    tx_type TEXT NOT NULL CHECK (tx_type IN ('RECEIPT', 'FEFO_SALE', 'ADJUSTMENT', 'QUARANTINE', 'TRANSFER_OUT', 'TRANSFER_IN', 'SUPPLIER_RETURN', 'DISPOSAL')),
    quantity_delta INTEGER NOT NULL,
    quantity_after INTEGER NOT NULL CHECK (quantity_after >= 0),
    reason TEXT NOT NULL,
    reference_no TEXT,
    performed_by INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (branch_id) REFERENCES pharmacy_branches(id) ON DELETE RESTRICT,
    FOREIGN KEY (medicine_id) REFERENCES medicines(id) ON DELETE RESTRICT,
    FOREIGN KEY (batch_id) REFERENCES medicine_batches(id) ON DELETE RESTRICT,
    FOREIGN KEY (performed_by) REFERENCES users(id) ON DELETE SET NULL
);

-- 9. Purchase Orders
CREATE TABLE IF NOT EXISTS purchase_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    po_number TEXT UNIQUE NOT NULL,
    branch_id INTEGER NOT NULL,
    supplier_id INTEGER NOT NULL,
    medicine_id INTEGER NOT NULL,
    ordered_qty INTEGER NOT NULL CHECK (ordered_qty > 0),
    unit_cost REAL NOT NULL CHECK (unit_cost >= 0),
    status TEXT NOT NULL DEFAULT 'ORDERED' CHECK (status IN ('DRAFT', 'ORDERED', 'RECEIVED', 'CANCELLED')),
    expected_delivery_date DATE,
    created_by INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (branch_id) REFERENCES pharmacy_branches(id) ON DELETE RESTRICT,
    FOREIGN KEY (supplier_id) REFERENCES suppliers(id) ON DELETE RESTRICT,
    FOREIGN KEY (medicine_id) REFERENCES medicines(id) ON DELETE RESTRICT,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
);

-- 10. Expiry Alerts
CREATE TABLE IF NOT EXISTS expiry_alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id INTEGER NOT NULL,
    branch_id INTEGER NOT NULL,
    alert_tier TEXT NOT NULL CHECK (alert_tier IN ('90_DAYS', '60_DAYS', '30_DAYS', '15_DAYS', '7_DAYS', 'EXPIRED')),
    days_to_expiry INTEGER NOT NULL,
    message TEXT NOT NULL,
    is_acknowledged INTEGER NOT NULL DEFAULT 0,
    acknowledged_by INTEGER,
    acknowledged_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (batch_id) REFERENCES medicine_batches(id) ON DELETE CASCADE,
    FOREIGN KEY (branch_id) REFERENCES pharmacy_branches(id) ON DELETE CASCADE,
    FOREIGN KEY (acknowledged_by) REFERENCES users(id) ON DELETE SET NULL,
    UNIQUE (batch_id, alert_tier)
);

-- 11. Demand Forecasts (ML Output Persistence)
CREATE TABLE IF NOT EXISTS demand_forecasts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    medicine_id INTEGER NOT NULL,
    branch_id INTEGER NOT NULL,
    model_name TEXT NOT NULL,
    horizon_days INTEGER NOT NULL CHECK (horizon_days > 0),
    forecast_start_date DATE NOT NULL,
    forecast_end_date DATE NOT NULL,
    predicted_total_qty REAL NOT NULL CHECK (predicted_total_qty >= 0),
    daily_avg_qty REAL NOT NULL CHECK (daily_avg_qty >= 0),
    uncertainty_std REAL NOT NULL DEFAULT 0.0,
    is_baseline INTEGER NOT NULL DEFAULT 0,
    data_points_used INTEGER NOT NULL DEFAULT 0,
    generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (medicine_id) REFERENCES medicines(id) ON DELETE CASCADE,
    FOREIGN KEY (branch_id) REFERENCES pharmacy_branches(id) ON DELETE CASCADE
);

-- 12. Predictive Expiry Risk Predictions
CREATE TABLE IF NOT EXISTS risk_predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id INTEGER NOT NULL UNIQUE,
    branch_id INTEGER NOT NULL,
    days_remaining INTEGER NOT NULL,
    available_quantity INTEGER NOT NULL,
    forecast_demand_before_expiry REAL NOT NULL,
    expected_allocated_sales REAL NOT NULL,
    predicted_unsold_qty REAL NOT NULL,
    expiry_risk_pct REAL NOT NULL,
    risk_level TEXT NOT NULL CHECK (risk_level IN ('LOW', 'MODERATE', 'HIGH', 'CRITICAL', 'EXPIRED')),
    potential_financial_loss REAL NOT NULL,
    computed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (batch_id) REFERENCES medicine_batches(id) ON DELETE CASCADE,
    FOREIGN KEY (branch_id) REFERENCES pharmacy_branches(id) ON DELETE CASCADE
);

-- 13. Smart Recommendations
CREATE TABLE IF NOT EXISTS recommendations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    medicine_id INTEGER NOT NULL,
    batch_id INTEGER,
    branch_id INTEGER NOT NULL,
    target_branch_id INTEGER,
    action_type TEXT NOT NULL CHECK (action_type IN ('SUPPLIER_RETURN', 'STOCK_REDISTRIBUTION', 'SMART_RESTOCKING', 'PURCHASE_REDUCTION', 'QUARANTINE')),
    recommended_qty INTEGER NOT NULL CHECK (recommended_qty >= 0),
    reason TEXT NOT NULL,
    estimated_recoverable_value REAL NOT NULL DEFAULT 0.0,
    priority TEXT NOT NULL CHECK (priority IN ('CRITICAL', 'HIGH', 'MEDIUM', 'LOW')),
    suggested_deadline DATE,
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'EXECUTED')),
    reviewed_by INTEGER,
    reviewed_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (medicine_id) REFERENCES medicines(id) ON DELETE CASCADE,
    FOREIGN KEY (batch_id) REFERENCES medicine_batches(id) ON DELETE CASCADE,
    FOREIGN KEY (branch_id) REFERENCES pharmacy_branches(id) ON DELETE CASCADE,
    FOREIGN KEY (target_branch_id) REFERENCES pharmacy_branches(id) ON DELETE SET NULL,
    FOREIGN KEY (reviewed_by) REFERENCES users(id) ON DELETE SET NULL
);

-- 14. Multi-Branch Stock Transfers
CREATE TABLE IF NOT EXISTS stock_transfers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    transfer_no TEXT UNIQUE NOT NULL,
    medicine_id INTEGER NOT NULL,
    source_batch_id INTEGER NOT NULL,
    source_branch_id INTEGER NOT NULL,
    dest_branch_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    transfer_days INTEGER NOT NULL DEFAULT 2 CHECK (transfer_days >= 0),
    estimated_wastage_avoided REAL NOT NULL DEFAULT 0.0,
    priority TEXT NOT NULL DEFAULT 'MEDIUM' CHECK (priority IN ('CRITICAL', 'HIGH', 'MEDIUM', 'LOW')),
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'COMPLETED')),
    requested_by INTEGER,
    approved_by INTEGER,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (medicine_id) REFERENCES medicines(id) ON DELETE RESTRICT,
    FOREIGN KEY (source_batch_id) REFERENCES medicine_batches(id) ON DELETE RESTRICT,
    FOREIGN KEY (source_branch_id) REFERENCES pharmacy_branches(id) ON DELETE RESTRICT,
    FOREIGN KEY (dest_branch_id) REFERENCES pharmacy_branches(id) ON DELETE RESTRICT,
    FOREIGN KEY (requested_by) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (approved_by) REFERENCES users(id) ON DELETE SET NULL
);

-- 15. Supplier Returns
CREATE TABLE IF NOT EXISTS supplier_returns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    return_no TEXT UNIQUE NOT NULL,
    batch_id INTEGER NOT NULL,
    supplier_id INTEGER NOT NULL,
    branch_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    estimated_credit REAL NOT NULL DEFAULT 0.0,
    reason TEXT NOT NULL,
    deadline_date DATE,
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'COMPLETED')),
    requested_by INTEGER,
    approved_by INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (batch_id) REFERENCES medicine_batches(id) ON DELETE RESTRICT,
    FOREIGN KEY (supplier_id) REFERENCES suppliers(id) ON DELETE RESTRICT,
    FOREIGN KEY (branch_id) REFERENCES pharmacy_branches(id) ON DELETE RESTRICT,
    FOREIGN KEY (requested_by) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (approved_by) REFERENCES users(id) ON DELETE SET NULL
);

-- 16. Audit Logs
CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    username TEXT,
    role TEXT,
    action TEXT NOT NULL,
    entity_type TEXT,
    entity_id TEXT,
    details TEXT,
    ip_address TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
);

-- Performance Indexes
CREATE INDEX IF NOT EXISTS idx_batches_med_branch_exp ON medicine_batches(medicine_id, branch_id, expiry_date);
CREATE INDEX IF NOT EXISTS idx_batches_expiry ON medicine_batches(expiry_date);
CREATE INDEX IF NOT EXISTS idx_sales_date_branch ON sales(sale_date, branch_id);
CREATE INDEX IF NOT EXISTS idx_sale_items_med_sale ON sale_items(medicine_id, sale_id);
CREATE INDEX IF NOT EXISTS idx_tx_batch_date ON inventory_transactions(batch_id, created_at);
CREATE INDEX IF NOT EXISTS idx_forecasts_med_branch ON demand_forecasts(medicine_id, branch_id, horizon_days);
CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created_at DESC);
