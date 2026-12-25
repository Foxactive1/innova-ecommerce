"""Health check para monitoramento da aplicação."""
import os

from flask import Blueprint, current_app
from sqlalchemy import text

from app.api.helpers import api_response
from app.extensions import db, limiter

health_bp = Blueprint("health", __name__)


@health_bp.route("", methods=["GET"])
@limiter.exempt
def health_check():
    # Apenas indicadores booleanos/versão: nenhum segredo é exposto.
    commit = os.environ.get("RENDER_GIT_COMMIT") or os.environ.get("GIT_COMMIT")
    info = {
        "service": "InNovaEcom API",
        "environment": current_app.config.get("ENV"),
        "commit": commit[:7] if commit else None,
        # Honesto: flag ligada sem credencial/origem não é "habilitado"
        # (toda cotação cairia no fallback / cobrança falharia).
        "payments_enabled": bool(
            current_app.config.get("ASAAS_ENABLED")
            and current_app.config.get("ASAAS_API_KEY")
        ),
        "shipping_enabled": bool(
            current_app.config.get("MELHOR_ENVIO_ENABLED")
            and current_app.config.get("MELHOR_ENVIO_TOKEN")
            and current_app.config.get("MELHOR_ENVIO_CEP_ORIGEM")
        ),
        "mail_configured": bool(
            current_app.config.get("MAIL_SUPPRESS_SEND")
            or (
                current_app.config.get("MAIL_USERNAME")
                and current_app.config.get("MAIL_PASSWORD")
            )
        ),
    }
    try:
        db.session.execute(text("SELECT 1"))
        return api_response(True, "Serviço operacional", {
            **info, "database": "healthy",
        })
    except Exception:
        current_app.logger.exception("Health check falhou ao consultar o banco.")
        return api_response(False, "Serviço indisponível", {
            **info, "database": "unhealthy",
        }, status_code=503)
