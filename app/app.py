# app.py — VERSÃO FINAL CORRIGIDA

import os
from datetime import datetime
from config import get_config
from database import db, jwt
from utils import setup_logging, create_directories, list_available_routes, list_registered_blueprints
from routes import register_blueprints
from admin import setup_admin

from flask import Flask, render_template, jsonify, request, redirect
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_caching import Cache
from flask_mail import Mail
from flask_migrate import Migrate
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import text
from flask_jwt_extended import jwt_required
# Importar modelos para shell
from models import Usuario, Produto, Categoria, Pedido, Cupom

# Instâncias globais (padrão clean)
cache = Cache()
csrf = CSRFProtect()
mail = Mail()
limiter = None


def create_app(config_name=None):
    """Factory function para criar a aplicação Flask"""
    
    app = Flask(
        __name__,
        static_folder='static',
        template_folder='templates',
        static_url_path='/static'
    )

    # Configuração
    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'default')

    app.config.from_object(get_config(config_name))

    # Diretórios e logging
    create_directories(app)
    setup_logging(app)
    app.logger.info(f"Iniciando InNovaEcom em modo: {config_name}")

    # Inicializar extensões
    db.init_app(app)
    jwt.init_app(app)
    cache.init_app(app)
    mail.init_app(app)
    
    # Inicializar CSRF APENAS se não estiver em modo API
    csrf.init_app(app)
    
    # DESABILITAR CSRF para API endpoints automaticamente
    app.config['WTF_CSRF_CHECK_DEFAULT'] = False
    csrf._exempt_views.add('api_health')
    csrf._exempt_views.add('get_public_config')
    
    Migrate(app, db)

    # CORS
    CORS(
        app,
        origins=app.config.get('CORS_ORIGINS', ['*']),
        supports_credentials=True,
        allow_headers=['Content-Type', 'Authorization', 'X-Requested-With'],
        methods=['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS', 'PATCH']
    )

    # Rate limit
    global limiter
    limiter = Limiter(
        app=app,
        key_func=get_remote_address,
        default_limits=app.config.get('RATE_LIMIT_DEFAULT', ['200 per day', '50 per hour'])
    )

    # Blueprints
    register_blueprints(app)

    # Admin
    if not app.config.get('TESTING', False):
        setup_admin(app, db)

    # ================= FRONTEND =================

    @app.route('/')
    def index():
        return render_template('index.html')

    @app.route('/login')
    def login_page():
        try:
            return render_template('auth/login.html')
        except Exception as e:
            app.logger.error(f'Erro ao carregar template login: {e}')
            # Fallback básico
            return """
            <!DOCTYPE html>
            <html>
            <head><title>Login - InNovaEcom</title></head>
            <body>
                <h1>Login</h1>
                <form><input type="email" placeholder="Email"><input type="password" placeholder="Senha"><button>Entrar</button></form>
            </body>
            </html>
            """

    @app.route('/cadastro')
    def register_page():
        return render_template('auth/register.html')

    @app.route('/produtos')
    def products_page():
        return render_template('products/list.html')

    @app.route('/produtos/<int:product_id>')
    def product_detail_page(product_id):
        return render_template('products/detail.html', product_id=product_id)

    @app.route('/carrinho')
    def cart_page():
        return render_template('cart/index.html')

    @app.route('/checkout')
    def checkout_page():
        return render_template('checkout/index.html')

    @app.route('/minha-conta')
    def account_page():
        return render_template('account/dashboard.html')

    # ================= FRONTEND ROTAS ADICIONAIS =================

    @app.route('/sobre')
    def sobre_page():
        return render_template('static/sobre.html')

    @app.route('/contato')
    def contato_page():
        return render_template('static/contato.html')

    @app.route('/faq')
    def faq_page():
        return render_template('static/faq.html')

    @app.route('/politica-privacidade')
    def politica_page():
        return render_template('static/politica.html')

    @app.route('/termos')
    def termos_page():
        return render_template('static/termos.html')

    @app.route('/meus-pedidos')
    @jwt_required()
    def meus_pedidos_page():
        return render_template('account/pedidos.html')

    @app.route('/enderecos')
    @jwt_required()
    def enderecos_page():
        return render_template('account/enderecos.html')

    @app.route('/logout')
    def logout():
        # Para JWT, o logout é geralmente feito no cliente removendo o token
        return redirect('/')

    # ================= API =================
    # Essas rotas devem ser isentas de CSRF

    @app.route('/api/health')
    @csrf.exempt
    def health_check():
        try:
            db.session.execute(text('SELECT 1'))
            db_status = 'healthy'
        except Exception as e:
            db_status = f'unhealthy: {str(e)}'

        return jsonify({
            'status': 'ok',
            'timestamp': datetime.utcnow().isoformat(),
            'service': 'InNovaEcom API',
            'version': '1.0.0',
            'database': db_status,
            'environment': app.config.get('ENV')
        })

    @app.route('/api/config')
    @csrf.exempt
    def get_public_config():
        return jsonify({
            'stripe_public_key': app.config.get('STRIPE_PUBLISHABLE_KEY'),
            'products_per_page': app.config.get('PRODUCTS_PER_PAGE'),
            'default_shipping': app.config.get('DEFAULT_SHIPPING_COST'),
            'free_shipping_minimum': app.config.get('FREE_SHIPPING_MINIMUM'),
            'currency': 'BRL',
            'site_name': 'InNovaEcom'
        })

    # Rota para favicon
    @app.route('/favicon.ico')
    def favicon():
        return app.send_static_file('favicon.ico')

    # ================= ERROS =================

    @app.errorhandler(404)
    def not_found(error):
        try:
            return render_template('errors/404.html'), 404
        except:
            return jsonify({
                'success': False,
                'message': 'Recurso não encontrado'
            }), 404

    @app.errorhandler(500)
    def internal_error(error):
        app.logger.error(f'Erro interno: {e}')
        if request.path.startswith('/api/'):
            return jsonify({
                'success': False,
                'message': 'Erro interno'
            }), 500
        return render_template('errors/500.html'), 500

    @app.errorhandler(429)
    def rate_limit_exceeded(error):
        return jsonify({
            'success': False,
            'message': 'Muitas requisições. Tente novamente mais tarde.'
        }), 429

    # ================= SHELL =================

    @app.shell_context_processor
    def make_shell_context():
        return {
            'db': db,
            'Usuario': Usuario,
            'Produto': Produto,
            'Categoria': Categoria,
            'Pedido': Pedido,
            'Cupom': Cupom
        }

    # ================= CLI =================

    @app.cli.command('clear-cache')
    def clear_cache_command():
        cache.clear()
        app.logger.info('Cache limpo')
        print("✅ Cache limpo com sucesso")

    @app.cli.command('list-routes')
    def list_routes_command():
        """Lista todas as rotas da aplicação."""
        list_available_routes(app)
        print("✅ Rotas listadas com sucesso")

    @app.cli.command('list-blueprints')
    def list_blueprints_command():
        """Lista todos os blueprints registrados."""
        list_registered_blueprints(app)
        print("✅ Blueprints listados com sucesso")

    return app


# Entry point
if __name__ == '__main__':
    app = create_app()
    app.run(
        host=os.environ.get('HOST', '0.0.0.0'),
        port=int(os.environ.get('PORT', 5000)),
        debug=app.config.get('DEBUG', False)
    )