"""Endpoints públicos de Webhooks dos provedores de pagamento."""
import hmac
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from flask import Blueprint, current_app, request
from sqlalchemy.exc import IntegrityError

from app.extensions import db, limiter
from app.models.asaas_webhook_event import AsaasWebhookEvent
from app.models.pedido import Pedido
from app.services.pedido_service import PedidoService

webhooks_bp = Blueprint("webhooks", __name__)

PAYMENT_EVENTS = {
    "PAYMENT_CONFIRMED",
    "PAYMENT_RECEIVED",
    "PAYMENT_OVERDUE",
    "PAYMENT_REFUNDED",
    "PAYMENT_PARTIALLY_REFUNDED",
    "PAYMENT_REFUND_IN_PROGRESS",
    "PAYMENT_REFUND_DENIED",
    "PAYMENT_DELETED",
    "PAYMENT_CREDIT_CARD_CAPTURE_REFUSED",
}


@webhooks_bp.route("/asaas", methods=["POST"])
@limiter.exempt
def asaas_webhook():
    expected = current_app.config.get("ASAAS_WEBHOOK_TOKEN", "")
    received = request.headers.get("asaas-access-token", "")
    if not expected or not received or not hmac.compare_digest(expected, received):
        return {"success": False, "message": "Não autorizado."}, 401

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return {"success": False, "message": "Payload inválido."}, 400

    event_id = payload.get("id")
    event_type = payload.get("event")
    payment = payload.get("payment") or {}
    payment_id = payment.get("id")
    if not isinstance(event_id, str) or not event_id or not isinstance(event_type, str):
        return {"success": False, "message": "Evento inválido."}, 400

    try:
        db.session.add(AsaasWebhookEvent(
            event_id=event_id[:160],
            event_type=event_type[:80],
            payment_id=str(payment_id)[:100] if payment_id else None,
            payment_status=str(payment.get("status", ""))[:40] or None,
        ))

        if event_type in PAYMENT_EVENTS and payment_id:
            pedido = Pedido.query.filter_by(transacao_id=payment_id).with_for_update().first()
            external_reference = payment.get("externalReference")
            if pedido is None and external_reference:
                pedido = Pedido.query.filter_by(
                    numero_pedido=external_reference
                ).with_for_update().first()
                if pedido and not pedido.transacao_id:
                    pedido.transacao_id = str(payment_id)

            if pedido:
                estado = pedido.status_pagamento
                # Valor divergente nunca confirma: vai para revisão manual.
                valor = payment.get("value")
                divergente = False
                if event_type in {"PAYMENT_RECEIVED", "PAYMENT_CONFIRMED"} \
                        and valor is not None:
                    try:
                        divergente = abs(
                            Decimal(str(valor)) - Decimal(str(pedido.total))
                        ) > Decimal("0.01")
                    except (InvalidOperation, ValueError):
                        divergente = True
                if divergente:
                    current_app.logger.error(
                        "ALERTA: webhook %s do pedido %s com valor %s "
                        "divergente do total %s; revisão manual.",
                        event_type, pedido.numero_pedido, valor, pedido.total,
                    )
                    if estado != "estornado":
                        pedido.status_pagamento = "revisao_pagamento"
                elif estado == "estornado":
                    pass  # terminal: evento tardio não ressuscita
                elif event_type == "PAYMENT_RECEIVED":
                    if estado not in {
                        "estorno_parcial", "estorno_solicitado",
                        "estorno_em_processamento",
                    }:
                        pedido.status_pagamento = "pago"
                        pedido.data_pagamento = (
                            pedido.data_pagamento
                            or datetime.now(timezone.utc)
                        )
                        if pedido.status == "cancelado":
                            pedido.status = "revisao_pagamento"
                        elif pedido.status == "pendente":
                            pedido.status = "confirmado"
                        # confirmado/processando/enviado/entregue não regridem
                elif event_type == "PAYMENT_CONFIRMED":
                    if estado in {"pendente", "vencido", "falhou",
                                  "revisao_pagamento"}:
                        pedido.status_pagamento = "confirmado"
                        if pedido.status == "pendente":
                            pedido.status = "confirmado"
                        elif pedido.status == "cancelado":
                            pedido.status = "revisao_pagamento"
                elif event_type == "PAYMENT_OVERDUE":
                    if estado in {"pendente", "falhou"}:
                        pedido.status_pagamento = "vencido"
                        # Libera a reserva; pagamento tardio cai em revisão.
                        PedidoService.devolver_estoque_e_cupom(pedido)
                elif event_type == "PAYMENT_REFUND_IN_PROGRESS":
                    if estado in {"pago", "confirmado", "estorno_parcial",
                                  "estorno_solicitado"}:
                        pedido.status_pagamento = "estorno_em_processamento"
                elif event_type == "PAYMENT_REFUND_DENIED":
                    if estado in {"estorno_solicitado",
                                  "estorno_em_processamento"}:
                        # Restaura pelo status real da cobrança no payload;
                        # sem ele, deriva de data_pagamento/status.
                        status_cobranca = str(
                            payment.get("status", "")
                        ).upper()
                        if status_cobranca == "RECEIVED" or (
                            not status_cobranca and pedido.data_pagamento
                        ):
                            pedido.status_pagamento = "pago"
                        else:
                            pedido.status_pagamento = "confirmado"
                elif event_type == "PAYMENT_REFUNDED":
                    pedido.status_pagamento = "estornado"
                    pedido.valor_estornado = Decimal(str(pedido.total))
                elif event_type == "PAYMENT_PARTIALLY_REFUNDED":
                    if estado != "estorno_parcial":
                        pedido.status_pagamento = "estorno_parcial"
                    reembolsado = payment.get("refundedValue")
                    if reembolsado is not None:
                        try:
                            pedido.valor_estornado = max(
                                Decimal(str(pedido.valor_estornado or 0)),
                                Decimal(str(reembolsado)),
                            )
                        except (InvalidOperation, ValueError):
                            pass
                elif event_type in {
                    "PAYMENT_DELETED", "PAYMENT_CREDIT_CARD_CAPTURE_REFUSED"
                }:
                    if estado in {"pendente", "vencido", "falhou"}:
                        pedido.status_pagamento = "falhou"
                        PedidoService.devolver_estoque_e_cupom(pedido)
                        if pedido.status == "pendente":
                            pedido.status = "cancelado"

        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return {"success": True, "duplicate": True}, 200
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Falha ao processar webhook Asaas.")
        return {"success": False, "message": "Falha ao persistir evento."}, 500

    return {"success": True}, 200
