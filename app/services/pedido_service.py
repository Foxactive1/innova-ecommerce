# app/services/pedido_service.py
"""Regras de negócio para pedidos."""

from decimal import Decimal
from datetime import datetime, timezone

from app.extensions import db
from app.models.carrinho_item import CarrinhoItem
from app.models.cupom import Cupom
from app.models.pedido import Pedido
from app.models.pedido_item import PedidoItem
from app.models.produto import Produto
from app.services.frete_service import FreteService


class PedidoService:
    @staticmethod
    def criar_pedido(usuario_id, endereco_entrega, metodo_pagamento, cupom_codigo=None,
                     checkout_idempotency_key=None, frete_servico_id=None):
        """Cria pedido a partir do carrinho persistido do usuário."""
        itens_carrinho = (
            CarrinhoItem.query.filter_by(usuario_id=usuario_id)
            .with_for_update()
            .all()
        )
        if not itens_carrinho:
            return None, "Carrinho vazio"

        produtos = {}
        for item in itens_carrinho:
            produto = (
                Produto.query.filter_by(id=item.produto_id)
                .with_for_update()
                .first()
            )
            if not produto:
                return None, "Um produto do carrinho não está mais disponível."
            disponivel, mensagem = produto.verificar_disponibilidade(item.quantidade)
            if not disponivel:
                return None, f"{produto.nome}: {mensagem}"
            item.preco_unitario = produto.preco_final
            produtos[item.produto_id] = produto

        subtotal = sum((item.subtotal for item in itens_carrinho), Decimal("0.00"))
        # Recota no servidor: o preço cobrado é o da opção recotada, nunca
        # um valor enviado pelo cliente. Se a opção escolhida sumiu ou a
        # cotação falhou, FreteService já devolve o fallback fixo.
        cotacao = FreteService.cotar_opcoes(
            endereco_entrega.get("cep", ""),
            [(produtos[item.produto_id], item.quantidade) for item in itens_carrinho],
            subtotal,
        )
        opcao_frete = FreteService.escolher_opcao(cotacao, frete_servico_id)
        frete = opcao_frete["preco"]

        pedido = Pedido(
            usuario_id=usuario_id,
            subtotal=subtotal,
            frete=frete,
            endereco_entrega=endereco_entrega,
            metodo_pagamento=metodo_pagamento,
            status="pendente",
            status_pagamento="pendente",
            desconto=Decimal("0.00"),
            checkout_idempotency_key=checkout_idempotency_key,
            tipo_frete=opcao_frete["nome"],
            frete_servico_id=str(opcao_frete["servico_id"]),
            prazo_entrega_dias=opcao_frete.get("prazo_max"),
        )

        cupom = None
        if cupom_codigo:
            cupom = (
                Cupom.query.filter_by(codigo=cupom_codigo.strip().upper())
                .with_for_update()
                .first()
            )
            if not cupom:
                return None, "Cupom não encontrado."
            valido, mensagem = cupom.esta_valido(subtotal, usuario_id)
            if not valido:
                return None, mensagem
            pedido.cupom_id = cupom.id
            pedido.cupom_codigo = cupom.codigo
            pedido.desconto = cupom.calcular_desconto(subtotal)
            if cupom.tipo == "frete_gratis":
                pedido.frete = Decimal("0.00")

        pedido.total = max(
            pedido.subtotal + pedido.frete - pedido.desconto,
            Decimal("0.00"),
        )
        db.session.add(pedido)
        db.session.flush()

        for item in itens_carrinho:
            produto = produtos[item.produto_id]
            db.session.add(PedidoItem(
                pedido_id=pedido.id,
                produto_id=produto.id,
                quantidade=item.quantidade,
                preco_unitario=item.preco_unitario,
                subtotal=item.subtotal,
            ))
            produto.estoque -= item.quantidade

        if cupom and pedido.cupom_id:
            cupom.usado += 1
            from app.models.log_uso_cupom import LogUsoCupom

            db.session.add(LogUsoCupom(
                cupom_id=pedido.cupom_id,
                pedido_id=pedido.id,
                usuario_id=usuario_id,
                valor_desconto=pedido.desconto,
            ))

        CarrinhoItem.query.filter_by(usuario_id=usuario_id).delete(synchronize_session=False)
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise
        return pedido, None

    @staticmethod
    def listar_pedidos_usuario(usuario_id, pagina=1, por_pagina=10):
        query = Pedido.query.filter_by(usuario_id=usuario_id).order_by(Pedido.data_criacao.desc())
        return query.paginate(page=pagina, per_page=por_pagina, error_out=False)

    @staticmethod
    def obter_pedido(pedido_id, usuario_id=None):
        query = Pedido.query.filter_by(id=pedido_id)
        if usuario_id is not None:
            query = query.filter_by(usuario_id=int(usuario_id))
        return query.first()

    @staticmethod
    def obter_por_transacao(transacao_id, usuario_id):
        return Pedido.query.filter_by(
            transacao_id=transacao_id,
            usuario_id=int(usuario_id),
        ).first()

    @staticmethod
    def atualizar_status_pagamento(pedido_id, status, transacao_id=None):
        pedido = Pedido.query.get(pedido_id)
        if not pedido:
            return None, "Pedido não encontrado"

        pedido.status_pagamento = status
        if status == "pago":
            pedido.data_pagamento = datetime.now(timezone.utc)
            pedido.status = "confirmado"
        if transacao_id:
            pedido.transacao_id = transacao_id

        db.session.commit()
        return pedido, None

    @staticmethod
    def atualizar_status(pedido_id, novo_status, observacao=None, usuario_id=None):
        pedido = Pedido.query.get(pedido_id)
        if not pedido:
            return None, "Pedido não encontrado"

        from app.models.log_pedido import LogPedido

        db.session.add(LogPedido(
            pedido_id=pedido_id,
            status_anterior=pedido.status,
            status_novo=novo_status,
            observacao=observacao,
            usuario_id=usuario_id,
        ))
        pedido.status = novo_status
        if novo_status == "enviado":
            pedido.data_envio = datetime.now(timezone.utc)
        elif novo_status == "entregue":
            pedido.data_entrega = datetime.now(timezone.utc)

        db.session.commit()
        return pedido, None

    @staticmethod
    def cancelar_pedido(pedido_id, usuario_id):
        """Cancela somente pedido pendente do próprio usuário; nunca estorna estoque duas vezes."""
        try:
            authenticated_user_id = int(usuario_id)
        except (TypeError, ValueError):
            return False, "Pedido não encontrado"

        pedido = Pedido.query.filter_by(id=pedido_id).with_for_update().first()
        if not pedido or pedido.usuario_id != authenticated_user_id:
            return False, "Pedido não encontrado"

        if pedido.status == "cancelado":
            return False, "Pedido já está cancelado"
        if pedido.status_pagamento in {"confirmado", "pago"} or pedido.status != "pendente":
            return False, "Este pedido não pode ser cancelado pelo cliente. Procure o suporte."

        try:
            for item in pedido.itens:
                produto = (
                    Produto.query.filter_by(id=item.produto_id)
                    .with_for_update()
                    .first()
                )
                if produto:
                    produto.estoque += item.quantidade

            from app.models.log_pedido import LogPedido

            db.session.add(LogPedido(
                pedido_id=pedido.id,
                status_anterior=pedido.status,
                status_novo="cancelado",
                observacao="Cancelamento solicitado pelo cliente.",
                usuario_id=usuario_id,
            ))
            pedido.status = "cancelado"
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

        return True, "Pedido cancelado com sucesso"
