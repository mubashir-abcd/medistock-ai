# MEDISTOCK — Medicine Inventory and Expiry Management System

**Project Type:** College Mini-Project (Computer Science & Engineering / Information Technology)  
**Backend:** Python 3 (Flask Framework)  
**Frontend:** HTML5, CSS3, JavaScript (ES6+), Bootstrap 5.3, Bootstrap Icons, Chart.js  
**Database:** MySQL (Normalized relational database `medistock_db`)  
**Development & Verification:** Antigravity AI  

---

## 1. Project Introduction
**MediStock** is an enterprise-grade, web-based pharmaceutical inventory and expiry tracking system engineered for pharmacies, hospital dispensaries, and drug distribution centers. 

Managing medicines manually using paper records or spreadsheets frequently results in expired stock remaining unnoticed on shelves, sudden stockouts of life-saving medicines, and financial loss. MediStock solves these critical healthcare logistics problems by providing:
1. **Batch-Level Expiry Monitoring:** Dynamic shelf-life calculations categorized into Expired, Expiring in 7 Days, 30 Days, 60 Days, and Safe.
2. **Strict FEFO (First Expiry, First Out) Stock Dispatching:** Automated prescription dispensing that ensures batches expiring earliest are dispensed first, while strictly forbidding expired stock from ever being dispensed.
3. **Proactive Low-Stock Alerts:** Continuous comparison between available non-expired stock and safety re-order minimums.
4. **Complete Audit Trail:** Immutable logging of stock receipts, customer dispensations, inventory reconciliations, and biomedical waste disposals.

---

## 2. Technologies Used

### Backend
- **Python 3.10+**
- **Flask 3.1+**: Lightweight, WSGI web application framework.
- **PyMySQL 1.2+**: Pure-Python MySQL client connecting Flask with MySQL database.
- **python-dotenv**: Environment variable management.
- **Werkzeug**: Cryptographic password hashing (`scrypt`) and session protection.
- **pytest**: Automated testing suite.

### Frontend
- **HTML5 & Semantic Markup**
- **CSS3 Design System**: Custom forest-green sidebar (`#0d3824`), emerald accents (`#10b981`), light-grey background (`#f4f6f9`), rounded cards, and high-contrast accessibility.
- **Bootstrap 5.3 & Bootstrap Icons**: Responsive grid, alerts, pills, and modals (bundled locally in `static/` for complete offline functionality).
- **Chart.js 4.4**: Interactive stock by therapeutic category bar chart and batch expiry doughnut chart.
- **JavaScript (ES6+)**: Live navbar clock, dynamic modal inputs, auto-dismiss alerts, and asynchronous chart updates.

### Database
- **MySQL 8.0+** (or **MariaDB / XAMPP / WAMP**)
- Database Name: `medistock_db`
- Normalized 3NF Schema with InnoDB foreign keys, unique constraints, and check constraints (`current_quantity >= 0`).

---

## 3. Project Directory Structure

```text
MINI PROJECT CSE/
├── MediStock.exe               # Standalone Windows Executable (Double-click to run anywhere)
├── dist/
│   └── MediStock.exe           # Built standalone executable
├── app.py                      # Application entry point and Flask app factory
├── config.py                   # Environment configuration and database settings
├── db.py                       # MySQL connection pool and parameterized SQL helpers
├── init_db.py                  # Automated MySQL database creation & seed script
├── database.sql                # Complete SQL schema DDL, foreign keys & demonstration data
├── requirements.txt            # Python package dependencies
├── .env.example                # Template for environment configuration
├── .gitignore                  # Git ignore rules for virtualenv, .env, and caches
├── README.md                   # Comprehensive guide and operational instructions
├── PROJECT_DOCUMENTATION.md    # Detailed academic mini-project documentation
│
├── templates/                  # Jinja2 HTML templates
│   ├── base.html               # Main layout: Dark-green sidebar, topbar, modals
│   ├── login.html              # Administrator authentication page
│   ├── dashboard.html          # Overview KPI cards, Chart.js graphs, alert banners
│   ├── medicines.html          # Medicine catalog listing, search, category filters
│   ├── add_medicine.html       # Register new medicine form with validation
│   ├── edit_medicine.html      # Update medicine master record
│   ├── inventory.html          # Batch stock management, FEFO dispatch, adjust modal
│   ├── expiry.html             # Real-time Expiry Management Center (Expired, 7d, 30d, 60d)
│   ├── low_stock.html          # Automatic low-stock detection and replenishment
│   ├── reports.html            # Tabbed intelligence reports with print & CSV export
│   ├── movements.html          # Complete stock movement audit history
│   └── error.html              # Custom 404/500 error views
│
├── static/                     # Static assets (Vendored for offline reliability)
│   ├── css/
│   │   ├── bootstrap.min.css       # Bootstrap 5.3 styling
│   │   ├── bootstrap-icons.min.css # Bootstrap icon glyph definitions
│   │   ├── style.css               # MediStock custom design system
│   │   └── fonts/                  # Bootstrap Icons WOFF2/WOFF font files
│   └── js/
│       ├── bootstrap.bundle.min.js # Bootstrap interactive components (modals, dropdowns)
│       ├── chart.umd.min.js        # Chart.js visualization engine
│       └── script.js               # MediStock frontend logic and Chart.js loader
│
├── routes/                     # Modular Flask Blueprints
│   ├── __init__.py
│   ├── auth.py                 # Login, session establishment, logout, @login_required
│   ├── dashboard.py            # Dashboard rendering & Chart.js JSON API endpoint
│   ├── medicines.py            # Medicine CRUD, search, category filter, safe archiving
│   ├── inventory.py            # Batch inventory, FEFO dispatch, adjust, expiry, low stock
│   └── reports.py              # Reports generation and CSV streaming exports
│
├── services/                   # Core Business Logic Layer
│   ├── __init__.py
│   ├── expiry_service.py       # Date difference calculation, expiry status classification
│   └── stock_service.py        # FEFO ordering, low-stock threshold detection, movement auditing
│
└── tests/                      # Automated Test Suite
    ├── __init__.py
    ├── test_app.py             # Route status, session protection, validation tests
    └── test_business_logic.py  # Expiry calculation, FEFO simulation, password tests
```

---

## 4. Setup and Installation Instructions

### Option 1: Standalone Windows Executable (Recommended - Zero Setup)
A portable Windows executable is provided in the root folder: `MediStock.exe` (and in `dist/MediStock.exe`).
1. **Double-click** `MediStock.exe`.
2. A console window will initialize the server and **automatically open your default web browser** to `http://127.0.0.1:5000`.
3. If MySQL is running on port 3306, it connects to your MySQL database. If MySQL is offline, it automatically runs with the persistent local standby database.
4. Log in with the default credentials:
   - **Username:** `admin`
   - **Password:** `admin123`
5. To stop the application, press `Ctrl+C` in the console window or simply close the console window.

---

### Option 2: Running from Python Source Code

#### Step 1: Install Prerequisites
1. **Python 3.10+**: Download and install from [python.org](https://www.python.org/). (Ensure *"Add Python to PATH"* is checked during installation).
2. **MySQL Database**: You can use either:
   - **XAMPP** (Recommended for beginners): Download from [apachefriends.org](https://www.apachefriends.org/) and start the **MySQL** module in XAMPP Control Panel.
   - **MySQL Community Server**: Download from [dev.mysql.com](https://dev.mysql.com/downloads/installer/).

---

### Step 2: Configure Environment Variables
Inside the project root directory, create a `.env` file (or copy `.env.example`):
```bash
cp .env.example .env
```
Open `.env` and verify your MySQL credentials:
```env
# Application Secret
SECRET_KEY=medistock-secure-key-2026

# MySQL Database Settings (Default XAMPP settings: root with empty password)
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=
DB_NAME=medistock_db
```
*(If you set a password for MySQL during MySQL Server installation, enter it in `DB_PASSWORD`)*.

---

### Step 3: Activate Python Virtual Environment & Install Dependencies
Open PowerShell or Command Prompt in the project folder:
```powershell
# If virtual environment is not already created:
python -m venv venv

# Activate the virtual environment:
.\venv\Scripts\Activate.ps1
# (Or on Command Prompt: venv\Scripts\activate.bat)

# Install required packages:
pip install -r requirements.txt
```

---

### Step 4: Initialize the MySQL Database
Make sure your MySQL server (or XAMPP MySQL) is running. Then run:
```powershell
python init_db.py
```
This automated command:
1. Connects to your MySQL server.
2. Creates the database `medistock_db`.
3. Creates all 4 tables (`users`, `medicines`, `medicine_batches`, `stock_movements`).
4. Generates the default administrator account.
5. Populates **18 diverse pharmaceutical medicines** and realistic demonstration batches with **dynamically calculated relative expiry dates** (some expired, some expiring in 7 days, 30 days, 60 days, and safe stock).

Alternatively, you can import `database.sql` directly inside **phpMyAdmin** (`http://localhost/phpmyadmin`) or MySQL Workbench.

---

### Step 5: Start the MediStock Web Application
Run the Flask server:
```powershell
python app.py
```
Output in terminal:
```text
============================================================
  Starting MEDISTOCK - Pharmacy Inventory System
  Database target: root@localhost:3306/medistock_db
============================================================
[OK] Successfully connected to MySQL database 'medistock_db'.
 * Serving Flask app 'app'
 * Debug mode: on
 * Running on http://127.0.0.1:5000
```

---

### Step 6: Open MediStock in Your Browser
Open your browser and navigate to:
**[http://127.0.0.1:5000](http://127.0.0.1:5000)**

Log in with the demonstration administrator credentials:
- **Username:** `admin`
- **Password:** `admin123`

---

## 5. Modules and Features Explanation

### 1. Authentication & Security Module (`routes/auth.py`)
- Session-based authentication stored in signed HTTP cookies.
- Passwords hashed using `werkzeug.security.generate_password_hash` (`scrypt`).
- All internal dashboard and management pages are strictly protected by the `@login_required` decorator.
- Safe redirect back to the requested URL after logging in.

### 2. Operational Dashboard (`routes/dashboard.py` & `templates/dashboard.html`)
- **Live KPI Metric Cards:** Total catalog medicines, available non-expired stock, quarantined expired stock, and low-stock count.
- **Urgent Expiry Notice Banner:** Appears automatically whenever batches are expired or within 7 days of expiration.
- **Chart.js Visualizations:**
  - Bar Chart: Real-time available units grouped by therapeutic category.
  - Doughnut Chart: Proportional breakdown of inventory shelf life (Expired, 7d, 30d, 60d, Safe).
- **Recent Movements & Watchlist:** Live audit logs of recent dispenses and top deficit items.

### 3. Medicine Master Catalog (`routes/medicines.py`)
- Complete **CRUD** functionality (Create, Read, Update, Delete).
- Form validation on required fields, positive integer thresholds, and prevention of duplicate brand names.
- Multi-field search (Brand Name, Generic Chemical, Manufacturer).
- Dropdown category filter with automatic pagination.
- **Safe Soft Deletion / Archiving:** When deleting a medicine with existing stock movements, the system sets `is_active = 0` to preserve foreign key integrity and financial transaction history.

### 4. Batch Inventory & FEFO Dispatch (`routes/inventory.py` & `services/stock_service.py`)
- Medicines are tracked at the **batch level** (`batch_number`, `purchase_date`, `expiry_date`, `purchase_price`, `selling_price`, `current_quantity`).
- **FEFO (First Expiry, First Out) Dispatch:**
  - Dispatches stock strictly in order of earliest expiry date.
  - Automatically prevents dispatching expired batches.
  - Rejects dispatch if requested quantity exceeds total non-expired stock.
  - Automatically updates batch remaining quantities and records an immutable `OUT` transaction in `stock_movements`.
- **Manual Stock Reconciliation & Disposal:** Allows adjusting stock for physical count audits or safely recording biomedical destruction of expired stock.

### 5. Point of Sale (POS) & Billing Module (`routes/billing.py`)
- **Multi-Medicine Invoicing:** Add several medicines to one patient bill with dynamic quantity selectors and stock availability checks.
- **Bilingual Medicine Identification:** Medicine names are presented simultaneously in English and Kannada (e.g. `Dolo 650 (ಡೋಲೋ 650)`).
- **Automated Financial Calculations:** Real-time subtotal, configurable percentage discount, and selectable GST tax tiers (0%, 5%, 12%, 18%).
- **Multi-Payment Modes:** Support for **Cash (ನಗದು)**, **UPI (PhonePe / GPay / Paytm)**, and **Card (Debit / Credit)** with optional transaction reference tracking.
- **Automatic FEFO Stock Deduction:** Stock is immediately deducted from the earliest expiring valid batch, with complete audit logging in `stock_movements`.
- **Printable Tax Invoice:** Thermal/A4 PDF-ready layout with hospital header, GSTIN, doctor details, amount in words, and one-click print preview (`window.print()`).
- **Sales History & Analytics:** Daily revenue metrics, invoice count, and one-click CSV export.

### 6. Expiry Management Center (`templates/expiry.html` & `services/expiry_service.py`)
- Real-time comparison between `CURRENT_DATE` and batch `expiry_date`.
- Color-coded badges:
  - **Expired (Red):** `days < 0` (Excluded from active sales).
  - **Critical (Pulsing Red):** `0 <= days <= 7`.
  - **Warning (Orange):** `8 <= days <= 30`.
  - **Notice (Blue):** `31 <= days <= 60`.
  - **Safe (Green):** `days > 60`.
- Quick-action button to safely dispose and record expired stock destruction.

### 6. Low-Stock Alert System (`templates/low_stock.html`)
- Compares available non-expired inventory against each medicine's `min_stock_level`.
- Shows exact deficit units required for replenishment.
- One-click modal to register new replenishment stock batches directly for deficit items.

### 7. Intelligence Reports & CSV Export (`routes/reports.py` & `templates/reports.html`)
- Tabbed reporting for:
  1. Complete Inventory Stock Report
  2. Critical Low-Stock Re-Order Report
  3. Expired Stock Financial Loss Report
  4. 60-Day Expiry Forecast Report
  5. Stock Movements Audit Trail
- **Export to CSV:** Direct CSV download for each report with a single click.
- **Print Friendly:** Dedicated CSS print styles (`@media print`) that format clean printable reports with hospital header and timestamp.

---

## 6. Running Automated Tests

Run the full pytest suite from the project directory:
```powershell
.\venv\Scripts\python.exe -m pytest tests/ -v
```
All **16 comprehensive test cases** verify:
- Login page rendering and demonstration credentials.
- Protected route redirection.
- Session termination on logout.
- Batch creation validation (rejects negative prices, invalid dates, negative quantities).
- FEFO dispatch validation (rejects negative or zero quantities).
- Stock adjustment validation.
- Cryptographic password hashing and verification.
- Expiry date calculation for all 5 shelf-life categories.
- FEFO priority sorting and multi-batch dispatch deduction simulation.
- Low-stock detection ignoring expired stock units.

---

## 7. Troubleshooting

| Issue | Cause | Solution |
| :--- | :--- | :--- |
| `Can't connect to MySQL server on 'localhost'` | MySQL service is not running | Start MySQL in the XAMPP Control Panel or start the Windows MySQL service (`services.msc`). |
| `Access denied for user 'root'@'localhost'` | MySQL password does not match | Check your `.env` file and set `DB_PASSWORD` to your MySQL root password (leave blank for XAMPP default). |
| `Unknown database 'medistock_db'` | Database not created yet | Run `python init_db.py` in your terminal to automatically build the database. |
| `Port 5000 already in use` | Another process is using port 5000 | In `app.py`, change `port=5000` to `port=5050` or another available port. |

