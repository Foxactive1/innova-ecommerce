# app/api/produtos.py
from flask import Blueprint, request
from app.api.helpers import api_response
from app.services.produto_service import ProdutoService

produtos_bp = Blueprint('produtos', __name__)

@produtos_bp.route('/', methods=['GET'])
def listar_produtos():
    # Parâmetros de query
    pagina = max(request.args.get('pagina', 1, type=int), 1)
    por_pagina = min(max(request.args.get('por_pagina', 20, type=int), 1), 100)
    categoria_id = request.args.get('categoria', type=int)
    destaque = request.args.get('destaque')
    termo = request.args.get('q', '').strip()

    if destaque is not None:
        destaque = destaque.lower() == 'true'

    if termo:
        result = ProdutoService.buscar(termo, pagina, por_pagina)
    else:
        result = ProdutoService.listar(ativos=True, categoria_id=categoria_id, destaque=destaque, pagina=pagina, por_pagina=por_pagina)

    produtos_dict = [p.to_dict() for p in result['items']]

    return api_response(True, "Produtos carregados", {
        'produtos': produtos_dict,
        'total': result['total'],
        'pagina': result['pagina'],
        'por_pagina': result['por_pagina'],
        'paginas': result['paginas']
    })

@produtos_bp.route('/destaques', methods=['GET'])
def produtos_destaque():
    limite = min(max(request.args.get('limite', 10, type=int), 1), 100)
    produtos = ProdutoService.produtos_em_destaque(limite)
    return api_response(True, "Produtos em destaque", [p.to_dict() for p in produtos])

@produtos_bp.route('/<int:produto_id>', methods=['GET'])
def obter_produto(produto_id):
    produto = ProdutoService.obter_por_id(produto_id)
    if not produto:
        return api_response(False, "Produto não encontrado", status_code=404)
    return api_response(True, "Produto carregado", produto.to_dict(include_details=True))

@produtos_bp.route('/slug/<slug>', methods=['GET'])
def obter_produto_por_slug(slug):
    produto = ProdutoService.obter_por_slug(slug)
    if not produto:
        return api_response(False, "Produto não encontrado", status_code=404)
    return api_response(True, "Produto carregado", produto.to_dict(include_details=True))

@produtos_bp.route('/<int:produto_id>/relacionados', methods=['GET'])
def produtos_relacionados(produto_id):
    limite = min(max(request.args.get('limite', 4, type=int), 1), 100)
    produtos = ProdutoService.relacionados(produto_id, limite)
    return api_response(True, "Produtos relacionados", [p.to_dict() for p in produtos])