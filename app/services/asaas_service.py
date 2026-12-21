"""Cliente HTTP mínimo para cobranças hospedadas pelo Asaas.

Os dados do cartão nunca passam pela aplicação: o comprador escolhe PIX ou
cartão na página segura de pagamento hospedada pelo Asaas.
"""
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

import requests
from flask import current_app


class AsaasError(RuntimeError):
    """Erro controlado na comunicação com o gateway."""


class AsaasService:
    @staticmethod
    def _settings():
        api_key = current_app.config.get("ASAAS_API_KEY")
        base_url = current_app.config.get(
            "ASAAS_BASE_URL", "https://api-sandbox.asaas.com/v3"
        ).rstrip("/")
        if not api_key:
            raise AsaasError("Gateway de pagamento não configurado.")
        if not base_url.startswith("https://"):
            raise AsaasError("A URL do Asaas deve utilizar HTTPS.")
        return api_key, base_url

    @classmethod
    def _request(cls, method, path, *, payload=None):
        api_key, base_url = cls._settings()
        try:
            response = requests.request(
                method,
                f"{base_url}/{path.lstrip('/')}",
                json=payload,
                headers={
                    "access_token": api_key,
                    "Content-Type": "application/json",
                    "User-Agent": "InNovaEcom/1.0",
                },
                timeout=(5, 30),
            )
        except requests.RequestException as exc:
            current_app.logger.exception("Falha de comunicação com Asaas.")
            raise AsaasError("Não foi possível comunicar com o gateway.") from exc

        if not response.ok:
            current_app.logger.error(
                "Asaas retornou HTTP %s ao executar %s.",
                response.status_code,
                path,
            )
            raise AsaasError("O gateway não conseguiu iniciar o pagamento.")
        try:
            return response.json()
        except ValueError as exc:
            raise AsaasError("Resposta inválida recebida do gateway.") from exc

    @classmethod
    def criar_cobranca_hospedada(cls, pedido, usuario):
        """Cria cliente e cobrança UNDEFINED com seleção de PIX/cartão no Asaas."""
        customer_payload = {
            "name": usuario.nome,
            "email": usuario.email,
            "externalReference": f"innovaecom-user-{usuario.id}",
        }
        if usuario.cpf:
            customer_payload["cpfCnpj"] = usuario.cpf
        if usuario.telefone:
            customer_payload["mobilePhone"] = usuario.telefone

        customer = cls._request("POST", "/customers", payload=customer_payload)
        customer_id = customer.get("id")
        if not customer_id:
            raise AsaasError("O gateway não retornou o identificador do cliente.")

        amount = Decimal(str(pedido.total)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        payment = cls._request(
            "POST",
            "/payments",
            payload={
                "customer": customer_id,
                "billingType": "UNDEFINED",
                "value": float(amount),
                "dueDate": (date.today() + timedelta(days=1)).isoformat(),
                "description": f"Pedido {pedido.numero_pedido} - InNovaEcom",
                "externalReference": pedido.numero_pedido,
            },
        )
        payment_id = payment.get("id")
        invoice_url = payment.get("invoiceUrl")
        if not payment_id or not invoice_url:
            raise AsaasError("O gateway não retornou uma URL de pagamento válida.")
        return {"payment_id": payment_id, "invoice_url": invoice_url}
