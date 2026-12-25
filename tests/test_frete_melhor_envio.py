"""Cotação de frete Melhor Envio: normalização, fallback e recotação."""
from decimal import Decimal

import requests
from flask_jwt_extended import create_access_token

from app.extensions import db
from app.models.carrinho_item import CarrinhoItem
from app.models.categoria import Categoria
from app.models.pedido import Pedido
from app.models.produto import Produto
from app.models.usuario import Usuario
from app.services.frete_service import FreteService
from app.services.melhor_envio_service import MelhorEnvioService
from app.services.pedido_service import PedidoService

ENDERECO = {"cep": "14400000", "logradouro": "Rua Teste", "numero": "1",
            "bairro": "Centro", "cidade": "Franca", "estado": "SP"}

RESPOSTA_ME = [
    {"id": 2, "name": "SEDEX", "price": "45.90", "custom_price": "42.90",
     "delivery_time": 3, "custom_delivery_time": 3,
     "delivery_range": {"min": 2, "max": 3},
     "company": {"name": "Correios"}},
    {"id": 1, "name": "PAC", "price": "25.50", "custom_price": "25.50",
     "delivery_time": 7, "custom_delivery_time": 7,
     "delivery_range": {"min": 5, "max": 7},
     "company": {"name": "Correios"}},
    {"id": 3, "name": ".Package", "price": "0", "error": "CEP fora da área",
     "company": {"name": "Jadlog"}},
]


class _RespostaFake:
    status_code = 200

    def __init__(self, dados):
        self._dados = dados

    def json(self):
        return self._dados


def _habilitar(app):
    app.config.update(
        MELHOR_ENVIO_ENABLED=True,
        MELHOR_ENVIO_TOKEN="token-de-teste",
        MELHOR_ENVIO_CEP_ORIGEM="14400000",
        MELHOR_ENVIO_BASE_URL="https://sandbox.melhorenvio.com.br",
    )


def _mock_me(monkeypatch, dados=RESPOSTA_ME, capturado=None):
    def post(url, json=None, headers=None, timeout=None):
        if capturado is not None:
            capturado.update(url=url, json=json, headers=headers, timeout=timeout)
        return _RespostaFake(dados)
    monkeypatch.setattr(requests, "post", post)


def _produto(app, preco="50.00", sku="SKU-FRETE-1", **kwargs):
    with app.app_context():
        categoria = Categoria(nome=f"Cat {sku}", slug=f"cat-{sku.lower()}")
        db.session.add(categoria)
        db.session.flush()
        produto = Produto(nome="Produto", sku=sku, preco=Decimal(preco),
                          categoria_id=categoria.id, estoque=10, **kwargs)
        db.session.add(produto)
        db.session.commit()
        return produto.id


def _usuario_carrinho(app, produto_id, preco="50.00", quantidade=1):
    with app.app_context():
        usuario = Usuario(nome="Comprador", email="frete@example.test",
                          ativo=True, email_verificado=True)
        usuario.set_senha("SenhaForte123")
        db.session.add(usuario)
        db.session.flush()
        db.session.add(CarrinhoItem(
            usuario_id=usuario.id, produto_id=produto_id,
            quantidade=quantidade, preco_unitario=Decimal(preco),
        ))
        db.session.commit()
        token = create_access_token(identity=str(usuario.id))
        return usuario.id, {"Authorization": f"Bearer {token}"}


def test_cotacao_normalizada_ordenada_e_sem_erros(app, monkeypatch):
    _habilitar(app)
    capturado = {}
    _mock_me(monkeypatch, capturado=capturado)
    produto_id = _produto(app, peso=Decimal("0.500"),
                          dimensoes={"altura": 5, "largura": 20, "comprimento": 30})
    with app.app_context():
        produto = db.session.get(Produto, produto_id)
        opcoes = MelhorEnvioService.cotar("01310-100", [(produto, 2)])

    assert [o["servico_id"] for o in opcoes] == ["1", "2"]  # erro filtrado, por preço
    assert opcoes[0]["nome"] == "Correios PAC"
    assert opcoes[0]["preco"] == Decimal("25.50")
    assert (opcoes[0]["prazo_min"], opcoes[0]["prazo_max"]) == (5, 7)
    assert opcoes[1]["preco"] == Decimal("42.90")  # custom_price
    payload = capturado["json"]["products"][0]
    assert payload == {"id": str(produto_id), "width": 20, "height": 5,
                       "length": 30, "weight": 0.5,
                       "insurance_value": 100.0, "quantity": 2}
    assert capturado["json"]["to"] == {"postal_code": "01310100"}
    assert capturado["headers"]["Authorization"] == "Bearer token-de-teste"
    assert capturado["timeout"] == 8


def test_dimensoes_e_peso_padrao(app, monkeypatch):
    _habilitar(app)
    capturado = {}
    _mock_me(monkeypatch, capturado=capturado)
    produto_id = _produto(app)  # sem peso/dimensões
    with app.app_context():
        produto = db.session.get(Produto, produto_id)
        MelhorEnvioService.cotar("14400000", [(produto, 1)])
    payload = capturado["json"]["products"][0]
    assert payload["weight"] == 0.3
    assert (payload["height"], payload["width"], payload["length"]) == (10, 15, 20)


def test_fallback_quando_desabilitado(app):
    produto_id = _produto(app)
    with app.app_context():
        produto = db.session.get(Produto, produto_id)
        cotacao = FreteService.cotar_opcoes("14400000", [(produto, 1)], Decimal("50.00"))
    assert cotacao["fonte"] == "fixo"
    assert [o["servico_id"] for o in cotacao["opcoes"]] == ["retirada", "padrao"]
    assert cotacao["opcoes"][1]["preco"] == Decimal("15.00")


def test_fallback_quando_api_falha(app, monkeypatch):
    _habilitar(app)

    def post(*args, **kwargs):
        raise requests.ConnectionError("sem rede")
    monkeypatch.setattr(requests, "post", post)
    produto_id = _produto(app)
    with app.app_context():
        produto = db.session.get(Produto, produto_id)
        cotacao = FreteService.cotar_opcoes("14400000", [(produto, 1)], Decimal("50.00"))
    assert cotacao["fonte"] == "fixo"
    assert cotacao["opcoes"][-1]["nome"] == "Entrega padrão"


def test_frete_gratis_acima_do_minimo(app, monkeypatch):
    _habilitar(app)
    _mock_me(monkeypatch)
    produto_id = _produto(app, preco="250.00")
    with app.app_context():
        produto = db.session.get(Produto, produto_id)
        cotacao = FreteService.cotar_opcoes("14400000", [(produto, 1)], Decimal("250.00"))
    assert cotacao["frete_gratis_aplicado"] is True
    entregas = [o for o in cotacao["opcoes"] if o["servico_id"] != "retirada"]
    assert all(o["preco"] == Decimal("0.00") for o in entregas)
    assert entregas[0]["preco_original"] == Decimal("25.50")


def test_endpoint_exige_login_e_retorna_opcoes(app, client, monkeypatch):
    assert client.post("/api/frete/cotar", json={"cep": "14400000"}).status_code == 401
    _habilitar(app)
    _mock_me(monkeypatch)
    produto_id = _produto(app)
    _, headers = _usuario_carrinho(app, produto_id)
    resposta = client.post("/api/frete/cotar", headers=headers,
                           json={"cep": "14400-000"})
    assert resposta.status_code == 200
    dados = resposta.get_json()["data"]
    assert dados["fonte"] == "melhor_envio"
    assert [o["servico_id"] for o in dados["opcoes"]] == ["retirada", "1", "2"]
    assert dados["opcoes"][1]["preco"] == 25.50


def test_pedido_usa_preco_recotado_no_servidor(app, monkeypatch):
    _habilitar(app)
    _mock_me(monkeypatch)
    produto_id = _produto(app)
    usuario_id, _ = _usuario_carrinho(app, produto_id)
    with app.app_context():
        pedido, erro = PedidoService.criar_pedido(
            usuario_id=usuario_id, endereco_entrega=ENDERECO,
            metodo_pagamento="asaas", frete_servico_id="2",
        )
        assert erro is None
        # Preço do SEDEX recotado, não qualquer valor do cliente.
        assert pedido.frete == Decimal("42.90")
        assert pedido.tipo_frete == "Correios SEDEX"
        assert pedido.frete_servico_id == "2"
        assert pedido.prazo_entrega_dias == 3
        assert pedido.total == Decimal("92.90")
        assert Pedido.query.count() == 1


def test_pedido_retirada_gratis(app, monkeypatch):
    _habilitar(app)
    _mock_me(monkeypatch)
    produto_id = _produto(app)
    usuario_id, _ = _usuario_carrinho(app, produto_id)
    with app.app_context():
        pedido, erro = PedidoService.criar_pedido(
            usuario_id=usuario_id, endereco_entrega=ENDERECO,
            metodo_pagamento="asaas", frete_servico_id="retirada",
        )
        assert erro is None
        assert pedido.frete == Decimal("0.00")
        assert pedido.tipo_frete == "Retirada na loja"
        assert pedido.total == Decimal("50.00")
