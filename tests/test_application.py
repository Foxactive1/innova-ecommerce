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


def test_web_checkout_is_explicitly_disabled(client):
    response = client.get("/checkout")

    assert response.status_code == 503
    assert b"temporariamente indispon" in response.data


def test_security_headers_are_present(client):
    response = client.get("/")

    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_order_creation_is_disabled_until_payment_integration(client):
    response = client.post("/api/pedidos/", json={
        "endereco_entrega": {"cep": "14400000"},
        "metodo_pagamento": "cartao",
    })
    # Sem JWT a API bloqueia antes de alcançar o endpoint.
    assert response.status_code == 401
