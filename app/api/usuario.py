# app/api/usuario.py
from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.api.helpers import api_response
from app.services.usuario_service import UsuarioService

usuario_bp = Blueprint('usuario', __name__)

@usuario_bp.route('/perfil', methods=['GET'])
@jwt_required()
def obter_perfil():
    user_id = get_jwt_identity()
    usuario = UsuarioService.obter_por_id(user_id)
    if not usuario:
        return api_response(False, "Usuário não encontrado", status_code=404)
    return api_response(True, "Perfil carregado", usuario.to_dict(include_sensitive=True))

@usuario_bp.route('/perfil', methods=['PUT'])
@jwt_required()
def atualizar_perfil():
    user_id = get_jwt_identity()
    data = request.get_json(silent=True) or {}
    usuario, error = UsuarioService.atualizar_perfil(user_id, data)
    if error:
        return api_response(False, error, status_code=400)
    return api_response(True, "Perfil atualizado", usuario.to_dict(include_sensitive=True))

@usuario_bp.route('/alterar-senha', methods=['POST'])
@jwt_required()
def alterar_senha():
    user_id = get_jwt_identity()
    data = request.get_json()
    senha_atual = data.get('senha_atual')
    nova_senha = data.get('nova_senha')

    if not senha_atual or not nova_senha:
        return api_response(False, "Senha atual e nova são obrigatórias", status_code=400)

    success, message = UsuarioService.alterar_senha(user_id, senha_atual, nova_senha)
    if success:
        return api_response(True, message)
    return api_response(False, message, status_code=400)

@usuario_bp.route('/enderecos', methods=['GET'])
@jwt_required()
def listar_enderecos():
    user_id = get_jwt_identity()
    enderecos = UsuarioService.listar_enderecos(user_id)
    return api_response(True, "Endereços carregados", [e.to_dict() for e in enderecos])

@usuario_bp.route('/enderecos', methods=['POST'])
@jwt_required()
def adicionar_endereco():
    user_id = get_jwt_identity()
    data = request.get_json()
    endereco, error = UsuarioService.adicionar_endereco(user_id, data)
    if error:
        return api_response(False, error, status_code=400)
    return api_response(True, "Endereço adicionado", endereco.to_dict(), status_code=201)

@usuario_bp.route('/enderecos/<int:endereco_id>', methods=['PUT'])
@jwt_required()
def atualizar_endereco(endereco_id):
    user_id = get_jwt_identity()
    data = request.get_json()
    endereco, error = UsuarioService.atualizar_endereco(user_id, endereco_id, data)
    if error:
        return api_response(False, error, status_code=400)
    return api_response(True, "Endereço atualizado", endereco.to_dict())

@usuario_bp.route('/enderecos/<int:endereco_id>', methods=['DELETE'])
@jwt_required()
def excluir_endereco(endereco_id):
    user_id = get_jwt_identity()
    success, message = UsuarioService.excluir_endereco(user_id, endereco_id)
    if success:
        return api_response(True, message)
    return api_response(False, message, status_code=404)