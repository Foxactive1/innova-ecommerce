# app/__init__.py
import os
from flask import Flask
from app.config import config_by_name
from app.extensions import (
    db, jwt, mail, cache, csrf, migrate, limiter, cors
)
from app.utils.logging import setup_logging
from app.utils.directories import create_directories

def create_app(config_name=None):
    """
    Factory function para criar e configurar a aplicação Flask.
    
    Args:
        config_name (str): Nome do ambiente ('development', 'production', 'testing').
                          Se não informado, usa FLASK_ENV ou 'development'.
    
    Returns:
        Flask app configurada.
    """
    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'development')
    
    app = Flask(
        __name__,
        template_folder='templates',
        static_folder='static',
        static_url_path='/static'
    )
    
    # Carregar configuração
    app.config.from_object(config_by_name[config_name])
    
    # Criar diretórios necessários
    create_directories(app)
    
    # Configurar logging
    setup_logging(app)
    
    app.logger.info(f"Iniciando aplicação em modo: {config_name}")
    
    # Inicializar extensões
    db.init_app(app)
    jwt.init_app(app)
    mail.init_app(app)
    cache.init_app(app)
    csrf.init_app(app)
    migrate.init_app(app, db)
    cors.init_app(app)
    
    # Configurar rate limiter apenas se não estiver em modo de teste
    if config_name != 'testing':
        limiter.init_app(app)
    
    # Configurações JWT adicionais
    setup_jwt_callbacks(app)
    
    # Registrar blueprints
    from app.api import register_api_blueprints
    from app.web import register_web_blueprints
    from app.admin import register_admin_blueprints
    
    register_api_blueprints(app)
    register_web_blueprints(app)
    register_admin_blueprints(app)
    
    # Registrar comandos CLI
    from app import cli
    cli.register_commands(app)
    
    # Configurar isenções CSRF para rotas de API
    csrf.exempt('app.api.auth.login')
    csrf.exempt('app.api.auth.registro')
    csrf.exempt('app.api.auth.refresh')
    
    # Configurar contexto do shell interativo
    @app.shell_context_processor
    def make_shell_context():
        from app.models import (
            Usuario, Produto, Categoria, Pedido, Cupom, Endereco
        )
        return {
            'db': db,
            'Usuario': Usuario,
            'Produto': Produto,
            'Categoria': Categoria,
            'Pedido': Pedido,
            'Cupom': Cupom,
            'Endereco': Endereco
        }
    
    # Handlers de erro globais
    register_error_handlers(app)
    
    app.logger.info("✅ Aplicação inicializada com sucesso")
    
    return app


def setup_jwt_callbacks(app):
    """Configura callbacks personalizados para o JWT."""
    
    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_payload):
        from flask import jsonify
        return jsonify({
            'success': False,
            'message': 'Token expirado. Faça login novamente.'
        }), 401
    
    @jwt.invalid_token_loader
    def invalid_token_callback(error):
        from flask import jsonify
        return jsonify({
            'success': False,
            'message': 'Token inválido. Faça login novamente.'
        }), 401
    
    @jwt.unauthorized_loader
    def missing_token_callback(error):
        from flask import jsonify
        return jsonify({
            'success': False,
            'message': 'Token de acesso não fornecido.'
        }), 401
    
    @jwt.revoked_token_loader
    def revoked_token_callback(jwt_header, jwt_payload):
        from flask import jsonify
        return jsonify({
            'success': False,
            'message': 'Token revogado. Faça login novamente.'
        }), 401
    
    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):
        from app.models.token_blacklist import TokenBlacklist
        jti = jwt_payload['jti']
        token = TokenBlacklist.query.filter_by(jti=jti).first()
        return token is not None


def register_error_handlers(app):
    """Registra handlers globais para erros HTTP."""
    
    @app.errorhandler(404)
    def not_found(error):
        from flask import render_template, request, jsonify
        if request.path.startswith('/api/'):
            return jsonify({'success': False, 'message': 'Recurso não encontrado'}), 404
        return render_template('errors/404.html'), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        from flask import render_template, request, jsonify
        app.logger.error(f'Erro interno: {error}')
        if request.path.startswith('/api/'):
            return jsonify({'success': False, 'message': 'Erro interno do servidor'}), 500
        return render_template('errors/500.html'), 500
    
    @app.errorhandler(429)
    def rate_limit_exceeded(error):
        from flask import jsonify
        return jsonify({
            'success': False,
            'message': 'Muitas requisições. Tente novamente mais tarde.'
        }), 429