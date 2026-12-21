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


def _create_user(app, email, is_admin=False):
    with app.app_context():
        user = Usuario(
            nome="Administrador" if is_admin else "Cliente de Teste",
            email=email,
            admin=is_admin,
            ativo=True,
            email_verificado=True,
        )
        user.set_senha("SenhaForte123")
        db.session.add(user)
        db.session.commit()
        return user.id


def _csrf_token(client, path="/admin/login"):
    import re

    response = client.get(path)
    assert response.status_code == 200
    match = re.search(
        r'name="csrf_token" value="([^"]+)"',
        response.get_data(as_text=True),
    )
    assert match, "Token CSRF não foi renderizado no formulário administrativo."
    return match.group(1)


def test_admin_pages_redirect_to_dedicated_login(client):
    response = client.get("/admin/dashboard")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/admin/login")


def test_admin_login_rejects_regular_users_without_creating_admin_session(app, client):
    _create_user(app, "customer@example.test", is_admin=False)
    token = _csrf_token(client)

    response = client.post(
        "/admin/login",
        data={
            "csrf_token": token,
            "email": "customer@example.test",
            "senha": "SenhaForte123",
        },
    )

    assert response.status_code == 403
    with client.session_transaction() as browser_session:
        assert "admin_user_id" not in browser_session


def test_admin_login_creates_session_and_opens_dashboard(app, client):
    _create_user(app, "admin@example.test", is_admin=True)
    token = _csrf_token(client)

    response = client.post(
        "/admin/login",
        data={
            "csrf_token": token,
            "email": "admin@example.test",
            "senha": "SenhaForte123",
        },
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/admin/dashboard")
    with client.session_transaction() as browser_session:
        assert browser_session.get("admin_user_id") is not None
        assert browser_session.permanent is True

    dashboard = client.get("/admin/dashboard")
    assert dashboard.status_code == 200


def test_admin_login_requires_csrf_token(client):
    response = client.post(
        "/admin/login",
        data={"email": "admin@example.test", "senha": "SenhaForte123"},
    )

    assert response.status_code == 400


def test_admin_logout_clears_session(app, client):
    user_id = _create_user(app, "logout-admin@example.test", is_admin=True)
    with client.session_transaction() as browser_session:
        browser_session["admin_user_id"] = user_id

    token = _csrf_token(client, path="/admin/dashboard")
    response = client.post("/admin/logout", data={"csrf_token": token})

    assert response.status_code == 302
    with client.session_transaction() as browser_session:
        assert "admin_user_id" not in browser_session


def test_login_issues_jwt_with_string_subject_and_profile_can_be_loaded(app, client):
    _create_user(app, "jwt-user@example.test", is_admin=False)

    login = client.post(
        "/api/auth/login",
        json={"email": "jwt-user@example.test", "senha": "SenhaForte123"},
    )
    assert login.status_code == 200
    token = login.get_json()["data"]["access_token"]

    profile = client.get(
        "/api/usuario/perfil",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert profile.status_code == 200
    assert profile.get_json()["data"]["email"] == "jwt-user@example.test"


def test_deactivated_admin_session_is_rejected_and_cleared(app, client):
    user_id = _create_user(app, "disabled-admin@example.test", is_admin=True)
    with app.app_context():
        usuario = Usuario.query.get(user_id)
        usuario.ativo = False
        db.session.commit()

    with client.session_transaction() as browser_session:
        browser_session["admin_user_id"] = user_id

    response = client.get("/admin/dashboard")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/admin/login")
    with client.session_transaction() as browser_session:
        assert "admin_user_id" not in browser_session


def test_regular_user_cannot_access_administrative_api(app, client):
    user_id = _create_user(app, "api-customer@example.test", is_admin=False)
    with app.app_context():
        token = create_access_token(identity=str(user_id))

    response = client.get(
        "/api/admin/dashboard/stats",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
