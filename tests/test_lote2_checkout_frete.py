"""Lote 2: checkout/frete — total exibido = cobrado, endereço, config,
total zero, etiqueta, parser de cotação e extras."""
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import requests
from flask_jwt_extended import create_access_token

from app.extensions import db
from app.models.carrinho_item import CarrinhoItem
from app.models.categoria import Categoria
from app.models.configuracao_sistema import ConfiguracaoSistema
from app.models.cupom import Cupom
from app.models.pedido import Pedido
from app.models.pedido_item import PedidoItem
from app.models.produto import Produto
from app.models.usuario import Usuario
from app.services.asaas_service import AsaasService
from app.services.frete_service import FreteService
from app.services.melhor_envio_service import MelhorEnvioService

ENDERECO = {"cep": "14400000", "logradouro": "Rua Teste", "numero": "1",
            "bairro": "Centro", "cidade": "Franca", "estado": "SP"}


def _setup(app, email="comprador2@example.test", sku="SKU-L2-1", preco="50.00"):
    app.config["ASAAS_ENABLED"] = True
    with app.app_context():
        usuario = Usuario(nome="Comprador Dois", email=email, ativo=True,
                          email_verificado=True, telefone="16999998888",
                          cpf="52998224725")
        usuario.set_senha("SenhaForte123")
        categoria = Categoria(nome=f"Categoria {sku}", slug=f"cat-{sku.lower()}")
        db.session.add_all([usuario, categoria])
        db.session.flush()
        produto = Produto(nome="Produto", sku=sku, preco=Decimal(preco),
                          categoria_id=categoria.id, estoque=3, ativo=True,
                          slug=f"produto-{sku.lower()}")
        db.session.add(produto)
        db.session.flush()
        db.session.add(CarrinhoItem(
            usuario_id=usuario.id, produto_id=produto.id,
            quantidade=1, preco_unitario=Decimal(preco),
        ))
        db.session.commit()
        token = create_access_token(identity=str(usuario.id))
        return {"Authorization": f"Bearer {token}"}, produto.id, usuario.id


def _gateway_ok(monkeypatch, chamadas=None):
    def criar(pedido, usuario, cpf_cnpj=None):
        if chamadas is not None:
            chamadas.append(pedido.numero_pedido)
        return {"payment_id": f"pay_{pedido.numero_pedido}",
                "invoice_url": "https://asaas.example.test/i/123"}
    monkeypatch.setattr(
        AsaasService, "criar_cobranca_hospedada", staticmethod(criar)
    )


def _checkout(client, headers, **payload):
    base = {"endereco_entrega": ENDERECO, "frete_servico_id": "padrao"}
    base.update(payload)
    return client.post("/api/pedidos/checkout", headers=headers, json=base)


# ------------------------------------------------------------------
# 7. Opção ausente/inválida e divergência de preço
# ------------------------------------------------------------------
def test_checkout_sem_opcao_de_frete_recusa_sem_criar_pedido(app, client, monkeypatch):
    headers, produto_id, _ = _setup(app)
    _gateway_ok(monkeypatch)
    resposta = client.post(
        "/api/pedidos/checkout", headers=headers,
        json={"endereco_entrega": ENDERECO},
    )
    assert resposta.status_code == 400
    assert "opção de entrega" in resposta.get_json()["message"]
    with app.app_context():
        assert Pedido.query.count() == 0
        assert db.session.get(Produto, produto_id).estoque == 3


def test_checkout_opcao_de_frete_invalida_recusa(app, client, monkeypatch):
    headers, _, _ = _setup(app)
    _gateway_ok(monkeypatch)
    resposta = _checkout(client, headers, frete_servico_id="999")
    assert resposta.status_code == 400
    with app.app_context():
        assert Pedido.query.count() == 0


def test_divergencia_de_preco_409_e_aceite_cobra_novo_total(app, client, monkeypatch):
    headers, _, _ = _setup(app)
    _gateway_ok(monkeypatch)
    # Exibido R$ 10, recotado (fixo) R$ 15: 409 sem criar pedido.
    resposta = _checkout(client, headers, frete_preco_esperado=10.00)
    assert resposta.status_code == 409
    dados = resposta.get_json()["data"]
    assert dados["codigo"] == "frete_preco_divergente"
    assert dados["frete"] == 15.00
    assert dados["total"] == 65.00
    assert dados["opcoes"]
    with app.app_context():
        assert Pedido.query.count() == 0

    aceite = _checkout(
        client, headers, frete_preco_esperado=15.00, aceitar_novo_preco=True,
    )
    assert aceite.status_code == 201
    with app.app_context():
        pedido = Pedido.query.one()
        assert pedido.frete == Decimal("15.00")
        assert pedido.total == Decimal("65.00")


# ------------------------------------------------------------------
# 13. Endereço incompleto
# ------------------------------------------------------------------
def test_endereco_so_com_cep_recusa_entrega_mas_aceita_retirada(
        app, client, monkeypatch):
    headers, _, _ = _setup(app)
    _gateway_ok(monkeypatch)
    resposta = _checkout(
        client, headers, endereco_entrega={"cep": "14400000"},
    )
    assert resposta.status_code == 400
    assert "logradouro" in resposta.get_json()["message"]

    retirada = _checkout(
        client, headers, endereco_entrega={"cep": "14400000"},
        frete_servico_id="retirada",
    )
    assert retirada.status_code == 201
    with app.app_context():
        assert Pedido.query.one().frete == Decimal("0.00")


def test_endereco_uf_invalida_recusa(app, client, monkeypatch):
    headers, _, _ = _setup(app)
    _gateway_ok(monkeypatch)
    resposta = _checkout(
        client, headers,
        endereco_entrega={**ENDERECO, "estado": "SPP"},
    )
    assert resposta.status_code == 400
    assert "UF" in resposta.get_json()["message"]


# ------------------------------------------------------------------
# 14. Config de frete inválida
# ------------------------------------------------------------------
def test_config_frete_invalida_cai_no_padrao_sem_quebrar(app):
    _, produto_id, _ = _setup(app)
    with app.app_context():
        db.session.add_all([
            ConfiguracaoSistema(chave="frete.gratis_acima_de", valor=None,
                                tipo="float"),
            ConfiguracaoSistema(chave="frete.valor_fixo", valor="abc",
                                tipo="float"),
        ])
        db.session.commit()
        produto = db.session.get(Produto, produto_id)
        cotacao = FreteService.cotar_opcoes(
            "14400000", [(produto, 1)], Decimal("50.00"),
        )
        padrao = [o for o in cotacao["opcoes"]
                  if o["servico_id"] == "padrao"][0]
        assert padrao["preco"] == Decimal("15.00")
        assert cotacao["frete_gratis_aplicado"] is False


def test_config_gratis_zero_nao_zera_frete_geral(app):
    _, produto_id, _ = _setup(app)
    with app.app_context():
        db.session.add(ConfiguracaoSistema(
            chave="frete.gratis_acima_de", valor="0", tipo="float",
        ))
        db.session.commit()
        produto = db.session.get(Produto, produto_id)
        cotacao = FreteService.cotar_opcoes(
            "14400000", [(produto, 1)], Decimal("1.00"),
        )
        assert cotacao["frete_gratis_aplicado"] is False


# ------------------------------------------------------------------
# 15. Total zero sem gateway
# ------------------------------------------------------------------
def test_total_zero_confirma_sem_chamar_gateway(app, client, monkeypatch):
    headers, _, _ = _setup(app)
    agora = datetime.now(timezone.utc)
    with app.app_context():
        db.session.add(Cupom(
            codigo="GRATIS100", tipo="percentual", valor=Decimal("100"),
            data_inicio=agora - timedelta(days=1),
            data_fim=agora + timedelta(days=30),
            limite_uso=10, usado=0, ativo=True,
        ))
        db.session.commit()

    def nao_chamar(pedido, usuario, cpf_cnpj=None):
        raise AssertionError("gateway não deve ser chamado com total zero")
    monkeypatch.setattr(
        AsaasService, "criar_cobranca_hospedada", staticmethod(nao_chamar)
    )

    resposta = _checkout(
        client, headers, frete_servico_id="retirada",
        cupom_codigo="GRATIS100",
    )
    assert resposta.status_code == 201
    dados = resposta.get_json()["data"]
    assert dados["sem_cobranca"] is True
    assert dados["checkout_url"] is None
    with app.app_context():
        pedido = Pedido.query.one()
        assert pedido.total == Decimal("0.00")
        assert pedido.status_pagamento == "pago"
        assert pedido.status == "confirmado"
        assert pedido.transacao_id is None


# ------------------------------------------------------------------
# 12. Etiqueta: destinatário e CPF legado inválido
# ------------------------------------------------------------------
def _configurar_me(app):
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


def _pedido_etiqueta(app, cpf):
    with app.app_context():
        categoria = Categoria(nome="Moda", slug="moda-l2")
        cliente = Usuario(nome="Maria Cliente", email="maria@example.test",
                          telefone="11988887777", cpf=cpf,
                          ativo=True, email_verificado=True)
        cliente.set_senha("SenhaForte123")
        db.session.add_all([categoria, cliente])
        db.session.flush()
        produto = Produto(nome="Camiseta", sku="CAM-L2", preco=Decimal("59.90"),
                          categoria_id=categoria.id, estoque=10, ativo=True,
                          peso=Decimal("0.150"),
                          dimensoes={"altura": 5, "largura": 25,
                                     "comprimento": 35})
        db.session.add(produto)
        db.session.flush()
        pedido = Pedido(
            usuario_id=cliente.id, status="confirmado",
            status_pagamento="pago", subtotal=Decimal("59.90"),
            frete=Decimal("25.50"), total=Decimal("85.40"),
            endereco_entrega={**ENDERECO, "nome": "Casa"},
            tipo_frete="Correios PAC", frete_servico_id="1",
        )
        db.session.add(pedido)
        db.session.flush()
        db.session.add(PedidoItem(pedido_id=pedido.id, produto_id=produto.id,
                                  quantidade=1,
                                  preco_unitario=Decimal("59.90")))
        db.session.commit()
        return pedido.id, cliente.id


def test_etiqueta_destinatario_e_nome_do_cliente_nao_rotulo(app):
    _configurar_me(app)
    pedido_id, _ = _pedido_etiqueta(app, cpf="52998224725")
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        payload = MelhorEnvioService._payload_carrinho(pedido)
        assert payload["to"]["name"] == "Maria Cliente"


def _admin_logado(app, client):
    with app.app_context():
        admin = Usuario(nome="Admin", email="admin2@example.test", admin=True,
                        ativo=True, email_verificado=True)
        admin.set_senha("SenhaForte123")
        db.session.add(admin)
        db.session.commit()
    token = re.search(r'name="csrf_token" value="([^"]+)"',
                      client.get("/admin/login").get_data(as_text=True)).group(1)
    assert client.post("/admin/login", data={
        "csrf_token": token, "email": "admin2@example.test",
        "senha": "SenhaForte123"}).status_code == 302


def test_etiqueta_cpf_legado_invalido_mostra_campo_e_corrige(
        app, client, monkeypatch):
    _configurar_me(app)
    _admin_logado(app, client)
    pedido_id, cliente_id = _pedido_etiqueta(app, cpf="123")

    detalhe = client.get(f"/admin/pedidos/{pedido_id}").get_data(as_text=True)
    assert 'name="documento_destinatario"' in detalhe

    chamadas = []

    class _Resposta:
        status_code = 200

        def __init__(self, dados):
            self._dados = dados

        def json(self):
            return self._dados

    def post(url, json=None, headers=None, timeout=None):
        chamadas.append((url, json))
        if url.endswith("/me/cart"):
            assert json["to"]["name"] == "Maria Cliente"
            assert json["to"]["document"] == "52998224725"
            return _Resposta({"id": "etq-l2", "status": "pending"})
        if url.endswith("/shipment/checkout"):
            return _Resposta({"purchase": {"id": "compra-1"}})
        if url.endswith("/shipment/generate"):
            return _Resposta({"etq-l2": {"status": "generated"}})
        if url.endswith("/shipment/print"):
            return _Resposta({"url": "https://sandbox.melhorenvio.com.br/e.pdf"})
        if url.endswith("/shipment/tracking"):
            return _Resposta({"etq-l2": {"status": "generated",
                                         "tracking": "AA123456789BR"}})
        raise AssertionError(url)
    monkeypatch.setattr(requests, "post", post)

    token = re.search(r'name="csrf_token" value="([^"]+)"',
                      detalhe).group(1)
    resposta = client.post(f"/admin/pedidos/{pedido_id}/etiqueta", data={
        "csrf_token": token, "documento_destinatario": "52998224725",
    })
    assert resposta.status_code == 302
    with app.app_context():
        assert db.session.get(Usuario, cliente_id).cpf == "52998224725"
        assert db.session.get(Pedido, pedido_id).etiqueta_id == "etq-l2"


# ------------------------------------------------------------------
# Extras: parser, custo público, _decimal_form, config admin
# ------------------------------------------------------------------
def test_parser_cotacao_tolerante(app, monkeypatch):
    _configurar_me(app)
    _, produto_id, _ = _setup(app)
    dados = [
        {"id": 1, "name": "PAC", "price": "25.50", "delivery_time": "3.5",
         "company": {"name": "Correios"}},
        {"name": "Sem id", "price": "10.00", "delivery_time": 2},
        {"id": 2, "name": "Negativo", "price": "-5.00", "delivery_time": 2},
        {"id": 3, "name": "SEDEX", "price": "42.90", "delivery_time": "lixo",
         "delivery_range": "quebrado", "company": "Correios"},
    ]

    class _Resposta:
        status_code = 200

        def json(self):
            return dados
    monkeypatch.setattr(requests, "post", lambda *a, **k: _Resposta())

    with app.app_context():
        produto = db.session.get(Produto, produto_id)
        opcoes = MelhorEnvioService.cotar("14400000", [(produto, 1)])
    assert [o["servico_id"] for o in opcoes] == ["1", "3"]
    assert opcoes[0]["prazo_max"] == 4
    assert opcoes[1]["prazo_max"] is None


def test_custo_nao_vaza_no_to_dict_publico(app):
    _, produto_id, _ = _setup(app)
    with app.app_context():
        produto = db.session.get(Produto, produto_id)
        produto.custo = Decimal("10.00")
        db.session.commit()
        assert "custo" not in produto.to_dict(include_details=True)


def test_decimal_form_pt_br(app):
    from app.admin.views import _decimal_form

    casos = {
        "1.234": "1234.00",
        "1.234,56": "1234.56",
        "1.234.567": "1234567.00",
        "12,34": "12.34",
        "12.34": "12.34",
        "50": "50.00",
    }
    for bruto, esperado in casos.items():
        with app.test_request_context(
                "/admin", method="POST", data={"preco": bruto}):
            assert _decimal_form("preco") == Decimal(esperado), bruto


def test_admin_configuracoes_recusa_gratis_zero(app, client):
    _admin_logado(app, client)
    pagina = client.get("/admin/configuracoes").get_data(as_text=True)
    token = re.search(r'name="csrf_token" value="([^"]+)"', pagina).group(1)
    resposta = client.post("/admin/configuracoes", data={
        "csrf_token": token,
        "loja.nome": "InNovaEcom",
        "loja.email_contato": "",
        "frete.valor_fixo": "15,00",
        "frete.gratis_acima_de": "0",
    })
    assert resposta.status_code == 400
    with app.app_context():
        assert ConfiguracaoSistema.query.filter_by(
            chave="frete.gratis_acima_de").first() is None
