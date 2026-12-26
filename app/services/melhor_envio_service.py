# app/services/melhor_envio_service.py
"""Melhor Envio: cotação de frete e geração de etiqueta."""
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
        preco = Decimal(str(valor)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return preco if preco >= 0 else None


def _prazo_int(valor):
    """Prazo tolerante: "3.5"/3.5 viram 4; lixo vira None (não quebra)."""
    if valor in (None, ""):
        return None
    try:
        prazo = int(round(float(str(valor).replace(",", "."))))
    except (TypeError, ValueError):
        return None
    return prazo if prazo >= 0 else None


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
    def _post(caminho, body, descricao):
        cfg = current_app.config
        if not MelhorEnvioService.habilitado():
            raise MelhorEnvioError("Melhor Envio não configurado.")
        base_url = (cfg.get("MELHOR_ENVIO_BASE_URL") or "").rstrip("/")
        try:
            resposta = requests.post(
                f"{base_url}{caminho}",
                json=body,
                headers={
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {cfg.get('MELHOR_ENVIO_TOKEN')}",
                    "User-Agent": cfg.get("MELHOR_ENVIO_USER_AGENT")
                    or "InNovaEcom (contato@innovaideia.com.br)",
                },
                timeout=15,
            )
        except requests.RequestException as exc:
            raise MelhorEnvioError(
                f"Falha de comunicação com o Melhor Envio ({descricao})."
            ) from exc
        if resposta.status_code not in (200, 201):
            detalhe = ""
            try:
                dados_erro = resposta.json()
                if isinstance(dados_erro, dict):
                    erros = dados_erro.get("errors")
                    if isinstance(erros, list):
                        partes = [
                            str(item.get("message") or item.get("error") or item)
                            for item in erros[:3]
                        ]
                        detalhe = "; ".join(partes)
                    if not detalhe:
                        detalhe = str(
                            dados_erro.get("error")
                            or dados_erro.get("message")
                            or dados_erro.get("detail")
                            or ""
                        )
                    detalhe = detalhe[:400]
            except ValueError:
                pass
            if "remetente e o destinat" in detalhe.lower():
                detalhe += (
                    " Use um destinatário diferente do remetente "
                    "(a etiqueta não pode ser para você mesmo)."
                )
            current_app.logger.warning(
                "Melhor Envio HTTP %s em %s: %s",
                resposta.status_code, descricao, detalhe or "(sem detalhe)",
            )
            raise MelhorEnvioError(
                f"Melhor Envio respondeu HTTP {resposta.status_code} "
                f"em {descricao}." + (f" {detalhe}" if detalhe else "")
            )
        try:
            return resposta.json()
        except ValueError as exc:
            raise MelhorEnvioError("Resposta inválida do Melhor Envio.") from exc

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
            # Sem id não há como escolher/etiquetar: descarta em vez de
            # gerar servico_id="None" pagável.
            if item.get("id") in (None, ""):
                continue
            preco = _preco_decimal(
                item.get("custom_price")
                if item.get("custom_price") not in (None, "")
                else item.get("price")
            )
            if preco is None:
                continue
            faixa = item.get("custom_delivery_range") or item.get("delivery_range") or {}
            if not isinstance(faixa, dict):
                faixa = {}
            prazo_max = _prazo_int(
                faixa.get("max")
                if faixa.get("max") not in (None, "")
                else item.get("custom_delivery_time")
                if item.get("custom_delivery_time") not in (None, "")
                else item.get("delivery_time")
            )
            prazo_min = _prazo_int(faixa.get("min"))
            if prazo_min is None:
                prazo_min = prazo_max
            empresa = (item.get("company") or {}).get("name") \
                if isinstance(item.get("company"), dict) else None
            nome = item.get("name") or "Entrega"
            opcoes.append({
                "servico_id": str(item.get("id")),
                "nome": f"{empresa} {nome}".strip() if empresa else nome,
                "transportadora": empresa,
                "preco": preco,
                "prazo_min": prazo_min,
                "prazo_max": prazo_max,
            })
        if not opcoes:
            raise MelhorEnvioError("Nenhuma opção de frete disponível para este CEP.")
        opcoes.sort(key=lambda opcao: opcao["preco"])
        return opcoes

    # ------------------------------------------------------------------
    # Etiqueta: carrinho -> checkout -> generate -> print -> tracking
    # Contratos conforme docs.melhorenvio.com.br/reference
    # (inserir-fretes-no-carrinho, compra-de-fretes-1,
    #  geracao-de-etiquetas, impressao-de-etiquetas, rastreio-de-envios).
    # ------------------------------------------------------------------
    @staticmethod
    def _pessoa(nome, email, telefone, documento, endereco, numero,
                complemento, bairro, cidade, uf, cep, inscricao=None):
        documento = _somente_digitos(documento)
        pessoa = {
            "name": nome,
            "email": email,
            "phone": _somente_digitos(telefone),
            "address": endereco,
            "complement": complemento or "",
            "number": str(numero or ""),
            "district": bairro,
            "city": cidade,
            "postal_code": _somente_digitos(cep),
            "state_abbr": (uf or "").upper(),
        }
        if len(documento) == 14:
            pessoa["company_document"] = documento
        else:
            pessoa["document"] = documento
        pessoa["state_register"] = inscricao or "ISENTO"
        return pessoa

    @staticmethod
    def _payload_carrinho(pedido):
        cfg = current_app.config
        servico = str(pedido.frete_servico_id or "")
        if not servico.isdigit():
            raise MelhorEnvioError(
                "Pedido sem serviço Melhor Envio válido para etiqueta "
                "(retirada/frete padrão não geram etiqueta)."
            )
        endereco = pedido.endereco_entrega or {}
        usuario = pedido.usuario
        remetente = {
            "nome": cfg.get("MELHOR_ENVIO_REMETENTE_NOME"),
            "documento": cfg.get("MELHOR_ENVIO_REMETENTE_DOCUMENTO"),
            "email": cfg.get("MELHOR_ENVIO_REMETENTE_EMAIL"),
            "telefone": cfg.get("MELHOR_ENVIO_REMETENTE_TELEFONE"),
            "logradouro": cfg.get("MELHOR_ENVIO_REMETENTE_LOGRADOURO"),
            "numero": cfg.get("MELHOR_ENVIO_REMETENTE_NUMERO"),
            "bairro": cfg.get("MELHOR_ENVIO_REMETENTE_BAIRRO"),
            "cidade": cfg.get("MELHOR_ENVIO_REMETENTE_CIDADE"),
            "uf": cfg.get("MELHOR_ENVIO_REMETENTE_UF"),
            "cep": cfg.get("MELHOR_ENVIO_CEP_ORIGEM"),
        }
        faltando = [k for k, v in remetente.items() if not str(v or "").strip()]
        if faltando:
            raise MelhorEnvioError(
                "Remetente Melhor Envio incompleto no servidor: "
                + ", ".join(faltando) + "."
            )
        destinatario = {
            # endereco["nome"] é o rótulo do endereço ("Casa"/"Trabalho"),
            # nunca o destinatário da etiqueta.
            "nome": (usuario.nome if usuario else None) or endereco.get("nome"),
            "documento": (endereco.get("documento") or endereco.get("cpf")
                          or (usuario.cpf if usuario else None)),
            "email": endereco.get("email") or (usuario.email if usuario else None),
            "telefone": (endereco.get("telefone")
                         or (usuario.telefone if usuario else None)),
            "logradouro": endereco.get("logradouro"),
            "numero": endereco.get("numero"),
            "bairro": endereco.get("bairro"),
            "cidade": endereco.get("cidade"),
            "uf": endereco.get("estado") or endereco.get("uf"),
            "cep": endereco.get("cep"),
        }
        faltando = [k for k, v in destinatario.items() if not str(v or "").strip()]
        if len(_somente_digitos(destinatario.get("documento"))) not in (11, 14) \
                and "documento" not in faltando:
            faltando.append("documento")
        if faltando:
            raise MelhorEnvioError(
                "Destinatário incompleto para etiqueta: "
                + ", ".join(faltando) + "."
            )

        produtos, volumes_peso, alturas, larguras, comprimentos = [], 0.0, [], [], []
        valor_total = Decimal("0")
        for item in pedido.itens:
            produto = item.produto
            if produto is None:
                continue
            payload = _produto_payload(produto, item.quantidade)
            produtos.append({
                "name": produto.nome,
                "quantity": int(item.quantidade),
                "unitary_value": float(item.preco_unitario),
            })
            volumes_peso += payload["weight"] * int(item.quantidade)
            alturas.append(payload["height"])
            larguras.append(payload["width"])
            comprimentos.append(payload["length"])
            valor_total += Decimal(str(item.preco_unitario)) * item.quantidade
        if not produtos:
            raise MelhorEnvioError("Pedido sem itens para gerar etiqueta.")

        declaracao = bool(cfg.get("MELHOR_ENVIO_DECLARACAO_CONTEUDO", True))
        options = {
            "platform": "InNovaEcom",
            "insurance_value": float(valor_total),
            "receipt": False,
            "own_hand": False,
            "reverse": False,
            "tags": [{"tag": pedido.numero_pedido, "url": None}],
        }
        if declaracao:
            # Envio não comercial: sem invoice.key, declaração de conteúdo.
            options["non_commercial"] = True

        return {
            "service": int(servico),
            "from": MelhorEnvioService._pessoa(
                remetente["nome"], remetente["email"], remetente["telefone"],
                remetente["documento"], remetente["logradouro"],
                remetente["numero"], cfg.get("MELHOR_ENVIO_REMETENTE_COMPLEMENTO"),
                remetente["bairro"], remetente["cidade"], remetente["uf"],
                remetente["cep"],
                inscricao=(None if declaracao else
                           cfg.get("MELHOR_ENVIO_REMETENTE_INSCRICAO_ESTADUAL")),
            ),
            "to": {
                **MelhorEnvioService._pessoa(
                    destinatario["nome"], destinatario["email"],
                    destinatario["telefone"], destinatario["documento"],
                    destinatario["logradouro"], destinatario["numero"],
                    endereco.get("complemento"), destinatario["bairro"],
                    destinatario["cidade"], destinatario["uf"],
                    destinatario["cep"],
                ),
                "country_id": "BR",
            },
            "products": produtos,
            # Um volume consolidado (Correios não aceita múltiplos volumes).
            "volumes": [{
                "height": max(alturas), "width": max(larguras),
                "length": max(comprimentos),
                "weight": round(max(volumes_peso, 0.01), 3),
            }],
            "options": options,
        }

    @staticmethod
    def adicionar_carrinho(pedido):
        dados = MelhorEnvioService._post(
            "/api/v2/me/cart",
            MelhorEnvioService._payload_carrinho(pedido),
            "inserir etiqueta no carrinho",
        )
        etiqueta_id = dados.get("id") if isinstance(dados, dict) else None
        if not etiqueta_id:
            raise MelhorEnvioError("Melhor Envio não retornou o id da etiqueta.")
        return str(etiqueta_id)

    @staticmethod
    def comprar_etiqueta(etiqueta_id):
        return MelhorEnvioService._post(
            "/api/v2/me/shipment/checkout",
            {"orders": [str(etiqueta_id)]},
            "comprar etiqueta",
        )

    @staticmethod
    def gerar_etiqueta(etiqueta_id):
        return MelhorEnvioService._post(
            "/api/v2/me/shipment/generate",
            {"orders": [str(etiqueta_id)]},
            "gerar etiqueta",
        )

    @staticmethod
    def link_impressao(etiqueta_id):
        dados = MelhorEnvioService._post(
            "/api/v2/me/shipment/print",
            {"mode": "private", "orders": [str(etiqueta_id)]},
            "imprimir etiqueta",
        )
        url = dados.get("url") if isinstance(dados, dict) else None
        if not url:
            raise MelhorEnvioError("Melhor Envio não retornou o link da etiqueta.")
        return url

    @staticmethod
    def rastreio(etiqueta_id):
        """Retorna {status, codigo_rastreio} normalizados."""
        dados = MelhorEnvioService._post(
            "/api/v2/me/shipment/tracking",
            {"orders": [str(etiqueta_id)]},
            "consultar rastreio",
        )
        info = {}
        if isinstance(dados, dict):
            info = dados.get(str(etiqueta_id)) or dados
            if isinstance(info, dict) and "status" not in info:
                # Alguns formatos aninham por id dentro de outra chave.
                for valor in dados.values():
                    if isinstance(valor, dict) and valor.get("status"):
                        info = valor
                        break
        elif isinstance(dados, list) and dados:
            info = dados[0] if isinstance(dados[0], dict) else {}
        if not isinstance(info, dict) or not info.get("status"):
            raise MelhorEnvioError("Rastreio indisponível no Melhor Envio.")
        return {
            "status": str(info.get("status")),
            "codigo_rastreio": info.get("tracking") or info.get("tracking_code"),
        }
