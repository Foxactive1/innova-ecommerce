# app/api/pedidos.py
from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.api.helpers import api_response
from app.services.pedido_service import PedidoService

pedidos_bp = Blueprint('pedidos', __name__)

@pedidos_bp.route('/', methods=['GET'])
@jwt_required()
def listar_pedidos():
    user_id = get_jwt_identity()
    pagina = request.args.get('pagina', 1, type=int)
    por_pagina = request.args.get('por_pagina', 10, type=int)

    paginacao = PedidoService.listar_pedidos_usuario(user_id, pagina, por_pagina)
    pedidos_dict = [p.to_dict(include_items=False) for p in paginacao.items]

    return api_response(True, "Pedidos carregados", {
        'pedidos': pedidos_dict,
        'total': paginacao.total,
        'pagina': paginacao.page,
        'paginas': paginacao.pages
    })

@pedidos_bp.route('/', methods=['POST'])
@jwt_required()
def criar_pedido():
    user_id = get_jwt_identity()
    data = request.get_json()
    endereco_entrega = data.get('endereco_entrega')
    metodo_pagamento = data.get('metodo_pagamento')
    cupom_codigo = data.get('cupom')

    if not endereco_entrega or not metodo_pagamento:
        return api_response(False, "Endereço de entrega e método de pagamento são obrigatórios", status_code=400)

    pedido, error = PedidoService.criar_pedido(user_id, endereco_entrega, metodo_pagamento, cupom_codigo)
    if error:
        return api_response(False, error, status_code=400)

    return api_response(True, "Pedido criado com sucesso", pedido.to_dict(), status_code=201)

@pedidos_bp.route('/<int:pedido_id>', methods=['GET'])
@jwt_required()
def obter_pedido(pedido_id):
    user_id = get_jwt_identity()
    pedido = PedidoService.obter_pedido(pedido_id, usuario_id=user_id)
    if not pedido:
        return api_response(False, "Pedido não encontrado", status_code=404)
    return api_response(True, "Pedido carregado", pedido.to_dict(include_items=True))

@pedidos_bp.route('/por-transacao/<transacao_id>', methods=['GET'])
def obter_pedido_por_transacao(transacao_id):
    pedido = PedidoService.obter_por_transacao(transacao_id)
    if not pedido:
        return api_response(False, "Pedido não encontrado", status_code=404)
    return api_response(True, "Pedido carregado", pedido.to_dict(include_items=True))

@pedidos_bp.route('/<int:pedido_id>/cancelar', methods=['POST'])
@jwt_required()
def cancelar_pedido(pedido_id):
    user_id = get_jwt_identity()
    success, message = PedidoService.cancelar_pedido(pedido_id, usuario_id=user_id)
    if success:
        return api_response(True, message)
    return api_response(False, message, status_code=400)