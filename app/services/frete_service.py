# app/services/frete_service.py
"""Opções de frete do checkout: Melhor Envio com fallback para o fixo."""
from decimal import Decimal

from flask import current_app

from app.models.configuracao_sistema import ConfiguracaoSistema
from app.services.melhor_envio_service import MelhorEnvioError, MelhorEnvioService

SERVICO_RETIRADA = "retirada"
SERVICO_PADRAO = "padrao"


class FreteService:
    @staticmethod
    def calcular_frete(cep_destino, peso_total=0, valor_pedido=0, aplicar_gratis=True):
        """Frete fixo configurável (fallback e comportamento histórico)."""
        if aplicar_gratis:
            frete_gratis_minimo = ConfiguracaoSistema.get('frete.gratis_acima_de', 200.00)
            if Decimal(str(valor_pedido)) >= Decimal(str(frete_gratis_minimo)):
                return Decimal('0.00')

        valor_fixo = ConfiguracaoSistema.get('frete.valor_fixo', 15.00)
        frete = Decimal(str(valor_fixo))

        # Adicional por peso (R$ 1 por kg acima de 1kg)
        peso = Decimal(str(peso_total or 0))
        if peso > 1:
            frete += (peso - 1) * Decimal('1.00')

        return frete.quantize(Decimal('0.01'))

    @staticmethod
    def _opcao_retirada():
        return {
            "servico_id": SERVICO_RETIRADA,
            "nome": "Retirada na loja",
            "transportadora": None,
            "preco": Decimal("0.00"),
            "prazo_min": 0,
            "prazo_max": 0,
        }

    @staticmethod
    def cotar_opcoes(cep_destino, itens, subtotal):
        """Retorna {fonte, frete_gratis_aplicado, opcoes}.

        ``itens``: lista de (produto, quantidade). Nunca levanta por falha
        do Melhor Envio: cai para a opção fixa única, como antes.
        """
        subtotal = Decimal(str(subtotal or 0))
        gratis_minimo = Decimal(str(
            ConfiguracaoSistema.get('frete.gratis_acima_de', 200.00)
        ))
        frete_gratis = subtotal >= gratis_minimo

        fonte = "fixo"
        entregas = []
        if MelhorEnvioService.habilitado():
            try:
                entregas = MelhorEnvioService.cotar(cep_destino, itens)
                fonte = "melhor_envio"
            except MelhorEnvioError as exc:
                current_app.logger.warning(
                    "Cotação Melhor Envio falhou; usando frete fixo. %s", exc
                )
        if not entregas:
            peso_total = sum(
                (Decimal(str(produto.peso or 0)) * quantidade
                 for produto, quantidade in itens),
                Decimal("0"),
            )
            entregas = [{
                "servico_id": SERVICO_PADRAO,
                "nome": "Entrega padrão",
                "transportadora": None,
                "preco": FreteService.calcular_frete(
                    cep_destino, float(peso_total), subtotal, aplicar_gratis=False
                ),
                "prazo_min": None,
                "prazo_max": None,
            }]
            fonte = "fixo"

        opcoes = []
        if current_app.config.get("MELHOR_ENVIO_RETIRADA", True):
            opcoes.append(FreteService._opcao_retirada())
        for entrega in entregas:
            opcao = dict(entrega)
            opcao["preco_original"] = entrega["preco"]
            if frete_gratis:
                opcao["preco"] = Decimal("0.00")
            opcoes.append(opcao)

        return {
            "fonte": fonte,
            "frete_gratis_aplicado": frete_gratis,
            "opcoes": opcoes,
        }

    @staticmethod
    def escolher_opcao(cotacao, servico_id):
        """Opção escolhida pelo cliente; sem escolha válida, a entrega mais barata."""
        opcoes = cotacao["opcoes"]
        if servico_id:
            for opcao in opcoes:
                if str(opcao["servico_id"]) == str(servico_id):
                    return opcao
        entregas = [o for o in opcoes if o["servico_id"] != SERVICO_RETIRADA]
        return entregas[0] if entregas else opcoes[0]
