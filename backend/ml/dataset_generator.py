"""
Reproducible Synthetic Pharmacy Dataset Generator for MediStock AI (Phase 4).
Generates:
  - 60 distinct medicines across 14 therapeutic categories
  - 5 suppliers with realistic lead times & return policies
  - 3 pharmacy branches with distinct demand profiles (HIGH, MEDIUM, LOW)
  - Multiple batches per medicine (active, near-expiry excess, expired)
  - 365 days (12+ months) of seasonal synthetic historical sales (fixed seed=42)
Clearly labelled as synthetic demonstration data (`is_synthetic = 1`).
"""

import random
from datetime import date, timedelta
import numpy as np
from backend.db import create_connection, query_one

SYNTHETIC_SUPPLIERS = [
    ('Cipla MedSupply Distributors', 'Rajesh Menon', '+91 98450 11001', 'orders@cipladist.demo', 'Peenya Industrial Area, Bengaluru', 3, 60, 'Accepts returns up to 60 days before expiry for sealed packs.'),
    ('SunPharma Healthcare Logistics', 'Kavitha Rao', '+91 98450 11002', 'supply@sunlogistics.demo', 'Bommasandra Phase II, Bengaluru', 5, 45, 'Accepts returns 45+ days prior to expiry with 90% credit note.'),
    ('Apollo Wholesale Pharma Hub', 'Suresh Kulkarni', '+91 98450 11003', 'wholesale@apollohub.demo', 'Yeshwanthpur Market, Bengaluru', 4, 30, 'Returns permitted minimum 30 days before expiry.'),
    ('MedPlus Regional Depot', 'Ananya Deshmukh', '+91 98450 11004', 'depot@medplusreg.demo', 'Hebbal Ring Road, Bengaluru', 6, 75, 'Generous 75-day pre-expiry return policy on chronic therapies.'),
    ('Karnataka Generic Drug House', 'Mahesh Gowda', '+91 98450 11005', 'kgh@generics.demo', 'KR Road, Mysuru', 7, 30, '30-day return window; bulk discounts on 200+ units.'),
]

# 60 realistic medicines: (name, generic, category, manufacturer, form, unit, storage, reorder, base_daily_demand, seasonal_peak_month, purchase_price, selling_price)
SYNTHETIC_MEDICINES = [
    ('Dolo 650', 'Paracetamol 650mg', 'Analgesics', 'Micro Labs', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 80, 14.0, 11, 1.80, 3.20),
    ('Calpol 500', 'Paracetamol 500mg', 'Analgesics', 'GSK', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 60, 9.5, 11, 1.40, 2.50),
    ('Crocin Advance', 'Paracetamol Fast Release', 'Analgesics', 'Haleon', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 50, 8.0, 10, 1.60, 2.80),
    ('Brufen 400', 'Ibuprofen 400mg', 'Analgesics', 'Abbott', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 50, 6.5, 1, 1.70, 3.10),
    ('Combiflam', 'Ibuprofen + Paracetamol', 'Analgesics', 'Sanofi', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 60, 8.8, 12, 2.10, 3.90),
    ('Zerodol SP', 'Aceclofenac + Serratiopeptidase', 'Analgesics', 'Ipca Labs', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 45, 5.5, 1, 6.50, 11.50),
    ('Augmentin 625 Duo', 'Amoxicillin + Clavulanic Acid', 'Antibiotics', 'GSK', 'Tablets', 'Tablets', 'Cool Dry (<25C)', 45, 6.8, 11, 14.00, 22.50),
    ('Azithral 500', 'Azithromycin 500mg', 'Antibiotics', 'Alembic', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 40, 7.2, 12, 15.50, 24.00),
    ('Taxim-O 200', 'Cefixime 200mg', 'Antibiotics', 'Alkem', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 35, 4.5, 8, 8.20, 13.50),
    ('Ciplox 500', 'Ciprofloxacin 500mg', 'Antibiotics', 'Cipla', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 35, 4.2, 7, 3.80, 6.50),
    ('Moxikind CV 625', 'Amoxicillin + Clavulanate', 'Antibiotics', 'Mankind', 'Tablets', 'Tablets', 'Cool Dry (<25C)', 30, 3.8, 11, 11.00, 18.50),
    ('Monocef-O 200', 'Cefpodoxime 200mg', 'Antibiotics', 'Aristo', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 30, 3.1, 9, 13.50, 21.00),
    ('Glycomet 500 SR', 'Metformin HCl 500mg', 'Antidiabetic', 'USV Ltd', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 90, 12.0, 5, 2.00, 3.50),
    ('Glycomet GP 2', 'Glimepiride + Metformin', 'Antidiabetic', 'USV Ltd', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 60, 7.8, 5, 8.50, 14.00),
    ('Janumet 50/500', 'Sitagliptin + Metformin', 'Antidiabetic', 'MSD', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 30, 2.6, 6, 19.00, 29.50),
    ('Mixtard 30/70 Pen', 'Human Insulin 100IU', 'Antidiabetic', 'Novo Nordisk', 'Injection', 'Cartridges', 'Refrigerated (2-8C)', 20, 1.8, 6, 240.00, 340.00),
    ('Galvus Met 50/500', 'Vildagliptin + Metformin', 'Antidiabetic', 'Novartis', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 35, 3.4, 4, 16.00, 25.00),
    ('Amlokind 5', 'Amlodipine 5mg', 'Cardiovascular', 'Mankind', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 75, 10.2, 4, 1.50, 2.80),
    ('Telma 40', 'Telmisartan 40mg', 'Cardiovascular', 'Glenmark', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 70, 9.4, 3, 7.50, 12.80),
    ('Atorva 10', 'Atorvastatin 10mg', 'Cardiovascular', 'Zydus', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 60, 8.1, 4, 5.20, 9.20),
    ('Ecosprin 75', 'Aspirin 75mg', 'Cardiovascular', 'USV Ltd', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 80, 11.5, 2, 0.80, 1.60),
    ('Concor 5', 'Bisoprolol 5mg', 'Cardiovascular', 'Merck', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 35, 3.9, 1, 8.00, 13.50),
    ('Rosuvas 10', 'Rosuvastatin 10mg', 'Cardiovascular', 'Sun Pharma', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 45, 5.4, 3, 12.00, 19.80),
    ('Pan 40', 'Pantoprazole 40mg', 'Gastrointestinal', 'Alkem', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 85, 12.5, 7, 6.20, 10.80),
    ('Pan-D Capsule', 'Pantoprazole + Domperidone', 'Gastrointestinal', 'Alkem', 'Capsules', 'Capsules', 'Room Temp (15-25C)', 70, 10.0, 8, 9.50, 16.50),
    ('Omez 20', 'Omeprazole 20mg', 'Gastrointestinal', 'Dr. Reddy', 'Capsules', 'Capsules', 'Room Temp (15-25C)', 65, 8.4, 7, 3.40, 6.00),
    ('Rantac 150', 'Ranitidine 150mg', 'Gastrointestinal', 'J.B. Chemicals', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 40, 3.2, 6, 1.20, 2.20),
    ('Digene Gel 200ml', 'Magnesium Hydroxide + Simethicone', 'Gastrointestinal', 'Abbott', 'Syrup', 'Bottles', 'Cool Dry (<25C)', 25, 2.9, 8, 95.00, 148.00),
    ('Econorm Sachet', 'Saccharomyces boulardii', 'Gastrointestinal', 'Dr. Reddy', 'Sachets', 'Sachets', 'Refrigerated (2-8C)', 30, 3.5, 7, 32.00, 52.00),
    ('Montair LC', 'Montelukast + Levocetirizine', 'Respiratory', 'Cipla', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 60, 8.9, 12, 11.50, 19.50),
    ('Asthalin Inhaler', 'Salbutamol 100mcg', 'Respiratory', 'Cipla', 'Inhaler', 'Units', 'Room Temp (<30C)', 25, 3.2, 11, 105.00, 165.00),
    ('Foracort 200 Inhaler', 'Budesonide + Formoterol', 'Respiratory', 'Cipla', 'Inhaler', 'Units', 'Room Temp (<30C)', 20, 2.1, 12, 260.00, 385.00),
    ('Benadryl Cough Syrup', 'Diphenhydramine + Ammonium Cl', 'Respiratory', 'Kenvue', 'Syrup', 'Bottles', 'Room Temp (15-25C)', 35, 5.2, 11, 78.00, 128.00),
    ('Ascoril LS Syrup', 'Levosalbutamol + Ambroxol', 'Respiratory', 'Glenmark', 'Syrup', 'Bottles', 'Room Temp (15-25C)', 35, 4.9, 12, 82.00, 134.00),
    ('Cetzine 10', 'Cetirizine 10mg', 'Antihistamines', 'Dr. Reddy', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 70, 9.8, 10, 1.50, 2.90),
    ('Allegra 120', 'Fexofenadine 120mg', 'Antihistamines', 'Sanofi', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 45, 5.8, 9, 13.00, 21.50),
    ('Avil 25', 'Pheniramine 25mg', 'Antihistamines', 'Sanofi', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 40, 4.0, 9, 0.90, 1.80),
    ('Shelcal 500', 'Calcium + Vitamin D3', 'Vitamins', 'Torrent', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 65, 8.7, 5, 6.80, 11.80),
    ('Zincovit Tablets', 'Multivitamins + Zinc', 'Vitamins', 'Apex Labs', 'Tablets', 'Tablets', 'Cool Dry (<25C)', 70, 9.6, 11, 7.20, 12.20),
    ('Becosules Capsules', 'B-Complex + Vitamin C', 'Vitamins', 'Pfizer', 'Capsules', 'Capsules', 'Cool Dry (<25C)', 60, 8.3, 6, 3.00, 5.20),
    ('Calcirol Sachet', 'Cholecalciferol 60000 IU', 'Vitamins', 'Cadila', 'Sachets', 'Sachets', 'Cool Dry (<25C)', 30, 3.4, 1, 38.00, 62.00),
    ('Neurobion Forte', 'Vitamin B1 + B6 + B12', 'Vitamins', 'P&G Health', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 65, 8.5, 4, 2.40, 4.20),
    ('Candid-B Cream 20g', 'Clotrimazole + Beclomethasone', 'Dermatology', 'Glenmark', 'Cream', 'Tubes', 'Cool Dry (<25C)', 25, 3.1, 7, 68.00, 112.00),
    ('Betadine Ointment', 'Povidone Iodine 5%', 'Dermatology', 'Win-Medicare', 'Ointment', 'Tubes', 'Room Temp (15-25C)', 30, 3.6, 6, 75.00, 120.00),
    ('Soframycin Skin Cream', 'Framycetin Sulphate', 'Dermatology', 'Sanofi', 'Cream', 'Tubes', 'Room Temp (15-25C)', 30, 3.3, 7, 36.00, 58.00),
    ('Mupirocin 2% Ointment', 'Mupirocin Topical', 'Dermatology', 'GSK', 'Ointment', 'Tubes', 'Cool Dry (<25C)', 20, 1.5, 8, 92.00, 145.00),
    ('Thyronorm 50mcg', 'Levothyroxine 50mcg', 'Endocrinology', 'Abbott', 'Tablets', 'Tablets', 'Cool Dry (<25C)', 55, 6.9, 5, 2.10, 3.80),
    ('Eltroxin 100mcg', 'Levothyroxine 100mcg', 'Endocrinology', 'GSK', 'Tablets', 'Tablets', 'Cool Dry (<25C)', 35, 3.8, 5, 2.60, 4.50),
    ('Tears Naturale II', 'Hypromellose Eye Drops', 'Ophthalmology', 'Alcon', 'Drops', 'Bottles', 'Cool Dry (<25C)', 20, 1.7, 4, 98.00, 155.00),
    ('Moxiflox Eye Drops', 'Moxifloxacin 0.5%', 'Ophthalmology', 'Sun Pharma', 'Drops', 'Bottles', 'Cool Dry (<25C)', 20, 1.4, 8, 72.00, 118.00),
    ('Voveran Emulgel 30g', 'Diclofenac Diethylamine', 'Topical Analgesic', 'Novartis', 'Gel', 'Tubes', 'Room Temp (15-25C)', 30, 3.7, 12, 85.00, 138.00),
    ('Electral ORS Powder', 'WHO Oral Rehydration Salts', 'Electrolytes', 'FDC Ltd', 'Sachets', 'Sachets', 'Room Temp (15-25C)', 60, 7.6, 5, 14.00, 22.00),
    ('Paracip 650', 'Paracetamol 650mg', 'Analgesics', 'Cipla', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 60, 14.0, 8, 1.90, 3.30),
    ('Clavam 625', 'Amoxicillin + Clavulanic Acid', 'Antibiotics', 'Alkem', 'Tablets', 'Tablets', 'Cool Dry (<25C)', 40, 8.5, 11, 14.00, 21.50),
    ('Metformin 850 SR', 'Metformin Hydrochloride 850mg', 'Antidiabetic', 'Sun Pharma', 'Tablets', 'Tablets', 'Room Temp (15-25C)', 50, 11.0, 4, 2.80, 5.20),
    ('Olmesar 20', 'Olmesartan Medoxomil 20mg', 'Cardiovascular', 'Macleods', 'Tablets', 'Tablets', 'Room Temp (<30C)', 35, 7.0, 1, 7.20, 12.80),
    ('Montek AB', 'Montelukast + Acebrophylline', 'Respiratory', 'Sun Pharma', 'Tablets', 'Tablets', 'Cool Dry (<25C)', 35, 6.5, 12, 12.50, 20.00),
    ('Limcee 500mg', 'Ascorbic Acid (Vitamin C)', 'Vitamins', 'Abbott', 'Chewable Tablets', 'Tablets', 'Cool Dry (<25C)', 70, 16.0, 11, 1.60, 2.90),
    ('Nexpro RD 40', 'Esomeprazole + Domperidone', 'Gastrointestinal', 'Torrent Pharma', 'Capsules', 'Capsules', 'Room Temp (15-25C)', 45, 9.5, 5, 9.00, 15.60),
    ('Gabapin NT 400', 'Gabapentin + Nortriptyline', 'Neurology', 'Intas Pharma', 'Tablets', 'Tablets', 'Cool Dry (<25C)', 25, 4.5, 2, 11.80, 19.50),
]


def seed_synthetic_dataset(db_path=None, force=False):
    """
    Populates 60 medicines, 5 suppliers, multiple batches across 3 branches,
    and 365 days of reproducible synthetic sales (seed=42).
    """
    conn = create_connection(db_path)
    try:
        existing_meds = conn.execute("SELECT COUNT(*) AS c FROM medicines").fetchone()['c']
        if existing_meds >= 50 and not force:
            return {'status': 'already_seeded', 'medicines': existing_meds}

        if force:
            for tbl in [
                'sale_items', 'sales', 'inventory_transactions', 'expiry_alerts',
                'risk_predictions', 'recommendations', 'stock_transfers',
                'supplier_returns', 'demand_forecasts', 'purchase_orders',
                'medicine_batches', 'medicines', 'suppliers',
            ]:
                conn.execute(f"DELETE FROM {tbl}")

        rng = random.Random(42)
        np_rng = np.random.default_rng(42)
        today = date.today()

        # 1. Insert 5 Suppliers
        supplier_ids = []
        for sup in SYNTHETIC_SUPPLIERS:
            conn.execute(
                """
                INSERT OR IGNORE INTO suppliers
                (name, contact_person, phone, email, address, lead_time_days, return_window_days, return_policy_notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                sup,
            )
            row = conn.execute("SELECT id FROM suppliers WHERE name = ?", (sup[0],)).fetchone()
            supplier_ids.append(row['id'])

        # 2. Insert 60 Medicines
        med_records = []
        for idx, med in enumerate(SYNTHETIC_MEDICINES, start=1):
            name, gen, cat, mfr, form, unit, storage, reorder, base_demand, peak_mo, p_price, s_price = med
            bc = f"8901058{idx:06d}"
            conn.execute(
                """
                INSERT OR IGNORE INTO medicines
                (name, generic_name, category, manufacturer, dosage_form, unit, storage_requirements, reorder_level, barcode, description)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (name, gen, cat, mfr, form, unit, storage, reorder, bc, f"{gen} ({cat}) - Synthetic demo catalog item."),
            )
            row = conn.execute("SELECT id FROM medicines WHERE name = ?", (name,)).fetchone()
            med_records.append({
                'id': row['id'],
                'name': name,
                'cat': cat,
                'base_demand': base_demand,
                'peak_mo': peak_mo,
                'p_price': p_price,
                's_price': s_price,
                'reorder': reorder,
                'supplier_id': supplier_ids[idx % len(supplier_ids)],
            })

        # 3. Insert Multi-Branch Batches (healthy, near-expiry excess, and expired)
        branch_ids = [r['id'] for r in conn.execute("SELECT id FROM pharmacy_branches ORDER BY id ASC").fetchall()]
        branch_mult = {branch_ids[0]: 1.0, branch_ids[1]: 0.72, branch_ids[2]: 0.42}

        batch_lookup = {}  # (med_id, branch_id) -> primary batch_id
        for m_idx, m in enumerate(med_records):
            for b_id in branch_ids:
                # Batch A: Healthy long-expiry stock
                qty_a = max(15, int(m['base_demand'] * branch_mult[b_id] * rng.randint(18, 30)))
                exp_a = (today + timedelta(days=rng.randint(180, 520))).strftime('%Y-%m-%d')
                mfg_a = (today - timedelta(days=rng.randint(30, 120))).strftime('%Y-%m-%d')
                bnum_a = f"B{m['id']:02d}-{b_id}-H1"
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO medicine_batches
                    (medicine_id, branch_id, supplier_id, batch_number, batch_barcode, manufacturing_date, expiry_date,
                     initial_quantity, available_quantity, purchase_price, selling_price, stock_status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE')
                    """,
                    (m['id'], b_id, m['supplier_id'], bnum_a, f"MSAI-M{m['id']}-BR{b_id}-H1", mfg_a, exp_a,
                     qty_a, qty_a, m['p_price'], m['s_price']),
                )
                row_a = conn.execute(
                    "SELECT id FROM medicine_batches WHERE medicine_id = ? AND branch_id = ? AND batch_number = ?",
                    (m['id'], b_id, bnum_a),
                ).fetchone()
                batch_lookup[(m['id'], b_id)] = row_a['id']

                # Batch B: Near-expiry / excess batches on ~45% of medicines in Main/North for risk & redistribution demos
                if (m_idx % 2 == 0 and b_id == branch_ids[0]) or (m_idx % 5 == 0 and b_id == branch_ids[1]):
                    days_left = rng.choice([6, 12, 24, 38, 52, 72])
                    # Make excess quantity so predicted unsold > 0
                    qty_b = max(30, int(m['base_demand'] * days_left * rng.uniform(1.3, 2.4)))
                    exp_b = (today + timedelta(days=days_left)).strftime('%Y-%m-%d')
                    mfg_b = (today - timedelta(days=300)).strftime('%Y-%m-%d')
                    bnum_b = f"B{m['id']:02d}-{b_id}-NR"
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO medicine_batches
                        (medicine_id, branch_id, supplier_id, batch_number, batch_barcode, manufacturing_date, expiry_date,
                         initial_quantity, available_quantity, purchase_price, selling_price, stock_status)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'NEAR_EXPIRY')
                        """,
                        (m['id'], b_id, m['supplier_id'], bnum_b, f"MSAI-M{m['id']}-BR{b_id}-NR", mfg_b, exp_b,
                         qty_b, qty_b, m['p_price'], m['s_price']),
                    )

                # Batch C: Expired batch on select medicines for quarantine / loss reporting
                if m_idx % 9 == 0 and b_id == branch_ids[0]:
                    qty_c = rng.randint(12, 36)
                    exp_c = (today - timedelta(days=rng.randint(5, 35))).strftime('%Y-%m-%d')
                    mfg_c = (today - timedelta(days=420)).strftime('%Y-%m-%d')
                    bnum_c = f"B{m['id']:02d}-{b_id}-EX"
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO medicine_batches
                        (medicine_id, branch_id, supplier_id, batch_number, batch_barcode, manufacturing_date, expiry_date,
                         initial_quantity, available_quantity, purchase_price, selling_price, stock_status, is_quarantined)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EXPIRED', 1)
                        """,
                        (m['id'], b_id, m['supplier_id'], bnum_c, f"MSAI-M{m['id']}-BR{b_id}-EX", mfg_c, exp_c,
                         qty_c, qty_c, m['p_price'], m['s_price']),
                    )

                # Create intentional low-stock condition on Branch 3 (South) or Branch 2 (North) for redistribution targets!
                if m_idx % 4 == 0 and b_id == branch_ids[2]:
                    conn.execute(
                        "UPDATE medicine_batches SET available_quantity = 3, stock_status = 'LOW_STOCK' WHERE id = ?",
                        (row_a['id'],),
                    )

        # 4. Generate 365 days of Synthetic Historical Sales across all 3 branches
        start_day = today - timedelta(days=364)
        inv_counter = 1
        sales_rows = []
        sale_item_rows = []

        for day_offset in range(365):
            cur_date = start_day + timedelta(days=day_offset)
            cur_date_str = cur_date.strftime('%Y-%m-%d')
            dow = cur_date.weekday()
            mo = cur_date.month
            weekend_factor = 1.18 if dow in (4, 5) else (0.85 if dow == 6 else 1.0)
            # Gentle upward growth trend over the year
            trend_factor = 0.90 + 0.22 * (day_offset / 364.0)

            for b_id in branch_ids:
                b_scale = branch_mult[b_id]
                day_items = []
                day_subtotal = 0.0

                for m in med_records:
                    # Annual seasonal wave peaking at peak_mo
                    phase = 2.0 * np.pi * ((mo - m['peak_mo']) / 12.0)
                    seasonal_factor = 1.0 + 0.28 * float(np.cos(phase))
                    lam = max(0.2, m['base_demand'] * b_scale * weekend_factor * trend_factor * seasonal_factor)
                    qty = int(np_rng.poisson(lam))
                    if qty > 0:
                        line_total = round(qty * m['s_price'], 2)
                        day_subtotal += line_total
                        day_items.append((m['id'], batch_lookup[(m['id'], b_id)], qty, m['s_price'], m['p_price'], line_total))

                if day_items:
                    inv_no = f"SYN-{cur_date.strftime('%Y%m%d')}-{b_id}-{inv_counter:05d}"
                    inv_counter += 1
                    tax_amt = round(day_subtotal * 0.05, 2)
                    grand_tot = round(day_subtotal + tax_amt, 2)
                    pm = ('UPI', 'CASH', 'CARD')[inv_counter % 3]
                    sales_rows.append((
                        inv_no, b_id, 'Synthetic Historical Aggregated Sale', '', '',
                        round(day_subtotal, 2), 0.0, 0.0, 5.0, tax_amt, grand_tot,
                        pm, '', None, 1, cur_date_str, 1, cur_date_str + ' 18:00:00', day_items
                    ))

        # Batch insert synthetic sales & sale_items cleanly
        for s in sales_rows:
            cur = conn.execute(
                """
                INSERT INTO sales (
                    invoice_no, branch_id, customer_name, customer_phone, doctor_name,
                    subtotal, discount_pct, discount_amount, tax_pct, tax_amount, grand_total,
                    payment_method, payment_ref, idempotency_key, sold_by, sale_date, is_synthetic, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                s[:-1],
            )
            sale_id = cur.lastrowid
            for med_id, batch_id, qty, sp, pp, lt in s[-1]:
                sale_item_rows.append((sale_id, med_id, batch_id, qty, sp, pp, lt))

        conn.executemany(
            """
            INSERT INTO sale_items (sale_id, medicine_id, batch_id, quantity, unit_price, purchase_price, line_total)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            sale_item_rows,
        )

        # Log initial receipt transactions for batches
        conn.execute(
            """
            INSERT INTO inventory_transactions (branch_id, medicine_id, batch_id, tx_type, quantity_delta, quantity_after, reason, reference_no, performed_by)
            SELECT branch_id, medicine_id, id, 'RECEIPT', initial_quantity, available_quantity,
                   'Synthetic demonstration batch initialization', batch_number, 1
            FROM medicine_batches
            """
        )

        conn.commit()
        return {
            'status': 'seeded',
            'medicines': len(med_records),
            'suppliers': len(supplier_ids),
            'branches': len(branch_ids),
            'synthetic_sales_headers': len(sales_rows),
            'synthetic_sale_items': len(sale_item_rows),
        }
    finally:
        conn.close()
