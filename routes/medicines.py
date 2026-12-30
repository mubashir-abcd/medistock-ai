"""
Medicine Management Routes for MediStock
Handles Medicine CRUD, Search, Category Filtering, and Safe Deletion.
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from routes.auth import login_required
from db import query_db, execute_db

medicines_bp = Blueprint('medicines', __name__)

STANDARD_CATEGORIES = [
    'Antibiotics',
    'Analgesics / Antipyretics',
    'Antihistamines',
    'Antidiabetic',
    'Cardiovascular',
    'Gastrointestinal',
    'NSAIDs / Analgesics',
    'Respiratory',
    'Respiratory / Syrups',
    'Vitamins & Supplements',
    'Dermatology',
    'Ophthalmic',
    'Neurological',
    'Other'
]

STANDARD_UNITS = [
    'Tablets',
    'Capsules',
    'Syrup / Bottles',
    'Injections / Vials',
    'Ointment / Tubes',
    'Drops',
    'Sachets'
]

@medicines_bp.route('/medicines')
@login_required
def list_medicines():
    """
    Lists medicines with search, category filtering, and pagination.
    """
    search_query = request.args.get('q', '').strip()
    category_filter = request.args.get('category', '').strip()
    page = request.args.get('page', 1, type=int)
    per_page = 10
    offset = (page - 1) * per_page
    
    # Filter conditions
    where_clauses = ["m.is_active = 1"]
    params = []
    
    if search_query:
        where_clauses.append("(m.name LIKE %s OR m.generic_name LIKE %s OR m.manufacturer LIKE %s)")
        pattern = f"%{search_query}%"
        params.extend([pattern, pattern, pattern])
        
    if category_filter:
        where_clauses.append("m.category = %s")
        params.append(category_filter)
        
    where_sql = " AND ".join(where_clauses)
    
    # Count total matching records
    count_sql = f"SELECT COUNT(*) AS total FROM medicines m WHERE {where_sql}"
    count_res = query_db(count_sql, params, one=True)
    total_items = count_res['total'] if count_res else 0
    total_pages = max(1, (total_items + per_page - 1) // per_page)
    
    # Fetch paginated rows with batch counts and available stock
    data_sql = f"""
        SELECT m.id, m.name, m.name_kn, m.generic_name, m.category, m.manufacturer, 
               m.description, m.min_stock_level, m.unit, m.is_active, m.created_at,
               COALESCE(SUM(b.current_quantity), 0) AS total_units,
               COUNT(b.id) AS batch_count
        FROM medicines m
        LEFT JOIN medicine_batches b ON m.id = b.medicine_id AND b.current_quantity > 0
        WHERE {where_sql}
        GROUP BY m.id, m.name, m.name_kn, m.generic_name, m.category, m.manufacturer, m.description, m.min_stock_level, m.unit, m.is_active, m.created_at
        ORDER BY m.name ASC
        LIMIT %s OFFSET %s
    """
    data_params = params + [per_page, offset]
    medicines = query_db(data_sql, data_params)
    
    # Get all distinct categories for filter dropdown
    categories_res = query_db("SELECT DISTINCT category FROM medicines WHERE is_active = 1 ORDER BY category ASC")
    existing_categories = [c['category'] for c in categories_res]
    
    return render_template(
        'medicines.html',
        medicines=medicines,
        categories=existing_categories or STANDARD_CATEGORIES,
        search_query=search_query,
        selected_category=category_filter,
        current_page=page,
        total_pages=total_pages,
        total_items=total_items
    )

@medicines_bp.route('/medicines/add', methods=['GET', 'POST'])
@login_required
def add_medicine():
    """
    Create a new medicine with server-side validation.
    """
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        name_kn = request.form.get('name_kn', '').strip()
        generic_name = request.form.get('generic_name', '').strip()
        category = request.form.get('category', '').strip()
        manufacturer = request.form.get('manufacturer', '').strip()
        description = request.form.get('description', '').strip()
        min_stock_level = request.form.get('min_stock_level', '').strip()
        unit = request.form.get('unit', 'Tablets').strip()
        
        # Validation
        errors = []
        if not name:
            errors.append("Medicine Name is required.")
        if not generic_name:
            errors.append("Generic Name is required.")
        if not category:
            errors.append("Category is required.")
        if not manufacturer:
            errors.append("Manufacturer is required.")
        try:
            min_stock = int(min_stock_level)
            if min_stock < 0:
                errors.append("Minimum Stock Level cannot be negative.")
        except ValueError:
            errors.append("Minimum Stock Level must be a valid integer.")
            min_stock = 15
            
        # Check duplicate medicine name
        existing = query_db("SELECT id FROM medicines WHERE name = %s AND is_active = 1", (name,), one=True)
        if existing:
            errors.append(f"A medicine named '{name}' already exists.")
            
        if errors:
            for err in errors:
                flash(err, 'danger')
            return render_template('add_medicine.html', categories=STANDARD_CATEGORIES, units=STANDARD_UNITS, form=request.form)
            
        try:
            insert_sql = """
                INSERT INTO medicines (name, name_kn, generic_name, category, manufacturer, description, min_stock_level, unit, is_active)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 1)
            """
            last_id, _ = execute_db(insert_sql, (name, name_kn, generic_name, category, manufacturer, description, min_stock, unit))
            flash(f"Medicine '{name}' was added successfully!", 'success')
            return redirect(url_for('medicines.list_medicines'))
        except Exception as e:
            flash(f"Error saving medicine: {str(e)}", 'danger')
            return render_template('add_medicine.html', categories=STANDARD_CATEGORIES, units=STANDARD_UNITS, form=request.form)
            
    return render_template('add_medicine.html', categories=STANDARD_CATEGORIES, units=STANDARD_UNITS, form={})

@medicines_bp.route('/medicines/<int:med_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_medicine(med_id):
    """
    Update existing medicine information.
    """
    medicine = query_db("SELECT * FROM medicines WHERE id = %s AND is_active = 1", (med_id,), one=True)
    if not medicine:
        flash("Medicine not found.", 'danger')
        return redirect(url_for('medicines.list_medicines'))
        
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        name_kn = request.form.get('name_kn', '').strip()
        generic_name = request.form.get('generic_name', '').strip()
        category = request.form.get('category', '').strip()
        manufacturer = request.form.get('manufacturer', '').strip()
        description = request.form.get('description', '').strip()
        min_stock_level = request.form.get('min_stock_level', '').strip()
        unit = request.form.get('unit', 'Tablets').strip()
        
        errors = []
        if not name:
            errors.append("Medicine Name is required.")
        if not generic_name:
            errors.append("Generic Name is required.")
        if not category:
            errors.append("Category is required.")
        if not manufacturer:
            errors.append("Manufacturer is required.")
        try:
            min_stock = int(min_stock_level)
            if min_stock < 0:
                errors.append("Minimum stock cannot be negative.")
        except ValueError:
            errors.append("Minimum stock must be a valid integer.")
            min_stock = 15
            
        # Check duplicate name with another medicine
        existing = query_db("SELECT id FROM medicines WHERE name = %s AND id != %s AND is_active = 1", (name, med_id), one=True)
        if existing:
            errors.append(f"Another medicine with the name '{name}' already exists.")
            
        if errors:
            for err in errors:
                flash(err, 'danger')
            return render_template('edit_medicine.html', medicine=medicine, categories=STANDARD_CATEGORIES, units=STANDARD_UNITS)
            
        try:
            update_sql = """
                UPDATE medicines 
                SET name = %s, name_kn = %s, generic_name = %s, category = %s, manufacturer = %s, 
                    description = %s, min_stock_level = %s, unit = %s
                WHERE id = %s
            """
            execute_db(update_sql, (name, name_kn, generic_name, category, manufacturer, description, min_stock, unit, med_id))
            flash(f"Medicine '{name}' was updated successfully!", 'success')
            return redirect(url_for('medicines.list_medicines'))
        except Exception as e:
            flash(f"Error updating medicine: {str(e)}", 'danger')
            
    return render_template('edit_medicine.html', medicine=medicine, categories=STANDARD_CATEGORIES, units=STANDARD_UNITS)

@medicines_bp.route('/medicines/<int:med_id>/delete', methods=['POST'])
@login_required
def delete_medicine(med_id):
    """
    Safely delete or archive medicine to preserve stock movement history and foreign keys.
    """
    medicine = query_db("SELECT * FROM medicines WHERE id = %s", (med_id,), one=True)
    if not medicine:
        flash("Medicine not found.", 'danger')
        return redirect(url_for('medicines.list_medicines'))
        
    # Check if this medicine has batches
    batch_check = query_db("SELECT COUNT(*) AS count FROM medicine_batches WHERE medicine_id = %s", (med_id,), one=True)
    has_batches = batch_check['count'] > 0 if batch_check else False
    
    try:
        # Safe archival soft-delete so stock history is preserved
        execute_db("UPDATE medicines SET is_active = 0 WHERE id = %s", (med_id,))
        if has_batches:
            flash(f"Medicine '{medicine['name']}' has historical batches and was safely archived. Stock history remains intact.", 'info')
        else:
            flash(f"Medicine '{medicine['name']}' was deleted.", 'success')
    except Exception as e:
        flash(f"Error deleting medicine: {str(e)}", 'danger')
        
    return redirect(url_for('medicines.list_medicines'))

