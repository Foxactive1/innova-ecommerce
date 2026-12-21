from decimal import Decimal

from app.extensions import db
from app.models.asaas_webhook_event import AsaasWebhookEvent
from app.models.pedido import Pedido
from app.models.usuario import Usuario


def _order(app, status="pendente", payment_status="pendente"):
    with app.app_context():
        user = Usuario(nome="Cliente Webhook", email="webhook@example.test",
                       senha_hash="unused", ativo=True)
        db.session.add(user)
        db.session.flush()
        order = Pedido(
            usuario_id=user.id, subtotal=Decimal("50.00"),
            desconto=Decimal("0.00"), frete=Decimal("0.00"),
            total=Decimal("50.00"), endereco_entrega={"cep": "14400000"},
            metodo_pagamento="asaas", status=status,
            status_pagamento=payment_status, transacao_id="pay_test_123",
        )
        db.session.add(order)
        db.session.commit()
        return order.id


def _send(client, app, event_id, event_type, status):
    token = app.config["ASAAS_WEBHOOK_TOKEN"]
    return client.post(
        "/api/webhooks/asaas",
        json={"id": event_id, "event": event_type,
              "payment": {"id": "pay_test_123", "status": status}},
        headers={"asaas-access-token": token},
    )


def test_asaas_webhook_rejects_missing_or_invalid_token(app, client):
    app.config["ASAAS_WEBHOOK_TOKEN"] = "token-de-webhook-com-mais-de-32-caracteres"
    response = client.post(
        "/api/webhooks/asaas",
        json={"id": "evt_1", "event": "PAYMENT_RECEIVED",
              "payment": {"id": "pay_test_123"}},
        headers={"asaas-access-token": "token-incorreto"},
    )
    assert response.status_code == 401


def test_asaas_webhook_marks_order_paid_and_is_idempotent(app, client):
    order_id = _order(app)
    app.config["ASAAS_WEBHOOK_TOKEN"] = "token-de-webhook-com-mais-de-32-caracteres"
    first = _send(client, app, "evt_paid_001", "PAYMENT_RECEIVED", "RECEIVED")
    second = _send(client, app, "evt_paid_001", "PAYMENT_RECEIVED", "RECEIVED")
    assert first.status_code == 200
    assert second.status_code == 200
    assert second.get_json()["duplicate"] is True
    with app.app_context():
        order = db.session.get(Pedido, order_id)
        assert order.status_pagamento == "pago"
        assert order.status == "confirmado"
        assert AsaasWebhookEvent.query.filter_by(event_id="evt_paid_001").count() == 1


def test_late_overdue_event_does_not_downgrade_paid_order(app, client):
    order_id = _order(app, status="confirmado", payment_status="pago")
    app.config["ASAAS_WEBHOOK_TOKEN"] = "token-de-webhook-com-mais-de-32-caracteres"
    response = _send(client, app, "evt_overdue_late", "PAYMENT_OVERDUE", "OVERDUE")
    assert response.status_code == 200
    with app.app_context():
        order = db.session.get(Pedido, order_id)
        assert order.status_pagamento == "pago"
        assert order.status == "confirmado"


def test_payment_received_for_cancelled_order_requires_manual_review(app, client):
    order_id = _order(app, status="cancelado", payment_status="falhou")
    app.config["ASAAS_WEBHOOK_TOKEN"] = "token-de-webhook-com-mais-de-32-caracteres"
    response = _send(client, app, "evt_cancelled_paid", "PAYMENT_RECEIVED", "RECEIVED")
    assert response.status_code == 200
    with app.app_context():
        order = db.session.get(Pedido, order_id)
        assert order.status_pagamento == "pago"
        assert order.status == "revisao_pagamento"


def test_refund_event_updates_previously_paid_order(app, client):
    order_id = _order(app, status="confirmado", payment_status="pago")
    app.config["ASAAS_WEBHOOK_TOKEN"] = "token-de-webhook-com-mais-de-32-caracteres"
    response = _send(client, app, "evt_refund_001", "PAYMENT_REFUNDED", "REFUNDED")
    assert response.status_code == 200
    with app.app_context():
        order = db.session.get(Pedido, order_id)
        assert order.status_pagamento == "estornado"



def test_refund_in_progress_and_denied_events_are_tracked(app, client):
    order_id = _order(app, status="confirmado", payment_status="estorno_solicitado")
    app.config["ASAAS_WEBHOOK_TOKEN"] = "token-de-webhook-com-mais-de-32-caracteres"
    progress = _send(client, app, "evt_refund_progress", "PAYMENT_REFUND_IN_PROGRESS", "REFUND_IN_PROGRESS")
    assert progress.status_code == 200
    with app.app_context():
        order = db.session.get(Pedido, order_id)
        assert order.status_pagamento == "estorno_em_processamento"

    denied = _send(client, app, "evt_refund_denied", "PAYMENT_REFUND_DENIED", "RECEIVED")
    assert denied.status_code == 200
    with app.app_context():
        order = db.session.get(Pedido, order_id)
        assert order.status_pagamento == "pago"
