from decimal import Decimal

from flask_jwt_extended import create_access_token

from app.extensions import db
from app.models.pedido import Pedido
from app.models.usuario import Usuario
from app.services.asaas_service import AsaasService


def _admin_order(app):
    with app.app_context():
        admin = Usuario(
            nome="Admin Financeiro",
            email="admin-refund@example.test",
            senha_hash="unused",
            ativo=True,
            admin=True,
        )
        db.session.add(admin)
        db.session.flush()
        pedido = Pedido(
            usuario_id=admin.id,
            subtotal=Decimal("80.00"),
            desconto=Decimal("0.00"),
            frete=Decimal("0.00"),
            total=Decimal("80.00"),
            endereco_entrega={"cep": "14400000"},
            metodo_pagamento="asaas",
            status="confirmado",
            status_pagamento="pago",
            transacao_id="pay_refund_123",
        )
        db.session.add(pedido)
        db.session.commit()
        token = create_access_token(identity=str(admin.id))
        return pedido.id, token


def test_admin_refund_endpoint_requires_admin_jwt(client):
    response = client.post(
        "/api/admin/pedidos/1/estorno",
        json={"descricao": "Solicitação do cliente"},
    )
    assert response.status_code == 401


def test_admin_can_request_partial_asaas_refund(app, client, monkeypatch):
    pedido_id, token = _admin_order(app)
    calls = {}

    def fake_refund(payment_id, *, value=None, description=None):
        calls.update(payment_id=payment_id, value=value, description=description)
        return {"id": "ref_123", "status": "PENDING"}

    monkeypatch.setattr(AsaasService, "solicitar_estorno", fake_refund)
    response = client.post(
        f"/api/admin/pedidos/{pedido_id}/estorno",
        headers={"Authorization": f"Bearer {token}"},
        json={"valor": "25.50", "descricao": "Devolução parcial"},
    )

    assert response.status_code == 202
    assert calls["payment_id"] == "pay_refund_123"
    assert calls["value"] == Decimal("25.50")
    assert calls["description"] == "Devolução parcial"
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.status_pagamento == "estorno_solicitado"


def test_admin_refund_rejects_amount_above_order_total(app, client, monkeypatch):
    pedido_id, token = _admin_order(app)
    monkeypatch.setattr(
        AsaasService, "solicitar_estorno",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("não deve chamar o gateway")),
    )
    response = client.post(
        f"/api/admin/pedidos/{pedido_id}/estorno",
        headers={"Authorization": f"Bearer {token}"},
        json={"valor": "100.00", "descricao": "Devolução acima do pedido"},
    )
    assert response.status_code == 400



def test_admin_session_can_request_full_refund_from_order_page(app, client, monkeypatch):
    with app.app_context():
        admin = Usuario(
            nome="Admin Web", email="admin-web-refund@example.test",
            senha_hash="unused", ativo=True, admin=True,
        )
        db.session.add(admin)
        db.session.flush()
        pedido = Pedido(
            usuario_id=admin.id, subtotal=Decimal("80.00"),
            desconto=Decimal("0.00"), frete=Decimal("0.00"),
            total=Decimal("80.00"), endereco_entrega={"cep": "14400000"},
            metodo_pagamento="asaas", status="confirmado",
            status_pagamento="pago", transacao_id="pay_web_refund_1",
        )
        db.session.add(pedido)
        db.session.commit()
        pedido_id = pedido.id
        admin_id = admin.id

    app.config["WTF_CSRF_ENABLED"] = False
    with client.session_transaction() as session:
        session["admin_user_id"] = admin_id

    calls = {}
    monkeypatch.setattr(
        AsaasService, "solicitar_estorno",
        lambda payment_id, **kwargs: calls.update(payment_id=payment_id, **kwargs) or {"status": "PENDING"},
    )
    response = client.post(
        f"/admin/pedidos/{pedido_id}/estorno",
        data={"descricao": "Cancelamento solicitado pelo comprador", "valor": ""},
    )
    assert response.status_code == 302
    assert calls["payment_id"] == "pay_web_refund_1"
    assert calls["value"] is None
    with app.app_context():
        assert db.session.get(Pedido, pedido_id).status_pagamento == "estorno_solicitado"
