from decimal import Decimal

from flask_jwt_extended import create_access_token

from app.extensions import db
from app.models.categoria import Categoria
from app.models.pedido import Pedido
from app.models.pedido_item import PedidoItem
from app.models.produto import Produto
from app.models.usuario import Usuario
from app.services.pedido_service import PedidoService


def test_auth_api_is_not_blocked_by_form_csrf(client):
    response = client.post("/api/auth/login", json={})

    assert response.status_code == 400
    assert b"Email e senha" in response.data


def test_cart_api_requires_authentication(client):
    response = client.get("/api/carrinho/")

    assert response.status_code == 401


def test_cart_write_api_requires_authentication(client):
    response = client.post(
        "/api/carrinho/",
        json={"produto_id": 1, "quantidade": 1},
    )

    assert response.status_code == 401


def test_admin_api_blueprint_is_registered_and_protected(client):
    response = client.get("/api/admin/dashboard/stats")

    assert response.status_code == 401


def test_order_creation_is_disabled_until_payment_integration(app, client):
    with app.app_context():
        token = create_access_token(identity="123")

    response = client.post(
        "/api/pedidos/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "endereco_entrega": {"cep": "14400000"},
            "metodo_pagamento": "cartao",
        },
    )

    assert response.status_code == 503


def test_web_checkout_is_explicitly_disabled(client):
    response = client.get("/checkout")

    assert response.status_code == 503
    assert b"temporariamente indispon" in response.data


def test_security_headers_are_present(client):
    response = client.get("/")

    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_customer_cannot_cancel_another_users_order_and_stock_is_restored_once(app):
    with app.app_context():
        owner = Usuario(nome="Dono", email="owner@example.test", senha_hash="unused")
        other = Usuario(nome="Outro", email="other@example.test", senha_hash="unused")
        category = Categoria(nome="Categoria teste", slug="categoria-teste")
        db.session.add_all([owner, other, category])
        db.session.flush()

        product = Produto(
            nome="Produto de teste",
            sku="TEST-ORDER-001",
            preco=Decimal("10.00"),
            categoria_id=category.id,
            estoque=3,
        )
        db.session.add(product)
        db.session.flush()

        order = Pedido(
            usuario_id=owner.id,
            subtotal=Decimal("20.00"),
            desconto=Decimal("0.00"),
            frete=Decimal("0.00"),
            total=Decimal("20.00"),
            endereco_entrega={"cep": "14400000"},
            status="pendente",
            status_pagamento="pendente",
        )
        db.session.add(order)
        db.session.flush()
        db.session.add(PedidoItem(
            pedido_id=order.id,
            produto_id=product.id,
            quantidade=2,
            preco_unitario=Decimal("10.00"),
            subtotal=Decimal("20.00"),
        ))
        db.session.commit()

        success, message = PedidoService.cancelar_pedido(order.id, other.id)
        assert not success
        assert message == "Pedido não encontrado"
        db.session.refresh(product)
        assert product.estoque == 3

        success, message = PedidoService.cancelar_pedido(order.id, owner.id)
        assert success
        db.session.refresh(product)
        assert product.estoque == 5

        success, message = PedidoService.cancelar_pedido(order.id, owner.id)
        assert not success
        db.session.refresh(product)
        assert product.estoque == 5


def test_health_endpoint_reports_database_status(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert payload["data"]["database"] == "healthy"
