# app/api/auth.py
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity, get_jwt
from app.api.helpers import api_response
from app.services.auth_service import AuthService
from app.utils.validators import validate_email, validate_password_strength

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    if not data:
        return api_response(False, "Requisição inválida. Envie JSON.", status_code=400)
    
    email = data.get('email', '').strip().lower()
    senha = data.get('senha', '')

    if not email or not senha:
        return api_response(False, "Email e senha são obrigatórios", status_code=400)

    result, error = AuthService.login(email, senha)
    if error:
        return api_response(False, error, status_code=401)

    return api_response(True, "Login realizado com sucesso", result)

@auth_bp.route('/registro', methods=['POST'])
def registro():
    data = request.get_json()
    if not data:
        return api_response(False, "Requisição inválida. Envie JSON.", status_code=400)
    
    nome = data.get('nome', '').strip()
    email = data.get('email', '').strip().lower()
    senha = data.get('senha', '')

    # Validações básicas
    if not nome or len(nome) < 2:
        return api_response(False, "Nome deve ter pelo menos 2 caracteres", status_code=400)
    if not validate_email(email):
        return api_response(False, "Email inválido", status_code=400)
    is_valid, msg = validate_password_strength(senha)
    if not is_valid:
        return api_response(False, msg, status_code=400)

    usuario, error = AuthService.registrar(nome, email, senha)
    if error:
        return api_response(False, error, status_code=400)

    return api_response(True, "Usuário registrado com sucesso", usuario.to_dict(), status_code=201)

@auth_bp.route('/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh():
    identity = get_jwt_identity()
    result, error = AuthService.refresh_token(identity)
    if error:
        return api_response(False, error, status_code=401)
    return api_response(True, "Token renovado", result)

@auth_bp.route('/logout', methods=['POST'])
@jwt_required()
def logout():
    jti = get_jwt()['jti']
    identity = get_jwt_identity()
    success, message = AuthService.logout(jti, identity)
    return api_response(success, message)

@auth_bp.route('/verificar-email/<token>', methods=['GET'])
def verificar_email(token):
    success, message = AuthService.verificar_email(token)
    return api_response(success, message)