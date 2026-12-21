from decimal import Decimal

from app.extensions import db
from app.models.asaas_webhook_event import AsaasWebhookEvent
from app.models.pedido import Pedido
from app.models.usuario import Usuario


def _order(app):
    with app.app_context():
        user = Usuario(
            nome="Cliente Webhook",
            email="webhook@example.test",
            senha_hash="unused",
            ativo=True,
        )
        db.session.add(user)
        db.session.flush()
        order = Pedido(
            usuario_id=user.id,
            subtotal=Decimal("50.00"),
            desconto=Decimal("0.00"),
            frete=Decimal("0.00"),
            total=Decimal("50.00"),
            endereco_entrega={"cep": "14400000"},
            metodo_pagamento="asaas",
            status="pendente",
            status_pagamento="pendente",
            transacao_id="pay_test_123",
        )
        db.session.add(order)
        db.session.commit()
        return order.id


def test_asaas_webhook_rejects_missing_or_invalid_token(app, client):
    app.config["ASAAS_WEBHOOK_TOKEN"] = "token-de-webhook-com-mais-de-32-caracteres"
    response = client.post(
        "/api/webhooks/asaas",
        json={"id": "evt_1", "event": "PAYMENT_RECEIVED", "payment": {"id": "pay_test_123"}},
        headers={"asaas-access-token": "token-incorreto"},
    )
    assert response.status_code == 401


def test_asaas_webhook_marks_order_paid_and_is_idempotent(app, client):
    order_id = _order(app)
    app.config["ASAAS_WEBHOOK_TOKEN"] = "token-de-webhook-com-mais-de-32-caracteres"
    payload = {
        "id": "evt_paid_001",
        "event": "PAYMENT_RECEIVED",
        "payment": {
            "id": "pay_test_123",
            "status": "RECEIVED",
            "externalReference": "not-used-in-this-test",
        },
    }
    headers = {"asaas-access-token": app.config["ASAAS_WEBHOOK_TOKEN"]}

    first = client.post("/api/webhooks/asaas", json=payload, headers=headers)
    second = client.post("/api/webhooks/asaas", json=payload, headers=headers)

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.get_json()["duplicate"] is True
    with app.app_context():
        order = db.session.get(Pedido, order_id)
        assert order.status_pagamento == "pago"
        assert order.status == "confirmado"
        assert AsaasWebhookEvent.query.filter_by(event_id="evt_paid_001").count() == 1


def test_late_overdue_event_does_not_downgrade_paid_order(app, client):
    order_id = _order(app)
    app.config["ASAAS_WEBHOOK_TOKEN"] = "token-de-webhook-com-mais-de-32-caracteres"
    with app.app_context():
        order = db.session.get(Pedido, order_id)
        order.status_pagamento = "pago"
        order.status = "confirmado"
        db.session.commit()

    response = client.post(
        "/api/webhooks/asaas",
        json={
            "id": "evt_overdue_late",
            "event": "PAYMENT_OVERDUE",
            "payment": {"id": "pay_test_123", "status": "OVERDUE"},
        },
        headers={"asaas-access-token": app.config["ASAAS_WEBHOOK_TOKEN"]},
    )
    assert response.status_code == 200
    with app.app_context():
        order = db.session.get(Pedido, order_id)
        assert order.status_pagamento == "pago"
        assert order.status == "confirmado"
