"""Imagem principal do produto na API e na página de detalhe."""
from decimal import Decimal

from app.extensions import db
from app.models.categoria import Categoria
from app.models.imagem_produto import ImagemProduto
from app.models.produto import Produto


def _produto_com_imagens():
    categoria = Categoria(nome="Eletrônicos", slug="eletronicos", ativa=True)
    produto = Produto(
        nome="Fone Bluetooth Teste",
        sku="TESTE-ELET-001",
        descricao="Produto de homologação - Eletrônicos",
        preco=Decimal("149.90"),
        estoque=10,
        categoria=categoria,
        ativo=True,
        destaque=True,
        slug="fone-bluetooth-teste",
    )
    db.session.add(produto)
    db.session.flush()
    db.session.add_all([
        ImagemProduto(
            produto_id=produto.id,
            url="https://example.com/secundaria.jpg",
            ordem=0,
            principal=False,
        ),
        ImagemProduto(
            produto_id=produto.id,
            url="https://example.com/principal.jpg",
            ordem=1,
            principal=True,
        ),
    ])
    db.session.commit()
    return produto


def test_imagem_principal_prefere_a_marcada_como_principal(app):
    with app.app_context():
        produto = _produto_com_imagens()
        assert produto.imagem_principal == "https://example.com/principal.jpg"


def test_api_lista_e_detalhe_expoem_imagem_principal(app, client):
    with app.app_context():
        produto = _produto_com_imagens()
        produto_id = produto.id

    lista = client.get("/api/produtos/").get_json()
    item = lista["data"]["produtos"][0]
    assert item["imagem_principal"] == "https://example.com/principal.jpg"
    # Sem descricao_curta, a vitrine reaproveita a descricao.
    assert item["descricao_curta"] == "Produto de homologação - Eletrônicos"

    detalhe = client.get(f"/api/produtos/{produto_id}").get_json()
    assert detalhe["data"]["imagem_principal"].endswith("principal.jpg")
    assert len(detalhe["data"]["imagens"]) == 2


def test_produto_sem_imagem_retorna_none(app, client):
    with app.app_context():
        categoria = Categoria(nome="Moda", slug="moda", ativa=True)
        db.session.add(Produto(
            nome="Camiseta Básica Teste",
            sku="TESTE-MODA-001",
            preco=Decimal("59.90"),
            estoque=20,
            categoria=categoria,
            ativo=True,
            slug="camiseta-basica-teste",
        ))
        db.session.commit()

    item = client.get("/api/produtos/").get_json()["data"]["produtos"][0]
    assert item["imagem_principal"] is None
