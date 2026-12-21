# config.py - Configurações do InNovaEcom
import os
from datetime import timedelta
from pathlib import Path

# Carregar variáveis de ambiente
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # dotenv opcional

# Diretório base do projeto
BASE_DIR = Path(__file__).parent.absolute()


class Config:
    """Configurações base da aplicação InNovaEcom"""
    
    # ==================== INFORMAÇÕES DO SISTEMA ====================
    APP_NAME = 'InNovaEcom'
    APP_VERSION = '1.0.0'
    APP_AUTHOR = 'Dione Castro Alves - InNovaIdeia'
    APP_EMAIL = 'innovaideia2023@gmail.com'
    
    # ==================== SEGURANÇA ====================
    SECRET_KEY = os.environ.get(
        'SECRET_KEY',
        'innovaecom-secret-key-change-in-production-2025'
    )
    
    JWT_SECRET_KEY = os.environ.get(
        'JWT_SECRET_KEY',
        'innovaecom-jwt-secret-key-change-in-production-2025'
    )
    
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        hours=int(os.environ.get('JWT_ACCESS_TOKEN_HOURS', '1'))
    )
    
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(
        days=int(os.environ.get('JWT_REFRESH_TOKEN_DAYS', '30'))
    )
    
    # Blacklist de tokens JWT
    JWT_BLACKLIST_ENABLED = True
    JWT_BLACKLIST_TOKEN_CHECKS = ['access', 'refresh']
    
    # ==================== BANCO DE DADOS ====================
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL',
        f'sqlite:///{BASE_DIR}/innovaecom.db'
    )
    
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_recycle': 280,
        'pool_pre_ping': True,
        'pool_size': 10,
        'max_overflow': 20,
        'echo': os.environ.get('SQL_ECHO', 'False').lower() == 'true'
    }
    
    # Timeout para queries longas (em segundos)
    SQLALCHEMY_POOL_TIMEOUT = 30
    
    # ==================== SESSÃO ====================
    PERMANENT_SESSION_LIFETIME = timedelta(
        hours=int(os.environ.get('SESSION_LIFETIME_HOURS', '24'))
    )
    
    SESSION_COOKIE_SECURE = os.environ.get(
        'SESSION_COOKIE_SECURE',
        'False'
    ).lower() == 'true'
    
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_REFRESH_EACH_REQUEST = True
    
    # ==================== UPLOAD DE ARQUIVOS ====================
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB
    
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
    
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'svg'}
    
    # Tamanhos de imagem
    IMAGE_SIZES = {
        'thumbnail': (150, 150),
        'medium': (400, 400),
        'large': (800, 800),
        'original': None
    }
    
    # ==================== PAGINAÇÃO ====================
    PRODUCTS_PER_PAGE = int(os.environ.get('PRODUCTS_PER_PAGE', '12'))
    ORDERS_PER_PAGE = int(os.environ.get('ORDERS_PER_PAGE', '10'))
    ADMIN_PER_PAGE = int(os.environ.get('ADMIN_PER_PAGE', '25'))
    REVIEWS_PER_PAGE = int(os.environ.get('REVIEWS_PER_PAGE', '10'))
    
    # ==================== ESTOQUE ====================
    LOW_STOCK_THRESHOLD = int(os.environ.get('LOW_STOCK_THRESHOLD', '5'))
    OUT_OF_STOCK_THRESHOLD = int(os.environ.get('OUT_OF_STOCK_THRESHOLD', '0'))
    ENABLE_STOCK_CONTROL = os.environ.get(
        'ENABLE_STOCK_CONTROL',
        'True'
    ).lower() == 'true'
    
    # ==================== CARRINHO ====================
    CART_EXPIRATION_DAYS = int(os.environ.get('CART_EXPIRATION_DAYS', '30'))
    MAX_CART_ITEMS = int(os.environ.get('MAX_CART_ITEMS', '50'))
    MAX_PRODUCT_QUANTITY = int(os.environ.get('MAX_PRODUCT_QUANTITY', '99'))
    
    # ==================== EMAIL ====================
    MAIL_SERVER = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', '587'))
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'True').lower() == 'true'
    MAIL_USE_SSL = os.environ.get('MAIL_USE_SSL', 'False').lower() == 'true'
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.environ.get(
        'MAIL_DEFAULT_SENDER',
        'noreply@innovaecom.com'
    )
    
    # Templates de email
    MAIL_TEMPLATES_FOLDER = os.path.join(BASE_DIR, 'templates', 'emails')
    
    # ==================== PAGAMENTO ====================
    # Stripe
    STRIPE_PUBLISHABLE_KEY = os.environ.get('STRIPE_PUBLISHABLE_KEY')
    STRIPE_SECRET_KEY = os.environ.get('STRIPE_SECRET_KEY')
    STRIPE_WEBHOOK_SECRET = os.environ.get('STRIPE_WEBHOOK_SECRET')
    STRIPE_CURRENCY = os.environ.get('STRIPE_CURRENCY', 'brl')
    
    # PayPal (opcional)
    PAYPAL_MODE = os.environ.get('PAYPAL_MODE', 'sandbox')
    PAYPAL_CLIENT_ID = os.environ.get('PAYPAL_CLIENT_ID')
    PAYPAL_CLIENT_SECRET = os.environ.get('PAYPAL_CLIENT_SECRET')
    
    # ==================== CACHE ====================
    CACHE_TYPE = os.environ.get('CACHE_TYPE', 'SimpleCache')
    CACHE_DEFAULT_TIMEOUT = int(os.environ.get('CACHE_DEFAULT_TIMEOUT', '300'))
    CACHE_KEY_PREFIX = 'innovaecom_'
    
    # Redis (se disponível)
    CACHE_REDIS_URL = os.environ.get('REDIS_URL') or os.environ.get('CACHE_REDIS_URL')
    
    if CACHE_REDIS_URL:
        CACHE_TYPE = 'RedisCache'
        CACHE_REDIS_HOST = os.environ.get('REDIS_HOST', 'localhost')
        CACHE_REDIS_PORT = int(os.environ.get('REDIS_PORT', '6379'))
        CACHE_REDIS_DB = int(os.environ.get('REDIS_DB', '0'))
        CACHE_REDIS_PASSWORD = os.environ.get('REDIS_PASSWORD')
    
    # ==================== LOGGING ====================
    LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO').upper()
    LOG_FILE = os.environ.get('LOG_FILE', 'innovaecom.log')
    LOG_MAX_BYTES = int(os.environ.get('LOG_MAX_BYTES', '10485760'))  # 10MB
    LOG_BACKUP_COUNT = int(os.environ.get('LOG_BACKUP_COUNT', '10'))
    
    # Logging estruturado
    LOG_FORMAT = (
        '%(asctime)s - %(name)s - %(levelname)s - '
        '[%(filename)s:%(lineno)d] - %(message)s'
    )
    
    # ==================== CORS ====================
    CORS_ORIGINS = os.environ.get(
        'CORS_ORIGINS',
        'http://localhost:3000,http://localhost:5000,http://127.0.0.1:5000'
    ).split(',')
    
    CORS_ALLOW_HEADERS = ['Content-Type', 'Authorization', 'X-Requested-With']
    CORS_METHODS = ['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS', 'PATCH']
    CORS_SUPPORTS_CREDENTIALS = True
    
    # ==================== RATE LIMITING ====================
    RATELIMIT_ENABLED = os.environ.get(
        'RATELIMIT_ENABLED',
        'True'
    ).lower() == 'true'
    
    RATELIMIT_STORAGE_URL = os.environ.get('REDIS_URL')
    
    # Limites por tipo de requisição
    RATE_LIMIT_DEFAULT = os.environ.get(
        'RATE_LIMIT_DEFAULT',
        '200 per day, 50 per hour'
    )
    
    RATE_LIMIT_LOGIN = os.environ.get('RATE_LIMIT_LOGIN', '5 per minute')
    RATE_LIMIT_REGISTER = os.environ.get('RATE_LIMIT_REGISTER', '3 per hour')
    RATE_LIMIT_API = os.environ.get('RATE_LIMIT_API', '100 per minute')
    
    # ==================== FRETE ====================
    DEFAULT_SHIPPING_COST = float(os.environ.get('DEFAULT_SHIPPING_COST', '15.00'))
    FREE_SHIPPING_MINIMUM = float(os.environ.get('FREE_SHIPPING_MINIMUM', '200.00'))
    
    # Peso máximo por pacote (kg)
    MAX_PACKAGE_WEIGHT = float(os.environ.get('MAX_PACKAGE_WEIGHT', '30.0'))
    
    # APIs de frete
    CORREIOS_USER = os.environ.get('CORREIOS_USER')
    CORREIOS_PASSWORD = os.environ.get('CORREIOS_PASSWORD')
    MELHOR_ENVIO_TOKEN = os.environ.get('MELHOR_ENVIO_TOKEN')
    
    # ==================== BUSCA ====================
    SEARCH_RESULTS_PER_PAGE = int(os.environ.get('SEARCH_RESULTS_PER_PAGE', '20'))
    ENABLE_FUZZY_SEARCH = os.environ.get(
        'ENABLE_FUZZY_SEARCH',
        'True'
    ).lower() == 'true'
    
    # ==================== SEO ====================
    SITE_NAME = os.environ.get('SITE_NAME', 'InNovaEcom')
    SITE_DESCRIPTION = os.environ.get(
        'SITE_DESCRIPTION',
        'E-commerce moderno e inovador'
    )
    SITE_KEYWORDS = os.environ.get(
        'SITE_KEYWORDS',
        'ecommerce, loja virtual, compras online'
    )
    
    # ==================== ANALYTICS ====================
    GOOGLE_ANALYTICS_ID = os.environ.get('GOOGLE_ANALYTICS_ID')
    FACEBOOK_PIXEL_ID = os.environ.get('FACEBOOK_PIXEL_ID')
    
    # ==================== SOCIAL MEDIA ====================
    FACEBOOK_URL = os.environ.get('FACEBOOK_URL')
    INSTAGRAM_URL = os.environ.get('INSTAGRAM_URL')
    TWITTER_URL = os.environ.get('TWITTER_URL')
    LINKEDIN_URL = os.environ.get('LINKEDIN_URL')
    
    # ==================== MODO E AMBIENTE ====================
    DEBUG = os.environ.get('DEBUG', 'False').lower() == 'true'
    TESTING = False
    ENV = os.environ.get('FLASK_ENV', 'production')
    
    # ==================== CSRF ====================
    WTF_CSRF_ENABLED = os.environ.get('CSRF_ENABLED', 'True').lower() == 'true'
    WTF_CSRF_TIME_LIMIT = None  # Token não expira
    WTF_CSRF_SSL_STRICT = os.environ.get(
        'CSRF_SSL_STRICT',
        'True'
    ).lower() == 'true'
    
    # ==================== INTERNACIONALIZAÇÃO ====================
    BABEL_DEFAULT_LOCALE = os.environ.get('BABEL_DEFAULT_LOCALE', 'pt_BR')
    BABEL_DEFAULT_TIMEZONE = os.environ.get('BABEL_DEFAULT_TIMEZONE', 'America/Sao_Paulo')
    LANGUAGES = ['pt_BR', 'en', 'es']
    
    # ==================== TIMEZONE ====================
    TIMEZONE = os.environ.get('TIMEZONE', 'America/Sao_Paulo')
    
    # ==================== BACKUP ====================
    BACKUP_ENABLED = os.environ.get('BACKUP_ENABLED', 'False').lower() == 'true'
    BACKUP_FOLDER = os.path.join(BASE_DIR, 'backups')
    BACKUP_RETENTION_DAYS = int(os.environ.get('BACKUP_RETENTION_DAYS', '30'))


class DevelopmentConfig(Config):
    """Configuração para ambiente de desenvolvimento"""
    
    DEBUG = True
    ENV = 'development'
    
    # Banco de dados de desenvolvimento
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DEV_DATABASE_URL',
        f'sqlite:///{BASE_DIR}/innovaecom_dev.db'
    )
    
    # SQL echo para debug
    SQLALCHEMY_ENGINE_OPTIONS = {
        **Config.SQLALCHEMY_ENGINE_OPTIONS,
        'echo': True
    }
    
    # Sem HTTPS em dev
    SESSION_COOKIE_SECURE = False
    WTF_CSRF_SSL_STRICT = False
    
    # Cache simples
    CACHE_TYPE = 'SimpleCache'
    
    # Emails em console (não envia)
    MAIL_SUPPRESS_SEND = False
    MAIL_DEBUG = True
    
    # Rate limiting desabilitado
    RATELIMIT_ENABLED = False


class ProductionConfig(Config):
    """Configuração para ambiente de produção"""
    
    DEBUG = False
    TESTING = False
    ENV = 'production'
    
    # Forçar HTTPS
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Strict'
    
    # CSRF rígido
    WTF_CSRF_ENABLED = True
    WTF_CSRF_SSL_STRICT = True
    
    # Banco de dados otimizado
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_recycle': 280,
        'pool_pre_ping': True,
        'pool_size': 20,
        'max_overflow': 40,
        'echo': False
    }
    
    # Cache Redis (recomendado)
    if os.environ.get('REDIS_URL'):
        CACHE_TYPE = 'RedisCache'
    
    # Rate limiting ativo
    RATELIMIT_ENABLED = True
    
    # Logging para arquivo
    LOG_LEVEL = 'WARNING'


class TestingConfig(Config):
    """Configuração para testes automatizados"""
    
    TESTING = True
    DEBUG = True
    ENV = 'testing'
    
    # Banco em memória
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    
    # Desabilitar CSRF para testes
    WTF_CSRF_ENABLED = False
    
    # Cache nulo
    CACHE_TYPE = 'NullCache'
    
    # Emails não enviados
    MAIL_SUPPRESS_SEND = True
    
    # Rate limiting desabilitado
    RATELIMIT_ENABLED = False
    
    # JWT tokens de teste
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=5)


# ==================== MAPEAMENTO DE CONFIGURAÇÕES ====================

config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}


def get_config(config_name=None):
    """
    Retorna a configuração apropriada baseada no ambiente.
    
    Args:
        config_name (str): Nome da configuração ('development', 'production', 'testing')
    
    Returns:
        Config: Classe de configuração
    """
    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'development')
    
    return config.get(config_name, DevelopmentConfig)


def validate_config(config_obj):
    """
    Valida configurações críticas.
    
    Args:
        config_obj: Objeto de configuração
    
    Raises:
        ValueError: Se configurações críticas estiverem faltando
    """
    required_in_production = [
        'SECRET_KEY',
        'JWT_SECRET_KEY',
        'SQLALCHEMY_DATABASE_URI'
    ]
    
    if config_obj.ENV == 'production':
        for key in required_in_production:
            value = getattr(config_obj, key, None)
            if not value or 'change-in-production' in str(value):
                raise ValueError(
                    f"Configuração '{key}' deve ser definida em produção!"
                )


# ==================== EXEMPLO DE USO ====================
"""
# No app.py:

from config import get_config, validate_config

config = get_config()
app.config.from_object(config)

# Validar em produção
if app.config['ENV'] == 'production':
    validate_config(app.config)
"""