# app/admin/decorators.py
"""Autorização das páginas administrativas por sessão HTTP segura."""

from functools import wraps

from flask import flash, redirect, session, url_for

from app.models.usuario import Usuario


def admin_required(view):
    """Exige uma sessão web válida pertencente a um administrador ativo."""
    @wraps(view)
    def decorated_function(*args, **kwargs):
        user_id = session.get("admin_user_id")
        if not user_id:
            flash("Entre com sua conta administrativa para continuar.", "warning")
            return redirect(url_for("admin.login"))

        usuario = Usuario.query.filter_by(
            id=user_id,
            ativo=True,
            admin=True,
        ).first()
        if usuario is None:
            session.clear()
            flash("Sua sessão administrativa expirou ou não possui permissão.", "warning")
            return redirect(url_for("admin.login"))

        return view(*args, **kwargs)

    return decorated_function
