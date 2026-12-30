# MEDISTOCK — MEDICINE INVENTORY AND EXPIRY MANAGEMENT SYSTEM
## College Mini-Project Academic Documentation & Project Report

---

## 1. ABSTRACT
In modern healthcare facilities and retail pharmacies, effective drug inventory control is a critical determinant of patient safety, clinical efficacy, and business viability. Traditional manual inventory methods often fail to track pharmaceutical expiry dates at the batch level, resulting in accidental dispensing of expired medications, unexpected stockouts of essential formulations, and significant financial wastage.

**MediStock** is an advanced, web-based Medicine Inventory and Expiry Management System designed to modernize pharmacy operations. Built with a Python-Flask backend, a normalized MySQL relational database, and an intuitive Bootstrap 5 responsive frontend, MediStock introduces automated batch-level tracking, real-time expiry categorization, proactive low-stock detection, and algorithmic **First Expiry, First Out (FEFO)** stock dispatching. This report presents the comprehensive design, database architecture, mathematical classification models, security protocols, implementation details, and verification results of the MediStock system.

---

## 2. INTRODUCTION
Pharmaceutical inventory management differs fundamentally from standard commercial inventory systems due to two inflexible parameters:
1. **Strict Shelf-Life Expiry:** Every medicine batch has a non-negotiable expiration date mandated by drug regulatory authorities. Dispensing an expired formulation can cause severe adverse health effects or death.
2. **Batch Heterogeneity:** The same pharmaceutical product (e.g., Paracetamol 500mg) can exist simultaneously in a pharmacy across several manufacturing batches, each characterized by different purchase dates, expiry dates, acquisition costs, and retail prices.

MediStock provides pharmacy administrators with a unified digital command center. By eliminating manual register lookups and spreadsheet errors, the system ensures regulatory compliance, minimizes stock loss, and streamlines dispensing workflows.

---

## 3. PROBLEM STATEMENT
Pharmacies operating under manual or rudimentary spreadsheet-based systems face severe operational hazards:
- **Human Oversight in Expiry Monitoring:** Pharmacy staff cannot inspect thousands of individual packaging boxes daily to identify expired products.
- **Dispensing Errors:** Under busy counter conditions, staff frequently pull the nearest available box rather than the earliest expiring one, leaving older batches to spoil on rear shelves.
- **Stockouts of Critical Drugs:** Lack of automated threshold warnings results in sudden depletion of life-saving medicines.
- **Inaccurate Audit Trails:** Discrepancies between purchased stock, dispensed quantities, and damaged goods cannot be traced accurately without an immutable movement log.

---

## 4. EXISTING SYSTEM VS. PROPOSED SYSTEM

### 4.1 Limitations of the Existing System
- Manual stock recording using paper registers or static Microsoft Excel sheets.
- High vulnerability to human transcription errors.
- No automated visual alerts for medicines nearing expiry.
- Random or Last-In-First-Out (LIFO) dispensing instead of regulatory FEFO.
- Lack of role-based access control and session security.
- Time-consuming and error-prone monthly auditing procedures.

### 4.2 Advantages of the Proposed MediStock System
- **Automated Real-Time Expiry Engine:** Dynamic date calculation on every page load against the host system clock.
- **FEFO (First Expiry, First Out) Dispatch Engine:** Automatic prioritization of batches with the earliest expiry date during dispensing, with absolute rejection of expired batches.
- **Safety Re-order Minimums:** Real-time calculation of available, non-expired stock against predefined minimum thresholds, highlighting exact deficit units.
- **Relational Integrity & Safe Archiving:** Soft deletion prevents orphan records and preserves historical financial logs.
- **Interactive Visual Analytics:** Integrated Chart.js dashboards displaying stock distribution across therapeutic categories and shelf-life health.
- **Instant Auditing & Export:** One-click CSV generation and printer-friendly reports.

---

## 5. OBJECTIVES OF THE PROJECT
1. Develop a secure, web-accessible pharmaceutical management system with role-based session authentication.
2. Design a 3NF normalized MySQL database capturing medicine master data, batch details, financial prices, and audit logs.
3. Implement an automated Expiry Management Engine categorizing batches into **Expired**, **Critical (&le; 7 Days)**, **Warning (&le; 30 Days)**, **Notice (&le; 60 Days)**, and **Safe**.
4. Enforce an algorithmic FEFO dispatch mechanism that automatically deducts stock in correct chronological order.
5. Provide automatic low-stock detection based strictly on valid, non-expired inventory.
6. Provide downloadable CSV reports and printable audit documentation for pharmacy administrators.

---

## 6. SYSTEM REQUIREMENTS SPECIFICATION

### 6.1 Hardware Requirements
- **Processor:** Intel Core i3 / AMD Ryzen 3 or higher.
- **RAM:** Minimum 4 GB (8 GB recommended).
- **Hard Disk:** 500 MB available storage for application, dependencies, and database.
- **Display:** 1024x768 minimum screen resolution (responsive on mobile devices).

### 6.2 Software Requirements
- **Operating System:** Windows 10/11, macOS, or Linux.
- **Programming Language:** Python 3.10 or higher.
- **Web Framework:** Flask 3.1.
- **Database Engine:** MySQL 8.0+ / MariaDB 10.4+ (XAMPP or standalone).
- **Web Browser:** Google Chrome, Mozilla Firefox, Microsoft Edge, or Safari.
- **Python Libraries:** `PyMySQL`, `python-dotenv`, `Werkzeug`, `pytest`, `cryptography`.

---

## 7. SYSTEM ARCHITECTURE

```mermaid
flowchart TD
    subgraph Client_Tier["Client Tier (Browser)"]
        UI["User Interface (HTML5, Bootstrap 5.3)"]
        Charts["Chart.js Dynamic Visualizations"]
        JS["Client Scripts & Live Clock (ES6)"]
    end

    subgraph Application_Tier["Application Tier (Flask WSGI Server)"]
        Router["Flask URL Routing & Blueprints"]
        AuthModule["Authentication & Session Guard (@login_required)"]
        
        subgraph Services["Core Business Logic Services"]
            ExpiryService["Expiry Management Service (Date Diff & Categorization)"]
            StockService["Stock & FEFO Dispatch Service"]
        end
    end

    subgraph Data_Tier["Data Tier (MySQL Relational Database)"]
        DB[(medistock_db)]
        UsersTable["users"]
        MedicinesTable["medicines"]
        BatchesTable["medicine_batches"]
        MovementsTable["stock_movements"]
    end

    UI -->|HTTP Requests| Router
    Router --> AuthModule
    AuthModule --> Services
    Services -->|PyMySQL Connection Pool| DB
    DB --> UsersTable
    DB --> MedicinesTable
    DB --> BatchesTable
    DB --> MovementsTable
    Services -->|JSON / Rendered Templates| UI
```

---

## 8. DATABASE DESIGN AND ENTITY RELATIONSHIP

### 8.1 Entity Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ STOCK_MOVEMENTS : performs
    MEDICINES ||--|{ MEDICINE_BATCHES : contains
    MEDICINE_BATCHES ||--o{ STOCK_MOVEMENTS : generates

    USERS {
        int id PK
        string username UK
        string password_hash
        string full_name
        string email
        string role
        timestamp created_at
    }

    MEDICINES {
        int id PK
        string name
        string generic_name
        string category
        string manufacturer
        text description
        int min_stock_level
        string unit
        tinyint is_active
        timestamp created_at
        timestamp updated_at
    }

    MEDICINE_BATCHES {
        int id PK
        int medicine_id FK
        string batch_number
        int initial_quantity
        int current_quantity
        date purchase_date
        date expiry_date
        decimal purchase_price
        decimal selling_price
        string status
        timestamp created_at
    }

    STOCK_MOVEMENTS {
        int id PK
        int batch_id FK
        enum movement_type
        int quantity
        string reason
        string reference_no
        int performed_by FK
        timestamp movement_date
    }
```

### 8.2 Database Tables Description

#### Table 1: `users`
Stores administrative user accounts and cryptographic password hashes.
- `id` (INT, PK, AUTO_INCREMENT): Unique user identifier.
- `username` (VARCHAR(50), UNIQUE, NOT NULL): Administrator login handle.
- `password_hash` (VARCHAR(255), NOT NULL): Scrypt hashed credentials.
- `full_name` (VARCHAR(100), NOT NULL): Real name of the pharmacist/administrator.
- `role` (VARCHAR(20), NOT NULL): Access permission tier (`admin`).

#### Table 2: `medicines`
Represents the pharmaceutical master catalog.
- `id` (INT, PK, AUTO_INCREMENT): Unique medicine identifier.
- `name` (VARCHAR(150), NOT NULL): Commercial brand name (e.g., *Dolo 650*).
- `generic_name` (VARCHAR(150), NOT NULL): Chemical formulation (e.g., *Paracetamol*).
- `category` (VARCHAR(80), NOT NULL): Therapeutic classification (e.g., *Antibiotics*, *Cardiovascular*).
- `manufacturer` (VARCHAR(150), NOT NULL): Pharmaceutical producing company.
- `min_stock_level` (INT, NOT NULL, DEFAULT 15): Minimum safety buffer quantity.
- `unit` (VARCHAR(30), NOT NULL): Measurement unit (*Tablets*, *Capsules*, *Syrup*, *Tubes*).
- `is_active` (TINYINT(1), DEFAULT 1): Soft-delete flag preserving history.

#### Table 3: `medicine_batches`
Tracks individual manufacturing lots, expiration dates, and financial pricing.
- `id` (INT, PK, AUTO_INCREMENT): Unique batch identifier.
- `medicine_id` (INT, FK -> `medicines.id`, ON DELETE RESTRICT).
- `batch_number` (VARCHAR(50), NOT NULL): Manufacturer lot number.
- `initial_quantity` (INT, NOT NULL): Units received at purchase.
- `current_quantity` (INT, NOT NULL, CHECK >= 0): Available units remaining.
- `purchase_date` (DATE, NOT NULL): Acquisition date.
- `expiry_date` (DATE, NOT NULL): Mandated product expiration date.
- `purchase_price` (DECIMAL(10,2), NOT NULL): Cost price per unit.
- `selling_price` (DECIMAL(10,2), NOT NULL): Maximum Retail Price (MRP) per unit.
- Unique constraint on (`medicine_id`, `batch_number`).

#### Table 4: `stock_movements`
Immutable audit log recording every inventory change.
- `id` (INT, PK, AUTO_INCREMENT): Movement event identifier.
- `batch_id` (INT, FK -> `medicine_batches.id`, ON DELETE RESTRICT).
- `movement_type` (ENUM: `IN`, `OUT`, `ADJUSTMENT`, `DISPOSAL`).
- `quantity` (INT, NOT NULL): Number of units affected.
- `reason` (VARCHAR(255), NOT NULL): Operational explanation.
- `reference_no` (VARCHAR(100)): Purchase order or prescription invoice reference.
- `performed_by` (INT, FK -> `users.id`, ON DELETE SET NULL).
- `movement_date` (TIMESTAMP, DEFAULT CURRENT_TIMESTAMP).

---

## 9. DETAILED MODULE DESCRIPTION

### 9.1 Authentication & Security Module
- **Mechanism:** Flask signed cookie sessions with `HttpOnly` and `SameSite='Lax'` flags.
- **Password Security:** Scrypt hashing prevents rainbow table attacks and credential leaks.
- **Route Protection:** Custom Python decorator `@login_required` intercepts unauthorized requests and safely redirects them to `/login` while preserving the intended destination parameter.

### 9.2 Dashboard Module
- Central operational cockpit showing 4 real-time KPI metrics: Total Catalog Items, Available Units, Quarantined Expired Batches, and Low-Stock Alert Count.
- Asynchronous Chart.js integration polling `/api/dashboard/chart-data` for dynamic bar and doughnut visualization rendering.
- Real-time urgent alerts displaying immediate notices for medicines expiring within 7 days.

### 9.3 Medicine CRUD Module
- Full lifecycle management: Add, View, Edit, and Archive medicines.
- Strict server-side validation ensuring valid positive integers for minimum stock levels and non-empty clinical names.
- Multi-field search across Brand Name, Generic Composition, and Manufacturer.
- Safe Archiving: Deleting a medicine with past transaction history marks `is_active = 0`, keeping historical financial and stock audit tables perfectly intact.

### 9.4 Batch Inventory & FEFO Dispatch Module
- Tracks stock at the individual batch level.
- **First Expiry, First Out (FEFO) Dispatch Algorithm:**
  1. User specifies `medicine_id` and requested `quantity`.
  2. System executes a `FOR UPDATE` transaction lock on non-expired active batches where `expiry_date >= CURRENT_DATE` ordered by `expiry_date ASC`.
  3. Rejects transaction immediately if requested quantity exceeds total non-expired stock.
  4. Iterates through batches in strict order of earliest expiration, deducting units and logging individual `OUT` movement records.
  5. Completely blocks expired batches from being included in the dispatch pool.

### 9.5 Expiry Management Engine
- Calculates remaining shelf life dynamically:
  $$\Delta t = \text{expiry\_date} - \text{CURRENT\_DATE}$$
- Classifies batches into five standardized categories:
  - $\Delta t < 0$: **EXPIRED** (Quarantined, highlighted in red).
  - $0 \le \Delta t \le 7$: **EXPIRING WITHIN 7 DAYS** (Critical warning, pulsing badge).
  - $8 \le \Delta t \le 30$: **EXPIRING WITHIN 30 DAYS** (Warning, amber badge).
  - $31 \le \Delta t \le 60$: **EXPIRING WITHIN 60 DAYS** (Notice, blue badge).
  - $\Delta t > 60$: **SAFE** (Good shelf life, green badge).

### 9.6 Low-Stock Detection Module
- For every active medicine, calculates:
  $$\text{Available Stock} = \sum_{\substack{\text{batch } i \\ \text{expiry}_i \ge \text{today}}} \text{current\_quantity}_i$$
- Triggers alert if:
  $$\text{Available Stock} < \text{min\_stock\_level}$$
- Expired stock is strictly excluded from available stock calculations to ensure patient safety.

### 9.7 Reports & Analytics Module
- Provides tabbed reporting covering Inventory, Deficits, Expired Stock Financial Loss, 60-Day Expiry Forecasts, and Movement Audit Logs.
- Direct CSV streaming export using Python's native `csv` generator.
- Clean printable layout using CSS `@media print` rules.

---

## 10. TESTING AND VERIFICATION RESULTS

An automated test suite (`tests/`) containing 16 unit and integration test cases was executed with `pytest`:

| Test ID | Test Scenario | Expected Outcome | Result |
| :--- | :--- | :--- | :--- |
| **TC-01** | Administrator Login Page Load | Returns HTTP 200 with credentials display | **PASSED** |
| **TC-02** | Unauthenticated Route Access | Redirects with HTTP 302 to `/login` | **PASSED** |
| **TC-03** | Empty Login Form Submission | Displays error "Both username and password are required" | **PASSED** |
| **TC-04** | Administrator Logout Execution | Session cleared, redirected to `/login` with success alert | **PASSED** |
| **TC-05** | Batch Negative Quantity Validation | Raises ValueError rejecting batch | **PASSED** |
| **TC-06** | Batch Negative Price Validation | Raises ValueError rejecting batch | **PASSED** |
| **TC-07** | Batch Invalid Expiry Date Validation | Raises ValueError if expiry &le; purchase date | **PASSED** |
| **TC-08** | Dispatch Zero/Negative Quantity | Raises ValueError rejecting dispatch | **PASSED** |
| **TC-09** | Stock Adjustment Negative Qty | Raises ValueError rejecting negative adjustment | **PASSED** |
| **TC-10** | Password Hashing & Verification | Scrypt generates secure non-plain text hash; verifies properly | **PASSED** |
| **TC-11** | Expiry Calculation: Overdue Date | Categorized as `EXPIRED` (`is_expired = True`) | **PASSED** |
| **TC-12** | Expiry Calculation: 4 Days Left | Categorized as `EXPIRING_7_DAYS` | **PASSED** |
| **TC-13** | Expiry Calculation: 20 Days Left | Categorized as `EXPIRING_30_DAYS` | **PASSED** |
| **TC-14** | Expiry Calculation: 45 Days Left | Categorized as `EXPIRING_60_DAYS` | **PASSED** |
| **TC-15** | Expiry Calculation: 300 Days Left | Categorized as `SAFE` | **PASSED** |
| **TC-16** | FEFO Sorting & Low Stock Exclusion | Expired stock excluded from available units and dispatch pool | **PASSED** |

**Summary:** 16 tests executed, 16 passed, 0 failures (100% pass rate).

---

## 11. ADVANTAGES OF THE SYSTEM
1. **Zero Expired Medication Dispensing:** Algorithmic safeguards prevent human error from dispensing expired pharmaceuticals.
2. **Reduced Financial Waste:** FEFO dispatch ensures older batches are sold before newer ones, maximizing inventory turnover.
3. **No Stockouts:** Proactive deficit alerts notify pharmacy staff before critical medicines run out.
4. **Offline Capability:** All Bootstrap styles, web fonts, and Chart.js libraries are vendored locally in `static/`, ensuring the system functions seamlessly even without an active internet connection.
5. **Modern Professional Interface:** Forest-green pharmacy aesthetic designed for professional college viva and lab demonstrations.

---

## 12. LIMITATIONS
1. Barcode and QR code scanning hardware integration is not currently enabled (requires physical handheld optical scanner drivers).
2. Multi-branch distributed warehouse synchronization across distinct regional servers is not included in the single-store mini-project scope.
3. Automated SMS/WhatsApp notifications to suppliers require third-party paid gateway API credentials (e.g., Twilio).

---

## 13. FUTURE ENHANCEMENTS
1. **Barcode / GS1 DataMatrix Scanner Support:** Direct camera and USB barcode scanning for lightning-fast batch check-in.
2. **Automated Supplier Purchase Order Generation:** System automatically emails PDF purchase orders to distributors when stock drops below safety thresholds.
3. **Machine Learning Demand Forecasting:** Predicting seasonal disease trends (e.g., Dengue, Influenza) using historical consumption patterns.
4. **Patient Prescription History & E-Prescription Portal:** Tracking patient dosage history and cross-checking drug interactions.

---

## 14. CONCLUSION
**MediStock** successfully achieves all objectives established for this computer science mini-project. By combining a normalized MySQL relational database with a Python-Flask backend and an intuitive Bootstrap 5 frontend, the project delivers a production-grade inventory and expiry management solution. The system guarantees drug safety through its automated expiry classification and FEFO dispatching engine, prevents stockouts with real-time threshold detection, and provides complete accountability through an immutable stock movement audit trail.

