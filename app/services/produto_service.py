# app/services/produto_service.py
from sqlalchemy import or_
from app.extensions import db
from app.models.produto import Produto
from app.models.categoria import Categoria

class ProdutoService:
    @staticmethod
    def listar(ativos=True, categoria_id=None, destaque=None, pagina=1, por_pagina=20):
        """Lista produtos com filtros e paginação."""
        query = Produto.query
        
        if ativos:
            query = query.filter_by(ativo=True)
        if categoria_id:
            query = query.filter_by(categoria_id=categoria_id)
        if destaque is not None:
            query = query.filter_by(destaque=destaque)
        
        total = query.count()
        produtos = query.order_by(Produto.nome).paginate(page=pagina, per_page=por_pagina, error_out=False)
        
        return {
            'items': produtos.items,
            'total': total,
            'pagina': produtos.page,
            'por_pagina': produtos.per_page,
            'paginas': produtos.pages
        }

    @staticmethod
    def buscar(termo, pagina=1, por_pagina=20):
        """Busca produtos por termo (nome, descrição, tags)."""
        if not termo:
            return ProdutoService.listar(pagina=pagina, por_pagina=por_pagina)
        
        termo_busca = f"%{termo}%"
        query = Produto.query.filter(
            or_(
                Produto.nome.ilike(termo_busca),
                Produto.descricao_curta.ilike(termo_busca),
                Produto.descricao.ilike(termo_busca),
                Produto.tags.ilike(termo_busca),
                Produto.sku.ilike(termo_busca)
            ),
            Produto.ativo == True
        )
        
        total = query.count()
        produtos = query.order_by(Produto.nome).paginate(page=pagina, per_page=por_pagina, error_out=False)
        
        return {
            'items': produtos.items,
            'total': total,
            'pagina': produtos.page,
            'por_pagina': produtos.per_page,
            'paginas': produtos.pages
        }

    @staticmethod
    def obter_por_id(produto_id):
        """Obtém produto por ID, incluindo informações detalhadas."""
        produto = Produto.query.get(produto_id)
        if produto and produto.ativo:
            return produto
        return None

    @staticmethod
    def obter_por_slug(slug):
        """Obtém produto por slug."""
        return Produto.query.filter_by(slug=slug, ativo=True).first()

    @staticmethod
    def produtos_em_destaque(limite=10):
        """Retorna produtos em destaque."""
        return Produto.query.filter_by(ativo=True, destaque=True).limit(limite).all()

    @staticmethod
    def produtos_estoque_baixo(limite=50):
        """Retorna produtos com estoque baixo."""
        return Produto.query.filter(
            Produto.ativo == True,
            Produto.estoque <= Produto.estoque_minimo
        ).order_by(Produto.estoque).limit(limite).all()

    @staticmethod
    def relacionados(produto_id, limite=4):
        """Retorna produtos relacionados (mesma categoria)."""
        produto = Produto.query.get(produto_id)
        if not produto:
            return []
        
        return Produto.query.filter(
            Produto.categoria_id == produto.categoria_id,
            Produto.id != produto_id,
            Produto.ativo == True
        ).limit(limite).all()