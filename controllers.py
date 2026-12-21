# controllers.py
# =============================================================
# InNovaEcom - Controllers (JWT ONLY)
# Padrão: InNovaIdeia Mode | Clean Architecture
# =============================================================

from flask import Blueprint, request, jsonify,current_app
from flask_jwt_extended import jwt_required, get_jwt_identity

from database import db
from models import Usuario, Produto, Categoria, Cupom, Pedido, CarrinhoItem
from auth import criar_resposta

# =============================================================
# AUTH CONTROLLER (somente endpoints públicos auxiliares)
# Login e registro OFICIAL ficam no auth.py
# =============================================================

auth_blueprint = Blueprint('auth', __name__)

@auth_blueprint.route('/status', methods=['GET'])
def auth_status():
    """Endpoint simples para debug de auth"""
    return criar_resposta(True, "Auth service ativo")


# =============================================================
# PRODUTOS CONTROLLER
# =============================================================

produtos_blueprint = Blueprint('produtos', __name__)

@produtos_blueprint.route('/', methods=['GET'])
def listar_produtos():
    produtos = Produto.query.filter_by(ativo=True).all()

    return criar_resposta(
        True,
        "Produtos listados",
        {
            'produtos': [
                {
                    'id': p.id,
                    'nome': p.nome,
                    'descricao_curta': p.descricao_curta,
                    'preco': float(p.preco),
                    'estoque': p.estoque,
                    'sku': p.sku,
                    'imagem_url': p.imagem_url
                } for p in produtos
            ]
        }
    )


@produtos_blueprint.route('/<int:produto_id>', methods=['GET'])
def obter_produto(produto_id):
    produto = Produto.query.get(produto_id)

    if not produto or not produto.ativo:
        return criar_resposta(False, "Produto não encontrado", status_code=404)

    return criar_resposta(
        True,
        "Produto encontrado",
        {
            'id': produto.id,
            'nome': produto.nome,
            'descricao': produto.descricao,
            'descricao_curta': produto.descricao_curta,
            'preco': float(produto.preco),
            'estoque': produto.estoque,
            'sku': produto.sku,
            'categoria_id': produto.categoria_id,
            'imagem_url': produto.imagem_url
        }
    )


# =============================================================
# CATEGORIAS CONTROLLER
# =============================================================

categorias_blueprint = Blueprint('categorias', __name__)

@categorias_blueprint.route('/', methods=['GET'])
def listar_categorias():
    categorias = Categoria.query.order_by(Categoria.nome).all()

    return criar_resposta(
        True,
        "Categorias listadas",
        {
            'categorias': [
                {
                    'id': c.id,
                    'nome': c.nome,
                    'descricao': c.descricao
                } for c in categorias
            ]
        }
    )


# =============================================================
# CUPONS CONTROLLER
# =============================================================

cupons_blueprint = Blueprint('cupons', __name__)

@cupons_blueprint.route('/validar/<codigo>', methods=['GET'])
def validar_cupom(codigo):
    cupom = Cupom.query.filter_by(codigo=codigo, ativo=True).first()

    if not cupom:
        return criar_resposta(False, "Cupom inválido ou expirado", status_code=404)

    return criar_resposta(
        True,
        "Cupom válido",
        {
            'codigo': cupom.codigo,
            'descricao': cupom.descricao,
            'tipo': cupom.tipo,
            'valor': float(cupom.valor),
            'valor_minimo': float(cupom.valor_minimo or 0)
        }
    )


# =============================================================
# USUÁRIO CONTROLLER (JWT PROTEGIDO)
# =============================================================

usuario_blueprint = Blueprint('usuario', __name__)

@usuario_blueprint.route('/perfil', methods=['GET'])
@jwt_required()
def obter_perfil():
    user_id = get_jwt_identity()
    usuario = Usuario.query.get(user_id)

    if not usuario:
        return criar_resposta(False, "Usuário não encontrado", status_code=404)

    return criar_resposta(
        True,
        "Perfil carregado",
        {
            'id': usuario.id,
            'nome': usuario.nome,
            'email': usuario.email,
            'admin': usuario.admin
        }
    )


# =============================================================
# CARRINHO CONTROLLER (JWT PROTEGIDO)
# =============================================================

carrinho_blueprint = Blueprint('carrinho', __name__)

@carrinho_blueprint.route('/', methods=['GET'])
@jwt_required()
def obter_carrinho():
    user_id = get_jwt_identity()

    itens = CarrinhoItem.query.filter_by(usuario_id=user_id).all()

    carrinho = []
    total = 0
    total_itens = 0

    for item in itens:
        produto = item.produto
        subtotal = (produto.preco * item.quantidade) if produto else 0
        total += subtotal
        total_itens += item.quantidade

        carrinho.append({
            'id': item.id,
            'produto_id': item.produto_id,
            'nome': produto.nome if produto else 'Produto não encontrado',
            'preco': float(produto.preco) if produto else 0,
            'quantidade': item.quantidade,
            'subtotal': float(subtotal)
        })

    return criar_resposta(
        True,
        'Carrinho carregado',
        {
            'carrinho': carrinho,
            'total_itens': total_itens,
            'total_valor': float(total)
        }
    )


@carrinho_blueprint.route('/', methods=['POST'])
@jwt_required()
def adicionar_carrinho():
    user_id = get_jwt_identity()
    data = request.get_json() or {}

    produto_id = data.get('produto_id')
    quantidade = int(data.get('quantidade', 1))

    if not produto_id or quantidade < 1:
        return criar_resposta(False, 'Dados inválidos', status_code=400)

    produto = Produto.query.get(produto_id)
    if not produto or not produto.ativo:
        return criar_resposta(False, 'Produto não encontrado', status_code=404)

    item = CarrinhoItem.query.filter_by(
        usuario_id=user_id,
        produto_id=produto_id
    ).first()

    if item:
        item.quantidade += quantidade
        item.data_adicao = datetime.utcnow()
    else:
        item = CarrinhoItem(
            usuario_id=user_id,
            produto_id=produto_id,
            quantidade=quantidade
        )
        db.session.add(item)

    db.session.commit()

    return criar_resposta(True, 'Produto adicionado ao carrinho')


@carrinho_blueprint.route('/<int:item_id>', methods=['DELETE'])
@jwt_required()
def remover_item_carrinho(item_id):
    user_id = get_jwt_identity()

    item = CarrinhoItem.query.filter_by(
        id=item_id,
        usuario_id=user_id
    ).first()

    if not item:
        return criar_resposta(False, 'Item não encontrado', status_code=404)

    db.session.delete(item)
    db.session.commit()

    return criar_resposta(True, 'Item removido do carrinho')


# =============================================================
# PEDIDOS CONTROLLER (JWT PROTEGIDO)
# =============================================================

pedidos_blueprint = Blueprint('pedidos', __name__)

@pedidos_blueprint.route('/', methods=['GET'])
@jwt_required()
def listar_pedidos():
    user_id = get_jwt_identity()

    pedidos = Pedido.query.filter_by(usuario_id=user_id) \
        .order_by(Pedido.data_criacao.desc())\
        .limit(10)\
        .all()

    return criar_resposta(
        True,
        "Pedidos do usuário",
        {
            'pedidos': [
                {
                    'id': p.id,
                    'numero': f"PED-{p.id:06d}",
                    'data': p.data_criacao.strftime('%d/%m/%Y'),
                    'total': float(p.valor_total),
                    'status': p.status,
                    'itens': len(p.itens) if hasattr(p, 'itens') else 0,
                    'data_iso': p.data_criacao.isoformat()
                } for p in pedidos
            ]
        }
    )