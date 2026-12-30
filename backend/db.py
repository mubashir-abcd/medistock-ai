"""
SQLite Database Adapter & Transaction Manager for MediStock AI.
Designed with normalized relational integrity and future MySQL migration helpers.
"""

import os
import sqlite3
from contextlib import contextmanager
from flask import g, current_app
from werkzeug.security import generate_password_hash
from backend.config import Config


def get_db_path():
    try:
        return current_app.config.get('DB_PATH', Config.DB_PATH)
    except RuntimeError:
        return Config.DB_PATH


def create_connection(db_path=None):
    path = db_path or get_db_path()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    conn = sqlite3.connect(path, timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def get_db():
    if 'ai_db' not in g:
        g.ai_db = create_connection()
    return g.ai_db


def close_db(e=None):
    db = g.pop('ai_db', None)
    if db is not None:
        try:
            db.close()
        except Exception:
            pass


@contextmanager
def transaction(conn=None):
    """Atomic database transaction with automatic rollback on error."""
    own_conn = conn is None
    active_conn = conn or get_db()
    try:
        yield active_conn
        active_conn.commit()
    except Exception:
        active_conn.rollback()
        raise
    finally:
        if own_conn and conn is not None:
            active_conn.close()


def query_all(sql, params=(), conn=None):
    c = conn or get_db()
    cur = c.execute(sql, params)
    return [dict(row) for row in cur.fetchall()]


def query_one(sql, params=(), conn=None):
    c = conn or get_db()
    cur = c.execute(sql, params)
    row = cur.fetchone()
    return dict(row) if row else None


def execute(sql, params=(), conn=None, commit=False):
    c = conn or get_db()
    cur = c.execute(sql, params)
    if commit:
        c.commit()
    return cur.lastrowid, cur.rowcount


def init_schema_and_seed_base(db_path=None):
    """
    Applies schema.sql and ensures demonstration branches and demo accounts exist.
    Safe to run multiple times (idempotent).
    """
    schema_path = os.path.join(os.path.dirname(__file__), 'schema.sql')
    with open(schema_path, 'r', encoding='utf-8') as f:
        schema_sql = f.read()

    conn = create_connection(db_path)
    try:
        conn.executescript(schema_sql)

        # Seed 3 demonstration pharmacy branches with distinct demand patterns
        branches = [
            ('BR-MAIN', 'MediStock Central Flagship', 'Bengaluru', '12 MG Road, Central District', '+91 80 4123 1001', 'HIGH'),
            ('BR-NORTH', 'MediStock North Clinic', 'Bengaluru', '45 Yelahanka New Town', '+91 80 4123 1002', 'MEDIUM'),
            ('BR-SOUTH', 'MediStock South Dispensary', 'Mysuru', '88 Saraswathipuram Main Rd', '+91 821 4123 1003', 'LOW'),
        ]
        for code, name, city, addr, phone, profile in branches:
            conn.execute(
                """
                INSERT OR IGNORE INTO pharmacy_branches (code, name, city, address, phone, demand_profile)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (code, name, city, addr, phone, profile),
            )

        # Seed clearly labelled demonstration accounts for local testing
        existing_admin = conn.execute("SELECT id FROM users WHERE username = 'admin'").fetchone()
        if not existing_admin:
            conn.execute(
                """
                INSERT INTO users (username, password_hash, full_name, email, role, branch_id)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                ('admin', generate_password_hash('admin123'), 'Dr. A. Sharma (Demo Admin)', 'admin@medistock.ai', 'admin', 1),
            )

        existing_pharma = conn.execute("SELECT id FROM users WHERE username = 'pharmacist'").fetchone()
        if not existing_pharma:
            conn.execute(
                """
                INSERT INTO users (username, password_hash, full_name, email, role, branch_id)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                ('pharmacist', generate_password_hash('pharma123'), 'Priya Nair (Demo Pharmacist)', 'pharmacist@medistock.ai', 'pharmacist', 1),
            )

        conn.commit()
    finally:
        conn.close()
