"""Endpoints públicos de Webhooks dos provedores de pagamento."""
import hmac
from datetime import datetime, timezone

from flask import Blueprint, current_app, request
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.asaas_webhook_event import AsaasWebhookEvent
from app.models.pedido import Pedido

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
                estados_estornados = {"estornado", "estorno_parcial"}
                if event_type == "PAYMENT_RECEIVED" and estado not in estados_estornados:
                    pedido.status_pagamento = "pago"
                    pedido.data_pagamento = datetime.now(timezone.utc)
                    pedido.status = (
                        "revisao_pagamento" if pedido.status == "cancelado" else "confirmado"
                    )
                elif event_type == "PAYMENT_CONFIRMED" and estado not in {
                    "pago", "estornado", "estorno_parcial"
                }:
                    pedido.status_pagamento = "confirmado"
                elif event_type == "PAYMENT_OVERDUE" and estado not in {
                    "confirmado", "pago", "estornado", "estorno_parcial"
                }:
                    pedido.status_pagamento = "vencido"
                elif event_type == "PAYMENT_REFUND_IN_PROGRESS":
                    pedido.status_pagamento = "estorno_em_processamento"
                elif event_type == "PAYMENT_REFUND_DENIED":
                    if estado in {"estorno_solicitado", "estorno_em_processamento"}:
                        pedido.status_pagamento = "pago"
                elif event_type == "PAYMENT_REFUNDED":
                    pedido.status_pagamento = "estornado"
                elif event_type == "PAYMENT_PARTIALLY_REFUNDED":
                    pedido.status_pagamento = "estorno_parcial"
                elif event_type in {
                    "PAYMENT_DELETED", "PAYMENT_CREDIT_CARD_CAPTURE_REFUSED"
                } and estado not in {
                    "confirmado", "pago", "estornado", "estorno_parcial"
                }:
                    pedido.status_pagamento = "falhou"

        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return {"success": True, "duplicate": True}, 200
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Falha ao processar webhook Asaas.")
        return {"success": False, "message": "Falha ao persistir evento."}, 500

    return {"success": True}, 200
