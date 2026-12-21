# app/api/admin.py
"""Endpoints REST administrativos."""

from functools import wraps

from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.api.helpers import api_response
from app.extensions import db
from app.models.pedido import Pedido
from app.models.usuario import Usuario
from app.services.admin_service import AdminService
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
                return api_response(
                    False,
                    "Acesso negado. Apenas administradores.",
                    status_code=403,
                )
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
        "total": paginacao.total,
        "pagina": paginacao.page,
        "paginas": paginacao.pages,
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
        pedido_id,
        novo_status,
        observacao if isinstance(observacao, str) else None,
        get_jwt_identity(),
    )
    if error:
        return api_response(False, error, status_code=404)
    return api_response(True, "Status atualizado", pedido.to_dict())


@admin_api_bp.route("/produtos/estoque-baixo", methods=["GET"])
@admin_required()
def produtos_estoque_baixo():
    limite = min(max(request.args.get("limite", 50, type=int), 1), 200)
    produtos = ProdutoService.produtos_estoque_baixo(limite)
    return api_response(True, "Produtos com estoque baixo", [produto.to_dict() for produto in produtos])
