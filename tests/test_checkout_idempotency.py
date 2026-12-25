"""Idempotência do checkout: mesma chave, mesmo pedido e mesma cobrança."""
from decimal import Decimal

import pytest
import requests
from flask_jwt_extended import create_access_token

from app.extensions import db
from app.models.carrinho_item import CarrinhoItem
from app.models.categoria import Categoria
from app.models.pedido import Pedido
from app.models.produto import Produto
from app.models.usuario import Usuario
from app.services.asaas_service import (
    AsaasError,
    AsaasInconclusiveError,
    AsaasService,
    AsaasValidationError,
)

ENDERECO = {"cep": "14400000", "logradouro": "Rua Teste", "numero": "1",
            "bairro": "Centro", "cidade": "Franca", "estado": "SP"}
CHAVE = "checkout-teste-0001"


def _setup(app, email="comprador@example.test", sku="SKU-IDEMP-1", cpf="52998224725"):
    app.config["ASAAS_ENABLED"] = True
    with app.app_context():
        usuario = Usuario(nome="Comprador", email=email, ativo=True,
                          email_verificado=True, telefone="16999998888",
                          cpf=cpf)
        usuario.set_senha("SenhaForte123")
        categoria = Categoria(nome=f"Categoria {sku}", slug=f"cat-{sku.lower()}")
        db.session.add_all([usuario, categoria])
        db.session.flush()
        produto = Produto(nome="Produto", sku=sku, preco=Decimal("50.00"),
                          categoria_id=categoria.id, estoque=3)
        db.session.add(produto)
        db.session.flush()
        db.session.add(CarrinhoItem(
            usuario_id=usuario.id, produto_id=produto.id,
            quantidade=1, preco_unitario=Decimal("50.00"),
        ))
        db.session.commit()
        token = create_access_token(identity=str(usuario.id))
        return {"Authorization": f"Bearer {token}"}, produto.id


def _checkout(client, headers, chave=CHAVE):
    extra = {"Idempotency-Key": chave} if chave else {}
    return client.post(
        "/api/pedidos/checkout",
        headers={**headers, **extra},
        json={"endereco_entrega": ENDERECO, "frete_servico_id": "padrao"},
    )


def _gateway_ok(monkeypatch, chamadas=None):
    def criar(pedido, usuario, cpf_cnpj=None):
        if chamadas is not None:
            chamadas.append(pedido.numero_pedido)
        # payment_id único por pedido: transacao_id tem unique no banco.
        return {"payment_id": f"pay_{pedido.numero_pedido}",
                "invoice_url": "https://asaas.example.test/i/123"}
    monkeypatch.setattr(
        AsaasService, "criar_cobranca_hospedada", staticmethod(criar)
    )


def test_retry_com_mesma_chave_retorna_mesmo_pedido_e_cobranca(app, client, monkeypatch):
    headers, produto_id = _setup(app)
    chamadas = []
    _gateway_ok(monkeypatch, chamadas)

    primeira = _checkout(client, headers)
    segunda = _checkout(client, headers)

    assert primeira.status_code == 201
    assert segunda.status_code == 200
    dados1 = primeira.get_json()["data"]
    dados2 = segunda.get_json()["data"]
    assert dados1["idempotent_replay"] is False
    assert dados2["idempotent_replay"] is True
    assert dados1["pedido"]["id"] == dados2["pedido"]["id"]
    assert dados1["payment_id"] == dados2["payment_id"]
    assert dados1["checkout_url"] == dados2["checkout_url"]
    assert len(chamadas) == 1

    with app.app_context():
        assert Pedido.query.count() == 1
        assert db.session.get(Produto, produto_id).estoque == 2
        pedido = Pedido.query.first()
        assert pedido.checkout_idempotency_key == CHAVE
        assert pedido.checkout_invoice_url == dados1["checkout_url"]


def test_timeout_inconclusivo_concilia_cobranca_existente(app, client, monkeypatch):
    headers, _ = _setup(app)

    def criar(pedido, usuario, cpf_cnpj=None):
        raise AsaasInconclusiveError("timeout")
    monkeypatch.setattr(
        AsaasService, "criar_cobranca_hospedada", staticmethod(criar)
    )
    monkeypatch.setattr(
        AsaasService, "buscar_cobranca_por_referencia",
        staticmethod(lambda numero: {
            "payment_id": "pay_recuperado",
            "invoice_url": "https://asaas.example.test/i/recuperado",
            "status": "PENDING",
        }),
    )

    response = _checkout(client, headers)
    assert response.status_code == 201
    assert response.get_json()["data"]["payment_id"] == "pay_recuperado"
    with app.app_context():
        pedido = Pedido.query.first()
        assert pedido.status == "pendente"
        assert pedido.transacao_id == "pay_recuperado"


def test_inconclusivo_sem_cobranca_mantem_pedido_para_retry(app, client, monkeypatch):
    headers, produto_id = _setup(app)

    def criar_inconclusivo(pedido, usuario, cpf_cnpj=None):
        raise AsaasInconclusiveError("timeout")
    monkeypatch.setattr(
        AsaasService, "criar_cobranca_hospedada",
        staticmethod(criar_inconclusivo),
    )
    monkeypatch.setattr(
        AsaasService, "buscar_cobranca_por_referencia",
        staticmethod(lambda numero: None),
    )

    primeira = _checkout(client, headers)
    assert primeira.status_code == 502
    assert primeira.get_json()["data"]["retryable"] is True
    with app.app_context():
        pedido = Pedido.query.first()
        assert pedido.status == "pendente"  # não cancelado
        assert db.session.get(Produto, produto_id).estoque == 2  # reservado
        pedido_id = pedido.id

    _gateway_ok(monkeypatch)
    segunda = _checkout(client, headers)
    assert segunda.status_code == 200
    assert segunda.get_json()["data"]["pedido"]["id"] == pedido_id
    with app.app_context():
        assert Pedido.query.count() == 1


def test_erro_de_validacao_mantem_pedido_para_correcao(app, client, monkeypatch):
    headers, _ = _setup(app)

    def criar(pedido, usuario, cpf_cnpj=None):
        raise AsaasValidationError("Informe um CPF ou CNPJ válido.")
    monkeypatch.setattr(
        AsaasService, "criar_cobranca_hospedada", staticmethod(criar)
    )

    primeira = _checkout(client, headers)
    assert primeira.status_code == 400
    with app.app_context():
        assert Pedido.query.first().status == "pendente"

    _gateway_ok(monkeypatch)
    segunda = _checkout(client, headers)
    assert segunda.status_code == 200
    with app.app_context():
        assert Pedido.query.count() == 1


def test_erro_definitivo_cancela_e_devolve_estoque(app, client, monkeypatch):
    headers, produto_id = _setup(app)

    def criar(pedido, usuario, cpf_cnpj=None):
        raise AsaasError("O gateway recusou.")
    monkeypatch.setattr(
        AsaasService, "criar_cobranca_hospedada", staticmethod(criar)
    )

    primeira = _checkout(client, headers)
    assert primeira.status_code == 502
    with app.app_context():
        assert Pedido.query.first().status == "cancelado"
        assert db.session.get(Produto, produto_id).estoque == 3

    # A mesma chave não ressuscita pedido cancelado.
    segunda = _checkout(client, headers)
    assert segunda.status_code == 409


def test_chave_invalida_e_recusada_e_sem_chave_continua_funcionando(app, client, monkeypatch):
    headers, _ = _setup(app)
    _gateway_ok(monkeypatch)

    invalida = _checkout(client, headers, chave="curta!")
    assert invalida.status_code == 400

    sem_chave = _checkout(client, headers, chave=None)
    assert sem_chave.status_code == 201
    assert sem_chave.get_json()["data"]["idempotent_replay"] is False


def test_mesma_chave_em_usuarios_diferentes_nao_colide(app, client, monkeypatch):
    headers1, _ = _setup(app)
    headers2, _ = _setup(app, email="outro@example.test", sku="SKU-IDEMP-2", cpf="11144477735")
    _gateway_ok(monkeypatch)

    primeira = _checkout(client, headers1)
    segunda = _checkout(client, headers2)
    assert primeira.status_code == segunda.status_code == 201
    assert (primeira.get_json()["data"]["pedido"]["id"]
            != segunda.get_json()["data"]["pedido"]["id"])


def test_criar_cobranca_reutiliza_existente_por_external_reference(app, monkeypatch):
    app.config["ASAAS_API_KEY"] = "chave-teste"
    chamadas = []

    def fake_request(method, path, *, payload=None, params=None, inconclusive=False):
        chamadas.append((method, path, params))
        return {"data": [{
            "id": "pay_existente",
            "invoiceUrl": "https://asaas.example.test/i/existente",
            "status": "PENDING",
        }]}
    monkeypatch.setattr(AsaasService, "_request", classmethod(
        lambda cls, *a, **kw: fake_request(*a, **kw)
    ))

    class PedidoFake:
        numero_pedido = "PED123"
        total = Decimal("50.00")

    with app.app_context():
        cobranca = AsaasService.criar_cobranca_hospedada(PedidoFake(), usuario=None)
    assert cobranca["payment_id"] == "pay_existente"
    assert chamadas == [("GET", "/payments",
                         {"externalReference": "PED123", "limit": 10})]


def test_timeout_na_criacao_da_cobranca_e_inconclusivo(app, monkeypatch):
    app.config["ASAAS_API_KEY"] = "chave-teste"
    monkeypatch.setattr(
        AsaasService, "buscar_cobranca_por_referencia",
        classmethod(lambda cls, numero: None),
    )
    monkeypatch.setattr(
        AsaasService, "_obter_ou_criar_cliente",
        classmethod(lambda cls, usuario, cpf_cnpj=None: "cus_123"),
    )

    def timeout(*args, **kwargs):
        raise requests.Timeout("sem resposta")
    monkeypatch.setattr(requests, "request", timeout)

    class PedidoFake:
        numero_pedido = "PED456"
        total = Decimal("50.00")

    with app.app_context():
        with pytest.raises(AsaasInconclusiveError):
            AsaasService.criar_cobranca_hospedada(PedidoFake(), usuario=None)


def test_checkout_documento_invalido_nao_grava_no_cadastro(app, client, monkeypatch):
    """CPF malformado não fica salvo: a nova tentativa pode corrigir."""
    headers, _ = _setup(app, cpf=None)
    _gateway_ok(monkeypatch)
    response = client.post(
        "/api/pedidos/checkout",
        headers={**headers, "Idempotency-Key": "checkout-doc-invalido-1"},
        json={"endereco_entrega": ENDERECO, "frete_servico_id": "padrao",
              "cpf_cnpj": "1234567890"},
    )
    # Novo contrato: entrega sem documento válido é recusada antes de
    # criar pedido, e nada fica gravado no cadastro.
    assert response.status_code == 400
    with app.app_context():
        assert Usuario.query.first().cpf is None


def test_checkout_documento_numerico_nao_quebra_e_grava(app, client, monkeypatch):
    """cpf_cnpj numérico no JSON não vira 500 e é gravado normalizado."""
    headers, _ = _setup(app, cpf=None)
    _gateway_ok(monkeypatch)
    response = client.post(
        "/api/pedidos/checkout",
        headers={**headers, "Idempotency-Key": "checkout-doc-numerico-1"},
        json={"endereco_entrega": ENDERECO, "frete_servico_id": "padrao",
              "cpf_cnpj": 52998224725},
    )
    assert response.status_code == 201
    with app.app_context():
        assert Usuario.query.first().cpf == "52998224725"


def test_asaas_400_mostra_descricao_do_gateway(app, monkeypatch):
    """Erro de validação do Asaas chega ao usuário com a descrição real."""
    import requests as _requests
    from app.services.asaas_service import AsaasService, AsaasValidationError

    class _Resp:
        ok = False
        status_code = 400

        def json(self):
            return {"errors": [{"code": "invalid_cpfCnpj",
                                "description": "CPF/CNPJ inválido"}]}

    monkeypatch.setattr(_requests, "request", lambda *a, **k: _Resp())
    with app.app_context():
        app.config["ASAAS_API_KEY"] = "chave-teste"
        try:
            AsaasService._request("POST", "/customers", payload={})
            raise AssertionError("deveria ter levantado")
        except AsaasValidationError as exc:
            assert "CPF/CNPJ inválido" in str(exc)
