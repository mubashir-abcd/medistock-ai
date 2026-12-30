"""
Authentication, User Management, Branch Listing & Audit Log Routes (Phase 1).
"""

import re
from flask import Blueprint, request, jsonify, g
from werkzeug.security import check_password_hash, generate_password_hash
from backend.db import query_one, query_all, execute, transaction
from backend.auth import issue_auth_token, require_auth, require_role, log_audit

auth_bp = Blueprint('ai_auth', __name__, url_prefix='/api')


@auth_bp.route('/auth/login', methods=['POST'])
def login():
    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''

    if not username or not password:
        return jsonify({'error': 'Username and password are required.'}), 400

    user = query_one(
        """
        SELECT u.*, b.name AS branch_name, b.code AS branch_code
        FROM users u
        LEFT JOIN pharmacy_branches b ON u.branch_id = b.id
        WHERE u.username = ?
        """,
        (username,),
    )
    if not user or not check_password_hash(user['password_hash'], password):
        log_audit('LOGIN_FAILED', 'user', username, f'Invalid credentials attempt for {username}')
        return jsonify({'error': 'Invalid username or password.'}), 401

    if not user['is_active']:
        return jsonify({'error': 'User account is disabled. Contact an Administrator.'}), 403

    token = issue_auth_token(user)
    safe_user = {
        'id': user['id'],
        'username': user['username'],
        'full_name': user['full_name'],
        'email': user['email'],
        'role': user['role'],
        'branch_id': user['branch_id'],
        'branch_name': user['branch_name'],
        'branch_code': user['branch_code'],
    }
    log_audit('LOGIN_SUCCESS', 'user', user['id'], f'Signed in as {user["role"]}', user=safe_user)
    return jsonify({'token': token, 'user': safe_user})


@auth_bp.route('/auth/branches', methods=['GET'])
def list_public_branches():
    branches = query_all(
        "SELECT id, code, name, city FROM pharmacy_branches WHERE is_active = 1 ORDER BY id ASC"
    )
    return jsonify({'branches': branches})


@auth_bp.route('/auth/register', methods=['POST'])
def register():
    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    full_name = (data.get('full_name') or '').strip()
    email = (data.get('email') or '').strip()
    branch_id_raw = data.get('branch_id')

    if not full_name:
        return jsonify({'error': 'Full name is required.'}), 400
    if not username or len(username) < 3 or len(username) > 40:
        return jsonify({'error': 'Username must be between 3 and 40 characters.'}), 400
    if not re.match(r'^[A-Za-z0-9._-]+$', username):
        return jsonify({'error': 'Username may only contain letters, numbers, dots, underscores, and hyphens.'}), 400
    if email and not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', email):
        return jsonify({'error': 'Please enter a valid email address.'}), 400
    if not password or len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters.'}), 400

    existing = query_one("SELECT id FROM users WHERE LOWER(username) = LOWER(?)", (username,))
    if existing:
        return jsonify({'error': f'Username "{username}" is already taken.'}), 409

    if branch_id_raw is not None and str(branch_id_raw).strip() != '':
        try:
            branch = query_one(
                "SELECT id, name, code FROM pharmacy_branches WHERE id = ? AND is_active = 1",
                (int(branch_id_raw),),
            )
        except (TypeError, ValueError):
            branch = None
        if not branch:
            return jsonify({'error': 'Selected pharmacy branch does not exist.'}), 400
    else:
        branch = query_one(
            "SELECT id, name, code FROM pharmacy_branches WHERE is_active = 1 ORDER BY id ASC LIMIT 1"
        )
        if not branch:
            return jsonify({'error': 'No active pharmacy branch available.'}), 400

    # Public self-registration always assigns least-privilege pharmacist role.
    role = 'pharmacist'
    with transaction() as conn:
        user_id, _ = execute(
            """
            INSERT INTO users (username, password_hash, full_name, email, role, branch_id)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (username, generate_password_hash(password), full_name, email, role, branch['id']),
            conn=conn,
        )
        safe_user = {
            'id': user_id,
            'username': username,
            'full_name': full_name,
            'email': email,
            'role': role,
            'branch_id': branch['id'],
            'branch_name': branch['name'],
            'branch_code': branch['code'],
        }
        log_audit('USER_REGISTERED', 'user', user_id, f'Self-registered as {role}', user=safe_user, conn=conn)

    token = issue_auth_token(safe_user)
    return jsonify({'token': token, 'user': safe_user}), 201


@auth_bp.route('/auth/me', methods=['GET'])
@require_auth
def get_me():
    return jsonify({'user': g.current_user})


@auth_bp.route('/auth/logout', methods=['POST'])
@require_auth
def logout():
    log_audit('LOGOUT', 'user', g.current_user['id'], 'User logged out')
    return jsonify({'message': 'Logged out successfully.'})


@auth_bp.route('/branches', methods=['GET'])
@require_auth
def list_branches():
    branches = query_all("SELECT * FROM pharmacy_branches WHERE is_active = 1 ORDER BY id ASC")
    return jsonify({'branches': branches})


@auth_bp.route('/users', methods=['GET'])
@require_role('admin')
def list_users():
    users = query_all(
        """
        SELECT u.id, u.username, u.full_name, u.email, u.role, u.branch_id, u.is_active, u.created_at,
               b.name AS branch_name
        FROM users u
        LEFT JOIN pharmacy_branches b ON u.branch_id = b.id
        ORDER BY u.id ASC
        """
    )
    return jsonify({'users': users})


@auth_bp.route('/users', methods=['POST'])
@require_role('admin')
def create_user():
    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    full_name = (data.get('full_name') or '').strip()
    email = (data.get('email') or '').strip()
    role = (data.get('role') or 'pharmacist').strip().lower()
    branch_id = data.get('branch_id') or 1

    if not username or len(username) < 3:
        return jsonify({'error': 'Username must be at least 3 characters.'}), 400
    if not password or len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters.'}), 400
    if not full_name:
        return jsonify({'error': 'Full name is required.'}), 400
    if role not in ('admin', 'pharmacist'):
        return jsonify({'error': 'Role must be admin or pharmacist.'}), 400

    existing = query_one("SELECT id FROM users WHERE username = ?", (username,))
    if existing:
        return jsonify({'error': f'Username "{username}" already exists.'}), 409

    with transaction() as conn:
        user_id, _ = execute(
            """
            INSERT INTO users (username, password_hash, full_name, email, role, branch_id)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (username, generate_password_hash(password), full_name, email, role, int(branch_id)),
            conn=conn,
        )
        log_audit('USER_CREATED', 'user', user_id, f'Created {role} user {username}', conn=conn)

    created = query_one(
        """
        SELECT u.id, u.username, u.full_name, u.email, u.role, u.branch_id, u.is_active, u.created_at,
               b.name AS branch_name
        FROM users u
        LEFT JOIN pharmacy_branches b ON u.branch_id = b.id
        WHERE u.id = ?
        """,
        (user_id,),
    )
    return jsonify({'user': created}), 201


@auth_bp.route('/users/<int:user_id>/toggle', methods=['PATCH'])
@require_role('admin')
def toggle_user_status(user_id):
    if user_id == g.current_user['id']:
        return jsonify({'error': 'You cannot deactivate your own active admin account.'}), 400
    target = query_one("SELECT id, username, is_active FROM users WHERE id = ?", (user_id,))
    if not target:
        return jsonify({'error': 'User not found.'}), 404

    new_status = 0 if target['is_active'] else 1
    with transaction() as conn:
        execute("UPDATE users SET is_active = ? WHERE id = ?", (new_status, user_id), conn=conn)
        log_audit('USER_STATUS_CHANGED', 'user', user_id, f'Set is_active={new_status} for {target["username"]}', conn=conn)

    return jsonify({'id': user_id, 'is_active': new_status})


@auth_bp.route('/audit-logs', methods=['GET'])
@require_role('admin')
def get_audit_logs():
    limit = min(int(request.args.get('limit', 100)), 500)
    logs = query_all(
        """
        SELECT * FROM audit_logs
        ORDER BY id DESC
        LIMIT ?
        """,
        (limit,),
    )
    return jsonify({'audit_logs': logs})
