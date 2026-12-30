"""WSGI entrypoint for production servers (Gunicorn on Render / Railway / Cloud Run)."""

from backend.app import create_ai_app

app = create_ai_app(auto_bootstrap_ai=True)
