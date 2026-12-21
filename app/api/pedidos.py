# app/api/pedidos.py
from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.api.helpers import api_response
from app.services.pedido_service import PedidoService

pedidos_bp = Blueprint("pedidos", __name__)


@pedidos_bp.route("/", methods=["GET"])
@jwt_required()
def listar_pedidos():
    user_id = get_jwt_identity()
    pagina = max(request.args.get("pagina", 1, type=int), 1)
    por_pagina = min(max(request.args.get("por_pagina", 10, type=int), 1), 100)

    paginacao = PedidoService.listar_pedidos_usuario(user_id, pagina, por_pagina)
    return api_response(True, "Pedidos carregados", {
        "pedidos": [pedido.to_dict(include_items=False) for pedido in paginacao.items],
        "total": paginacao.total,
        "pagina": paginacao.page,
        "paginas": paginacao.pages,
    })


@pedidos_bp.route("/", methods=["POST"])
@jwt_required()
def criar_pedido():
    # O serviço ainda não possui confirmação de pagamento/webhook integrado.
    # Não criar pedidos, baixar estoque ou limpar o carrinho antes da ativação.
    return api_response(
        False,
        "Finalização temporariamente desabilitada até a integração e validação do pagamento.",
        status_code=503,
    )


@pedidos_bp.route("/<int:pedido_id>", methods=["GET"])
@jwt_required()
def obter_pedido(pedido_id):
    pedido = PedidoService.obter_pedido(pedido_id, usuario_id=get_jwt_identity())
    if not pedido:
        return api_response(False, "Pedido não encontrado", status_code=404)
    return api_response(True, "Pedido carregado", pedido.to_dict(include_items=True))


@pedidos_bp.route("/por-transacao/<transacao_id>", methods=["GET"])
@jwt_required()
def obter_pedido_por_transacao(transacao_id):
    pedido = PedidoService.obter_por_transacao(transacao_id, get_jwt_identity())
    if not pedido:
        return api_response(False, "Pedido não encontrado", status_code=404)
    return api_response(True, "Pedido carregado", pedido.to_dict(include_items=True))


@pedidos_bp.route("/<int:pedido_id>/cancelar", methods=["POST"])
@jwt_required()
def cancelar_pedido(pedido_id):
    sucesso, mensagem = PedidoService.cancelar_pedido(
        pedido_id,
        usuario_id=get_jwt_identity(),
    )
    if sucesso:
        return api_response(True, mensagem)
    status_code = 404 if mensagem == "Pedido não encontrado" else 400
    return api_response(False, mensagem, status_code=status_code)
