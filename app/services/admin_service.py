# app/services/admin_service.py
from datetime import datetime, timedelta, timezone
from sqlalchemy import func
from app.extensions import db
from app.models.usuario import Usuario
from app.models.produto import Produto
from app.models.categoria import Categoria
from app.models.pedido import Pedido
from app.models.cupom import Cupom

class AdminService:
    @staticmethod
    def get_dashboard_stats():
        """Retorna estatísticas para o dashboard administrativo."""
        hoje = datetime.now(timezone.utc)
        inicio_mes = hoje.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        data_limite = hoje - timedelta(days=7)
        
        stats = {
            'total_usuarios': Usuario.query.count(),
            'usuarios_ativos': Usuario.query.filter_by(ativo=True).count(),
            'total_produtos': Produto.query.count(),
            'produtos_ativos': Produto.query.filter_by(ativo=True).count(),
            'total_categorias': Categoria.query.filter_by(ativa=True).count(),
            'total_pedidos': Pedido.query.count(),
            'total_cupons': Cupom.query.count(),
            'pedidos_recentes': Pedido.query.filter(Pedido.data_criacao >= data_limite).count(),
            'alertas_estoque': Produto.query.filter(
                Produto.estoque <= Produto.estoque_minimo,
                Produto.ativo == True
            ).count(),
            'receita_total': float(
                db.session.query(func.sum(Pedido.total)).filter(
                    Pedido.status_pagamento == 'pago'
                ).scalar() or 0
            )
        }
        return stats

    @staticmethod
    def get_ultimos_pedidos(limite=10):
        """Retorna últimos pedidos."""
        return Pedido.query.order_by(Pedido.data_criacao.desc()).limit(limite).all()

    @staticmethod
    def get_produtos_estoque_baixo(limite=10):
        """Retorna produtos com estoque baixo."""
        return Produto.query.filter(
            Produto.estoque <= Produto.estoque_minimo,
            Produto.ativo == True
        ).order_by(Produto.estoque).limit(limite).all()