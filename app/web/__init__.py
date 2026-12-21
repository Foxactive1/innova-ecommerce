# app/web/__init__.py
from flask import Blueprint

web_bp = Blueprint('web', __name__, template_folder='templates')

def register_web_blueprints(app):
    from app.web import views
    app.register_blueprint(web_bp)
    app.logger.info("  ✓ Web Blueprint registrado")