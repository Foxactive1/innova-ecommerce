# app/services/carrinho_service.py
from decimal import Decimal
from app.extensions import db
from app.models.carrinho_item import CarrinhoItem
from app.models.produto import Produto

class CarrinhoService:
    @staticmethod
    def obter_carrinho(usuario_id):
        """Retorna itens do carrinho com totais calculados."""
        itens = CarrinhoItem.query.filter_by(usuario_id=usuario_id).all()
        
        # Atualizar preços se necessário
        for item in itens:
            if item.produto and item.preco_unitario != item.produto.preco_final:
                item.atualizar_preco()
        if itens:
            db.session.commit()
        
        total_itens = sum(item.quantidade for item in itens)
        subtotal = sum(item.subtotal for item in itens)
        
        return {
            'itens': itens,
            'total_itens': total_itens,
            'subtotal': float(subtotal)
        }

    @staticmethod
    def adicionar_item(usuario_id, produto_id, quantidade=1):
        """Adiciona produto ao carrinho ou aumenta quantidade."""
        produto = Produto.query.get(produto_id)
        if not produto or not produto.ativo:
            return None, "Produto indisponível"
        
        if quantidade <= 0:
            return None, "Quantidade deve ser maior que zero"
        
        disponivel, msg = produto.verificar_disponibilidade(quantidade)
        if not disponivel:
            return None, msg
        
        item = CarrinhoItem.query.filter_by(usuario_id=usuario_id, produto_id=produto_id).first()
        
        if item:
            nova_quantidade = item.quantidade + quantidade
            disponivel, msg = produto.verificar_disponibilidade(nova_quantidade)
            if not disponivel:
                return None, msg
            item.quantidade = nova_quantidade
            item.atualizar_preco()
        else:
            item = CarrinhoItem(
                usuario_id=usuario_id,
                produto_id=produto_id,
                quantidade=quantidade,
                preco_unitario=produto.preco_final
            )
            db.session.add(item)
        
        db.session.commit()
        return item, None

    @staticmethod
    def atualizar_quantidade(usuario_id, item_id, quantidade):
        """Atualiza quantidade de um item."""
        if quantidade <= 0:
            return CarrinhoService.remover_item(usuario_id, item_id)
        
        item = CarrinhoItem.query.filter_by(id=item_id, usuario_id=usuario_id).first()
        if not item:
            return None, "Item não encontrado"
        
        disponivel, msg = item.produto.verificar_disponibilidade(quantidade)
        if not disponivel:
            return None, msg
        
        item.quantidade = quantidade
        item.atualizar_preco()
        db.session.commit()
        return item, None

    @staticmethod
    def remover_item(usuario_id, item_id):
        """Remove item do carrinho."""
        item = CarrinhoItem.query.filter_by(id=item_id, usuario_id=usuario_id).first()
        if item:
            db.session.delete(item)
            db.session.commit()
            return True, "Item removido"
        return False, "Item não encontrado"

    @staticmethod
    def limpar_carrinho(usuario_id):
        """Remove todos os itens do carrinho."""
        CarrinhoItem.query.filter_by(usuario_id=usuario_id).delete()
        db.session.commit()
        return True, "Carrinho limpo"