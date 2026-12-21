# app/api/carrinho.py
from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.api.helpers import api_response
from app.services.carrinho_service import CarrinhoService

carrinho_bp = Blueprint("carrinho", __name__)


@carrinho_bp.route("/completo", methods=["GET"])
@jwt_required()
def obter_carrinho_completo():
    return _obter_carrinho()


@carrinho_bp.route("/", methods=["GET"])
@jwt_required()
def obter_carrinho():
    return _obter_carrinho()


def _obter_carrinho():
    carrinho = CarrinhoService.obter_carrinho(get_jwt_identity())
    return api_response(True, "Carrinho carregado", {
        "itens": [item.to_dict() for item in carrinho["itens"]],
        "total_itens": carrinho["total_itens"],
        "subtotal": carrinho["subtotal"],
    })


@carrinho_bp.route("/", methods=["POST"])
@jwt_required()
def adicionar_item():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return api_response(False, "Envie os dados do item em JSON.", status_code=400)

    produto_id = data.get("produto_id")
    quantidade = data.get("quantidade", 1)
    if not isinstance(produto_id, int) or produto_id <= 0:
        return api_response(False, "ID de produto inválido.", status_code=400)
    if not isinstance(quantidade, int) or quantidade < 1 or quantidade > 99:
        return api_response(False, "Quantidade deve estar entre 1 e 99.", status_code=400)

    item, error = CarrinhoService.adicionar_item(
        get_jwt_identity(), produto_id, quantidade
    )
    if error:
        return api_response(False, error, status_code=400)
    return api_response(True, "Item adicionado ao carrinho", item.to_dict(), status_code=201)


@carrinho_bp.route("/<int:item_id>", methods=["PUT"])
@jwt_required()
def atualizar_quantidade(item_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return api_response(False, "Envie os dados em JSON.", status_code=400)

    quantidade = data.get("quantidade")
    if not isinstance(quantidade, int) or quantidade < 1 or quantidade > 99:
        return api_response(False, "Quantidade deve estar entre 1 e 99.", status_code=400)

    item, error = CarrinhoService.atualizar_quantidade(
        get_jwt_identity(), item_id, quantidade
    )
    if error:
        return api_response(False, error, status_code=400)
    return api_response(True, "Quantidade atualizada", item.to_dict())


@carrinho_bp.route("/<int:item_id>", methods=["DELETE"])
@jwt_required()
def remover_item(item_id):
    sucesso, mensagem = CarrinhoService.remover_item(get_jwt_identity(), item_id)
    if sucesso:
        return api_response(True, mensagem)
    return api_response(False, mensagem, status_code=404)


@carrinho_bp.route("/limpar", methods=["DELETE"])
@jwt_required()
def limpar_carrinho():
    sucesso, mensagem = CarrinhoService.limpar_carrinho(get_jwt_identity())
    return api_response(sucesso, mensagem)
