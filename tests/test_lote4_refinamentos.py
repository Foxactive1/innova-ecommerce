"""Lote 4: cupom com escopo, estoque à prova de None e auditoria
do frete grátis (desconto_frete)."""
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from flask_jwt_extended import create_access_token

from app.extensions import db
from app.models.carrinho_item import CarrinhoItem
from app.models.categoria import Categoria
from app.models.cupom import Cupom
from app.models.pedido import Pedido
from app.models.produto import Produto
from app.models.usuario import Usuario
from app.services.asaas_service import AsaasService

ENDERECO = {"cep": "14400000", "logradouro": "Rua Teste", "numero": "1",
            "bairro": "Centro", "cidade": "Franca", "estado": "SP"}


def _setup(app, itens, email="comprador4@example.test"):
    """itens: lista de (sku, preco, categoria_slug). Retorna headers,
    {sku: produto_id}, {slug: categoria_id}."""
    app.config["ASAAS_ENABLED"] = True
    with app.app_context():
        usuario = Usuario(nome="Comprador Quatro", email=email, ativo=True,
                          email_verificado=True, telefone="16999998888",
                          cpf="52998224725")
        usuario.set_senha("SenhaForte123")
        db.session.add(usuario)
        db.session.flush()
        categorias, produtos = {}, {}
        for sku, preco, slug in itens:
            if slug not in categorias:
                categoria = Categoria(nome=slug.title(), slug=slug)
                db.session.add(categoria)
                db.session.flush()
                categorias[slug] = categoria.id
            produto = Produto(
                nome=f"Produto {sku}", sku=sku, preco=Decimal(preco),
                categoria_id=categorias[slug], estoque=5, ativo=True,
                slug=f"produto-{sku.lower()}",
            )
            db.session.add(produto)
            db.session.flush()
            produtos[sku] = produto.id
            db.session.add(CarrinhoItem(
                usuario_id=usuario.id, produto_id=produto.id,
                quantidade=1, preco_unitario=Decimal(preco),
            ))
        db.session.commit()
        token = create_access_token(identity=str(usuario.id))
        return {"Authorization": f"Bearer {token}"}, produtos, categorias


def _cupom(app, codigo, tipo="percentual", valor="10", **kwargs):
    agora = datetime.now(timezone.utc)
    with app.app_context():
        cupom = Cupom(
            codigo=codigo, tipo=tipo, valor=Decimal(valor),
            valor_minimo=Decimal("0"),
            data_inicio=agora - timedelta(days=1),
            data_fim=agora + timedelta(days=30),
            limite_por_usuario=5, ativo=True, usado=0, **kwargs,
        )
        db.session.add(cupom)
        db.session.commit()
        return cupom.id


def _gateway_ok(monkeypatch):
    monkeypatch.setattr(
        AsaasService, "criar_cobranca_hospedada",
        staticmethod(lambda pedido, usuario, cpf_cnpj=None: {
            "payment_id": f"pay_{pedido.numero_pedido}",
            "invoice_url": "https://asaas.example.test/i/123",
        }),
    )


def _checkout(client, headers, **payload):
    base = {"endereco_entrega": ENDERECO, "frete_servico_id": "padrao"}
    base.update(payload)
    return client.post("/api/pedidos/checkout", headers=headers, json=base)


# ------------------------------------------------------------------
# 1. Cupom com escopo
# ------------------------------------------------------------------
def test_cupom_categoria_desconto_so_no_item_elegivel(app, client, monkeypatch):
    headers, _, categorias = _setup(app, [
        ("SKU-L4-ELET", "100.00", "eletronicos-l4"),
        ("SKU-L4-MODA", "50.00", "moda-l4"),
    ])
    _cupom(app, "ELET10", categorias_ids=[categorias["eletronicos-l4"]])
    _gateway_ok(monkeypatch)
    resposta = _checkout(client, headers, cupom_codigo="ELET10")
    assert resposta.status_code == 201
    with app.app_context():
        pedido = Pedido.query.one()
        # 10% só sobre os R$ 100 elegíveis, não sobre os R$ 150.
        assert pedido.desconto == Decimal("10.00")
        assert pedido.subtotal == Decimal("150.00")
        assert pedido.total == Decimal("150.00") + pedido.frete - Decimal("10.00")


def test_cupom_produto_e_categoria_uniao_elegivel(app, client, monkeypatch):
    headers, produtos, categorias = _setup(app, [
        ("SKU-L4-A", "100.00", "cat-a-l4"),
        ("SKU-L4-B", "50.00", "cat-b-l4"),
        ("SKU-L4-C", "30.00", "cat-c-l4"),
    ])
    _cupom(app, "UNIAO10", produtos_ids=[produtos["SKU-L4-A"]],
           categorias_ids=[categorias["cat-b-l4"]])
    _gateway_ok(monkeypatch)
    assert _checkout(client, headers, cupom_codigo="UNIAO10").status_code == 201
    with app.app_context():
        # Elegível: A (produto) + B (categoria) = 150; C fica fora.
        assert Pedido.query.one().desconto == Decimal("15.00")


def test_cupom_sem_item_elegivel_recusa_sem_criar_pedido(app, client, monkeypatch):
    headers, produtos, _ = _setup(app, [("SKU-L4-X", "50.00", "moda-x-l4")])
    _cupom(app, "SOELET", categorias_ids=[999999])
    _gateway_ok(monkeypatch)
    resposta = _checkout(client, headers, cupom_codigo="SOELET")
    assert resposta.status_code == 400
    assert "elegível" in resposta.get_json()["message"]
    with app.app_context():
        assert Pedido.query.count() == 0
        assert db.session.get(Produto, produtos["SKU-L4-X"]).estoque == 5
        assert Cupom.query.filter_by(codigo="SOELET").one().usado == 0


def test_cupom_sem_escopo_inalterado(app, client, monkeypatch):
    headers, _, _ = _setup(app, [
        ("SKU-L4-S1", "100.00", "cat-s1-l4"),
        ("SKU-L4-S2", "50.00", "cat-s2-l4"),
    ])
    _cupom(app, "GERAL10")
    _gateway_ok(monkeypatch)
    assert _checkout(client, headers, cupom_codigo="GERAL10").status_code == 201
    with app.app_context():
        assert Pedido.query.one().desconto == Decimal("15.00")


def test_admin_cupom_com_ids_de_escopo(app, client):
    with app.app_context():
        admin = Usuario(nome="Admin", email="admin4@example.test", admin=True,
                        ativo=True, email_verificado=True)
        admin.set_senha("SenhaForte123")
        db.session.add(admin)
        db.session.commit()
    token = re.search(
        r'name="csrf_token" value="([^"]+)"',
        client.get("/admin/login").get_data(as_text=True),
    ).group(1)
    assert client.post("/admin/login", data={
        "csrf_token": token, "email": "admin4@example.test",
        "senha": "SenhaForte123",
    }).status_code == 302

    def post_cupom(**dados):
        token = re.search(
            r'name="csrf_token" value="([^"]+)"',
            client.get("/admin/cupons/novo").get_data(as_text=True),
        ).group(1)
        base = {
            "csrf_token": token, "tipo": "percentual", "valor": "10",
            "data_inicio": "2026-12-01T00:00", "data_fim": "2027-01-31T23:59",
            "limite_por_usuario": "1", "ativo": "on",
        }
        base.update(dados)
        return client.post("/admin/cupons/novo", data=base)

    resposta = post_cupom(codigo="ESCOPO", produtos_ids="3, 7, 7",
                          categorias_ids="2,4")
    assert resposta.status_code == 302
    with app.app_context():
        cupom = Cupom.query.filter_by(codigo="ESCOPO").one()
        assert cupom.produtos_ids == [3, 7]
        assert cupom.categorias_ids == [2, 4]

    # ID não numérico é recusado sem gravar.
    resposta = post_cupom(codigo="RUIM", produtos_ids="3, abc")
    assert resposta.status_code == 400
    with app.app_context():
        assert Cupom.query.filter_by(codigo="RUIM").first() is None


# ------------------------------------------------------------------
# 2. Estoque/preço None
# ------------------------------------------------------------------
def test_verificar_disponibilidade_com_none():
    produto = Produto(nome="Legado", sku="LEG-1", preco=Decimal("10.00"),
                      estoque=None, ativo=True)
    disponivel, mensagem = produto.verificar_disponibilidade(1)
    assert disponivel is False
    assert "Disponível: 0" in mensagem

    produto.estoque = 5
    produto.ativo = None
    assert produto.verificar_disponibilidade(1)[0] is False

    produto.ativo = True
    assert produto.verificar_disponibilidade(5)[0] is True
    # Preço NULL legado não quebra preco_final/em_promocao.
    produto.preco = None
    assert produto.preco_final == Decimal("0.00")
    assert produto.em_promocao is False


# ------------------------------------------------------------------
# 3. Auditoria do frete grátis
# ------------------------------------------------------------------
def test_cupom_frete_gratis_registra_desconto_frete(app, client, monkeypatch):
    headers, _, _ = _setup(app, [("SKU-L4-FG", "50.00", "cat-fg-l4")])
    _cupom(app, "FRETE0", tipo="frete_gratis", valor="0")
    _gateway_ok(monkeypatch)
    assert _checkout(client, headers, cupom_codigo="FRETE0").status_code == 201
    with app.app_context():
        pedido = Pedido.query.one()
        assert pedido.frete == Decimal("0.00")
        # Frete fixo padrão de R$ 15 registrado como benefício.
        assert pedido.desconto_frete == Decimal("15.00")
        assert pedido.total == Decimal("50.00")
        assert pedido.to_dict()["desconto_frete"] == 15.00


def test_limiar_frete_gratis_registra_desconto_frete(app, client, monkeypatch):
    # Subtotal >= R$ 200 (limiar padrão): frete zerado pelo limiar,
    # sem cupom, e o benefício fica registrado.
    headers, _, _ = _setup(app, [("SKU-L4-LIM", "250.00", "cat-lim-l4")])
    _gateway_ok(monkeypatch)
    assert _checkout(client, headers).status_code == 201
    with app.app_context():
        pedido = Pedido.query.one()
        assert pedido.frete == Decimal("0.00")
        assert pedido.desconto_frete == Decimal("15.00")
        assert pedido.total == Decimal("250.00")


def test_sem_frete_gratis_desconto_frete_zero(app, client, monkeypatch):
    headers, _, _ = _setup(app, [("SKU-L4-NF", "50.00", "cat-nf-l4")])
    _gateway_ok(monkeypatch)
    assert _checkout(client, headers).status_code == 201
    with app.app_context():
        pedido = Pedido.query.one()
        assert pedido.frete == Decimal("15.00")
        assert pedido.desconto_frete == Decimal("0.00")
