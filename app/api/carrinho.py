# app/api/carrinho.py
from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.api.helpers import api_response
from app.services.carrinho_service import CarrinhoService

carrinho_bp = Blueprint('carrinho', __name__)

@carrinho_bp.route('/completo', methods=['GET'])
@jwt_required()
def obter_carrinho_completo():
    """Retorna o carrinho com detalhes completos dos produtos."""
    user_id = get_jwt_identity()
    carrinho = CarrinhoService.obter_carrinho(user_id)
    itens_dict = [item.to_dict() for item in carrinho['itens']]
    return api_response(True, "Carrinho completo carregado", {
        'itens': itens_dict,
        'total_itens': carrinho['total_itens'],
        'subtotal': carrinho['subtotal']
    })

@carrinho_bp.route('/', methods=['GET'])
@jwt_required()
def obter_carrinho():
    user_id = get_jwt_identity()
    carrinho = CarrinhoService.obter_carrinho(user_id)
    itens_dict = [item.to_dict() for item in carrinho['itens']]
    return api_response(True, "Carrinho carregado", {
        'itens': itens_dict,
        'total_itens': carrinho['total_itens'],
        'subtotal': carrinho['subtotal']
    })

@carrinho_bp.route('/', methods=['POST'])
@jwt_required()
def adicionar_item():
    user_id = get_jwt_identity()
    data = request.get_json()
    produto_id = data.get('produto_id')
    quantidade = data.get('quantidade', 1)

    if not produto_id:
        return api_response(False, "ID do produto é obrigatório", status_code=400)

    item, error = CarrinhoService.adicionar_item(user_id, produto_id, quantidade)
    if error:
        return api_response(False, error, status_code=400)
    return api_response(True, "Item adicionado ao carrinho", item.to_dict())

@carrinho_bp.route('/<int:item_id>', methods=['PUT'])
@jwt_required()
def atualizar_quantidade(item_id):
    user_id = get_jwt_identity()
    data = request.get_json()
    quantidade = data.get('quantidade')

    if quantidade is None:
        return api_response(False, "Quantidade é obrigatória", status_code=400)

    item, error = CarrinhoService.atualizar_quantidade(user_id, item_id, quantidade)
    if error:
        return api_response(False, error, status_code=400)
    return api_response(True, "Quantidade atualizada", item.to_dict())

@carrinho_bp.route('/<int:item_id>', methods=['DELETE'])
@jwt_required()
def remover_item(item_id):
    user_id = get_jwt_identity()
    success, message = CarrinhoService.remover_item(user_id, item_id)
    if success:
        return api_response(True, message)
    return api_response(False, message, status_code=404)

@carrinho_bp.route('/limpar', methods=['DELETE'])
@jwt_required()
def limpar_carrinho():
    user_id = get_jwt_identity()
    success, message = CarrinhoService.limpar_carrinho(user_id)
    return api_response(success, message)