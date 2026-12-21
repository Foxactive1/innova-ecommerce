# app/api/pedidos.py
from flask import Blueprint, current_app, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.api.helpers import api_response
from app.extensions import db
from app.models.usuario import Usuario
from app.services.asaas_service import AsaasError, AsaasService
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
    # Mantido desabilitado: a rota antiga não garantia pagamento.
    return api_response(
        False,
        "Utilize o endpoint /checkout para iniciar um pagamento seguro.",
        status_code=503,
    )


@pedidos_bp.route("/checkout", methods=["POST"])
@jwt_required()
def iniciar_checkout():
    """Cria o pedido e uma cobrança Asaas com página de pagamento hospedada."""
    if not current_app.config.get("ASAAS_ENABLED", False):
        return api_response(False, "Pagamento online temporariamente indisponível.", status_code=503)

    payload = request.get_json(silent=True) or {}
    endereco = payload.get("endereco_entrega")
    if not isinstance(endereco, dict) or not endereco.get("cep"):
        return api_response(False, "Informe um endereço de entrega válido.", status_code=400)

    try:
        usuario_id = int(get_jwt_identity())
    except (TypeError, ValueError):
        return api_response(False, "Sessão inválida. Faça login novamente.", status_code=401)

    usuario = db.session.get(Usuario, usuario_id)
    if not usuario or not usuario.ativo:
        return api_response(False, "Usuário não encontrado ou inativo.", status_code=403)

    pedido, erro = PedidoService.criar_pedido(
        usuario_id=usuario.id,
        endereco_entrega=endereco,
        metodo_pagamento="asaas",
        cupom_codigo=payload.get("cupom_codigo"),
    )
    if erro:
        return api_response(False, erro, status_code=400)

    try:
        cobranca = AsaasService.criar_cobranca_hospedada(\n            pedido, usuario, cpf_cnpj=payload.get("cpf_cnpj")\n        )
        pedido.transacao_id = cobranca["payment_id"]
        db.session.commit()
    except AsaasError as exc:
        db.session.rollback()
        # O pedido já foi persistido pelo serviço de domínio. Compensar estoque
        # e cancelar o pedido se o gateway não conseguiu criar a cobrança.
        try:
            PedidoService.cancelar_pedido(pedido.id, usuario.id)
        except Exception:
            current_app.logger.exception(
                "Falha ao compensar pedido %s após erro no Asaas.", pedido.id
            )
        return api_response(False, str(exc), status_code=502)
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Falha ao vincular cobrança Asaas ao pedido %s.", pedido.id)
        return api_response(False, "Não foi possível concluir a solicitação de pagamento.", status_code=500)

    return api_response(True, "Pedido criado. Conclua o pagamento na página segura do Asaas.", {
        "pedido": pedido.to_dict(include_items=False),
        "checkout_url": cobranca["invoice_url"],
        "payment_id": cobranca["payment_id"],
    }, status_code=201)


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
