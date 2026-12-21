# app/api/auth.py
from flask import Blueprint, request
from flask_jwt_extended import get_jwt, get_jwt_identity, jwt_required

from app.api.helpers import api_response
from app.extensions import limiter
from app.services.auth_service import AuthService
from app.utils.validators import validate_email, validate_password_strength

auth_bp = Blueprint("auth", __name__)


def _json_payload():
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else None


@auth_bp.route("/login", methods=["POST"])
@limiter.limit("5 per minute")
def login():
    data = _json_payload()
    if data is None:
        return api_response(False, "Requisição inválida. Envie JSON.", status_code=400)

    email = data.get("email")
    senha = data.get("senha")
    if not isinstance(email, str) or not isinstance(senha, str):
        return api_response(False, "Email e senha são obrigatórios.", status_code=400)

    email = email.strip().lower()
    if not email or not senha:
        return api_response(False, "Email e senha são obrigatórios.", status_code=400)

    result, error = AuthService.login(email, senha)
    if error:
        return api_response(False, error, status_code=401)
    return api_response(True, "Login realizado com sucesso", result)


@auth_bp.route("/registro", methods=["POST"])
@limiter.limit("3 per hour")
def registro():
    data = _json_payload()
    if data is None:
        return api_response(False, "Requisição inválida. Envie JSON.", status_code=400)

    nome = data.get("nome")
    email = data.get("email")
    senha = data.get("senha")
    if not all(isinstance(value, str) for value in (nome, email, senha)):
        return api_response(False, "Nome, email e senha são obrigatórios.", status_code=400)

    nome = nome.strip()
    email = email.strip().lower()
    if len(nome) < 2:
        return api_response(False, "Nome deve ter pelo menos 2 caracteres.", status_code=400)
    if not validate_email(email):
        return api_response(False, "Email inválido.", status_code=400)
    is_valid, message = validate_password_strength(senha)
    if not is_valid:
        return api_response(False, message, status_code=400)

    usuario, error = AuthService.registrar(nome, email, senha)
    if error:
        return api_response(False, error, status_code=400)
    return api_response(True, "Usuário registrado com sucesso", usuario.to_dict(), status_code=201)


@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    result, error = AuthService.refresh_token(get_jwt_identity())
    if error:
        return api_response(False, error, status_code=401)
    return api_response(True, "Token renovado", result)


@auth_bp.route("/logout", methods=["POST"])
@jwt_required()
def logout():
    sucesso, mensagem = AuthService.logout(get_jwt()["jti"], get_jwt_identity())
    return api_response(sucesso, mensagem)


@auth_bp.route("/verificar-email/<token>", methods=["GET"])
def verificar_email(token):
    # Não aceitar um access/refresh token como token de verificação.
    # A emissão/validação de token com finalidade própria ainda não foi implementada.
    return api_response(
        False,
        "Verificação de e-mail ainda não está configurada.",
        status_code=503,
    )
