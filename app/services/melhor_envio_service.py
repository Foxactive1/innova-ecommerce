# app/services/melhor_envio_service.py
"""Cotação de frete via API do Melhor Envio (somente cotação, sem etiqueta)."""
import re
from decimal import Decimal, InvalidOperation

import requests
from flask import current_app

PESO_PADRAO_KG = 0.3
DIMENSOES_PADRAO = {"height": 10, "width": 15, "length": 20}  # cm
DIMENSAO_MINIMA = 1


class MelhorEnvioError(Exception):
    """Falha de cotação com mensagem segura para exibição/log (sem token)."""


def _somente_digitos(valor):
    return re.sub(r"\D", "", str(valor or ""))


def _dimensao(produto, *chaves, padrao):
    dimensoes = produto.dimensoes if isinstance(produto.dimensoes, dict) else {}
    for chave in chaves:
        bruto = dimensoes.get(chave)
        if bruto in (None, ""):
            continue
        try:
            valor = int(round(float(str(bruto).replace(",", "."))))
        except (TypeError, ValueError):
            continue
        if valor > 0:
            return max(valor, DIMENSAO_MINIMA)
    return padrao


def _produto_payload(produto, quantidade):
    try:
        peso = float(produto.peso) if produto.peso else 0.0
    except (TypeError, ValueError):
        peso = 0.0
    if peso <= 0:
        peso = PESO_PADRAO_KG
    preco = Decimal(str(produto.preco_final or 0))
    return {
        "id": str(produto.id),
        "width": _dimensao(produto, "largura", "width", padrao=DIMENSOES_PADRAO["width"]),
        "height": _dimensao(produto, "altura", "height", padrao=DIMENSOES_PADRAO["height"]),
        "length": _dimensao(produto, "comprimento", "length", padrao=DIMENSOES_PADRAO["length"]),
        "weight": round(peso, 3),
        "insurance_value": float(preco * quantidade),
        "quantity": int(quantidade),
    }


def _preco_decimal(valor):
    try:
        return Decimal(str(valor)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        return None


class MelhorEnvioService:
    @staticmethod
    def habilitado():
        cfg = current_app.config
        return bool(
            cfg.get("MELHOR_ENVIO_ENABLED")
            and cfg.get("MELHOR_ENVIO_TOKEN")
            and _somente_digitos(cfg.get("MELHOR_ENVIO_CEP_ORIGEM"))
        )

    @staticmethod
    def cotar(cep_destino, itens):
        """Retorna opções normalizadas ordenadas por preço.

        ``itens`` é uma lista de tuplas (produto, quantidade). Levanta
        MelhorEnvioError em qualquer falha; quem chama decide o fallback.
        """
        cfg = current_app.config
        if not MelhorEnvioService.habilitado():
            raise MelhorEnvioError("Cotação Melhor Envio não configurada.")
        cep_destino = _somente_digitos(cep_destino)
        if len(cep_destino) != 8:
            raise MelhorEnvioError("CEP de destino inválido para cotação.")
        if not itens:
            raise MelhorEnvioError("Carrinho vazio para cotação de frete.")

        base_url = (cfg.get("MELHOR_ENVIO_BASE_URL") or "").rstrip("/")
        body = {
            "from": {"postal_code": _somente_digitos(cfg.get("MELHOR_ENVIO_CEP_ORIGEM"))},
            "to": {"postal_code": cep_destino},
            "products": [_produto_payload(produto, qtd) for produto, qtd in itens],
            "options": {"receipt": False, "own_hand": False},
        }
        services = (cfg.get("MELHOR_ENVIO_SERVICES") or "").strip()
        if services:
            body["services"] = services

        try:
            resposta = requests.post(
                f"{base_url}/api/v2/me/shipment/calculate",
                json=body,
                headers={
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {cfg.get('MELHOR_ENVIO_TOKEN')}",
                    "User-Agent": cfg.get("MELHOR_ENVIO_USER_AGENT")
                    or "InNovaEcom (contato@innovaideia.com.br)",
                },
                timeout=8,
            )
        except requests.RequestException as exc:
            raise MelhorEnvioError("Falha de comunicação com o Melhor Envio.") from exc

        if resposta.status_code != 200:
            raise MelhorEnvioError(
                f"Melhor Envio respondeu HTTP {resposta.status_code} na cotação."
            )
        try:
            dados = resposta.json()
        except ValueError as exc:
            raise MelhorEnvioError("Resposta inválida do Melhor Envio.") from exc
        if not isinstance(dados, list):
            raise MelhorEnvioError("Resposta inválida do Melhor Envio.")

        opcoes = []
        for item in dados:
            if not isinstance(item, dict) or item.get("error"):
                continue
            preco = _preco_decimal(item.get("custom_price") or item.get("price"))
            if preco is None:
                continue
            faixa = item.get("custom_delivery_range") or item.get("delivery_range") or {}
            prazo_max = (
                faixa.get("max")
                or item.get("custom_delivery_time")
                or item.get("delivery_time")
            )
            prazo_min = faixa.get("min") or prazo_max
            empresa = (item.get("company") or {}).get("name")
            nome = item.get("name") or "Entrega"
            opcoes.append({
                "servico_id": str(item.get("id")),
                "nome": f"{empresa} {nome}".strip() if empresa else nome,
                "transportadora": empresa,
                "preco": preco,
                "prazo_min": int(prazo_min) if prazo_min else None,
                "prazo_max": int(prazo_max) if prazo_max else None,
            })
        if not opcoes:
            raise MelhorEnvioError("Nenhuma opção de frete disponível para este CEP.")
        opcoes.sort(key=lambda opcao: opcao["preco"])
        return opcoes
