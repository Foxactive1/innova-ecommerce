# app/admin/decorators.py
from functools import wraps
from flask import redirect, url_for, flash
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
from app.models.usuario import Usuario

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        try:
            verify_jwt_in_request()
            user_id = get_jwt_identity()
            usuario = Usuario.query.get(user_id)
            if not usuario or not usuario.admin:
                flash('Acesso negado. Apenas administradores.', 'danger')
                return redirect(url_for('web.index'))
            return f(*args, **kwargs)
        except Exception:
            flash('Faça login como administrador.', 'warning')
            return redirect(url_for('web.login_page'))
    
    # Garantir que o nome da função seja único (redundante, mas seguro)
    decorated_function.__name__ = f.__name__
    return decorated_function