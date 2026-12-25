# app/api/admin.py
"""Endpoints REST administrativos."""
from decimal import Decimal, InvalidOperation
from functools import wraps

from flask import Blueprint, current_app, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.api.helpers import api_response
from app.extensions import db
from app.models.pedido import Pedido
from app.models.usuario import Usuario
from app.services.admin_service import AdminService
from app.services.asaas_service import (
    AsaasError, AsaasInconclusiveError, AsaasService,
)
from app.services.pedido_service import PedidoService
from app.services.produto_service import ProdutoService

admin_api_bp = Blueprint("admin_api", __name__)


def admin_required():
    """Exige JWT válido e usuário com privilégio administrativo."""
    def decorator(view):
        @wraps(view)
        @jwt_required()
        def wrapped(*args, **kwargs):
            user_id = get_jwt_identity()
            usuario = Usuario.query.get(user_id)
            if not usuario or not usuario.ativo or not usuario.admin:
                return api_response(False, "Acesso negado. Apenas administradores.", status_code=403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


@admin_api_bp.route("/dashboard/stats", methods=["GET"])
@admin_required()
def dashboard_stats():
    return api_response(True, "Estatísticas carregadas", AdminService.get_dashboard_stats())


@admin_api_bp.route("/pedidos", methods=["GET"])
@admin_required()
def listar_pedidos_admin():
    pagina = max(request.args.get("pagina", 1, type=int), 1)
    por_pagina = min(max(request.args.get("por_pagina", 20, type=int), 1), 100)
    status = request.args.get("status")
    query = Pedido.query
    if status:
        query = query.filter_by(status=status)
    paginacao = query.order_by(Pedido.data_criacao.desc()).paginate(
        page=pagina, per_page=por_pagina, error_out=False
    )
    return api_response(True, "Pedidos carregados", {
        "pedidos": [pedido.to_dict(include_items=False) for pedido in paginacao.items],
        "total": paginacao.total, "pagina": paginacao.page, "paginas": paginacao.pages,
    })


@admin_api_bp.route("/pedidos/<int:pedido_id>/status", methods=["PUT"])
@admin_required()
def atualizar_status_pedido(pedido_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return api_response(False, "Envie os dados em JSON.", status_code=400)
    novo_status = data.get("status")
    observacao = data.get("observacao")
    allowed_statuses = {"pendente", "confirmado", "processando", "enviado", "entregue"}
    if novo_status not in allowed_statuses:
        return api_response(False, "Status de pedido inválido.", status_code=400)
    pedido, error = PedidoService.atualizar_status(
        pedido_id, novo_status,
        observacao if isinstance(observacao, str) else None,
        get_jwt_identity(),
    )
    if error:
        return api_response(False, error, status_code=404)
    return api_response(True, "Status atualizado", pedido.to_dict())


@admin_api_bp.route("/pedidos/<int:pedido_id>/estorno", methods=["POST"])
@admin_required()
def solicitar_estorno_pedido(pedido_id):
    """Solicita estorno Asaas; o Webhook confirma a conclusão financeira."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return api_response(False, "Envie os dados do estorno em JSON.", status_code=400)

    pedido = Pedido.query.filter_by(id=pedido_id).with_for_update().first()
    if not pedido:
        return api_response(False, "Pedido não encontrado.", status_code=404)
    if not pedido.transacao_id or pedido.metodo_pagamento != "asaas":
        db.session.rollback()
        return api_response(False, "Pedido sem cobrança Asaas vinculada.", status_code=400)
    if pedido.status_pagamento not in {"pago", "confirmado", "estorno_parcial"}:
        db.session.rollback()
        return api_response(False, "Somente pagamentos confirmados podem ser estornados.", status_code=409)

    descricao = data.get("descricao")
    if not isinstance(descricao, str) or len(descricao.strip()) < 3:
        db.session.rollback()
        return api_response(False, "Informe o motivo do estorno.", status_code=400)

    saldo = Decimal(str(pedido.total)) - Decimal(str(pedido.valor_estornado or 0))
    if saldo <= 0:
        db.session.rollback()
        return api_response(False, "Este pedido já foi estornado integralmente.", status_code=409)

    valor = data.get("valor")
    if valor is not None:
        try:
            valor = Decimal(str(valor)).quantize(Decimal("0.01"))
        except (InvalidOperation, ValueError):
            db.session.rollback()
            return api_response(False, "Valor de estorno inválido.", status_code=400)
        if valor <= 0 or valor > saldo:
            db.session.rollback()
            return api_response(
                False,
                f"O valor deve ser positivo e não pode exceder o saldo "
                f"estornável de R$ {saldo:.2f}.",
                status_code=400,
            )
    valor_efetivo = valor if valor is not None else saldo

    try:
        resultado = AsaasService.solicitar_estorno(
            pedido.transacao_id,
            # None = integral no Asaas; parcial restante vai explícito.
            value=valor if valor is not None or saldo < pedido.total else None,
            description=descricao.strip(),
        )
        pedido.valor_estornado = (
            Decimal(str(pedido.valor_estornado or 0)) + valor_efetivo
        )
        pedido.status_pagamento = "estorno_solicitado"
        db.session.commit()
    except AsaasInconclusiveError:
        db.session.rollback()
        return api_response(
            False,
            "O gateway não confirmou o estorno; ele pode ter sido "
            "processado. Confira no Asaas antes de repetir.",
            {"retryable": False},
            status_code=502,
        )
    except AsaasError as exc:
        db.session.rollback()
        return api_response(False, str(exc), status_code=502)
    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Falha ao registrar solicitação de estorno do pedido %s.", pedido.id
        )
        return api_response(False, "Não foi possível registrar o estorno.", status_code=500)

    return api_response(True, "Solicitação de estorno enviada. A confirmação será recebida pelo Webhook.", {
        "pedido_id": pedido.id,
        "status_pagamento": pedido.status_pagamento,
        "asaas": {"id": resultado.get("id"), "status": resultado.get("status")},
    }, status_code=202)


@admin_api_bp.route("/produtos/estoque-baixo", methods=["GET"])
@admin_required()
def produtos_estoque_baixo():
    limite = min(max(request.args.get("limite", 50, type=int), 1), 200)
    produtos = ProdutoService.produtos_estoque_baixo(limite)
    return api_response(True, "Produtos com estoque baixo", [produto.to_dict() for produto in produtos])
