# app/api/health.py
"""Health check para monitoramento da aplicação."""

from flask import Blueprint, current_app
from sqlalchemy import text

from app.api.helpers import api_response
from app.extensions import db

health_bp = Blueprint("health", __name__)


@health_bp.route("", methods=["GET"])
def health_check():
    try:
        db.session.execute(text("SELECT 1"))
        return api_response(True, "Serviço operacional", {
            "service": "InNovaEcom API",
            "database": "healthy",
            "environment": current_app.config.get("ENV"),
        })
    except Exception:
        current_app.logger.exception("Health check falhou ao consultar o banco.")
        return api_response(False, "Serviço indisponível", {
            "service": "InNovaEcom API",
            "database": "unhealthy",
        }, status_code=503)
