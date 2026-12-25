"""Cliente HTTP mínimo para cobranças hospedadas pelo Asaas."""
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
import re

import requests
from flask import current_app


class AsaasError(RuntimeError):
    """Erro definitivo do gateway: nenhuma cobrança foi criada."""


class AsaasValidationError(AsaasError):
    """Erro corrigível pelo usuário/configuração, antes de criar cobrança."""


class AsaasInconclusiveError(AsaasError):
    """Falha sem resposta conclusiva: a cobrança pode ter sido criada.

    Quem chama não deve cancelar o pedido; deve conciliar pelo
    ``externalReference`` (número do pedido) antes de qualquer nova tentativa.
    """


class AsaasService:
    @staticmethod
    def _settings():
        api_key = current_app.config.get("ASAAS_API_KEY")
        base_url = current_app.config.get(
            "ASAAS_BASE_URL", "https://api-sandbox.asaas.com/v3"
        ).rstrip("/")
        if not api_key:
            raise AsaasValidationError("Gateway de pagamento não configurado.")
        if not base_url.startswith("https://"):
            raise AsaasValidationError("A URL do Asaas deve utilizar HTTPS.")
        return api_key, base_url

    @classmethod
    def _request(cls, method, path, *, payload=None, params=None, inconclusive=False):
        api_key, base_url = cls._settings()
        try:
            response = requests.request(
                method, f"{base_url}/{path.lstrip('/')}",
                json=payload, params=params,
                headers={
                    "access_token": api_key,
                    "Content-Type": "application/json",
                    "User-Agent": "InNovaEcom/1.0",
                },
                timeout=(5, 30),
            )
        except requests.RequestException as exc:
            current_app.logger.exception("Falha de comunicação com Asaas.")
            error = AsaasInconclusiveError if inconclusive else AsaasError
            raise error("Não foi possível comunicar com o gateway.") from exc
        if not response.ok:
            # O Asaas devolve {"errors": [{"code", "description"}]}: registrar
            # e, em erro de validação (400), mostrar a descrição ao usuário
            # em vez da mensagem genérica — sem isso o diagnóstico é cego.
            descricao = ""
            try:
                erros = (response.json() or {}).get("errors") or []
                descricao = "; ".join(
                    str(erro.get("description") or erro.get("code") or "")
                    for erro in erros if isinstance(erro, dict)
                ).strip("; ")
            except ValueError:
                pass
            current_app.logger.error(
                "Asaas retornou HTTP %s ao executar %s: %s",
                response.status_code, path, descricao or "(sem detalhe)",
            )
            if inconclusive and response.status_code >= 500:
                raise AsaasInconclusiveError(
                    "O gateway não respondeu de forma conclusiva."
                )
            if response.status_code == 400 and descricao:
                raise AsaasValidationError(
                    f"O gateway recusou o pagamento: {descricao}"
                )
            raise AsaasError("O gateway não conseguiu iniciar o pagamento.")
        try:
            return response.json()
        except ValueError as exc:
            error = AsaasInconclusiveError if inconclusive else AsaasError
            raise error("Resposta inválida recebida do gateway.") from exc

    @classmethod
    def _obter_ou_criar_cliente(cls, usuario, cpf_cnpj=None):
        reference = f"innovaecom-user-{usuario.id}"
        result = cls._request(
            "GET", "/customers", params={"externalReference": reference, "limit": 1}
        )
        # Documento informado no checkout prevalece sobre o gravado: um
        # CPF com dígito verificador errado salvo antes não pode travar
        # o cliente para sempre.
        informado = re.sub(r"\D", "", str(cpf_cnpj or ""))
        customers = result.get("data") or []
        if customers and customers[0].get("id"):
            customer_id = customers[0]["id"]
            atual = re.sub(r"\D", "", str(customers[0].get("cpfCnpj") or ""))
            if len(informado) in (11, 14) and informado != atual:
                cls._request(
                    "PUT", f"/customers/{customer_id}",
                    payload={"cpfCnpj": informado},
                )
            return customer_id

        cpf = informado or re.sub(r"\D", "", str(usuario.cpf or ""))
        if len(cpf) not in (11, 14):
            raise AsaasValidationError(
                "Informe um CPF ou CNPJ válido para cadastrar o pagador."
            )

        customer_payload = {
            "name": usuario.nome,
            "email": usuario.email,
            "cpfCnpj": cpf,
            "externalReference": reference,
        }
        if usuario.telefone:
            customer_payload["mobilePhone"] = usuario.telefone
        customer = cls._request("POST", "/customers", payload=customer_payload)
        customer_id = customer.get("id")
        if not customer_id:
            raise AsaasError("O gateway não retornou o identificador do cliente.")
        return customer_id

    @classmethod
    def buscar_cobranca_por_referencia(cls, numero_pedido):
        """Localiza cobrança já criada para o pedido (conciliação).

        Requer a permissão ``PAYMENT:READ`` na chave Asaas. Retorna
        ``{"payment_id", "invoice_url", "status"}`` ou ``None``.
        """
        result = cls._request(
            "GET", "/payments",
            params={"externalReference": numero_pedido, "limit": 10},
        )
        payments = [
            payment for payment in (result.get("data") or [])
            if payment.get("id") and payment.get("invoiceUrl")
            and str(payment.get("status", "")).upper() != "DELETED"
        ]
        if not payments:
            return None
        if len(payments) > 1:
            # Alerta: duas invoices pagáveis para o mesmo pedido indicam
            # corrida antiga ou criação manual; exige conferência/estorno.
            current_app.logger.error(
                "ALERTA: pedido %s possui %s cobranças ativas no Asaas; "
                "reutilizando a primeira e as demais devem ser excluídas/"
                "estornadas manualmente.",
                numero_pedido, len(payments),
            )
        payment = payments[0]
        return {
            "payment_id": payment["id"],
            "invoice_url": payment["invoiceUrl"],
            "status": payment.get("status"),
        }

    @classmethod
    def criar_cobranca_hospedada(cls, pedido, usuario, cpf_cnpj=None):
        """Cria cobrança UNDEFINED com seleção de PIX/cartão no Asaas.

        Idempotente por pedido: se já existir cobrança com o
        ``externalReference`` do pedido (ex.: criada numa tentativa cuja
        resposta se perdeu), ela é reutilizada em vez de duplicada.
        """
        existente = cls.buscar_cobranca_por_referencia(pedido.numero_pedido)
        if existente:
            return existente

        customer_id = cls._obter_ou_criar_cliente(usuario, cpf_cnpj)
        amount = Decimal(str(pedido.total)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        payment = cls._request(
            "POST", "/payments",
            payload={
                "customer": customer_id,
                "billingType": "UNDEFINED",
                "value": float(amount),
                "dueDate": (date.today() + timedelta(days=1)).isoformat(),
                "description": f"Pedido {pedido.numero_pedido} - InNovaEcom",
                "externalReference": pedido.numero_pedido,
            },
            inconclusive=True,
        )
        payment_id = payment.get("id")
        invoice_url = payment.get("invoiceUrl")
        if not payment_id or not invoice_url:
            raise AsaasInconclusiveError(
                "O gateway não retornou uma URL de pagamento válida."
            )
        return {"payment_id": payment_id, "invoice_url": invoice_url}

    @classmethod
    def excluir_cobranca(cls, payment_id):
        """Exclui/invalida uma cobrança ainda não paga (DELETE /payments/{id}).

        Usado ao cancelar/expirar pedido para a invoice antiga não poder
        ser paga depois. Cobrança já paga não é excluível pelo Asaas —
        quem chama trata o erro como best-effort.
        """
        return cls._request("DELETE", f"/payments/{payment_id}")

    @classmethod
    def solicitar_estorno(cls, payment_id, *, value=None, description=None):
        """Solicita estorno total ou parcial; a conclusão é confirmada por Webhook."""
        payload = {}
        if value is not None:
            payload["value"] = float(Decimal(str(value)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            ))
        if description:
            payload["description"] = str(description)[:500]
        # inconclusive: timeout/5xx pode ter processado o estorno; quem
        # chama não deve repetir sem conferir no Asaas (duplicaria).
        return cls._request(
            "POST", f"/payments/{payment_id}/refund",
            payload=payload, inconclusive=True,
        )
