# app/api/admin.py
from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.api.helpers import api_response
from app.services.admin_service import AdminService
from app.services.pedido_service import PedidoService
from app.services.produto_service import ProdutoService
from app.models.usuario import Usuario
from app.extensions import db

admin_bp = Blueprint('admin', __name__)

def admin_required():
    """Decorator para verificar se usuário é admin."""
    def wrapper(f):
        @jwt_required()
        def decorated(*args, **kwargs):
            user_id = get_jwt_identity()
            usuario = Usuario.query.get(user_id)
            if not usuario or not usuario.admin:
                return api_response(False, "Acesso negado. Apenas administradores.", status_code=403)
            return f(*args, **kwargs)
        return decorated
    return wrapper

@admin_bp.route('/dashboard/stats', methods=['GET'])
@admin_required()
def dashboard_stats():
    stats = AdminService.get_dashboard_stats()
    return api_response(True, "Estatísticas carregadas", stats)

@admin_bp.route('/pedidos', methods=['GET'])
@admin_required()
def listar_pedidos_admin():
    pagina = request.args.get('pagina', 1, type=int)
    por_pagina = request.args.get('por_pagina', 20, type=int)
    status = request.args.get('status')

    from app.models.pedido import Pedido
    query = Pedido.query
    if status:
        query = query.filter_by(status=status)
    paginacao = query.order_by(Pedido.data_criacao.desc()).paginate(page=pagina, per_page=por_pagina, error_out=False)

    return api_response(True, "Pedidos carregados", {
        'pedidos': [p.to_dict(include_items=False) for p in paginacao.items],
        'total': paginacao.total,
        'pagina': paginacao.page,
        'paginas': paginacao.pages
    })

@admin_bp.route('/pedidos/<int:pedido_id>/status', methods=['PUT'])
@admin_required()
def atualizar_status_pedido(pedido_id):
    user_id = get_jwt_identity()
    data = request.get_json()
    novo_status = data.get('status')
    observacao = data.get('observacao')

    if not novo_status:
        return api_response(False, "Status é obrigatório", status_code=400)

    pedido, error = PedidoService.atualizar_status(pedido_id, novo_status, observacao, user_id)
    if error:
        return api_response(False, error, status_code=400)
    return api_response(True, "Status atualizado", pedido.to_dict())

@admin_bp.route('/produtos/estoque-baixo', methods=['GET'])
@admin_required()
def produtos_estoque_baixo():
    limite = request.args.get('limite', 50, type=int)
    produtos = ProdutoService.produtos_estoque_baixo(limite)
    return api_response(True, "Produtos com estoque baixo", [p.to_dict() for p in produtos])