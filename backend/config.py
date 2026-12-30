"""
Configuration management for MediStock AI backend.
Uses environment variables with safe local development defaults.
"""

import os
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(BASE_DIR, '..'))

load_dotenv(os.path.join(PROJECT_ROOT, '.env'))


class Config:
    SECRET_KEY = os.environ.get('MEDISTOCK_AI_SECRET_KEY') or os.environ.get('SECRET_KEY') or 'medistock-ai-local-dev-secret-change-in-prod'
    TOKEN_EXPIRES_SECONDS = int(os.environ.get('MEDISTOCK_TOKEN_TTL', 86400))

    DB_PATH = os.environ.get('MEDISTOCK_AI_DB', os.path.join(BASE_DIR, 'medistock_ai.db'))
    UPLOAD_FOLDER = os.environ.get('MEDISTOCK_UPLOAD_DIR', os.path.join(BASE_DIR, 'uploads'))
    MODEL_DIR = os.environ.get('MEDISTOCK_MODEL_DIR', os.path.join(BASE_DIR, 'models_store'))
    FRONTEND_DIST = os.path.join(PROJECT_ROOT, 'frontend', 'dist')

    MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # 10 MB max upload size
    ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp', 'bmp'}

    # Optional future MySQL migration settings
    MYSQL_HOST = os.environ.get('DB_HOST', 'localhost')
    MYSQL_PORT = int(os.environ.get('DB_PORT', 3306))
    MYSQL_USER = os.environ.get('DB_USER', 'root')
    MYSQL_PASSWORD = os.environ.get('DB_PASSWORD', '')
    MYSQL_DB = os.environ.get('DB_NAME', 'medistock_ai_db')

    # Configurable Expiry Risk Thresholds (%)
    RISK_THRESHOLDS = {
        'low_max': 20.0,
        'moderate_max': 50.0,
        'high_max': 80.0,
    }


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = 'medistock-ai-test-secret-key'
