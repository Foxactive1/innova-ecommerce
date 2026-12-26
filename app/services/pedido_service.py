# app/services/pedido_service.py
"""Regras de negócio para pedidos."""

from decimal import Decimal
from datetime import datetime, timedelta, timezone

from flask import current_app

from app.extensions import db
from app.models.carrinho_item import CarrinhoItem
from app.models.cupom import Cupom
from app.models.pedido import Pedido
from app.models.pedido_item import PedidoItem
from app.models.produto import Produto
from app.services.frete_service import SERVICO_RETIRADA, FreteService


class FretePrecoDivergente(Exception):
    """Recotação mudou o preço da opção escolhida.

    Quem chama responde 409 com as opções/total recotados para o
    cliente confirmar o novo valor; nunca cobra diferente do exibido
    em silêncio.
    """

    def __init__(self, cotacao, subtotal, frete, total):
        super().__init__(
            "O preço do frete mudou desde a cotação. "
            "Confira o novo total e confirme para continuar."
        )
        self.cotacao = cotacao
        self.subtotal = subtotal
        self.frete = frete
        self.total = total


def _validar_endereco_entrega(endereco):
    """Erro (str) se o endereço não serve para entrega; None se ok."""
    if not isinstance(endereco, dict):
        return "Informe um endereço de entrega válido."
    cep = "".join(ch for ch in str(endereco.get("cep") or "") if ch.isdigit())
    if len(cep) != 8:
        return "Informe um CEP de entrega válido (8 dígitos)."
    for campo, rotulo in (
        ("logradouro", "logradouro"), ("numero", "número"),
        ("bairro", "bairro"), ("cidade", "cidade"),
    ):
        if not str(endereco.get(campo) or "").strip():
            return f"Informe o {rotulo} do endereço de entrega."
    uf = str(endereco.get("estado") or endereco.get("uf") or "").strip()
    if len(uf) != 2 or not uf.isalpha():
        return "Informe a UF do endereço de entrega (2 letras)."
    return None


class PedidoService:
    @staticmethod
    def criar_pedido(usuario_id, endereco_entrega, metodo_pagamento, cupom_codigo=None,
                     checkout_idempotency_key=None, frete_servico_id=None,
                     frete_preco_esperado=None, aceitar_novo_preco=False):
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
                db.session.rollback()
                return None, "Um produto do carrinho não está mais disponível."
            disponivel, mensagem = produto.verificar_disponibilidade(item.quantidade)
            if not disponivel:
                db.session.rollback()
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
        if opcao_frete is None:
            db.session.rollback()
            return None, (
                "Selecione uma opção de entrega válida. "
                "Recote o frete e tente novamente."
            )
        if str(opcao_frete["servico_id"]) != SERVICO_RETIRADA:
            erro_endereco = _validar_endereco_entrega(endereco_entrega)
            if erro_endereco:
                db.session.rollback()
                return None, erro_endereco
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
                db.session.rollback()
                return None, "Cupom não encontrado."
            valido, mensagem = cupom.esta_valido(subtotal, usuario_id)
            if not valido:
                db.session.rollback()
                return None, mensagem
            # Cupom com escopo: desconto só sobre itens elegíveis
            # (produto/categoria); sem nenhum elegível, recusa sem
            # criar pedido. valor_minimo já foi conferido sobre o
            # subtotal total em esta_valido.
            base_elegivel = cupom.base_elegivel([
                (produtos[item.produto_id], item.quantidade,
                 item.preco_unitario)
                for item in itens_carrinho
            ])
            if base_elegivel is not None and base_elegivel <= 0:
                db.session.rollback()
                return None, (
                    "Este cupom é válido apenas para produtos ou "
                    "categorias específicas e nenhum item do carrinho "
                    "é elegível."
                )
            pedido.cupom_id = cupom.id
            pedido.cupom_codigo = cupom.codigo
            pedido.desconto = cupom.calcular_desconto(
                base_elegivel if base_elegivel is not None else subtotal
            )
            if cupom.tipo == "frete_gratis":
                # Frete é do pedido inteiro: zera mesmo com escopo,
                # desde que haja item elegível (conferido acima).
                pedido.frete = Decimal("0.00")

        # Auditoria do frete não cobrado (cupom frete_gratis e/ou
        # limiar de frete grátis): benefício = preço original da
        # opção menos o frete efetivamente cobrado.
        preco_original_frete = opcao_frete.get("preco_original")
        if preco_original_frete is not None:
            pedido.desconto_frete = max(
                Decimal(str(preco_original_frete)) - pedido.frete,
                Decimal("0.00"),
            )

        pedido.total = max(
            pedido.subtotal + pedido.frete - pedido.desconto,
            Decimal("0.00"),
        )

        # Preço exibido x recotado: divergência sem aceite explícito não
        # cria pedido nem cobra; o cliente confirma o novo total (409).
        if frete_preco_esperado is not None and not aceitar_novo_preco:
            try:
                esperado = Decimal(str(frete_preco_esperado)).quantize(
                    Decimal("0.01")
                )
            except Exception:
                esperado = None
            if esperado is not None and esperado != pedido.frete:
                db.session.rollback()
                raise FretePrecoDivergente(
                    cotacao, pedido.subtotal, pedido.frete, pedido.total,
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
            produto.estoque = (produto.estoque or 0) - item.quantidade

        if cupom and pedido.cupom_id:
            cupom.usado = (cupom.usado or 0) + 1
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


    # -------------------------------------------------------------
    # Devolução única de estoque/cupom e invalidação de cobrança
    # -------------------------------------------------------------
    @staticmethod
    def devolver_estoque_e_cupom(pedido):
        """Devolve estoque e libera o cupom uma única vez (flag no pedido).

        Não faz commit: quem chama decide a transação. Retorna True se
        devolveu agora, False se já tinha sido devolvido.
        """
        if pedido.estoque_devolvido:
            return False
        for item in sorted(pedido.itens, key=lambda i: i.produto_id or 0):
            produto = (
                Produto.query.filter_by(id=item.produto_id)
                .with_for_update()
                .first()
            )
            if produto:
                produto.estoque = (produto.estoque or 0) + item.quantidade
        if pedido.cupom_id:
            cupom = (
                Cupom.query.filter_by(id=pedido.cupom_id)
                .with_for_update()
                .first()
            )
            if cupom:
                cupom.usado = max((cupom.usado or 0) - 1, 0)
            # Sem o log, o limite por usuário também é liberado.
            from app.models.log_uso_cupom import LogUsoCupom

            LogUsoCupom.query.filter_by(pedido_id=pedido.id).delete(
                synchronize_session=False
            )
        pedido.estoque_devolvido = True
        return True

    @staticmethod
    def invalidar_cobranca(pedido):
        """Exclui a invoice Asaas de pedido não pago (best-effort).

        Chamado depois do commit do cancelamento/expiração, para não
        segurar lock durante HTTP. Se falhar, o webhook de um pagamento
        tardio cai em revisao_pagamento.
        """
        if not pedido.transacao_id:
            return
        if pedido.status_pagamento in {
            "pago", "confirmado", "estornado", "estorno_parcial",
            "estorno_solicitado", "estorno_em_processamento",
        }:
            return
        if not current_app.config.get("ASAAS_ENABLED", False):
            return
        from app.services.asaas_service import AsaasService

        try:
            AsaasService.excluir_cobranca(pedido.transacao_id)
        except Exception:
            current_app.logger.exception(
                "Falha ao excluir cobrança %s do pedido %s no Asaas.",
                pedido.transacao_id, pedido.numero_pedido,
            )

    @staticmethod
    def _cancelar_e_liberar(pedido, observacao, usuario_id=None):
        """Cancela, devolve estoque/cupom 1x, commita e invalida a invoice.

        Pressupõe pedido carregado (idealmente com lock). Retorna False
        se já estava cancelado.
        """
        if pedido.status == "cancelado":
            return False
        from app.models.log_pedido import LogPedido

        PedidoService.devolver_estoque_e_cupom(pedido)
        db.session.add(LogPedido(
            pedido_id=pedido.id,
            status_anterior=pedido.status,
            status_novo="cancelado",
            observacao=observacao,
            usuario_id=usuario_id,
        ))
        pedido.status = "cancelado"
        db.session.commit()
        PedidoService.invalidar_cobranca(pedido)
        return True

    @staticmethod
    def expirar_pedidos(horas=None, limite=50, usuario_id=None):
        """Cancela pedidos não pagos vencidos, liberando estoque/cupom.

        Retorna quantos expiraram. Usado pelo comando flask
        ``expirar-pedidos`` e de forma oportunista (limite baixo) no
        checkout e no dashboard admin.
        """
        if horas is None:
            horas = current_app.config.get("PEDIDO_EXPIRACAO_HORAS", 24)
        # data_criacao é DateTime sem tz (UTC); comparar em UTC naive.
        limite_data = (
            datetime.now(timezone.utc).replace(tzinfo=None)
            - timedelta(hours=float(horas))
        )
        query = Pedido.query.filter(
            Pedido.status == "pendente",
            Pedido.status_pagamento.in_(["pendente", "vencido", "falhou"]),
            Pedido.data_criacao < limite_data,
        )
        if usuario_id is not None:
            query = query.filter(Pedido.usuario_id == int(usuario_id))
        ids = [
            row.id for row in query.order_by(Pedido.data_criacao)
            .limit(max(int(limite), 1)).all()
        ]
        expirados = 0
        for pedido_id in ids:
            pedido = (
                Pedido.query.filter_by(id=pedido_id)
                .with_for_update()
                .populate_existing()
                .first()
            )
            if (
                not pedido or pedido.status != "pendente"
                or pedido.status_pagamento not in {"pendente", "vencido", "falhou"}
            ):
                db.session.rollback()
                continue
            if PedidoService._cancelar_e_liberar(
                pedido,
                f"Pedido expirado sem pagamento após {horas}h; "
                "estoque e cupom liberados.",
            ):
                expirados += 1
        return expirados

    @staticmethod
    def expirar_oportunista(usuario_id=None, limite=5):
        """Expiração leve em requisições comuns; nunca quebra o fluxo."""
        try:
            return PedidoService.expirar_pedidos(
                limite=limite, usuario_id=usuario_id
            )
        except Exception:
            db.session.rollback()
            current_app.logger.exception("Falha na expiração oportunista.")
            return 0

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
        pedido = (
            Pedido.query.filter_by(id=pedido_id).with_for_update().first()
        )
        if not pedido:
            return None, "Pedido não encontrado"
        if pedido.status == "cancelado":
            db.session.rollback()
            return None, "Pedido cancelado não pode mudar de status."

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
        """Cancela somente pedido pendente do próprio usuário.

        Devolve estoque/cupom uma única vez e invalida a cobrança Asaas
        para a invoice antiga não ser paga depois do cancelamento.
        """
        try:
            authenticated_user_id = int(usuario_id)
        except (TypeError, ValueError):
            return False, "Pedido não encontrado"

        pedido = Pedido.query.filter_by(id=pedido_id).with_for_update().first()
        if not pedido or pedido.usuario_id != authenticated_user_id:
            db.session.rollback()
            return False, "Pedido não encontrado"

        if pedido.status == "cancelado":
            db.session.rollback()
            return False, "Pedido já está cancelado"
        if pedido.status_pagamento in {"confirmado", "pago"} or pedido.status != "pendente":
            db.session.rollback()
            return False, "Este pedido não pode ser cancelado pelo cliente. Procure o suporte."

        PedidoService._cancelar_e_liberar(
            pedido,
            "Cancelamento solicitado pelo cliente.",
            usuario_id=authenticated_user_id,
        )
        return True, "Pedido cancelado com sucesso"
