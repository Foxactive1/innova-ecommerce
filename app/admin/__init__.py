# app/admin/__init__.py
from flask import Blueprint

admin_bp = Blueprint('admin', __name__, url_prefix='/admin', template_folder='templates/admin')

def register_admin_blueprints(app):
    """Registra o blueprint do painel administrativo."""
    from app.admin import views  # Garante que as rotas sejam carregadas
    app.register_blueprint(admin_bp)
    app.logger.info("  ✓ Admin Blueprint registrado em /admin")