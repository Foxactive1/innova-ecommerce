# app/config.py
"""Configurações centralizadas da aplicação InNovaEcom."""

import os
from datetime import timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

def normalize_database_url(url):
    """Fixa o driver psycopg2 nas URLs PostgreSQL sem dialeto explícito.

    O SQLAlchemy 2.1 mudou o DBAPI padrão de ``postgresql://`` para o
    psycopg (v3); sem isto, o boot quebra com ``No module named 'psycopg'``
    mesmo com o psycopg2-binary instalado.
    """
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return url


DATABASE_URL = normalize_database_url(
    os.environ.get("DATABASE_URL", f"sqlite:///{PROJECT_ROOT / 'innovaecom.db'}")
)


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "development-only-change-me")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "development-jwt-only-change-me")
    JWT_TOKEN_LOCATION = ["headers"]
    JWT_HEADER_TYPE = "Bearer"
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=1)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=30)
    JWT_BLOCKLIST_TOKEN_CHECKS = ["access", "refresh"]

    SQLALCHEMY_DATABASE_URI = DATABASE_URL
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_recycle": 280, "pool_pre_ping": True}

    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    UPLOAD_FOLDER = str(PROJECT_ROOT / "app" / "static" / "uploads")
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

    PRODUCTS_PER_PAGE = 12
    ORDERS_PER_PAGE = 10
    ADMIN_PER_PAGE = 25

    MAIL_SERVER = os.environ.get("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", "587"))
    MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "true").lower() == "true"
    MAIL_USE_SSL = os.environ.get("MAIL_USE_SSL", "false").lower() == "true"
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD")
    MAIL_DEFAULT_SENDER = os.environ.get("MAIL_DEFAULT_SENDER", "noreply@innovaecom.com")
    MAIL_SUPPRESS_SEND = os.environ.get("MAIL_SUPPRESS_SEND", "false").lower() == "true"

    # URL pública usada nos links enviados por e-mail. Em produção, defina
    # para não depender do cabeçalho Host da requisição.
    PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL")
    # Validade dos links assinados enviados por e-mail (em segundos).
    EMAIL_VERIFICATION_TOKEN_MAX_AGE = int(
        os.environ.get("EMAIL_VERIFICATION_TOKEN_HOURS", "48")
    ) * 3600
    PASSWORD_RESET_TOKEN_MAX_AGE = int(
        os.environ.get("PASSWORD_RESET_TOKEN_MINUTES", "60")
    ) * 60

    CACHE_TYPE = os.environ.get("CACHE_TYPE", "SimpleCache")
    CACHE_DEFAULT_TIMEOUT = int(os.environ.get("CACHE_DEFAULT_TIMEOUT", "300"))

    CORS_ORIGINS = [
        origin.strip()
        for origin in os.environ.get(
            "CORS_ORIGINS",
            "http://localhost:5000,http://127.0.0.1:5000"
        ).split(",")
        if origin.strip()
    ]

    RATELIMIT_ENABLED = os.environ.get("RATELIMIT_ENABLED", "true").lower() == "true"
    RATELIMIT_DEFAULT = os.environ.get("RATE_LIMIT_DEFAULT", "200 per day, 50 per hour")
    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")

    DEFAULT_SHIPPING_COST = float(os.environ.get("DEFAULT_SHIPPING_COST", "15.00"))
    FREE_SHIPPING_MINIMUM = float(os.environ.get("FREE_SHIPPING_MINIMUM", "200.00"))

    # Asaas: por padrão desativado até configurar credenciais e webhook.
    ASAAS_ENABLED = os.environ.get("ASAAS_ENABLED", "false").lower() == "true"
    ASAAS_API_KEY = os.environ.get("ASAAS_API_KEY")
    ASAAS_BASE_URL = os.environ.get(
        "ASAAS_BASE_URL", "https://api-sandbox.asaas.com/v3"
    )
    ASAAS_WEBHOOK_TOKEN = os.environ.get("ASAAS_WEBHOOK_TOKEN")

    # Pedido não pago expira (estoque/cupom liberados) após este prazo.
    PEDIDO_EXPIRACAO_HORAS = int(os.environ.get("PEDIDO_EXPIRACAO_HORAS", "24"))

    # Melhor Envio: cotação de frete; desativado até configurar token/origem.
    MELHOR_ENVIO_ENABLED = os.environ.get("MELHOR_ENVIO_ENABLED", "false").lower() == "true"
    MELHOR_ENVIO_TOKEN = os.environ.get("MELHOR_ENVIO_TOKEN")
    MELHOR_ENVIO_BASE_URL = os.environ.get(
        "MELHOR_ENVIO_BASE_URL", "https://sandbox.melhorenvio.com.br"
    )
    MELHOR_ENVIO_CEP_ORIGEM = os.environ.get("MELHOR_ENVIO_CEP_ORIGEM")
    MELHOR_ENVIO_USER_AGENT = os.environ.get(
        "MELHOR_ENVIO_USER_AGENT", "InNovaEcom (contato@innovaideia.com.br)"
    )
    MELHOR_ENVIO_SERVICES = os.environ.get("MELHOR_ENVIO_SERVICES")
    MELHOR_ENVIO_RETIRADA = os.environ.get("MELHOR_ENVIO_RETIRADA", "true").lower() == "true"
    # Remetente para geração de etiqueta (CEP reusa MELHOR_ENVIO_CEP_ORIGEM).
    MELHOR_ENVIO_REMETENTE_NOME = os.environ.get("MELHOR_ENVIO_REMETENTE_NOME")
    MELHOR_ENVIO_REMETENTE_DOCUMENTO = os.environ.get("MELHOR_ENVIO_REMETENTE_DOCUMENTO")
    MELHOR_ENVIO_REMETENTE_EMAIL = os.environ.get("MELHOR_ENVIO_REMETENTE_EMAIL")
    MELHOR_ENVIO_REMETENTE_TELEFONE = os.environ.get("MELHOR_ENVIO_REMETENTE_TELEFONE")
    MELHOR_ENVIO_REMETENTE_LOGRADOURO = os.environ.get("MELHOR_ENVIO_REMETENTE_LOGRADOURO")
    MELHOR_ENVIO_REMETENTE_NUMERO = os.environ.get("MELHOR_ENVIO_REMETENTE_NUMERO")
    MELHOR_ENVIO_REMETENTE_COMPLEMENTO = os.environ.get("MELHOR_ENVIO_REMETENTE_COMPLEMENTO")
    MELHOR_ENVIO_REMETENTE_BAIRRO = os.environ.get("MELHOR_ENVIO_REMETENTE_BAIRRO")
    MELHOR_ENVIO_REMETENTE_CIDADE = os.environ.get("MELHOR_ENVIO_REMETENTE_CIDADE")
    MELHOR_ENVIO_REMETENTE_UF = os.environ.get("MELHOR_ENVIO_REMETENTE_UF")
    MELHOR_ENVIO_REMETENTE_INSCRICAO_ESTADUAL = os.environ.get(
        "MELHOR_ENVIO_REMETENTE_INSCRICAO_ESTADUAL"
    )
    MELHOR_ENVIO_DECLARACAO_CONTEUDO = os.environ.get(
        "MELHOR_ENVIO_DECLARACAO_CONTEUDO", "true"
    ).lower() == "true"

    WTF_CSRF_ENABLED = True
    WTF_CSRF_CHECK_DEFAULT = True
    SESSION_COOKIE_NAME = "innovaecom_session"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    SESSION_REFRESH_EACH_REQUEST = True
    TIMEZONE = timezone.utc


class DevelopmentConfig(Config):
    DEBUG = True
    ENV = "development"
    SQLALCHEMY_ECHO = os.environ.get("SQL_ECHO", "false").lower() == "true"
    SESSION_COOKIE_SECURE = False
    WTF_CSRF_SSL_STRICT = False


class ProductionConfig(Config):
    DEBUG = False
    ENV = "production"
    SESSION_COOKIE_SECURE = True
    WTF_CSRF_SSL_STRICT = True


class TestingConfig(Config):
    TESTING = True
    ENV = "testing"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_ENGINE_OPTIONS = {}
    WTF_CSRF_ENABLED = False
    RATELIMIT_ENABLED = False
    SESSION_COOKIE_SECURE = False
    MAIL_SUPPRESS_SEND = True
    PUBLIC_BASE_URL = "https://loja.example.test"


config_by_name = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
    "default": DevelopmentConfig,
}
