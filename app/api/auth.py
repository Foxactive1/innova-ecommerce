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
    telefone = data.get("telefone")
    cpf_cnpj = data.get("cpf_cnpj") or data.get("cpf") or data.get("documento")
    if not all(isinstance(value, str) for value in (nome, email, senha)):
        return api_response(False, "Nome, email e senha são obrigatórios.", status_code=400)
    if not isinstance(telefone, str) or not telefone.strip():
        return api_response(False, "Informe um telefone/WhatsApp válido com DDD.", status_code=400)
    if not isinstance(cpf_cnpj, str) or not cpf_cnpj.strip():
        return api_response(False, "Informe um CPF ou CNPJ válido.", status_code=400)

    nome = nome.strip()
    email = email.strip().lower()
    if len(nome) < 2:
        return api_response(False, "Nome deve ter pelo menos 2 caracteres.", status_code=400)
    if not validate_email(email):
        return api_response(False, "Email inválido.", status_code=400)
    is_valid, message = validate_password_strength(senha)
    if not is_valid:
        return api_response(False, message, status_code=400)

    usuario, error, email_enviado = AuthService.registrar(
        nome, email, senha, telefone=telefone, cpf_cnpj=cpf_cnpj
    )
    if error:
        return api_response(False, error, status_code=400)
    data = usuario.to_dict()
    data["email_verificacao_enviado"] = email_enviado
    message = (
        "Usuário registrado com sucesso. Enviamos um link de verificação "
        "para o seu e-mail."
        if email_enviado
        else "Usuário registrado com sucesso."
    )
    return api_response(True, message, data, status_code=201)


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
    # Token assinado de finalidade própria: access/refresh JWT não é aceito.
    sucesso, mensagem = AuthService.verificar_email(token)
    return api_response(sucesso, mensagem, status_code=200 if sucesso else 400)


def _email_do_payload():
    data = _json_payload()
    if data is None:
        return None
    email = data.get("email")
    if not isinstance(email, str):
        return None
    email = email.strip().lower()
    return email if validate_email(email) else None


# Respostas genéricas idênticas exista ou não a conta (anti-enumeração).
_MENSAGEM_REENVIO = (
    "Se houver uma conta aguardando verificação para este e-mail, "
    "enviamos um novo link de verificação."
)
_MENSAGEM_RECUPERACAO = (
    "Se houver uma conta para este e-mail, enviamos um link para "
    "redefinir a senha."
)


@auth_bp.route("/reenviar-verificacao", methods=["POST"])
@limiter.limit("3 per hour")
def reenviar_verificacao():
    email = _email_do_payload()
    if email is None:
        return api_response(False, "Informe um e-mail válido.", status_code=400)
    AuthService.solicitar_reenvio_verificacao(email)
    return api_response(True, _MENSAGEM_REENVIO)


@auth_bp.route("/recuperar-senha", methods=["POST"])
@limiter.limit("3 per hour")
def recuperar_senha():
    email = _email_do_payload()
    if email is None:
        return api_response(False, "Informe um e-mail válido.", status_code=400)
    AuthService.solicitar_recuperacao_senha(email)
    return api_response(True, _MENSAGEM_RECUPERACAO)


@auth_bp.route("/redefinir-senha", methods=["POST"])
@limiter.limit("5 per hour")
def redefinir_senha():
    data = _json_payload()
    if data is None:
        return api_response(False, "Requisição inválida. Envie JSON.", status_code=400)
    token = data.get("token")
    senha = data.get("senha")
    if not isinstance(token, str) or not isinstance(senha, str):
        return api_response(False, "Token e nova senha são obrigatórios.", status_code=400)
    is_valid, message = validate_password_strength(senha)
    if not is_valid:
        return api_response(False, message, status_code=400)
    sucesso, mensagem = AuthService.redefinir_senha(token, senha)
    return api_response(sucesso, mensagem, status_code=200 if sucesso else 400)
