"""Cadastro com dados de etiqueta: telefone + CPF/CNPJ obrigatórios."""
import re
from decimal import Decimal

import requests
from flask_jwt_extended import create_access_token

from app.extensions import db
from app.models.carrinho_item import CarrinhoItem
from app.models.categoria import Categoria
from app.models.pedido import Pedido
from app.models.pedido_item import PedidoItem
from app.models.produto import Produto
from app.models.usuario import Usuario
from app.services.asaas_service import AsaasService

SENHA = "SenhaForte123"
ENDERECO = {"cep": "14400000", "logradouro": "Rua Teste", "numero": "1",
            "bairro": "Centro", "cidade": "Franca", "estado": "SP"}


def _registrar(client, **extra):
    payload = {"nome": "Cliente Novo", "email": "novo@example.test",
               "senha": SENHA, "telefone": "(16) 99999-8888",
               "cpf_cnpj": "529.982.247-25"}
    payload.update(extra)
    return client.post("/api/auth/registro", json=payload)


def test_registro_sem_telefone_ou_documento_recusado(app, client):
    assert _registrar(client, telefone="").status_code == 400
    assert _registrar(client, telefone="123").status_code == 400
    assert _registrar(client, cpf_cnpj="").status_code == 400
    with app.app_context():
        assert Usuario.query.count() == 0


def test_registro_cpf_invalido_e_duplicado_recusado(app, client):
    invalido = _registrar(client, cpf_cnpj="52998224724")
    assert invalido.status_code == 400
    assert "CPF ou CNPJ válido" in invalido.get_json()["message"]

    assert _registrar(client).status_code == 201
    duplicado = _registrar(client, email="outro@example.test")
    assert duplicado.status_code == 400
    assert "já cadastrado" in duplicado.get_json()["message"]


def test_registro_completo_grava_normalizado(app, client):
    assert _registrar(client).status_code == 201
    with app.app_context():
        usuario = Usuario.query.one()
        assert usuario.telefone == "16999998888"
        assert usuario.cpf == "52998224725"


def _checkout_setup(app, monkeypatch, *, telefone=None, cpf=None):
    app.config["ASAAS_ENABLED"] = True
    with app.app_context():
        usuario = Usuario(nome="Legado", email="legado@example.test",
                          ativo=True, email_verificado=True,
                          telefone=telefone, cpf=cpf)
        usuario.set_senha(SENHA)
        categoria = Categoria(nome="Moda", slug="moda-cadastro")
        db.session.add_all([usuario, categoria])
        db.session.flush()
        produto = Produto(nome="Camiseta", sku="CAM-CAD",
                          preco=Decimal("50.00"), categoria_id=categoria.id,
                          estoque=3, ativo=True, slug="camiseta-cad")
        db.session.add(produto)
        db.session.flush()
        db.session.add(CarrinhoItem(usuario_id=usuario.id,
                                    produto_id=produto.id, quantidade=1,
                                    preco_unitario=Decimal("50.00")))
        db.session.commit()
        token = create_access_token(identity=str(usuario.id))
        usuario_id = usuario.id
    monkeypatch.setattr(
        AsaasService, "criar_cobranca_hospedada",
        staticmethod(lambda pedido, usuario, cpf_cnpj=None: {
            "payment_id": f"pay_{pedido.numero_pedido}",
            "invoice_url": "https://asaas.example.test/i/1",
        }),
    )
    return {"Authorization": f"Bearer {token}"}, usuario_id


def test_checkout_entrega_sem_telefone_recusa_e_com_telefone_grava(
        app, client, monkeypatch):
    headers, usuario_id = _checkout_setup(app, monkeypatch, cpf="52998224725")
    sem = client.post("/api/pedidos/checkout", headers=headers, json={
        "endereco_entrega": ENDERECO, "frete_servico_id": "padrao"})
    assert sem.status_code == 400
    assert "telefone" in sem.get_json()["message"]
    with app.app_context():
        assert Pedido.query.count() == 0

    com = client.post("/api/pedidos/checkout", headers=headers, json={
        "endereco_entrega": ENDERECO, "frete_servico_id": "padrao",
        "telefone": "(16) 98888-7777"})
    assert com.status_code == 201
    with app.app_context():
        assert db.session.get(Usuario, usuario_id).telefone == "16988887777"


def test_checkout_retirada_dispensa_telefone(app, client, monkeypatch):
    headers, _ = _checkout_setup(app, monkeypatch, cpf="52998224725")
    resposta = client.post("/api/pedidos/checkout", headers=headers, json={
        "endereco_entrega": ENDERECO, "frete_servico_id": "retirada"})
    assert resposta.status_code == 201


class _Resposta:
    def __init__(self, dados, status_code=200):
        self._dados, self.status_code = dados, status_code

    def json(self):
        return self._dados


def test_admin_etiqueta_com_telefone_informado(app, client, monkeypatch):
    app.config.update(
        MELHOR_ENVIO_ENABLED=True, MELHOR_ENVIO_TOKEN="token-teste",
        MELHOR_ENVIO_CEP_ORIGEM="14400000",
        MELHOR_ENVIO_BASE_URL="https://sandbox.melhorenvio.com.br",
        MELHOR_ENVIO_REMETENTE_NOME="InNovaIdeia",
        MELHOR_ENVIO_REMETENTE_DOCUMENTO="11222333000181",
        MELHOR_ENVIO_REMETENTE_EMAIL="loja@example.test",
        MELHOR_ENVIO_REMETENTE_TELEFONE="1633334444",
        MELHOR_ENVIO_REMETENTE_LOGRADOURO="Rua da Loja",
        MELHOR_ENVIO_REMETENTE_NUMERO="10",
        MELHOR_ENVIO_REMETENTE_BAIRRO="Centro",
        MELHOR_ENVIO_REMETENTE_CIDADE="Franca",
        MELHOR_ENVIO_REMETENTE_UF="SP",
        MELHOR_ENVIO_DECLARACAO_CONTEUDO=True,
    )
    with app.app_context():
        admin = Usuario(nome="Admin", email="admin-cad@example.test",
                        admin=True, ativo=True, email_verificado=True)
        admin.set_senha(SENHA)
        cliente = Usuario(nome="Cliente", email="cli-cad@example.test",
                          cpf="52998224725", ativo=True,
                          email_verificado=True)  # sem telefone
        cliente.set_senha(SENHA)
        categoria = Categoria(nome="Moda", slug="moda-cad-etq")
        db.session.add_all([admin, cliente, categoria])
        db.session.flush()
        produto = Produto(nome="Camiseta", sku="CAM-CAD-ETQ",
                          preco=Decimal("59.90"), categoria_id=categoria.id,
                          estoque=10, ativo=True, peso=Decimal("0.150"),
                          slug="camiseta-cad-etq")
        db.session.add(produto)
        db.session.flush()
        pedido = Pedido(usuario_id=cliente.id, status="confirmado",
                        status_pagamento="pago", subtotal=Decimal("59.90"),
                        frete=Decimal("25.50"), total=Decimal("85.40"),
                        endereco_entrega=ENDERECO, tipo_frete="Correios PAC",
                        frete_servico_id="1")
        db.session.add(pedido)
        db.session.flush()
        db.session.add(PedidoItem(pedido_id=pedido.id, produto_id=produto.id,
                                  quantidade=1,
                                  preco_unitario=Decimal("59.90")))
        db.session.commit()
        pedido_id, cliente_id = pedido.id, cliente.id

    token = re.search(r'name="csrf_token" value="([^"]+)"',
                      client.get("/admin/login").get_data(as_text=True)).group(1)
    assert client.post("/admin/login", data={
        "csrf_token": token, "email": "admin-cad@example.test",
        "senha": SENHA}).status_code == 302

    detalhe = client.get(f"/admin/pedidos/{pedido_id}").get_data(as_text=True)
    assert 'name="telefone_destinatario"' in detalhe

    chamadas = []

    def post(url, json=None, headers=None, timeout=None):
        chamadas.append((url, json))
        if url.endswith("/me/cart"):
            return _Resposta({"id": "etq-cad", "status": "pending"})
        if url.endswith("/shipment/checkout"):
            return _Resposta({"purchase": {"id": "compra-1"}})
        if url.endswith("/shipment/generate"):
            return _Resposta({"etq-cad": {"status": "generated"}})
        if url.endswith("/shipment/print"):
            return _Resposta({"url": "https://me.example.test/etq.pdf"})
        if url.endswith("/shipment/tracking"):
            return _Resposta({"etq-cad": {"status": "generated",
                                           "tracking": "AA1BR"}})
        raise AssertionError(url)

    monkeypatch.setattr(requests, "post", post)
    token = re.search(r'name="csrf_token" value="([^"]+)"',
                      client.get("/admin/produtos").get_data(as_text=True)).group(1)
    resposta = client.post(f"/admin/pedidos/{pedido_id}/etiqueta", data={
        "csrf_token": token, "telefone_destinatario": "(16) 99999-8888"})
    assert resposta.status_code == 302
    # A primeira chamada conclui a geração assíncrona; a segunda obtém o PDF.
    token = re.search(r'name="csrf_token" value="([^"]+)"',
                      client.get("/admin/produtos").get_data(as_text=True)).group(1)
    resposta = client.post(f"/admin/pedidos/{pedido_id}/etiqueta",
                           data={"csrf_token": token})
    assert resposta.status_code == 302
    with app.app_context():
        assert db.session.get(Usuario, cliente_id).telefone == "16999998888"
        assert db.session.get(Pedido, pedido_id).etiqueta_id == "etq-cad"
    payload = chamadas[0][1]
    assert payload["to"]["phone"] == "16999998888"
