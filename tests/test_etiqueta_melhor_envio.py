"""Etiqueta Melhor Envio: fluxo admin com HTTP mockado."""
import re
from decimal import Decimal

import requests

from app.extensions import db
from app.models.categoria import Categoria
from app.models.pedido import Pedido
from app.models.pedido_item import PedidoItem
from app.models.produto import Produto
from app.models.usuario import Usuario

ENDERECO = {"cep": "01310100", "logradouro": "Av. Paulista", "numero": "1000",
            "bairro": "Bela Vista", "cidade": "São Paulo", "estado": "SP"}


class _Resposta:
    def __init__(self, dados, status_code=200):
        self._dados, self.status_code = dados, status_code

    def json(self):
        return self._dados


def _configurar(app):
    app.config.update(
        MELHOR_ENVIO_ENABLED=True,
        MELHOR_ENVIO_TOKEN="token-teste",
        MELHOR_ENVIO_CEP_ORIGEM="14400000",
        MELHOR_ENVIO_BASE_URL="https://sandbox.melhorenvio.com.br",
        MELHOR_ENVIO_REMETENTE_NOME="InNovaIdeia",
        MELHOR_ENVIO_REMETENTE_DOCUMENTO="12345678901",
        MELHOR_ENVIO_REMETENTE_EMAIL="loja@example.test",
        MELHOR_ENVIO_REMETENTE_TELEFONE="16999998888",
        MELHOR_ENVIO_REMETENTE_LOGRADOURO="Rua da Loja",
        MELHOR_ENVIO_REMETENTE_NUMERO="10",
        MELHOR_ENVIO_REMETENTE_BAIRRO="Centro",
        MELHOR_ENVIO_REMETENTE_CIDADE="Franca",
        MELHOR_ENVIO_REMETENTE_UF="SP",
        MELHOR_ENVIO_DECLARACAO_CONTEUDO=True,
    )


def _admin_logado(app, client):
    with app.app_context():
        admin = Usuario(nome="Admin", email="admin@example.test", admin=True,
                        ativo=True, email_verificado=True)
        admin.set_senha("SenhaForte123")
        db.session.add(admin)
        db.session.commit()
    token = re.search(r'name="csrf_token" value="([^"]+)"',
                      client.get("/admin/login").get_data(as_text=True)).group(1)
    assert client.post("/admin/login", data={
        "csrf_token": token, "email": "admin@example.test",
        "senha": "SenhaForte123"}).status_code == 302


def _pedido(app, status_pagamento="pago", servico="1", cpf="52998224725"):
    with app.app_context():
        categoria = Categoria(nome="Moda", slug="moda-etiqueta")
        cliente = Usuario(nome="Cliente", email="cliente@example.test",
                          telefone="11988887777", cpf=cpf,
                          ativo=True, email_verificado=True)
        cliente.set_senha("SenhaForte123")
        db.session.add_all([categoria, cliente])
        db.session.flush()
        produto = Produto(nome="Camiseta", sku="CAM-ETQ", preco=Decimal("59.90"),
                          categoria_id=categoria.id, estoque=10,
                          peso=Decimal("0.150"),
                          dimensoes={"altura": 5, "largura": 25, "comprimento": 35})
        db.session.add(produto)
        db.session.flush()
        pedido = Pedido(usuario_id=cliente.id, status="confirmado",
                        status_pagamento=status_pagamento,
                        subtotal=Decimal("59.90"), frete=Decimal("25.50"),
                        total=Decimal("85.40"), endereco_entrega=ENDERECO,
                        tipo_frete="Correios PAC", frete_servico_id=servico)
        db.session.add(pedido)
        db.session.flush()
        db.session.add(PedidoItem(pedido_id=pedido.id, produto_id=produto.id,
                                  quantidade=1, preco_unitario=Decimal("59.90")))
        db.session.commit()
        return pedido.id


def _post(client, path):
    token = re.search(r'name="csrf_token" value="([^"]+)"',
                      client.get("/admin/produtos").get_data(as_text=True)).group(1)
    return client.post(path, data={"csrf_token": token})


def _mock_fluxo(monkeypatch, chamadas, rastreio_status="generated"):
    def post(url, json=None, headers=None, timeout=None):
        chamadas.append((url, json))
        if url.endswith("/me/cart"):
            return _Resposta({"id": "etq-123", "status": "pending"})
        if url.endswith("/shipment/checkout"):
            return _Resposta({"purchase": {"id": "compra-1"}})
        if url.endswith("/shipment/generate"):
            return _Resposta({"etq-123": {"status": "generated"}})
        if url.endswith("/shipment/print"):
            return _Resposta({"url": "https://sandbox.melhorenvio.com.br/etiqueta.pdf"})
        if url.endswith("/shipment/tracking"):
            return _Resposta({"etq-123": {"status": rastreio_status,
                                           "tracking": "AA123456789BR"}})
        raise AssertionError(url)
    monkeypatch.setattr(requests, "post", post)


def test_fluxo_completo_e_idempotencia(app, client, monkeypatch):
    _configurar(app)
    _admin_logado(app, client)
    pedido_id = _pedido(app)
    chamadas = []
    _mock_fluxo(monkeypatch, chamadas)

    assert _post(client, f"/admin/pedidos/{pedido_id}/etiqueta").status_code == 302
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.etiqueta_id == "etq-123"
        assert pedido.etiqueta_status == "gerada"
        assert pedido.etiqueta_url is None
        assert pedido.status == "confirmado"
    urls = [url for url, _ in chamadas]
    assert urls == [
        "https://sandbox.melhorenvio.com.br/api/v2/me/cart",
        "https://sandbox.melhorenvio.com.br/api/v2/me/shipment/checkout",
        "https://sandbox.melhorenvio.com.br/api/v2/me/shipment/generate",
    ]

    # A geração é assíncrona: em um segundo clique solicita o PDF,
    # sem repetir carrinho, checkout ou geração.
    assert _post(client, f"/admin/pedidos/{pedido_id}/etiqueta").status_code == 302
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.etiqueta_id == "etq-123"
        assert pedido.codigo_rastreio == "AA123456789BR"
        assert pedido.etiqueta_url.endswith("etiqueta.pdf")
        assert pedido.status == "processando"
    urls = [url for url, _ in chamadas]
    assert urls[-2:] == [
        "https://sandbox.melhorenvio.com.br/api/v2/me/shipment/print",
        "https://sandbox.melhorenvio.com.br/api/v2/me/shipment/tracking",
    ]
    payload = chamadas[0][1]
    assert payload["service"] == 1
    assert payload["from"]["city"] == "Franca"
    assert payload["to"]["postal_code"] == "01310100"
    assert payload["options"]["non_commercial"] is True
    assert "invoice" not in payload["options"]
    assert payload["volumes"][0]["weight"] == 0.15

    chamadas.clear()
    assert _post(client, f"/admin/pedidos/{pedido_id}/etiqueta").status_code == 302
    assert chamadas == []  # segundo clique não compra de novo


def test_recusa_nao_pago_e_retirada(app, client, monkeypatch):
    _configurar(app)
    _admin_logado(app, client)
    chamadas = []
    _mock_fluxo(monkeypatch, chamadas)
    nao_pago = _pedido(app, status_pagamento="pendente")
    _post(client, f"/admin/pedidos/{nao_pago}/etiqueta")
    assert chamadas == []


def test_erro_api_nao_salva(app, client, monkeypatch):
    _configurar(app)
    _admin_logado(app, client)
    pedido_id = _pedido(app)
    monkeypatch.setattr(requests, "post",
                        lambda *a, **k: _Resposta({"error": "saldo insuficiente"}, 422))
    resposta = _post(client, f"/admin/pedidos/{pedido_id}/etiqueta")
    assert resposta.status_code == 302
    with app.app_context():
        assert db.session.get(Pedido, pedido_id).etiqueta_id is None


def test_atualizar_rastreio_entregue(app, client, monkeypatch):
    _configurar(app)
    _admin_logado(app, client)
    pedido_id = _pedido(app)
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        pedido.etiqueta_id = "etq-123"
        pedido.status = "enviado"
        db.session.commit()
    _mock_fluxo(monkeypatch, [], rastreio_status="delivered")
    assert _post(client, f"/admin/pedidos/{pedido_id}/rastreio").status_code == 302
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.status == "entregue"
        assert pedido.data_entrega is not None
        assert pedido.codigo_rastreio == "AA123456789BR"


def test_etiqueta_documento_informado_no_admin(app, client, monkeypatch):
    """Cliente sem CPF salvo: admin informa no formulário e fica gravado."""
    _configurar(app)
    _admin_logado(app, client)
    pedido_id = _pedido(app, cpf=None)
    chamadas = []
    _mock_fluxo(monkeypatch, chamadas)
    token = re.search(r'name="csrf_token" value="([^"]+)"',
                      client.get("/admin/produtos").get_data(as_text=True)).group(1)
    response = client.post(f"/admin/pedidos/{pedido_id}/etiqueta", data={
        "csrf_token": token, "documento_destinatario": "529.982.247-25"})
    assert response.status_code == 302
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.etiqueta_id == "etq-123"
        assert pedido.usuario.cpf == "52998224725"


def test_etiqueta_documento_invalido_no_admin_nao_grava(app, client, monkeypatch):
    """Documento com tamanho inválido não é gravado nem chama a API."""
    _configurar(app)
    _admin_logado(app, client)
    pedido_id = _pedido(app, cpf=None)
    chamadas = []
    _mock_fluxo(monkeypatch, chamadas)
    token = re.search(r'name="csrf_token" value="([^"]+)"',
                      client.get("/admin/produtos").get_data(as_text=True)).group(1)
    response = client.post(f"/admin/pedidos/{pedido_id}/etiqueta", data={
        "csrf_token": token, "documento_destinatario": "1234567890"})
    assert response.status_code == 302
    assert chamadas == []
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.etiqueta_id is None
        assert pedido.usuario.cpf is None


def test_impressao_pendente_retorna_sem_recomprar(app, client, monkeypatch):
    """PDF ainda indisponível: mantém etapa gerada e permite tentar depois."""
    _configurar(app)
    _admin_logado(app, client)
    pedido_id = _pedido(app)
    chamadas = []
    tentativas_print = {"count": 0}

    def post(url, json=None, headers=None, timeout=None):
        chamadas.append((url, json))
        if url.endswith("/me/cart"):
            return _Resposta({"id": "etq-async", "status": "pending"})
        if url.endswith("/shipment/checkout"):
            return _Resposta({"purchase": {"id": "compra-async"}})
        if url.endswith("/shipment/generate"):
            return _Resposta({"etq-async": {"status": "generated"}})
        if url.endswith("/shipment/print"):
            tentativas_print["count"] += 1
            if tentativas_print["count"] == 1:
                return _Resposta({"message": "Etiqueta ainda em processamento"}, 422)
            return _Resposta({"url": "https://sandbox.melhorenvio.com.br/etq-async.pdf"})
        if url.endswith("/shipment/tracking"):
            return _Resposta({"etq-async": {"status": "generated",
                                             "tracking": "AAASYNCBR"}})
        raise AssertionError(url)

    monkeypatch.setattr(requests, "post", post)

    # Primeiro clique compra e solicita a geração, sem pedir impressão.
    _post(client, f"/admin/pedidos/{pedido_id}/etiqueta")
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.etiqueta_id == "etq-async"
        assert pedido.etiqueta_status == "gerada"
        assert pedido.etiqueta_url is None

    # A impressão ainda não está pronta: a etapa comprada/gerada permanece.
    _post(client, f"/admin/pedidos/{pedido_id}/etiqueta")
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.etiqueta_id == "etq-async"
        assert pedido.etiqueta_status == "gerada"
        assert pedido.etiqueta_url is None

    # Nova tentativa obtém o PDF sem nova compra ou geração.
    _post(client, f"/admin/pedidos/{pedido_id}/etiqueta")
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.etiqueta_url.endswith("etq-async.pdf")

    urls = [url for url, _ in chamadas]
    assert urls.count("https://sandbox.melhorenvio.com.br/api/v2/me/cart") == 1
    assert urls.count("https://sandbox.melhorenvio.com.br/api/v2/me/shipment/checkout") == 1
    assert urls.count("https://sandbox.melhorenvio.com.br/api/v2/me/shipment/generate") == 1
    assert urls.count("https://sandbox.melhorenvio.com.br/api/v2/me/shipment/print") == 2
