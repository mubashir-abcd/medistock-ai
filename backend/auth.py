"""
Role-based Authentication, Signed Bearer Token Validation, and Audit Logging
for MediStock AI.
"""

from functools import wraps
from flask import request, jsonify, g, current_app
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from backend.db import query_one, execute


def _get_serializer():
    return URLSafeTimedSerializer(current_app.config['SECRET_KEY'], salt='medistock-ai-auth')


def issue_auth_token(user_dict):
    s = _get_serializer()
    return s.dumps({
        'user_id': user_dict['id'],
        'username': user_dict['username'],
        'role': user_dict['role'],
        'branch_id': user_dict.get('branch_id') or 1,
    })


def verify_auth_token(token):
    s = _get_serializer()
    max_age = current_app.config.get('TOKEN_EXPIRES_SECONDS', 86400)
    return s.loads(token, max_age=max_age)


def extract_token():
    auth_header = request.headers.get('Authorization', '')
    if auth_header.startswith('Bearer '):
        return auth_header[7:].strip()
    return request.args.get('token')


def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        token = extract_token()
        if not token:
            return jsonify({'error': 'Authentication token required.'}), 401
        try:
            payload = verify_auth_token(token)
        except SignatureExpired:
            return jsonify({'error': 'Session expired. Please sign in again.'}), 401
        except BadSignature:
            return jsonify({'error': 'Invalid authentication token.'}), 401

        user = query_one(
            """
            SELECT u.id, u.username, u.full_name, u.email, u.role, u.branch_id, u.is_active,
                   b.name AS branch_name, b.code AS branch_code
            FROM users u
            LEFT JOIN pharmacy_branches b ON u.branch_id = b.id
            WHERE u.id = ?
            """,
            (payload['user_id'],),
        )
        if not user or not user['is_active']:
            return jsonify({'error': 'Account inactive or not found.'}), 401

        g.current_user = user
        return fn(*args, **kwargs)

    return wrapper


def require_role(*allowed_roles):
    def decorator(fn):
        @wraps(fn)
        @require_auth
        def wrapper(*args, **kwargs):
            user_role = g.current_user['role']
            if user_role not in allowed_roles:
                return jsonify({
                    'error': f'Forbidden. Requires role: {", ".join(allowed_roles)}.',
                    'current_role': user_role,
                }), 403
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def log_audit(action, entity_type=None, entity_id=None, details=None, user=None, conn=None):
    active_user = user or getattr(g, 'current_user', None)
    user_id = active_user['id'] if active_user else None
    username = active_user['username'] if active_user else 'system'
    role = active_user['role'] if active_user else 'system'
    ip = request.remote_addr if request else 'local'

    execute(
        """
        INSERT INTO audit_logs (user_id, username, role, action, entity_type, entity_id, details, ip_address)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (user_id, username, role, action, entity_type, str(entity_id) if entity_id is not None else None, details, ip),
        conn=conn,
        commit=(conn is None),
    )
