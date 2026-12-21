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
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return api_response(False, "Envie os dados do pedido em JSON.", status_code=400)

    endereco_entrega = data.get("endereco_entrega")
    metodo_pagamento = data.get("metodo_pagamento")
    cupom_codigo = data.get("cupom")

    if not isinstance(endereco_entrega, dict) or not endereco_entrega.get("cep"):
        return api_response(False, "Endereço de entrega válido é obrigatório.", status_code=400)
    if not isinstance(metodo_pagamento, str) or not metodo_pagamento.strip():
        return api_response(False, "Método de pagamento é obrigatório.", status_code=400)

    pedido, error = PedidoService.criar_pedido(
        get_jwt_identity(),
        endereco_entrega,
        metodo_pagamento.strip(),
        cupom_codigo if isinstance(cupom_codigo, str) else None,
    )
    if error:
        return api_response(False, error, status_code=400)
    return api_response(True, "Pedido criado com sucesso", pedido.to_dict(), status_code=201)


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
