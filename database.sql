-- =====================================================================
-- MEDISTOCK: Medicine Inventory, Expiry Management & POS Billing System
-- Database Schema & Demonstration Seed Data (with Bilingual Kannada Support)
-- =====================================================================

CREATE DATABASE IF NOT EXISTS `medistock_db` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `medistock_db`;

-- Drop existing tables if re-initializing (in correct foreign key order)
DROP TABLE IF EXISTS `bill_items`;
DROP TABLE IF EXISTS `bills`;
DROP TABLE IF EXISTS `stock_movements`;
DROP TABLE IF EXISTS `medicine_batches`;
DROP TABLE IF EXISTS `medicines`;
DROP TABLE IF EXISTS `users`;

-- ---------------------------------------------------------------------
-- 1. USERS TABLE
-- ---------------------------------------------------------------------
CREATE TABLE `users` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `username` VARCHAR(50) NOT NULL UNIQUE,
    `password_hash` VARCHAR(255) NOT NULL,
    `full_name` VARCHAR(100) NOT NULL,
    `email` VARCHAR(100) DEFAULT NULL,
    `role` VARCHAR(20) NOT NULL DEFAULT 'admin',
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- 2. MEDICINES TABLE (with Bilingual Kannada Name support: name_kn)
-- ---------------------------------------------------------------------
CREATE TABLE `medicines` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `name` VARCHAR(150) NOT NULL,
    `name_kn` VARCHAR(150) DEFAULT NULL,
    `generic_name` VARCHAR(150) NOT NULL,
    `category` VARCHAR(80) NOT NULL,
    `manufacturer` VARCHAR(150) NOT NULL,
    `description` TEXT DEFAULT NULL,
    `min_stock_level` INT NOT NULL DEFAULT 15,
    `unit` VARCHAR(30) NOT NULL DEFAULT 'Tablets',
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX `idx_medicines_name` (`name`),
    INDEX `idx_medicines_name_kn` (`name_kn`),
    INDEX `idx_medicines_generic` (`generic_name`),
    INDEX `idx_medicines_category` (`category`),
    INDEX `idx_medicines_active` (`is_active`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- 3. MEDICINE BATCHES TABLE
-- Expiry dates and financial pricing are tracked per individual batch
-- ---------------------------------------------------------------------
CREATE TABLE `medicine_batches` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `medicine_id` INT NOT NULL,
    `batch_number` VARCHAR(50) NOT NULL,
    `initial_quantity` INT NOT NULL,
    `current_quantity` INT NOT NULL,
    `purchase_date` DATE NOT NULL,
    `expiry_date` DATE NOT NULL,
    `purchase_price` DECIMAL(10, 2) NOT NULL,
    `selling_price` DECIMAL(10, 2) NOT NULL,
    `status` VARCHAR(25) NOT NULL DEFAULT 'active',
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT `fk_batches_medicine` FOREIGN KEY (`medicine_id`) REFERENCES `medicines`(`id`) ON DELETE RESTRICT,
    CONSTRAINT `chk_current_qty_non_negative` CHECK (`current_quantity` >= 0),
    UNIQUE KEY `uk_medicine_batch` (`medicine_id`, `batch_number`),
    INDEX `idx_batches_expiry` (`expiry_date`),
    INDEX `idx_batches_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- 4. STOCK MOVEMENTS TABLE
-- Complete audit trail of IN, OUT (Dispense), ADJUSTMENT, and DISPOSAL
-- ---------------------------------------------------------------------
CREATE TABLE `stock_movements` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `batch_id` INT NOT NULL,
    `movement_type` ENUM('IN', 'OUT', 'ADJUSTMENT', 'DISPOSAL') NOT NULL,
    `quantity` INT NOT NULL,
    `reason` VARCHAR(255) NOT NULL,
    `reference_no` VARCHAR(100) DEFAULT NULL,
    `performed_by` INT DEFAULT NULL,
    `movement_date` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT `fk_movements_batch` FOREIGN KEY (`batch_id`) REFERENCES `medicine_batches`(`id`) ON DELETE RESTRICT,
    CONSTRAINT `fk_movements_user` FOREIGN KEY (`performed_by`) REFERENCES `users`(`id`) ON DELETE SET NULL,
    INDEX `idx_movements_batch` (`batch_id`),
    INDEX `idx_movements_date` (`movement_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- 5. BILLS / INVOICES TABLE (POS Module)
-- ---------------------------------------------------------------------
CREATE TABLE `bills` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `invoice_no` VARCHAR(50) NOT NULL UNIQUE,
    `customer_name` VARCHAR(100) NOT NULL DEFAULT 'Cash Customer',
    `customer_phone` VARCHAR(20) DEFAULT NULL,
    `doctor_name` VARCHAR(100) DEFAULT NULL,
    `subtotal` DECIMAL(10, 2) NOT NULL,
    `discount_percentage` DECIMAL(5, 2) NOT NULL DEFAULT 0.00,
    `discount_amount` DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    `tax_percentage` DECIMAL(5, 2) NOT NULL DEFAULT 5.00,
    `tax_amount` DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    `grand_total` DECIMAL(10, 2) NOT NULL,
    `payment_method` ENUM('CASH', 'UPI', 'CARD') NOT NULL DEFAULT 'CASH',
    `payment_ref` VARCHAR(100) DEFAULT NULL,
    `created_by` INT DEFAULT NULL,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT `fk_bills_user` FOREIGN KEY (`created_by`) REFERENCES `users`(`id`) ON DELETE SET NULL,
    INDEX `idx_bills_invoice` (`invoice_no`),
    INDEX `idx_bills_date` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- 6. BILL ITEMS TABLE (POS Line Items)
-- ---------------------------------------------------------------------
CREATE TABLE `bill_items` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `bill_id` INT NOT NULL,
    `medicine_id` INT NOT NULL,
    `batch_id` INT NOT NULL,
    `quantity` INT NOT NULL,
    `unit_price` DECIMAL(10, 2) NOT NULL,
    `total_price` DECIMAL(10, 2) NOT NULL,
    CONSTRAINT `fk_items_bill` FOREIGN KEY (`bill_id`) REFERENCES `bills`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_items_medicine` FOREIGN KEY (`medicine_id`) REFERENCES `medicines`(`id`) ON DELETE RESTRICT,
    CONSTRAINT `fk_items_batch` FOREIGN KEY (`batch_id`) REFERENCES `medicine_batches`(`id`) ON DELETE RESTRICT,
    INDEX `idx_items_bill` (`bill_id`),
    INDEX `idx_items_medicine` (`medicine_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- DEMONSTRATION SEED DATA
-- Default administrator: username 'admin', password 'admin123'
-- =====================================================================

INSERT INTO `users` (`id`, `username`, `password_hash`, `full_name`, `email`, `role`) VALUES
(1, 'admin', 'scrypt:32768:8:1$tyvFi5VEGJ2mwPM1$b411e50e3ebd98f009e60819fa7a069ad6248d6ea5824a919af3cfb40a8d5897b3d56e0c8b3d788ff16858ec8b967b23b18d5c0058dde0f839d12063927aa4c1', 'Pharmacy Administrator', 'admin@medistock.local', 'admin');

-- 18 Diverse Medicines with Authentic Kannada Names (ಕನ್ನಡ ಹೆಸರು)
INSERT INTO `medicines` (`id`, `name`, `name_kn`, `generic_name`, `category`, `manufacturer`, `description`, `min_stock_level`, `unit`, `is_active`) VALUES
(1, 'Dolo 650', 'ಡೋಲೋ 650', 'Paracetamol', 'Analgesics / Antipyretics', 'Micro Labs Ltd', 'Relief of mild to moderate pain and fever reduction.', 50, 'Tablets', 1),
(2, 'Augmentin 625 Duo', 'ಆಗ್ಮೆಂಟಿನ್ 625 ಡ್ಯುಯೊ', 'Amoxicillin + Clavulanic Acid', 'Antibiotics', 'GlaxoSmithKline', 'Broad spectrum antibiotic for bacterial infections.', 30, 'Tablets', 1),
(3, 'Azithral 500', 'ಅಜಿಥ್ರಾಲ್ 500', 'Azithromycin', 'Antibiotics', 'Alembic Pharmaceuticals', 'Macrolide antibiotic for respiratory tract infections.', 20, 'Tablets', 1),
(4, 'Glycomet 500 SR', 'ಗ್ಲೈಕೊಮೆಟ್ 500 ಎಸ್ಆರ್', 'Metformin Hydrochloride', 'Antidiabetic', 'USV Ltd', 'Oral anti-hyperglycemic drug for Type-2 Diabetes.', 40, 'Tablets', 1),
(5, 'Amlokind 5', 'ಆಮ್ಲೋಕಿಂಡ್ 5', 'Amlodipine Besylate', 'Cardiovascular', 'Mankind Pharma', 'Calcium channel blocker for hypertension and angina.', 30, 'Tablets', 1),
(6, 'Omez 20', 'ಒಮೆಜ್ 20', 'Omeprazole', 'Gastrointestinal', 'Dr. Reddy Laboratories', 'Proton pump inhibitor for acid reflux and GERD.', 25, 'Capsules', 1),
(7, 'Cetzine 10', 'ಸೆಟ್ಜಿನ್ 10', 'Cetirizine Hydrochloride', 'Antihistamines', 'Dr. Reddy Laboratories', 'Non-sedating antihistamine for allergies and hay fever.', 30, 'Tablets', 1),
(8, 'Atorva 10', 'ಅಟೋರ್ವಾ 10', 'Atorvastatin Calcium', 'Cardiovascular', 'Zydus Cadila', 'Statin for hypercholesterolemia and lipid reduction.', 25, 'Tablets', 1),
(9, 'Brufen 400', 'ಬ್ರೂಫೆನ್ 400', 'Ibuprofen', 'NSAIDs / Analgesics', 'Abbott India', 'Anti-inflammatory and analgesic for pain relief.', 40, 'Tablets', 1),
(10, 'Pan 40', 'ಪಾನ್ 40', 'Pantoprazole Sodium', 'Gastrointestinal', 'Alkem Laboratories', 'Reduces excess stomach acid and heals peptic ulcers.', 30, 'Tablets', 1),
(11, 'Telma 40', 'ಟೆಲ್ಮಾ 40', 'Telmisartan', 'Cardiovascular', 'Glenmark Pharmaceuticals', 'Angiotensin receptor blocker for high blood pressure.', 25, 'Tablets', 1),
(12, 'Ciplox 500', 'ಸಿಪ್ಲಾಕ್ಸ್ 500', 'Ciprofloxacin', 'Antibiotics', 'Cipla Ltd', 'Fluoroquinolone antibiotic for urinary and skin infections.', 20, 'Tablets', 1),
(13, 'Calcirol 60k', 'ಕ್ಯಾಲ್ಸಿರಾಲ್ 60ಕೆ', 'Cholecalciferol (Vit D3)', 'Vitamins & Supplements', 'Cadila Healthcare', 'High dose Vitamin D3 supplement for bone health.', 15, 'Sachets', 1),
(14, 'Montair LC', 'ಮಾಂಟೇರ್ ಎಲ್ ಸಿ', 'Montelukast + Levocetirizine', 'Respiratory', 'Cipla Ltd', 'Dual action anti-allergy and asthma symptom controller.', 25, 'Tablets', 1),
(15, 'Shelcal 500', 'ಶೆಲ್ಕಾಲ್ 500', 'Calcium + Vitamin D3', 'Vitamins & Supplements', 'Torrent Pharma', 'Calcium and vitamin supplement for strong bones.', 30, 'Tablets', 1),
(16, 'Candid B Cream 20g', 'ಕ್ಯಾಂಡಿಡ್ ಬಿ ಕ್ರೀಮ್ 20ಗ್ರಾಂ', 'Clotrimazole + Beclomethasone', 'Dermatology', 'Glenmark Pharmaceuticals', 'Topical antifungal and anti-inflammatory cream.', 10, 'Tubes', 1),
(17, 'Benadryl Cough Syrup 100ml', 'ಬೆನಾಡ್ರಿಲ್ ಸಿರಪ್ 100ಮಿಲಿ', 'Diphenhydramine + Ammonium Cl', 'Respiratory / Syrups', 'Johnson & Johnson', 'Soothes dry cough and relieves throat irritation.', 15, 'Bottles', 1),
(18, 'Zincovit Tablets', 'ಜಿಂಕೋವಿಟ್ ಮಾತ್ರೆಗಳು', 'Multivitamin & Multimineral + Zinc', 'Vitamins & Supplements', 'Apex Laboratories', 'Comprehensive daily health supplement and immunity booster.', 40, 'Tablets', 1);

-- Batches with dynamic relative dates
INSERT INTO `medicine_batches` (`id`, `medicine_id`, `batch_number`, `initial_quantity`, `current_quantity`, `purchase_date`, `expiry_date`, `purchase_price`, `selling_price`, `status`) VALUES
(1, 1, 'DL-2024-01', 100, 35, DATE_SUB(CURRENT_DATE, INTERVAL 180 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 5 DAY), 18.50, 30.00, 'active'),
(2, 1, 'DL-2025-08', 200, 140, DATE_SUB(CURRENT_DATE, INTERVAL 30 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 450 DAY), 19.00, 32.00, 'active'),
(3, 2, 'AUG-8812', 50, 6, DATE_SUB(CURRENT_DATE, INTERVAL 90 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 18 DAY), 120.00, 175.50, 'active'),
(4, 3, 'AZ-9901-EX', 40, 22, DATE_SUB(CURRENT_DATE, INTERVAL 400 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 14 DAY), 75.00, 115.00, 'active'),
(5, 3, 'AZ-9902-OK', 80, 65, DATE_SUB(CURRENT_DATE, INTERVAL 20 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 320 DAY), 78.00, 118.00, 'active'),
(6, 4, 'GLY-7731', 60, 28, DATE_SUB(CURRENT_DATE, INTERVAL 200 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 3 DAY), 22.00, 38.00, 'active'),
(7, 5, 'AML-5510', 100, 85, DATE_SUB(CURRENT_DATE, INTERVAL 40 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 280 DAY), 15.00, 28.00, 'active'),
(8, 6, 'OMZ-1011', 50, 18, DATE_SUB(CURRENT_DATE, INTERVAL 150 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 25 DAY), 32.00, 55.00, 'active'),
(9, 6, 'OMZ-1025', 100, 92, DATE_SUB(CURRENT_DATE, INTERVAL 10 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 500 DAY), 34.00, 58.00, 'active'),
(10, 7, 'CTZ-3320', 120, 95, DATE_SUB(CURRENT_DATE, INTERVAL 45 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 360 DAY), 12.00, 22.00, 'active'),
(11, 8, 'ATV-4412', 80, 50, DATE_SUB(CURRENT_DATE, INTERVAL 120 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 45 DAY), 55.00, 95.00, 'active'),
(12, 9, 'BRF-6611', 150, 110, DATE_SUB(CURRENT_DATE, INTERVAL 60 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 400 DAY), 16.00, 29.00, 'active'),
(13, 10, 'PAN-001-EX', 30, 14, DATE_SUB(CURRENT_DATE, INTERVAL 420 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 40 DAY), 60.00, 98.00, 'active'),
(14, 10, 'PAN-002-NW', 100, 80, DATE_SUB(CURRENT_DATE, INTERVAL 15 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 380 DAY), 62.00, 105.00, 'active'),
(15, 11, 'TLM-7801', 90, 72, DATE_SUB(CURRENT_DATE, INTERVAL 30 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 300 DAY), 70.00, 120.00, 'active'),
(16, 12, 'CPX-4010', 40, 5, DATE_SUB(CURRENT_DATE, INTERVAL 80 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 210 DAY), 28.00, 48.00, 'active'),
(17, 13, 'CAL-8921', 60, 45, DATE_SUB(CURRENT_DATE, INTERVAL 50 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 260 DAY), 42.00, 68.00, 'active'),
(18, 14, 'MNT-1212', 70, 48, DATE_SUB(CURRENT_DATE, INTERVAL 90 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 50 DAY), 85.00, 145.00, 'active'),
(19, 15, 'SHL-3419', 110, 88, DATE_SUB(CURRENT_DATE, INTERVAL 40 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 340 DAY), 65.00, 110.00, 'active'),
(20, 16, 'CND-9022', 25, 3, DATE_SUB(CURRENT_DATE, INTERVAL 160 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 6 DAY), 50.00, 85.00, 'active'),
(21, 17, 'BND-2210', 50, 36, DATE_SUB(CURRENT_DATE, INTERVAL 45 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 240 DAY), 72.00, 115.00, 'active'),
(22, 18, 'ZNC-6701', 120, 95, DATE_SUB(CURRENT_DATE, INTERVAL 25 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 480 DAY), 60.00, 105.00, 'active');

-- Stock Movements History
INSERT INTO `stock_movements` (`batch_id`, `movement_type`, `quantity`, `reason`, `reference_no`, `performed_by`, `movement_date`) VALUES
(1, 'IN', 100, 'Initial Purchase Order stock received', 'PO-2024-001', 1, DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 180 DAY)),
(1, 'OUT', 65, 'Prescription dispensing to walk-in patients', 'DISP-1011', 1, DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 40 DAY)),
(2, 'IN', 200, 'Quarterly bulk replenishment from manufacturer', 'PO-2025-014', 1, DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 30 DAY)),
(2, 'OUT', 60, 'OPD Pharmacy counter dispensing', 'DISP-1045', 1, DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 10 DAY)),
(3, 'IN', 50, 'Purchase received from distributor', 'PO-2025-008', 1, DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 90 DAY)),
(3, 'OUT', 44, 'Dispensed under antibiotic treatment cycles', 'DISP-1033', 1, DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 12 DAY)),
(4, 'IN', 40, 'Initial stock entry', 'PO-2024-005', 1, DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 400 DAY)),
(4, 'OUT', 18, 'Dispensed to outpatients', 'DISP-1019', 1, DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 90 DAY)),
(5, 'IN', 80, 'Fresh batch received', 'PO-2025-021', 1, DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 20 DAY)),
(5, 'OUT', 15, 'Counter sales', 'DISP-1055', 1, DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 5 DAY)),
(6, 'IN', 60, 'Monthly replenishment', 'PO-2025-010', 1, DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 200 DAY)),
(6, 'OUT', 32, 'Dispensed for diabetic care clinics', 'DISP-1028', 1, DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 8 DAY));

-- Demonstration Invoices / Bills (POS Module)
INSERT INTO `bills` (`id`, `invoice_no`, `customer_name`, `customer_phone`, `doctor_name`, `subtotal`, `discount_percentage`, `discount_amount`, `tax_percentage`, `tax_amount`, `grand_total`, `payment_method`, `payment_ref`, `created_by`, `created_at`) VALUES
(1, 'INV-2026-0001', 'Ramesh Kumar (ರಮೇಶ್ ಕುಮಾರ್)', '9876543210', 'Dr. S. K. Rao (MBBS, MD)', 320.00, 5.00, 16.00, 5.00, 15.20, 319.20, 'UPI', 'UPI-9921048821', 1, DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 2 DAY)),
(2, 'INV-2026-0002', 'Pooja Hegde (ಪೂಜಾ ಹೆಗ್ಡೆ)', '9123456780', 'Dr. Ananya Patil', 175.50, 0.00, 0.00, 5.00, 8.78, 184.28, 'CASH', NULL, 1, DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 1 DAY)),
(3, 'INV-2026-0003', 'Suresh Gowda (ಸುರೇಶ್ ಗೌಡ)', '9448123456', 'Dr. Manjunath (Physician)', 540.00, 10.00, 54.00, 5.00, 24.30, 510.30, 'CARD', 'CARD-TXN-4019', 1, CURRENT_TIMESTAMP);

INSERT INTO `bill_items` (`id`, `bill_id`, `medicine_id`, `batch_id`, `quantity`, `unit_price`, `total_price`) VALUES
(1, 1, 1, 1, 5, 30.00, 150.00),
(2, 1, 5, 7, 5, 28.00, 140.00),
(3, 1, 1, 1, 1, 30.00, 30.00),
(4, 2, 2, 3, 1, 175.50, 175.50),
(5, 3, 6, 8, 4, 55.00, 220.00),
(6, 3, 10, 14, 3, 105.00, 315.00),
(7, 3, 7, 10, 1, 22.00, 22.00);
