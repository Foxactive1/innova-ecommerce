"""CRUD administrativo completo: produtos, categorias, cupons, usuários,
configurações e status do pedido (sessão admin + CSRF)."""
import re
from decimal import Decimal

from app.extensions import db
from app.models.categoria import Categoria
from app.models.configuracao_sistema import ConfiguracaoSistema
from app.models.cupom import Cupom
from app.models.log_pedido import LogPedido
from app.models.pedido import Pedido
from app.models.pedido_item import PedidoItem
from app.models.produto import Produto
from app.models.usuario import Usuario


def _criar_admin(app, email="admin@example.test"):
    with app.app_context():
        admin = Usuario(nome="Admin", email=email, admin=True, ativo=True,
                        email_verificado=True)
        admin.set_senha("SenhaForte123")
        db.session.add(admin)
        db.session.commit()
        return admin.id


def _csrf(client, path):
    response = client.get(path)
    assert response.status_code == 200, path
    match = re.search(r'name="csrf_token" value="([^"]+)"',
                      response.get_data(as_text=True))
    assert match, f"CSRF não renderizado em {path}"
    return match.group(1)


def _login_admin(app, client):
    admin_id = _criar_admin(app)
    token = _csrf(client, "/admin/login")
    response = client.post("/admin/login", data={
        "csrf_token": token, "email": "admin@example.test",
        "senha": "SenhaForte123",
    })
    assert response.status_code == 302
    return admin_id


def _categoria(app, nome="Eletrônicos", slug="eletronicos"):
    with app.app_context():
        categoria = Categoria(nome=nome, slug=slug, ativa=True)
        db.session.add(categoria)
        db.session.commit()
        return categoria.id


def _post(client, path, data):
    token = _csrf(client, path)
    return client.post(path, data={"csrf_token": token, **data})


def test_admin_crud_exige_login(client):
    for path in ("/admin/produtos/novo", "/admin/categorias/nova",
                 "/admin/cupons/novo", "/admin/usuarios/novo",
                 "/admin/configuracoes"):
        response = client.get(path)
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/admin/login")


def test_criar_editar_e_desativar_produto_com_imagem(app, client):
    _login_admin(app, client)
    categoria_id = _categoria(app)

    response = _post(client, "/admin/produtos/novo", {
        "nome": "Fone Bluetooth", "sku": "FONE-001",
        "categoria_id": str(categoria_id), "preco": "149,90",
        "preco_promocional": "129.90", "estoque": "10", "estoque_minimo": "2",
        "descricao": "Fone sem fio", "ativo": "on", "destaque": "on",
        "imagem_principal": "https://example.com/fone.jpg",
    })
    assert response.status_code == 302

    with app.app_context():
        produto = Produto.query.filter_by(sku="FONE-001").one()
        produto_id = produto.id
        assert produto.slug == "fone-bluetooth"
        assert produto.preco == Decimal("149.90")
        assert produto.imagem_principal == "https://example.com/fone.jpg"

    # SKU duplicado é recusado sem criar outro produto.
    response = _post(client, "/admin/produtos/novo", {
        "nome": "Outro", "sku": "FONE-001", "categoria_id": str(categoria_id),
        "preco": "10.00", "estoque": "1", "ativo": "on",
    })
    assert response.status_code == 400
    with app.app_context():
        assert Produto.query.count() == 1

    # Busca da listagem por nome/SKU.
    assert b"FONE-001" in client.get("/admin/produtos?q=fone").data
    assert b"FONE-001" not in client.get("/admin/produtos?q=inexistente").data

    # Editar preço e trocar a imagem principal.
    response = _post(client, f"/admin/produtos/editar/{produto_id}", {
        "nome": "Fone Bluetooth Pro", "sku": "FONE-001",
        "categoria_id": str(categoria_id), "preco": "159.90",
        "estoque": "8", "estoque_minimo": "2", "ativo": "on",
        "imagem_principal": "https://example.com/fone-pro.jpg",
    })
    assert response.status_code == 302
    with app.app_context():
        produto = db.session.get(Produto, produto_id)
        assert produto.nome == "Fone Bluetooth Pro"
        assert produto.imagem_principal == "https://example.com/fone-pro.jpg"
        assert produto.imagens.count() == 1

    # Desativar (sem excluir) e reativar.
    token = _csrf(client, "/admin/produtos")
    client.post(f"/admin/produtos/{produto_id}/alternar-ativo",
                data={"csrf_token": token})
    with app.app_context():
        assert db.session.get(Produto, produto_id).ativo is False
    token = _csrf(client, "/admin/produtos")
    client.post(f"/admin/produtos/{produto_id}/alternar-ativo",
                data={"csrf_token": token})
    with app.app_context():
        assert db.session.get(Produto, produto_id).ativo is True


def test_criar_e_editar_categoria(app, client):
    _login_admin(app, client)
    response = _post(client, "/admin/categorias/nova", {
        "nome": "Casa e Decoração", "descricao": "Itens para casa",
        "ordem": "3", "ativa": "on",
    })
    assert response.status_code == 302
    with app.app_context():
        categoria = Categoria.query.one()
        assert categoria.slug == "casa-e-decoracao"
        categoria_id = categoria.id

    response = _post(client, "/admin/categorias/nova", {
        "nome": "Casa e Decoração", "ativa": "on",
    })
    assert response.status_code == 400

    response = _post(client, f"/admin/categorias/editar/{categoria_id}", {
        "nome": "Casa", "ordem": "1",
    })
    assert response.status_code == 302
    with app.app_context():
        categoria = db.session.get(Categoria, categoria_id)
        assert categoria.nome == "Casa"
        assert categoria.ativa is False


def test_criar_cupom_e_alternar(app, client):
    _login_admin(app, client)
    response = _post(client, "/admin/cupons/novo", {
        "codigo": "bemvindo10", "tipo": "percentual", "valor": "10",
        "valor_minimo": "50", "data_inicio": "2026-12-01T00:00",
        "data_fim": "2027-01-31T23:59", "limite_uso": "100",
        "limite_por_usuario": "1", "ativo": "on",
    })
    assert response.status_code == 302
    with app.app_context():
        cupom = Cupom.query.one()
        assert cupom.codigo == "BEMVINDO10"
        cupom_id = cupom.id

    # Percentual acima de 100 é recusado.
    response = _post(client, "/admin/cupons/novo", {
        "codigo": "EXAGERO", "tipo": "percentual", "valor": "150",
        "data_inicio": "2026-12-01T00:00", "data_fim": "2027-01-31T23:59",
        "ativo": "on",
    })
    assert response.status_code == 400

    token = _csrf(client, "/admin/cupons")
    assert b"BEMVINDO10" in client.get("/admin/cupons").data
    client.post(f"/admin/cupons/{cupom_id}/alternar-ativo",
                data={"csrf_token": token})
    with app.app_context():
        assert db.session.get(Cupom, cupom_id).ativo is False


def test_criar_usuario_e_protecoes_admin(app, client):
    admin_id = _login_admin(app, client)

    response = _post(client, "/admin/usuarios/novo", {
        "nome": "Cliente Novo", "email": "cliente@example.test",
        "senha": "SenhaForte123", "ativo": "on",
    })
    assert response.status_code == 302
    with app.app_context():
        cliente = Usuario.query.filter_by(email="cliente@example.test").one()
        assert cliente.check_senha("SenhaForte123")
        cliente_id = cliente.id

    # Senha fraca é recusada.
    response = _post(client, "/admin/usuarios/novo", {
        "nome": "Fraco", "email": "fraco@example.test", "senha": "123",
        "ativo": "on",
    })
    assert response.status_code == 400

    # Admin não desativa a si mesmo nem remove o próprio admin.
    response = _post(client, f"/admin/usuarios/editar/{admin_id}", {
        "nome": "Admin", "telefone": "",
    })
    assert response.status_code == 400
    with app.app_context():
        admin = db.session.get(Usuario, admin_id)
        assert admin.ativo is True and admin.admin is True

    # Último admin ativo não pode ser desativado por outro admin.
    with app.app_context():
        outro = Usuario(nome="Admin 2", email="admin2@example.test",
                        admin=True, ativo=True, email_verificado=True)
        outro.set_senha("SenhaForte123")
        db.session.add(outro)
        db.session.commit()
        outro_id = outro.id
    token = _csrf(client, "/admin/usuarios")
    client.post(f"/admin/usuarios/{outro_id}/alternar-ativo",
                data={"csrf_token": token})
    with app.app_context():
        assert db.session.get(Usuario, outro_id).ativo is False

    # Desativar cliente comum funciona.
    token = _csrf(client, "/admin/usuarios")
    client.post(f"/admin/usuarios/{cliente_id}/alternar-ativo",
                data={"csrf_token": token})
    with app.app_context():
        assert db.session.get(Usuario, cliente_id).ativo is False


def test_salvar_configuracoes_frete_e_loja(app, client):
    _login_admin(app, client)
    response = _post(client, "/admin/configuracoes", {
        "loja.nome": "InNovaEcom Teste",
        "loja.email_contato": "contato@example.test",
        "frete.valor_fixo": "19,90",
        "frete.gratis_acima_de": "299.90",
    })
    assert response.status_code == 302
    with app.app_context():
        assert ConfiguracaoSistema.get("frete.valor_fixo") == 19.90
        assert ConfiguracaoSistema.get("frete.gratis_acima_de") == 299.90
        assert ConfiguracaoSistema.get("loja.nome") == "InNovaEcom Teste"

    # Valor negativo é recusado e não sobrescreve.
    response = _post(client, "/admin/configuracoes", {
        "loja.nome": "InNovaEcom Teste", "loja.email_contato": "",
        "frete.valor_fixo": "-1", "frete.gratis_acima_de": "299.90",
    })
    assert response.status_code == 400
    with app.app_context():
        assert ConfiguracaoSistema.get("frete.valor_fixo") == 19.90

    pagina = client.get("/admin/configuracoes").data
    assert b"InNovaEcom Teste" in pagina
    assert b"19.90" in pagina


def test_status_pedido_e_cancelamento_devolve_estoque_uma_vez(app, client):
    _login_admin(app, client)
    categoria_id = _categoria(app)
    with app.app_context():
        cliente = Usuario(nome="Cliente", email="c@example.test", ativo=True)
        cliente.set_senha("SenhaForte123")
        produto = Produto(nome="Garrafa", sku="GAR-001", preco=Decimal("39.90"),
                          estoque=7, categoria_id=categoria_id, ativo=True,
                          slug="garrafa")
        db.session.add_all([cliente, produto])
        db.session.flush()
        pedido = Pedido(
            numero_pedido="PED-TESTE-1", usuario_id=cliente.id,
            status="confirmado", status_pagamento="pendente",
            subtotal=Decimal("119.70"), frete=Decimal("15.00"),
            total=Decimal("134.70"), endereco_entrega={"cep": "14400000"},
        )
        db.session.add(pedido)
        db.session.flush()
        db.session.add(PedidoItem(
            pedido_id=pedido.id, produto_id=produto.id, quantidade=3,
            preco_unitario=Decimal("39.90"), subtotal=Decimal("119.70"),
        ))
        db.session.commit()
        pedido_id, produto_id = pedido.id, produto.id

    # Avança status operacional sem tocar no pagamento.
    token = _csrf(client, f"/admin/pedidos/{pedido_id}")
    client.post(f"/admin/pedidos/{pedido_id}/status",
                data={"csrf_token": token, "status": "enviado"})
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.status == "enviado"
        assert pedido.status_pagamento == "pendente"
        assert pedido.data_envio is not None

    # Pedido enviado não pode ser cancelado (lote 1).
    token = _csrf(client, f"/admin/pedidos/{pedido_id}")
    client.post(f"/admin/pedidos/{pedido_id}/status",
                data={"csrf_token": token, "status": "cancelado"})
    with app.app_context():
        assert db.session.get(Pedido, pedido_id).status == "enviado"
        assert db.session.get(Produto, produto_id).estoque == 7

    # Volta a processando e cancela: devolve o estoque uma única vez.
    token = _csrf(client, f"/admin/pedidos/{pedido_id}")
    client.post(f"/admin/pedidos/{pedido_id}/status",
                data={"csrf_token": token, "status": "processando"})
    token = _csrf(client, f"/admin/pedidos/{pedido_id}")
    client.post(f"/admin/pedidos/{pedido_id}/status",
                data={"csrf_token": token, "status": "cancelado"})
    token = _csrf(client, f"/admin/pedidos/{pedido_id}")
    client.post(f"/admin/pedidos/{pedido_id}/status",
                data={"csrf_token": token, "status": "cancelado"})
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.status == "cancelado"
        assert pedido.status_pagamento == "pendente"
        assert db.session.get(Produto, produto_id).estoque == 10
        logs = LogPedido.query.filter_by(pedido_id=pedido_id).all()
        assert [log.status_novo for log in logs] == [
            "enviado", "processando", "cancelado"]

    # Cancelado é terminal: tentar reabrir e cancelar de novo não pode
    # devolver o estoque uma segunda vez (revisão da PR #11).
    token = _csrf(client, f"/admin/pedidos/{pedido_id}")
    client.post(f"/admin/pedidos/{pedido_id}/status",
                data={"csrf_token": token, "status": "processando"})
    token = _csrf(client, f"/admin/pedidos/{pedido_id}")
    client.post(f"/admin/pedidos/{pedido_id}/status",
                data={"csrf_token": token, "status": "cancelado"})
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.status == "cancelado"
        assert db.session.get(Produto, produto_id).estoque == 10
        logs = LogPedido.query.filter_by(pedido_id=pedido_id).all()
        assert [log.status_novo for log in logs] == [
            "enviado", "processando", "cancelado"]


def test_dashboard_renderiza_pedidos_estoque_baixo_e_menu(app, client):
    _login_admin(app, client)
    categoria_id = _categoria(app)
    with app.app_context():
        cliente = Usuario(nome="Cliente Dashboard", email="dash@example.test",
                          ativo=True)
        cliente.set_senha("SenhaForte123")
        produto = Produto(nome="Produto Acabando", sku="ACB-001",
                          preco=Decimal("10.00"), estoque=1, estoque_minimo=5,
                          categoria_id=categoria_id, ativo=True,
                          slug="produto-acabando")
        db.session.add_all([cliente, produto])
        db.session.flush()
        pedido = Pedido(
            numero_pedido="PED-DASH-1", usuario_id=cliente.id,
            status="confirmado", status_pagamento="pago",
            subtotal=Decimal("10.00"), frete=Decimal("15.00"),
            total=Decimal("25.00"), endereco_entrega={"cep": "14400000"},
        )
        db.session.add(pedido)
        db.session.commit()
        pedido_id, produto_id = pedido.id, produto.id

    pagina = client.get("/admin/").get_data(as_text=True)
    assert "Carregar via API" not in pagina
    assert "PED-DASH-1" in pagina
    assert "Cliente Dashboard" in pagina
    assert f'href="/admin/pedidos/{pedido_id}"' in pagina
    assert "Produto Acabando" in pagina
    assert "ACB-001" in pagina
    assert f'href="/admin/produtos/editar/{produto_id}"' in pagina
    # Menu de navegação do admin presente com os destinos principais.
    for destino in ("/admin/produtos", "/admin/categorias", "/admin/pedidos",
                    "/admin/cupons", "/admin/usuarios", "/admin/configuracoes",
                    "/admin/relatorios", "/admin/produtos/estoque-baixo"):
        assert f'href="{destino}"' in pagina, destino
    assert 'action="/admin/logout"' in pagina

    # O menu também aparece nas demais telas do painel (exceto login).
    for caminho in ("/admin/produtos", "/admin/pedidos", "/admin/usuarios"):
        html = client.get(caminho).get_data(as_text=True)
        assert 'aria-label="Navegação administrativa"' in html, caminho


def test_todas_paginas_admin_respondem(app, client):
    """Nenhuma tela do painel pode retornar 500 para o admin logado."""
    _login_admin(app, client)
    categoria_id = _categoria(app)
    with app.app_context():
        produto = Produto(nome="Fone", sku="FONE-1", preco=Decimal("99.90"),
                          estoque=1, estoque_minimo=5, categoria_id=categoria_id,
                          slug="fone", ativo=True)
        db.session.add(produto)
        db.session.commit()
        produto_id = produto.id
    for path in ["/admin/", "/admin/produtos", "/admin/produtos/novo",
                 f"/admin/produtos/editar/{produto_id}", "/admin/categorias",
                 "/admin/categorias/nova", f"/admin/categorias/editar/{categoria_id}",
                 "/admin/pedidos", "/admin/cupons", "/admin/cupons/novo",
                 "/admin/usuarios", "/admin/usuarios/novo",
                 "/admin/produtos/estoque-baixo", "/admin/relatorios",
                 "/admin/configuracoes"]:
        response = client.get(path)
        assert response.status_code == 200, f"{path} -> {response.status_code}"


def test_admin_produtos_com_campos_nulos_do_sql(app, client):
    """Produtos inseridos via SQL podem ter estoque_minimo/ativo NULL."""
    _login_admin(app, client)
    categoria_id = _categoria(app)
    with app.app_context():
        produto = Produto(nome="Legado SQL", sku="LEGADO-1", preco=Decimal("10.00"),
                          estoque=3, estoque_minimo=None, categoria_id=categoria_id,
                          slug="legado-sql", ativo=None, destaque=None)
        db.session.add(produto)
        db.session.commit()
    response = client.get("/admin/produtos")
    assert response.status_code == 200
    assert "Legado SQL" in response.get_data(as_text=True)


def test_admin_produto_peso_em_gramas_recusado(app, client):
    """Peso é em kg: 150 (gramas) estouraria frete/cotação, deve recusar."""
    _login_admin(app, client)
    categoria_id = _categoria(app)
    response = _post(client, "/admin/produtos/novo", {
        "nome": "Camiseta", "sku": "CAM-150", "categoria_id": str(categoria_id),
        "preco": "59.90", "estoque": "10", "estoque_minimo": "5",
        "peso": "150", "ativo": "on",
    })
    assert response.status_code == 400
    assert "unidade" in response.get_data(as_text=True)
    with app.app_context():
        assert Produto.query.filter_by(sku="CAM-150").first() is None
