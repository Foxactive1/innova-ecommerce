# app/services/categoria_service.py
from app.models.categoria import Categoria

class CategoriaService:
    @staticmethod
    def listar(ativas=True):
        """Lista todas as categorias ordenadas por ordem."""
        query = Categoria.query
        if ativas:
            query = query.filter_by(ativa=True)
        return query.order_by(Categoria.ordem).all()

    @staticmethod
    def obter_por_id(categoria_id):
        return Categoria.query.get(categoria_id)

    @staticmethod
    def obter_por_slug(slug):
        return Categoria.query.filter_by(slug=slug, ativa=True).first()

    @staticmethod
    def obter_com_produtos(slug):
        """Obtém categoria com seus produtos ativos."""
        categoria = Categoria.query.filter_by(slug=slug, ativa=True).first()
        if categoria:
            categoria.produtos_ativos = categoria.produtos.filter_by(ativo=True).all()
        return categoria