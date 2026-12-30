"""
MediStock Localization Dictionary
Supports English (en) and Kannada (kn - ಕನ್ನಡ)
"""

TRANSLATIONS = {
    'en': {
        # App & Brand
        'app_name': 'MediStock',
        'tagline': 'Pharmacy Inventory & Expiry Management System',
        'hospital_name': 'Central Pharmacy Store',
        
        # Navigation
        'nav_core': 'Core Operations',
        'nav_monitoring': 'Monitoring & Alerts',
        'nav_analytics': 'Analytics',
        'nav_account': 'Account',
        'nav_dashboard': 'Dashboard',
        'nav_medicines': 'Medicines',
        'nav_add_medicine': 'Add Medicine',
        'nav_inventory': 'Inventory',
        'nav_expiry': 'Expiry Management',
        'nav_low_stock': 'Low Stock Alerts',
        'nav_movements': 'Stock Movements',
        'nav_reports': 'Reports',
        'nav_billing': 'Billing / POS',
        'nav_sales_history': 'Sales History',
        'nav_logout': 'Logout',
        'role_admin': 'Administrator',
        
        # POS & Billing
        'pos_title': 'New Bill / POS Checkout',
        'pos_subtitle': 'Dispense prescription medications with FEFO stock deduction, tax & discounts, and printable invoice.',
        'customer_details': 'Patient / Customer Information',
        'customer_name': 'Customer / Patient Name',
        'customer_phone': 'Mobile Number',
        'doctor_name': 'Prescribing Doctor',
        'select_medicine': 'Select Medicine...',
        'add_to_bill': 'Add to Bill',
        'bill_items_title': 'Prescribed Medicines / Cart',
        'subtotal': 'Subtotal',
        'discount': 'Discount (%)',
        'tax_gst': 'GST Tax (%)',
        'grand_total': 'Grand Total',
        'payment_method': 'Payment Mode',
        'pay_cash': 'Cash',
        'pay_upi': 'UPI (GPay / PhonePe)',
        'pay_card': 'Card (Debit / Credit)',
        'payment_ref': 'Transaction / Ref No.',
        'btn_complete_bill': 'Complete Sale & Print Invoice',
        'sales_history_title': 'Sales History & Daily Revenue',
        'sales_history_sub': 'Comprehensive log of pharmacy counter receipts, payment methods, and daily revenue metrics.',
        'invoice_heading': 'PHARMACY TAX INVOICE',
        'invoice_sub': 'Retail Drug Dispensing & Patient Receipt',
        'invoice_no': 'Invoice #',
        'bill_date': 'Bill Date',
        'total_amount_words': 'Amount in Words',
        'pharmacist_sign': 'Authorized Pharmacist',
        
        # Dashboard KPIs
        'dashboard_title': 'Pharmacy Overview',
        'dashboard_subtitle': 'Real-time inventory levels, FEFO dispatch metrics, and automated expiry tracking.',
        'kpi_total_medicines': 'Total Medicines',
        'kpi_active_catalog': 'Active Catalog items',
        'kpi_available_stock': 'Stock Available',
        'kpi_physical_units': 'physical units',
        'kpi_expired_batches': 'Expired Batches',
        'kpi_quarantined': 'units quarantined',
        'kpi_low_stock': 'Low Stock Items',
        'kpi_view_deficits': 'View required re-stocks',
        'urgent_expiry_notice': 'Urgent Expiry Notice:',
        'urgent_expiry_desc': 'batch(es) are expired, and batch(es) expire within 7 days. These have been restricted from sales.',
        'open_expiry_center': 'Open Expiry Center',
        
        # Charts
        'chart_category_stock': 'Available Stock by Category',
        'chart_expiry_breakdown': 'Batch Expiry Status',
        'chart_units': 'Units',
        'chart_batches': 'Batches',
        
        # Sections
        'recent_movements': 'Recent Stock Movements',
        'view_full_log': 'Full Log',
        'low_stock_watchlist': 'Low Stock Watchlist',
        'view_all': 'View All',
        'all_stock_healthy': 'All medicines have sufficient stock above minimum levels!',
        'no_movements_yet': 'No stock movements recorded yet.',
        
        # Common Table Headers
        'th_id': '#ID',
        'th_details': 'Medicine Details',
        'th_category': 'Category',
        'th_manufacturer': 'Manufacturer',
        'th_min_level': 'Min Level',
        'th_current_stock': 'Current Stock',
        'th_actions': 'Actions',
        'th_batch_no': 'Batch #',
        'th_available_qty': 'Available Qty',
        'th_expiry_date': 'Expiry Date',
        'th_status': 'Status',
        'th_purchase_price': 'Purchase Price',
        'th_selling_price': 'Selling Price',
        'th_date_time': 'Date & Time',
        'th_type': 'Type',
        'th_qty': 'Qty',
        'th_reason': 'Reason / Details',
        'th_user': 'User',
        'th_deficit': 'Deficit Units',
        'th_urgency': 'Urgency Indicator',
        'th_action': 'Action',
        
        # Buttons & Actions
        'btn_add_medicine': 'Add Medicine',
        'btn_add_new_medicine': 'Add New Medicine',
        'btn_manage_stock': 'Manage Stock',
        'btn_add_batch': 'Add New Batch',
        'btn_fefo_dispatch': 'FEFO Dispatch',
        'btn_adjust': 'Adjust',
        'btn_dispose': 'Dispose',
        'btn_filter': 'Filter',
        'btn_reset': 'Reset',
        'btn_save': 'Save',
        'btn_cancel': 'Cancel',
        'btn_print': 'Print Report',
        'btn_export_csv': 'Export CSV',
        'btn_login': 'Sign In to Dashboard',
        
        # Status Badges
        'badge_expired': 'Expired',
        'badge_safe': 'Safe / Good',
        'badge_low_stock': 'Low Stock',
        'badge_out_of_stock': 'Out of Stock',
        'badge_within_7_days': 'Within 7 Days',
        'badge_within_30_days': 'Within 30 Days',
        'badge_within_60_days': 'Within 60 Days',
        
        # Expiry Management Center
        'expiry_center_title': 'Expiry Management Center',
        'expiry_center_sub': 'Automated classification of medicine batches based on remaining shelf life and regulatory compliance.',
        'all_active_batches': 'All Active Batches',
        'time_remaining': 'Time Remaining',
        'regulatory_status': 'Regulatory Status',
        'days_overdue': 'days overdue',
        'days_remaining': 'days remaining',
        'expires_today': 'Expires TODAY',
        
        # Low Stock
        'low_stock_title': 'Low Stock & Inventory Deficit Alerts',
        'low_stock_sub': 'Automatic comparison between non-expired on-hand stock and safety threshold levels.',
        'critical_out_of_stock': 'CRITICAL: OUT OF STOCK',
        'severe_deficit': 'SEVERE DEFICIT',
        
        # Reports
        'reports_title': 'Pharmacy Intelligence Reports',
        'reports_sub': 'Generate, analyze, print, and export CSV logs for inventory audits and compliance.',
        'tab_inventory': 'Inventory Stock',
        'tab_low_stock': 'Low Stock',
        'tab_expired': 'Expired Stock',
        'tab_upcoming': 'Upcoming Expiry',
        'tab_movements': 'Movements Log',
        
        # Language Switcher
        'lang_name': 'English',
        'switch_language': 'Language / ಭಾಷೆ'
    },
    
    'kn': {
        # App & Brand
        'app_name': 'ಮೆಡಿಸ್ಟಾಕ್',
        'tagline': 'ಔಷಧಿ ದಾಸ್ತಾನು ಮತ್ತು ಅವಧಿ ಮುಕ್ತಾಯ ನಿರ್ವಹಣಾ ವ್ಯವಸ್ಥೆ',
        'hospital_name': 'ಕೇಂದ್ರ ಔಷಧ ಮಳಿಗೆ',
        
        # Navigation
        'nav_core': 'ಮುಖ್ಯ ಕಾರ್ಯಾಚರಣೆಗಳು',
        'nav_monitoring': 'ಮೇಲ್ವಿಚಾರಣೆ ಮತ್ತು ಎಚ್ಚರಿಕೆಗಳು',
        'nav_analytics': 'ವಿಶ್ಲೇಷಣೆ ಮತ್ತು ವರದಿಗಳು',
        'nav_account': 'ಖಾತೆ',
        'nav_dashboard': 'ಡ್ಯಾಶ್‌ಬೋರ್ಡ್',
        'nav_medicines': 'ಔಷಧಿಗಳ ಪಟ್ಟಿ',
        'nav_add_medicine': 'ಹೊಸ ಔಷಧಿ ಸೇರಿಸಿ',
        'nav_inventory': 'ದಾಸ್ತಾನು (ಬ್ಯಾಚ್‌ಗಳು)',
        'nav_expiry': 'ಅವಧಿ ಮುಕ್ತಾಯ ನಿರ್ವಹಣೆ',
        'nav_low_stock': 'ಕಡಿಮೆ ದಾಸ್ತಾನು ಎಚ್ಚರಿಕೆಗಳು',
        'nav_movements': 'ದಾಸ್ತಾನು ಚಲನವಲನಗಳು',
        'nav_reports': 'ವರದಿಗಳು',
        'nav_billing': 'ಬಿಲ್ಲಿಂಗ್ / POS',
        'nav_sales_history': 'ಮಾರಾಟ ಇತಿಹಾಸ',
        'nav_logout': 'ಲಾಗ್‌ಔಟ್',
        'role_admin': 'ಆಡಳಿತಗಾರ',
        
        # POS & Billing
        'pos_title': 'ಹೊಸ ಬಿಲ್ / POS ಕೌಂಟರ್',
        'pos_subtitle': 'FEFO ದಾಸ್ತಾನು ಕಡಿತ, ಜಿಎಸ್‌ಟಿ ಮತ್ತು ರಿಯಾಯಿತಿ ಲೆಕ್ಕಾಚಾರ, ಮತ್ತು ಮುದ್ರಿಸಬಹುದಾದ ಇನ್‌ವಾಯ್ಸ್‌ನೊಂದಿಗೆ ಔಷಧಿ ವಿತರಣೆ.',
        'customer_details': 'ರೋಗಿಯ / ಗ್ರಾಹಕರ ವಿವರಗಳು',
        'customer_name': 'ಗ್ರಾಹಕರ / ರೋಗಿಯ ಹೆಸರು',
        'customer_phone': 'ಮೊಬೈಲ್ ಸಂಖ್ಯೆ',
        'doctor_name': 'ಶಿಫಾರಸು ಮಾಡಿದ ವೈದ್ಯರ ಹೆಸರು',
        'select_medicine': 'ಔಷಧಿ ಆಯ್ಕೆಮಾಡಿ...',
        'add_to_bill': 'ಬಿಲ್‌ಗೆ ಸೇರಿಸಿ',
        'bill_items_title': 'ಆಯ್ಕೆಮಾಡಿದ ಔಷಧಿಗಳ ಪಟ್ಟಿ (Cart)',
        'subtotal': 'ಉಪಮೊತ್ತ (Subtotal)',
        'discount': 'ರಿಯಾಯಿತಿ (Discount %)',
        'tax_gst': 'ಜಿಎಸ್‌ಟಿ ತೆರಿಗೆ (GST %)',
        'grand_total': 'ಒಟ್ಟು ಪಾವತಿಸಬೇಕಾದ ಮೊತ್ತ',
        'payment_method': 'ಪಾವತಿ ವಿಧಾನ',
        'pay_cash': 'ನಗದು (Cash)',
        'pay_upi': 'ಯುಪಿಐ (UPI - GPay/PhonePe)',
        'pay_card': 'ಕಾರ್ಡ್ (Card - Debit/Credit)',
        'payment_ref': 'ವಹಿವಾಟು ಸಂಖ್ಯೆ (Ref No)',
        'btn_complete_bill': 'ಮಾರಾಟ ಪೂರ್ಣಗೊಳಿಸಿ & ಬಿಲ್ ಮುದ್ರಿಸಿ',
        'sales_history_title': 'ಮಾರಾಟ ಇತಿಹಾಸ ಮತ್ತು ದೈನಂದಿನ ಆದಾಯ',
        'sales_history_sub': 'ಫಾರ್ಮಸಿ ಕೌಂಟರ್ ರಸೀದಿಗಳು, ಪಾವತಿ ವಿಧಾನಗಳು ಮತ್ತು ದೈನಂದಿನ ಆದಾಯದ ಮೆಟ್ರಿಕ್‌ಗಳ ಸಮಗ್ರ ಲಾಗ್.',
        'invoice_heading': 'ಫಾರ್ಮಸಿ ತೆರಿಗೆ ಸರಕುಪಟ್ಟಿ (TAX INVOICE)',
        'invoice_sub': 'ಚಿಲ್ಲರೆ ಔಷಧ ವಿತರಣೆ ಮತ್ತು ರೋಗಿಯ ರಸೀದಿ',
        'invoice_no': 'ಇನ್‌ವಾಯ್ಸ್ ಸಂಖ್ಯೆ',
        'bill_date': 'ಬಿಲ್ ದಿನಾಂಕ',
        'total_amount_words': 'ಅಕ್ಷರಗಳಲ್ಲಿ ಮೊತ್ತ',
        'pharmacist_sign': 'ಅಧಿಕೃತ ಫಾರ್ಮಸಿಸ್ಟ್ ಸಹಿ',
        
        # Dashboard KPIs
        'dashboard_title': 'ಫಾರ್ಮಸಿ ಅವಲೋಕನ',
        'dashboard_subtitle': 'ನೈಜ-ಸಮಯದ ದಾಸ್ತಾನು ಮಟ್ಟಗಳು, FEFO ವಿತರಣೆ ಮತ್ತು ಸ್ವಯಂಚಾಲಿತ ಅವಧಿ ಮುಕ್ತಾಯ ಟ್ರ್ಯಾಕಿಂಗ್.',
        'kpi_total_medicines': 'ಒಟ್ಟು ಔಷಧಿಗಳು',
        'kpi_active_catalog': 'ಸಕ್ರಿಯ ಔಷಧಿಗಳ ಪಟ್ಟಿ',
        'kpi_available_stock': 'ಲಭ್ಯವಿರುವ ದಾಸ್ತಾನು',
        'kpi_physical_units': 'ಭೌತಿಕ ಘಟಕಗಳು',
        'kpi_expired_batches': 'ಅವಧಿ ಮುಗಿದ ಬ್ಯಾಚ್‌ಗಳು',
        'kpi_quarantined': 'ಘಟಕಗಳನ್ನು ಪ್ರತ್ಯೇಕಿಸಲಾಗಿದೆ',
        'kpi_low_stock': 'ಕಡಿಮೆ ದಾಸ್ತಾನು ಔಷಧಿಗಳು',
        'kpi_view_deficits': 'ಮರು-ಖರೀದಿ ವಿವರಗಳನ್ನು ನೋಡಿ',
        'urgent_expiry_notice': 'ತುರ್ತು ಅವಧಿ ಮುಕ್ತಾಯ ಸೂಚನೆ:',
        'urgent_expiry_desc': 'ಬ್ಯಾಚ್‌ಗಳ ಅವಧಿ ಮುಗಿದಿದೆ ಮತ್ತು ಬ್ಯಾಚ್‌ಗಳು 7 ದಿನಗಳಲ್ಲಿ ಅವಧಿ ಮುಗಿಯುತ್ತವೆ. ಇವುಗಳನ್ನು ಮಾರಾಟದಿಂದ ತಡೆಹಿಡಿಯಲಾಗಿದೆ.',
        'open_expiry_center': 'ಅವಧಿ ನಿರ್ವಹಣಾ ಕೇಂದ್ರ ತೆರೆಯಿರಿ',
        
        # Charts
        'chart_category_stock': 'ವರ್ಗವಾರು ಲಭ್ಯವಿರುವ ದಾಸ್ತಾನು',
        'chart_expiry_breakdown': 'ಬ್ಯಾಚ್ ಅವಧಿ ಮುಕ್ತಾಯ ಸ್ಥಿತಿ',
        'chart_units': 'ಘಟಕಗಳು (Units)',
        'chart_batches': 'ಬ್ಯಾಚ್‌ಗಳು',
        
        # Sections
        'recent_movements': 'ಇತ್ತೀಚಿನ ದಾಸ್ತಾನು ಚಲನವಲನಗಳು',
        'view_full_log': 'ಸಂಪೂರ್ಣ ಲಾಗ್',
        'low_stock_watchlist': 'ಕಡಿಮೆ ದಾಸ್ತಾನು ನಿಗಾ ಪಟ್ಟಿ',
        'view_all': 'ಎಲ್ಲವನ್ನೂ ವೀಕ್ಷಿಸಿ',
        'all_stock_healthy': 'ಎಲ್ಲಾ ಔಷಧಿಗಳು ಕನಿಷ್ಠ ಮಟ್ಟಕ್ಕಿಂತ ಹೆಚ್ಚಿನ ಸಮರ್ಪಕ ದಾಸ್ತಾನು ಹೊಂದಿವೆ!',
        'no_movements_yet': 'ಇನ್ನೂ ಯಾವುದೇ ದಾಸ್ತಾನು ಚಲನೆಗಳು ದಾಖಲಾಗಿಲ್ಲ.',
        
        # Common Table Headers
        'th_id': '#ಐಡಿ',
        'th_details': 'ಔಷಧಿಯ ವಿವರಗಳು',
        'th_category': 'ವರ್ಗ (Category)',
        'th_manufacturer': 'ತಯಾರಕರು (Company)',
        'th_min_level': 'ಕನಿಷ್ಠ ಮಟ್ಟ',
        'th_current_stock': 'ಪ್ರಸ್ತುತ ದಾಸ್ತಾನು',
        'th_actions': 'ಕ್ರಮಗಳು',
        'th_batch_no': 'ಬ್ಯಾಚ್ ಸಂಖ್ಯೆ',
        'th_available_qty': 'ಲಭ್ಯವಿರುವ ಪ್ರಮಾಣ',
        'th_expiry_date': 'ಮುಕ್ತಾಯ ದಿನಾಂಕ',
        'th_status': 'ಸ್ಥಿತಿ',
        'th_purchase_price': 'ಖರೀದಿ ಬೆಲೆ',
        'th_selling_price': 'ಮಾರಾಟ ಬೆಲೆ',
        'th_date_time': 'ದಿನಾಂಕ ಮತ್ತು ಸಮಯ',
        'th_type': 'ರೀತಿ',
        'th_qty': 'ಪ್ರಮಾಣ',
        'th_reason': 'ಕಾರಣ / ವಿವರ',
        'th_user': 'ಬಳಕೆದಾರ',
        'th_deficit': 'ಕೊರತೆಯ ಘಟಕಗಳು',
        'th_urgency': 'ತುರ್ತು ಸೂಚಕ',
        'th_action': 'ಕ್ರಮ',
        
        # Buttons & Actions
        'btn_add_medicine': 'ಔಷಧಿ ಸೇರಿಸಿ',
        'btn_add_new_medicine': 'ಹೊಸ ಔಷಧಿ ನೋಂದಾಯಿಸಿ',
        'btn_manage_stock': 'ದಾಸ್ತಾನು ನಿರ್ವಹಣೆ',
        'btn_add_batch': 'ಹೊಸ ಬ್ಯಾಚ್ ಸೇರಿಸಿ',
        'btn_fefo_dispatch': 'FEFO ವಿತರಣೆ',
        'btn_adjust': 'ಹೊಂದಿಸಿ',
        'btn_dispose': 'ವಿಲೇವಾರಿ ಮಾಡಿ',
        'btn_filter': 'ಫಿಲ್ಟರ್ ಮಾಡಿ',
        'btn_reset': 'ಮರುಹೊಂದಿಸಿ',
        'btn_save': 'ಉಳಿಸಿ',
        'btn_cancel': 'ರದ್ದುಮಾಡಿ',
        'btn_print': 'ವರದಿ ಮುದ್ರಿಸಿ',
        'btn_export_csv': 'CSV ರಫ್ತು ಮಾಡಿ',
        'btn_login': 'ಡ್ಯಾಶ್‌ಬೋರ್ಡ್‌ಗೆ ಲಾಗ್ ಇನ್ ಮಾಡಿ',
        
        # Status Badges
        'badge_expired': 'ಅವಧಿ ಮುಗಿದಿದೆ (Expired)',
        'badge_safe': 'ಸುರಕ್ಷಿತ (Safe)',
        'badge_low_stock': 'ಕಡಿಮೆ ದಾಸ್ತಾನು',
        'badge_out_of_stock': 'ದಾಸ್ತಾನು ಖಾಲಿಯಾಗಿದೆ',
        'badge_within_7_days': '7 ದಿನಗಳಲ್ಲಿ ಮುಕ್ತಾಯ',
        'badge_within_30_days': '30 ದಿನಗಳಲ್ಲಿ ಮುಕ್ತಾಯ',
        'badge_within_60_days': '60 ದಿನಗಳಲ್ಲಿ ಮುಕ್ತಾಯ',
        
        # Expiry Management Center
        'expiry_center_title': 'ಅವಧಿ ಮುಕ್ತಾಯ ನಿರ್ವಹಣಾ ಕೇಂದ್ರ',
        'expiry_center_sub': 'ಉಳಿದಿರುವ ಶೆಲ್ಫ್ ಜೀವಿತಾವಧಿ ಮತ್ತು ನಿಯಮಾವಳಿಗಳ ಆಧಾರದ ಮೇಲೆ ಔಷಧ ಬ್ಯಾಚ್‌ಗಳ ಸ್ವಯಂಚಾಲಿತ ವರ್ಗೀಕರಣ.',
        'all_active_batches': 'ಎಲ್ಲಾ ಸಕ್ರಿಯ ಬ್ಯಾಚ್‌ಗಳು',
        'time_remaining': 'ಉಳಿದಿರುವ ಸಮಯ',
        'regulatory_status': 'ನಿಯಂತ್ರಕ ಸ್ಥಿತಿ',
        'days_overdue': 'ದಿನಗಳು ಮೀರಿವೆ',
        'days_remaining': 'ದಿನಗಳು ಬಾಕಿ ಇವೆ',
        'expires_today': 'ಇಂದೇ ಅವಧಿ ಮುಗಿಯುತ್ತದೆ',
        
        # Low Stock
        'low_stock_title': 'ಕಡಿಮೆ ದಾಸ್ತಾನು ಮತ್ತು ಕೊರತೆ ಎಚ್ಚರಿಕೆಗಳು',
        'low_stock_sub': 'ಅವಧಿ ಮುಗಿಯದ ಲಭ್ಯ ದಾಸ್ತಾನು ಮತ್ತು ಸುರಕ್ಷತಾ ಮಿತಿ ಮಟ್ಟಗಳ ನಡುವಿನ ಸ್ವಯಂಚಾಲಿತ ಹೋಲಿಕೆ.',
        'critical_out_of_stock': 'ತುರ್ತು: ದಾಸ್ತಾನು ಸಂಪೂರ್ಣ ಖಾಲಿಯಾಗಿದೆ',
        'severe_deficit': 'ತೀವ್ರ ಕೊರತೆ',
        
        # Reports
        'reports_title': 'ಫಾರ್ಮಸಿ ಗುಪ್ತಚರ ವರದಿಗಳು',
        'reports_sub': 'ದಾಸ್ತಾನು ಪರಿಶೋಧನೆಗಳಿಗಾಗಿ CSV ಲಾಗ್‌ಗಳನ್ನು ರಚಿಸಿ, ವಿಶ್ಲೇಷಿಸಿ, ಮುದ್ರಿಸಿ ಮತ್ತು ರಫ್ತು ಮಾಡಿ.',
        'tab_inventory': 'ದಾಸ್ತಾನು ವಿವರ',
        'tab_low_stock': 'ಕಡಿಮೆ ದಾಸ್ತಾನು',
        'tab_expired': 'ಅವಧಿ ಮುಗಿದ ದಾಸ್ತಾನು',
        'tab_upcoming': 'ಮುಂಬರುವ ಮುಕ್ತಾಯ',
        'tab_movements': 'ಚಲನವಲನ ಲಾಗ್',
        
        # Language Switcher
        'lang_name': 'ಕನ್ನಡ',
        'switch_language': 'ಭಾಷೆ / Language'
    }
}

def get_text(key, lang='en', default=None):
    """
    Retrieve localized string for given key.
    Falls back to English if key is missing in chosen language.
    """
    selected_dict = TRANSLATIONS.get(lang, TRANSLATIONS['en'])
    if key in selected_dict:
        return selected_dict[key]
    # Fallback to English
    return TRANSLATIONS['en'].get(key, default if default is not None else key)

