# controllers_adicionais.py
from flask import Blueprint, request
from models import Produto
from auth import criar_resposta
from sqlalchemy import or_
import re

api_extras = Blueprint('api_extras', __name__)

# ==================================================
# BUSCA DE PRODUTOS
# ==================================================
@api_extras.route('/produtos/busca', methods=['GET'])
def buscar_produtos():
    """
    Busca produtos ativos por termo, categoria e paginação
    """
    termo = request.args.get('q', '').strip()
    categoria_id = request.args.get('categoria', type=int)
    page = request.args.get('page', default=1, type=int)
    per_page = min(request.args.get('per_page', default=20, type=int), 50)

    query = Produto.query.filter(Produto.ativo.is_(True))

    if termo:
        query = query.filter(
            or_(
                Produto.nome.ilike(f'%{termo}%'),
                Produto.descricao_curta.ilike(f'%{termo}%'),
                Produto.tags.ilike(f'%{termo}%')
            )
        )

    if categoria_id:
        query = query.filter(Produto.categoria_id == categoria_id)

    paginacao = query.order_by(Produto.nome.asc()).paginate(
        page=page,
        per_page=per_page,
        error_out=False
    )

    produtos = [
        {
            'id': p.id,
            'nome': p.nome,
            'preco': float(p.preco_final),
            'descricao_curta': p.descricao_curta,
            'imagem_principal': next(
                (img.url for img in p.imagens if img.principal),
                p.imagens[0].url if p.imagens else None
            ),
            'em_promocao': p.em_promocao
        }
        for p in paginacao.items
    ]

    return criar_resposta(
        True,
        'Produtos encontrados',
        {
            'produtos': produtos,
            'paginacao': {
                'pagina_atual': paginacao.page,
                'total_paginas': paginacao.pages,
                'total_itens': paginacao.total
            }
        }
    )

# ==================================================
# NEWSLETTER
# ==================================================
@api_extras.route('/newsletter', methods=['POST'])
def newsletter():
    """
    Inscrição em newsletter
    """
    data = request.get_json(silent=True) or {}
    email = data.get('email', '').strip().lower()

    if not email:
        return criar_resposta(False, 'Email é obrigatório', status_code=400)

    if not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
        return criar_resposta(False, 'Email inválido', status_code=400)

    # 🔔 Em produção:
    # - salvar no banco
    # - evitar duplicidade
    # - integrar com ferramenta (Mailchimp, Brevo, etc.)

    return criar_resposta(
        True,
        'Inscrição realizada com sucesso!'
    )