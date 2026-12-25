"""Lote 3: travas (rate limit, idempotência, CPF) e deploy honesto."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

from app import create_app
from app.config import TestingConfig
from app.extensions import db
from app.models.cupom import Cupom
from app.models.pedido import Pedido
from app.services.asaas_service import AsaasService
from app.services.email_service import EmailService


def _app_rate_limit(monkeypatch):
    monkeypatch.setattr(TestingConfig, "RATELIMIT_ENABLED", True)
    monkeypatch.setattr(TestingConfig, "RATELIMIT_DEFAULT", "2 per hour")
    application = create_app("testing")
    application.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    with application.app_context():
        db.create_all()
    return application


def test_rate_limit_buckets_por_ip_real_e_isencoes(monkeypatch):
    application = _app_rate_limit(monkeypatch)
    client = application.test_client()
    ip1 = {"X-Forwarded-For": "203.0.113.10"}
    ip2 = {"X-Forwarded-For": "203.0.113.11"}
    assert client.get("/api/produtos/", headers=ip1).status_code == 200
    assert client.get("/api/produtos/", headers=ip1).status_code == 200
    assert client.get("/api/produtos/", headers=ip1).status_code == 429
    # Outro IP real (atrás do proxy) tem bucket próprio.
    assert client.get("/api/produtos/", headers=ip2).status_code == 200
    # Health e webhook isentos do limite default.
    for _ in range(5):
        assert client.get("/api/health", headers=ip1).status_code == 200
        assert client.post("/api/webhooks/asaas", json={},
                           headers=ip1).status_code == 401
    with application.app_context():
        db.session.remove()
        db.drop_all()


def test_proxyfix_proto_e_ip(app, client):
    @app.route("/__proxy_check")
    def proxy_check():
        from flask import request
        return {"remote": request.remote_addr, "secure": request.is_secure}

    response = client.get("/__proxy_check", headers={
        "X-Forwarded-For": "198.51.100.7",
        "X-Forwarded-Proto": "https",
    })
    assert response.get_json() == {"remote": "198.51.100.7", "secure": True}


def test_health_honesto(app, client):
    app.config.update(ASAAS_ENABLED=True, ASAAS_API_KEY=None,
                      MELHOR_ENVIO_ENABLED=True, MELHOR_ENVIO_TOKEN="tok",
                      MELHOR_ENVIO_CEP_ORIGEM=None)
    data = client.get("/api/health").get_json()["data"]
    assert data["payments_enabled"] is False
    assert data["shipping_enabled"] is False
    app.config.update(ASAAS_API_KEY="chave", MELHOR_ENVIO_CEP_ORIGEM="14400000")
    data = client.get("/api/health").get_json()["data"]
    assert data["payments_enabled"] is True
    assert data["shipping_enabled"] is True


def test_cpf_informado_prevalece_e_atualiza_cliente_asaas(app, monkeypatch):
    chamadas = []

    def fake_request(method, path, payload=None, params=None, inconclusive=False):
        chamadas.append((method, path, payload))
        if method == "GET":
            return {"data": [{"id": "cus_1", "cpfCnpj": "11111111111"}]}
        return {"id": "cus_1"}

    monkeypatch.setattr(AsaasService, "_request", classmethod(
        lambda cls, *a, **k: fake_request(*a, **k)))
    usuario = SimpleNamespace(id=7, nome="Cliente", email="c@example.test",
                              telefone=None, cpf="11111111111")
    with app.app_context():
        assert AsaasService._obter_ou_criar_cliente(
            usuario, cpf_cnpj="12345678901") == "cus_1"
    assert ("PUT", "/customers/cus_1", {"cpfCnpj": "12345678901"}) in chamadas


def test_email_producao_sem_base_url_nao_usa_host(app, client):
    app.config.update(ENV="production", PUBLIC_BASE_URL=None)
    usuario = SimpleNamespace(nome="Cliente", email="c@example.test")
    with app.test_request_context("/", headers={"Host": "atacante.example"}):
        assert EmailService.build_link("/redefinir-senha/x") is None
        assert EmailService.enviar_recuperacao_senha(usuario, "x") is False
    app.config.update(PUBLIC_BASE_URL="http://loja.example.test")
    with app.test_request_context("/"):
        assert EmailService.build_link("/x") is None  # produção exige https
    app.config.update(PUBLIC_BASE_URL="https://loja.example.test")
    with app.test_request_context("/"):
        assert EmailService.build_link("/x") == "https://loja.example.test/x"


def test_nulos_legados_pedido_e_cupom(app):
    with app.app_context():
        pedido = Pedido(subtotal=None, desconto=None, frete=None, total=None)
        data = pedido.to_dict(include_items=False)
        assert data["desconto"] == 0 and data["frete"] == 0
        agora = datetime.now(timezone.utc)
        cupom = Cupom(codigo="NULO", tipo="percentual", valor=Decimal("10"),
                      valor_minimo=None, usado=None, ativo=True,
                      data_inicio=agora - timedelta(days=1),
                      data_fim=agora + timedelta(days=1), limite_uso=5)
        assert cupom.esta_valido(Decimal("50"))[0] is True
        assert cupom.to_dict()["usado"] == 0


def test_paginacao_publica_com_teto(app, client):
    data = client.get("/api/produtos/?por_pagina=100000").get_json()["data"]
    assert data["por_pagina"] == 100


def test_checkout_rotaciona_chave_em_erro_definitivo(app, client):
    from pathlib import Path
    html = Path("app/templates/checkout/index.html").read_text()
    assert "[409, 502, 503].includes(response._status)" in html
    assert "response.data.retryable" in html
