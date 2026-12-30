# MediStock AI — Complete Technical & Academic Documentation

## 1. Traditional Inventory Management vs. Predictive Inventory Optimization

| Dimension | Traditional Pharmacy Inventory | MediStock AI (Predictive Optimization) |
|---|---|---|
| **Expiry Tracking** | Fixed rule reminders (e.g., 30 days before expiry) | Predicts **unsold quantity** before expiry via FEFO demand burn-down simulation |
| **Financial Visibility** | Reports loss *after* medicines expire | Estimates future financial exposure (`Predicted Unsold * Purchase Price`) *before* expiry |
| **Replenishment** | Static minimum reorder threshold | Dynamic demand-driven sizing using ML forecasts, supplier lead time & safety buffer |
| **Prevention** | Manual discounting or write-off | Automated explainable recommendations: **Supplier Return**, **Branch Redistribution**, **Smart Restocking** |
| **Data Entry** | Manual typing of batch & expiry | OpenCV + OCR packaging extraction (mandatory confirmation) & barcode decoding |

---

## 2. System Architecture Diagram

```mermaid
flowchart LR
    UI["React.js + Tailwind CSS + Recharts (13 Pages)"] -->|"REST API (JSON + Bearer Auth)"| API["Python Flask REST API (backend/app.py)"]
    API --> AUTH["RBAC & Audit Logger (Admin / Pharmacist)"]
    API --> FEFO["FEFO Dispensing Engine + Expiry Sync"]
    API --> ML["Scikit-learn ML Pipeline (MA / Linear Reg / Random Forest)"]
    API --> RISK["Predictive Expiry Risk & Recommendation Engine"]
    API --> VIS["OpenCV + OCR / pyzbar Vision Service"]
    API --> SIM["FIFO vs FEFO vs Predictive Simulator"]
    FEFO --> DB[("SQLite Database (16 Normalized Tables, MySQL-Ready)")]
    ML --> DB
    RISK --> DB
    AUTH --> DB
```

---

## 3. Data Flow Diagram (DFD)

```mermaid
flowchart TD
    S["Historical Sales (12+ Months)"] --> PRE["Causal Feature Engineering (Lags, Rolling Mean, Seasonality)"]
    PRE --> SPLIT["Chronological Split (80% Train / 20% Test)"]
    SPLIT --> TRAIN["Train MA Baseline, Linear Regression, Random Forest"]
    TRAIN --> EVAL["Evaluate MAE / RMSE / R2 & Select Best Model"]
    EVAL --> FC["Recursive Multi-Step Forecasts (7d, 30d, 60d, 90d)"]
    B["Multi-Branch Batch Inventory"] --> RISK["FEFO Burn-Down Expiry Risk Simulation"]
    FC --> RISK
    RISK --> REC["Explainable Recommendations (Return / Redistribute / Restock)"]
    REC -->|"Admin Approval"| EXEC["Atomic Stock Transfer / Supplier Return / Quarantine"]
```

---

## 4. Database Schema & Entity-Relationship (ER) Diagram

MediStock AI uses **16 normalized relational tables** in `backend/schema.sql` with `PRAGMA foreign_keys = ON`, check constraints, unique constraints, and performance indexes:

```mermaid
erDiagram
    pharmacy_branches ||--o{ users : "employs"
    pharmacy_branches ||--o{ medicine_batches : "holds"
    suppliers ||--o{ medicine_batches : "supplies"
    medicines ||--o{ medicine_batches : "stocked_as"
    pharmacy_branches ||--o{ sales : "processes"
    sales ||--o{ sale_items : "contains"
    medicines ||--o{ sale_items : "sold_in"
    medicine_batches ||--o{ sale_items : "deducted_via_FEFO"
    medicine_batches ||--o{ inventory_transactions : "audited_by"
    medicine_batches ||--o| risk_predictions : "evaluated_by"
    medicine_batches ||--o{ expiry_alerts : "triggers"
    medicines ||--o{ demand_forecasts : "forecast_for"
    medicine_batches ||--o{ recommendations : "targets"
    medicine_batches ||--o{ stock_transfers : "redistributed_via"
    medicine_batches ||--o{ supplier_returns : "returned_via"
    users ||--o{ audit_logs : "generates"
```

---

## 5. Machine Learning Workflow & Algorithms

1. **Synthetic Dataset (`backend/ml/dataset_generator.py`):**
   - Fixed random seed (`42`) for reproducibility.
   - **52 medicines**, **5 suppliers**, **3 pharmacy branches** (`BR-MAIN` High demand, `BR-NORTH` Medium demand, `BR-SOUTH` Low demand), and **365 days** of seasonal synthetic sales clearly tagged (`is_synthetic = 1`).
   - Synthetic metrics demonstrate system behavior and are **never** presented as real-world clinical validation.
2. **Causal Feature Engineering (`backend/ml/forecasting.py`):**
   - Features: `medicine_id`, `branch_id`, `day_of_week`, `month`, `is_weekend`, `sin_season`, `cos_season`, `lag_1`, `lag_7`, `rolling_mean_7`, `rolling_mean_30`, `rolling_std_7`, `historical_stock_available`.
   - All lag and rolling window features use `.shift(1)` prior to target day `t` to strictly prevent data leakage.
   - Insufficient history (`< 14` days) cleanly falls back to a clearly labelled Baseline Forecast.
3. **Predictive Expiry Risk (`backend/ml/expiry_risk.py`):**
   - Iterates batches of each `(medicine, branch)` in **FEFO order** (`expiry_date ASC`), tracking cumulative demand days consumed so earlier batches absorb early demand and later batches do not double-count the same predicted demand.
   - `Predicted Unsold = max(0, Available - Expected Allocated Sales Before Expiry)`
   - `Potential Financial Loss = Predicted Unsold * Purchase Price`
   - `Expiry Risk % = (Predicted Unsold / Available) * 100`

---

## 6. REST API Endpoints Overview

- **Auth & RBAC:** `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/logout`, `GET/POST /api/users`, `PATCH /api/users/<id>/toggle`, `GET /api/audit-logs`
- **Dashboard:** `GET /api/dashboard`
- **Inventory & Batches:** `GET/POST /api/medicines`, `PUT/DELETE /api/medicines/<id>`, `GET/POST /api/batches`, `POST /api/batches/<id>/adjust`, `GET /api/inventory/transactions`, `GET /api/inventory/export-csv`, `POST /api/inventory/import-csv`
- **Suppliers & POs:** `GET/POST /api/suppliers`, `PUT /api/suppliers/<id>`, `GET/POST /api/purchase-orders`, `POST /api/purchase-orders/<id>/receive`
- **Smart Scanner (OCR & Barcode):** `POST /api/scanner/ocr`, `POST /api/scanner/barcode-image`, `GET /api/scanner/lookup`
- **Billing (FEFO):** `POST /api/billing/checkout`, `GET /api/billing/sales`, `GET /api/billing/sales/<id>`
- **ML & Risk:** `POST /api/ml/bootstrap-ai`, `POST /api/ml/train`, `GET /api/ml/forecasts`, `GET /api/ml/expiry-risk`, `GET /api/ml/performance`, `GET /api/ml/simulation`, `POST /api/ml/import-sales-csv`
- **Recommendations & Redistribution:** `GET /api/recommendations`, `POST /api/recommendations/refresh`, `POST /api/recommendations/<id>/decision`, `GET/POST /api/transfers`, `POST /api/transfers/<id>/decision`, `GET /api/supplier-returns`, `POST /api/supplier-returns/<id>/decision`
- **Alerts & Reports:** `GET /api/alerts`, `POST /api/alerts/<id>/acknowledge`, `GET /api/reports/financial`, `GET /api/reports/export-csv`, `GET /api/reports/export-pdf`, `GET /api/settings/system-info`

---

## 7. Windows PowerShell Installation & Execution Commands

### Backend Setup & Run
```powershell
cd "c:\Users\abdul\OneDrive\Desktop\MINI PROJECT CSE"
.\venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\venv\Scripts\python.exe -m backend.app
```
The Flask API + built React production frontend runs at **http://127.0.0.1:5001**.

### Frontend Development Mode (Optional Hot Reload)
```powershell
cd "c:\Users\abdul\OneDrive\Desktop\MINI PROJECT CSE\frontend"
npm install
npm run dev
```
Vite dev server runs at **http://localhost:5173** and proxies `/api` to Flask on port `5001`.

### Run Automated Verification Tests
```powershell
.\venv\Scripts\python.exe -m pytest backend\tests -v
```

### Local Demonstration Accounts
- **Admin:** `admin` / `admin123`
- **Pharmacist:** `pharmacist` / `pharma123`

---

## 8. Known Limitations & Future Enhancements

- **OCR Engine Dependency:** OpenCV image preprocessing and regex/date parsing run natively in Python, while character extraction requires either a local **Tesseract OCR** installation (`C:\Program Files\Tesseract-OCR\tesseract.exe`) or **EasyOCR** (`pip install easyocr`) when packaging offline. Manual editable confirmation fallback is always active if neither OCR binary is installed.
- **Synthetic Training Data:** Initial forecasts and simulations rely on the reproducible 52-medicine synthetic dataset until real pharmacy sales CSVs or live POS transactions accumulate.
- **Future Enhancements:** MySQL 8.0+ production database cutover (DDL converter included in Settings), automated supplier EDI/email triggers, and scheduled nightly cron retraining.
