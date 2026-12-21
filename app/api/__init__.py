# app/api/__init__.py
"""Registro centralizado dos blueprints da API."""

from app.extensions import csrf


def register_api_blueprints(app):
    """Registra os endpoints REST e isenta a API do CSRF baseado em formulário.

    A API autentica por Bearer token no header Authorization. A proteção CSRF
    permanece habilitada para formulários web tradicionais.
    """
    from app.api.admin import admin_api_bp
    from app.api.auth import auth_bp
    from app.api.carrinho import carrinho_bp
    from app.api.categorias import categorias_bp
    from app.api.cupons import cupons_bp
    from app.api.health import health_bp
    from app.api.pedidos import pedidos_bp
    from app.api.produtos import produtos_bp
    from app.api.usuario import usuario_bp

    blueprints = [
        (auth_bp, "/api/auth"),
        (usuario_bp, "/api/usuario"),
        (produtos_bp, "/api/produtos"),
        (categorias_bp, "/api/categorias"),
        (carrinho_bp, "/api/carrinho"),
        (pedidos_bp, "/api/pedidos"),
        (cupons_bp, "/api/cupons"),
        (health_bp, "/api/health"),
        (admin_api_bp, "/api/admin"),
    ]

    for blueprint, prefix in blueprints:
        csrf.exempt(blueprint)
        app.register_blueprint(blueprint, url_prefix=prefix)
        app.logger.info("API blueprint '%s' registrado em %s", blueprint.name, prefix)
