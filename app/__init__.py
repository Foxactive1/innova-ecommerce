# app/__init__.py
"""Application factory e inicialização dos componentes do InNovaEcom."""

import os

from flask import Flask, jsonify, request
from werkzeug.middleware.proxy_fix import ProxyFix

from app.config import config_by_name
from app.extensions import (
    cache,
    cors,
    csrf,
    db,
    jwt,
    limiter,
    mail,
    migrate,
)
from app.utils.directories import create_directories
from app.utils.logging import setup_logging


def create_app(config_name=None):
    """Cria uma instância Flask configurada para o ambiente escolhido."""
    config_name = config_name or os.environ.get("FLASK_ENV", "development")
    if config_name not in config_by_name:
        raise ValueError(f"Ambiente inválido: {config_name}")

    if config_name == "production":
        required = ("SECRET_KEY", "JWT_SECRET_KEY", "DATABASE_URL")
        missing = [key for key in required if not os.environ.get(key)]
        if missing:
            raise RuntimeError(
                "Configuração de produção incompleta. Defina: " + ", ".join(missing)
            )
        secret_key = os.environ["SECRET_KEY"]
        jwt_secret = os.environ["JWT_SECRET_KEY"]
        if len(secret_key) < 32 or len(jwt_secret) < 32:
            raise RuntimeError("SECRET_KEY e JWT_SECRET_KEY devem ter pelo menos 32 caracteres.")
        if secret_key == jwt_secret:
            raise RuntimeError("SECRET_KEY e JWT_SECRET_KEY devem ser diferentes.")

    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
        static_url_path="/static",
    )
    app.config.from_object(config_by_name[config_name])
    # Render fica atrás de um proxy: sem ProxyFix, remote_addr é o do
    # proxy (rate limit com bucket único para todos) e is_secure é False
    # mesmo em HTTPS (HSTS nunca emite). Um nível de proxy confiável.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    create_directories(app)
    setup_logging(app)
    app.logger.info("Iniciando InNovaEcom em modo: %s", config_name)

    db.init_app(app)
    jwt.init_app(app)
    mail.init_app(app)
    cache.init_app(app)
    csrf.init_app(app)
    migrate.init_app(app, db)
    cors.init_app(app)

    # A extensão precisa ser registrada também em testes, onde RATE_LIMIT_ENABLED
    # desabilita os bloqueios, para decorators @limiter.limit funcionarem.
    limiter.init_app(app)

    setup_jwt_callbacks(app)

    # Carrega todos os modelos antes de comandos de criação/migração do schema.
    from app import models as _models  # noqa: F401

    from app.api import register_api_blueprints
    from app.web import register_web_blueprints
    from app.admin import register_admin_blueprints

    register_api_blueprints(app)
    register_web_blueprints(app)
    register_admin_blueprints(app)

    from app import cli
    cli.register_commands(app)

    @app.shell_context_processor
    def make_shell_context():
        from app.models import Categoria, Cupom, Endereco, Pedido, Produto, Usuario

        return {
            "db": db,
            "Usuario": Usuario,
            "Produto": Produto,
            "Categoria": Categoria,
            "Pedido": Pedido,
            "Cupom": Cupom,
            "Endereco": Endereco,
        }

    register_error_handlers(app)

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if config_name == "production" and request.is_secure:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response

    app.logger.info("Aplicação InNovaEcom inicializada.")
    return app


def setup_jwt_callbacks(app):
    """Configura mensagens e verificação da blacklist JWT."""

    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_payload):
        return jsonify({
            "success": False,
            "message": "Token expirado. Faça login novamente.",
        }), 401

    @jwt.invalid_token_loader
    def invalid_token_callback(error):
        return jsonify({
            "success": False,
            "message": "Token inválido. Faça login novamente.",
        }), 401

    @jwt.unauthorized_loader
    def missing_token_callback(error):
        return jsonify({
            "success": False,
            "message": "Token de acesso não fornecido.",
        }), 401

    @jwt.revoked_token_loader
    def revoked_token_callback(jwt_header, jwt_payload):
        return jsonify({
            "success": False,
            "message": "Token revogado. Faça login novamente.",
        }), 401

    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):
        from app.models.token_blacklist import TokenBlacklist

        token = TokenBlacklist.query.filter_by(jti=jwt_payload["jti"]).first()
        return token is not None


def register_error_handlers(app):
    """Registra respostas de erro consistentes para páginas e API."""

    @app.errorhandler(404)
    def not_found(error):
        from flask import render_template

        if request.path.startswith("/api/"):
            return jsonify({"success": False, "message": "Recurso não encontrado"}), 404
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_error(error):
        app.logger.exception("Erro interno não tratado")
        if request.path.startswith("/api/"):
            return jsonify({"success": False, "message": "Erro interno do servidor"}), 500
        from flask import render_template
        return render_template("errors/500.html"), 500

    @app.errorhandler(429)
    def rate_limit_exceeded(error):
        return jsonify({
            "success": False,
            "message": "Muitas requisições. Tente novamente mais tarde.",
        }), 429
