# app/services/pedido_service.py
from decimal import Decimal
from datetime import datetime, timezone
from app.extensions import db
from app.models.pedido import Pedido
from app.models.pedido_item import PedidoItem
from app.models.carrinho_item import CarrinhoItem
from app.models.produto import Produto
from app.models.cupom import Cupom
from app.services.frete_service import FreteService

class PedidoService:
    @staticmethod
    def criar_pedido(usuario_id, endereco_entrega, metodo_pagamento, cupom_codigo=None):
        """Cria pedido a partir do carrinho do usuário."""
        # Obter itens do carrinho
        itens_carrinho = CarrinhoItem.query.filter_by(usuario_id=usuario_id).all()
        if not itens_carrinho:
            return None, "Carrinho vazio"
        
        # Verificar disponibilidade de estoque
        for item in itens_carrinho:
            disponivel, msg = item.produto.verificar_disponibilidade(item.quantidade)
            if not disponivel:
                return None, f"{item.produto.nome}: {msg}"
        
        # Calcular subtotal e peso
        subtotal = sum(item.subtotal for item in itens_carrinho)
        peso_total = sum(float(item.produto.peso or 0) * item.quantidade for item in itens_carrinho)
        
        # Calcular frete
        frete = FreteService.calcular_frete(endereco_entrega.get('cep', ''), peso_total, subtotal)
        
        # Criar pedido
        pedido = Pedido(
            usuario_id=usuario_id,
            subtotal=subtotal,
            frete=frete,
            endereco_entrega=endereco_entrega,
            metodo_pagamento=metodo_pagamento,
            status='pendente',
            status_pagamento='pendente'
        )
        
        # Aplicar cupom se fornecido
        if cupom_codigo:
            cupom = Cupom.query.filter_by(codigo=cupom_codigo.upper()).first()
            if cupom:
                valido, _ = cupom.esta_valido(subtotal, usuario_id)
                if valido:
                    pedido.cupom_id = cupom.id
                    pedido.cupom_codigo = cupom.codigo
                    pedido.desconto = cupom.calcular_desconto(subtotal)
                    if cupom.tipo == 'frete_gratis':
                        pedido.frete = Decimal('0.00')
        
        # Calcular total
        pedido.total = pedido.subtotal + pedido.frete - pedido.desconto
        if pedido.total < 0:
            pedido.total = Decimal('0.00')
        
        db.session.add(pedido)
        db.session.flush()  # Para obter ID
        
        # Transferir itens do carrinho para pedido
        for item in itens_carrinho:
            pedido_item = PedidoItem(
                pedido_id=pedido.id,
                produto_id=item.produto_id,
                quantidade=item.quantidade,
                preco_unitario=item.preco_unitario,
                subtotal=item.subtotal
            )
            db.session.add(pedido_item)
            
            # Dar baixa no estoque
            produto = item.produto
            produto.estoque -= item.quantidade
            # Registrar movimentação de estoque (opcional)
        
        # Registrar uso do cupom
        if pedido.cupom:
            pedido.cupom.usado += 1
            from app.models.log_uso_cupom import LogUsoCupom
            log_uso = LogUsoCupom(
                cupom_id=pedido.cupom_id,
                pedido_id=pedido.id,
                usuario_id=usuario_id,
                valor_desconto=pedido.desconto
            )
            db.session.add(log_uso)
        
        # Limpar carrinho
        CarrinhoItem.query.filter_by(usuario_id=usuario_id).delete()
        
        db.session.commit()
        return pedido, None

    @staticmethod
    def listar_pedidos_usuario(usuario_id, pagina=1, por_pagina=10):
        """Lista pedidos de um usuário."""
        query = Pedido.query.filter_by(usuario_id=usuario_id).order_by(Pedido.data_criacao.desc())
        return query.paginate(page=pagina, per_page=por_pagina, error_out=False)

    @staticmethod
    def obter_pedido(pedido_id, usuario_id=None):
        """Obtém pedido por ID, opcionalmente verificando se pertence ao usuário."""
        query = Pedido.query.filter_by(id=pedido_id)
        if usuario_id:
            query = query.filter_by(usuario_id=usuario_id)
        return query.first()

    @staticmethod
    def obter_por_transacao(transacao_id):
        """Obtém pedido por ID de transação de pagamento."""
        return Pedido.query.filter_by(transacao_id=transacao_id).first()

    @staticmethod
    def atualizar_status_pagamento(pedido_id, status, transacao_id=None):
        """Atualiza status de pagamento do pedido."""
        pedido = Pedido.query.get(pedido_id)
        if not pedido:
            return None, "Pedido não encontrado"
        
        pedido.status_pagamento = status
        if status == 'pago':
            pedido.data_pagamento = datetime.now(timezone.utc)
            pedido.status = 'confirmado'
        if transacao_id:
            pedido.transacao_id = transacao_id
        
        db.session.commit()
        return pedido, None

    @staticmethod
    def atualizar_status(pedido_id, novo_status, observacao=None, usuario_id=None):
        """Atualiza status do pedido (admin)."""
        pedido = Pedido.query.get(pedido_id)
        if not pedido:
            return None, "Pedido não encontrado"
        
        from app.models.log_pedido import LogPedido
        log = LogPedido(
            pedido_id=pedido_id,
            status_anterior=pedido.status,
            status_novo=novo_status,
            observacao=observacao,
            usuario_id=usuario_id
        )
        db.session.add(log)
        
        pedido.status = novo_status
        if novo_status == 'enviado':
            pedido.data_envio = datetime.now(timezone.utc)
        elif novo_status == 'entregue':
            pedido.data_entrega = datetime.now(timezone.utc)
        
        db.session.commit()
        return pedido, None

    @staticmethod
    def cancelar_pedido(pedido_id, usuario_id=None):
        """Cancela pedido e devolve estoque."""
        pedido = Pedido.query.get(pedido_id)
        if not pedido:
            return False, "Pedido não encontrado"
        
        if pedido.status in ['entregue', 'cancelado']:
            return False, "Pedido não pode ser cancelado"
        
        # Devolver estoque
        for item in pedido.itens:
            produto = item.produto
            if produto:
                produto.estoque += item.quantidade
        
        pedido.status = 'cancelado'
        db.session.commit()
        return True, "Pedido cancelado com sucesso"