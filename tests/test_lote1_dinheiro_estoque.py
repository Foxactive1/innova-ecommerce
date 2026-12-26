"""Lote 1 (dinheiro/estoque): etiqueta sem recomprar, cancelamento com
devolução única e invalidação da cobrança, expiração, webhook com valor
e estados monotônicos, estorno com saldo."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import requests
from flask_jwt_extended import create_access_token

from app.extensions import db
from app.models.categoria import Categoria
from app.models.cupom import Cupom
from app.models.log_uso_cupom import LogUsoCupom
from app.models.pedido import Pedido
from app.models.pedido_item import PedidoItem
from app.models.produto import Produto
from app.models.usuario import Usuario
from app.services.asaas_service import AsaasService
from app.services.pedido_service import PedidoService

ENDERECO = {"cep": "01310100", "logradouro": "Av. Paulista", "numero": "1000",
            "bairro": "Bela Vista", "cidade": "São Paulo", "estado": "SP"}


def _usuario(email="cliente@example.test", **kwargs):
    usuario = Usuario(nome="Cliente", email=email, ativo=True,
                      email_verificado=True, **kwargs)
    usuario.set_senha("SenhaForte123")
    db.session.add(usuario)
    db.session.flush()
    return usuario


def _pedido_com_estoque(app, *, status="pendente", status_pagamento="pendente",
                        transacao_id=None, com_cupom=False, idade_horas=0):
    with app.app_context():
        categoria = Categoria(nome="Moda", slug="moda-lote1")
        cliente = _usuario()
        db.session.add(categoria)
        db.session.flush()
        produto = Produto(nome="Camiseta", sku="CAM-L1", preco=Decimal("50.00"),
                          categoria_id=categoria.id, estoque=7, ativo=True,
                          slug="camiseta-l1")
        db.session.add(produto)
        db.session.flush()
        cupom = None
        if com_cupom:
            agora = datetime.now(timezone.utc)
            cupom = Cupom(
                codigo="BEMVINDO", tipo="percentual", valor=Decimal("10"),
                data_inicio=agora - timedelta(days=1),
                data_fim=agora + timedelta(days=30),
                limite_uso=1, usado=1, ativo=True,
            )
            db.session.add(cupom)
            db.session.flush()
        pedido = Pedido(
            usuario_id=cliente.id, status=status,
            status_pagamento=status_pagamento,
            subtotal=Decimal("100.00"), desconto=Decimal("0.00"),
            frete=Decimal("0.00"), total=Decimal("100.00"),
            endereco_entrega=ENDERECO, metodo_pagamento="asaas",
            transacao_id=transacao_id,
            cupom_id=cupom.id if cupom else None,
            cupom_codigo=cupom.codigo if cupom else None,
        )
        if idade_horas:
            pedido.data_criacao = (
                datetime.now(timezone.utc).replace(tzinfo=None)
                - timedelta(hours=idade_horas)
            )
        db.session.add(pedido)
        db.session.flush()
        db.session.add(PedidoItem(
            pedido_id=pedido.id, produto_id=produto.id, quantidade=3,
            preco_unitario=Decimal("50.00"), subtotal=Decimal("100.00"),
        ))
        if cupom:
            db.session.add(LogUsoCupom(
                cupom_id=cupom.id, pedido_id=pedido.id,
                usuario_id=cliente.id, valor_desconto=Decimal("10.00"),
            ))
        db.session.commit()
        return pedido.id, produto.id, cliente.id, cupom.id if cupom else None


# ---------------------------------------------------------------- etiqueta
class _Resposta:
    def __init__(self, dados, status_code=200):
        self._dados, self.status_code = dados, status_code

    def json(self):
        return self._dados


def test_etiqueta_falha_apos_compra_retoma_sem_recomprar(app, client, monkeypatch):
    app.config.update(
        MELHOR_ENVIO_ENABLED=True, MELHOR_ENVIO_TOKEN="token-teste",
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
    pedido_id, _, cliente_id, _ = _pedido_com_estoque(
        app, status="confirmado", status_pagamento="pago")
    with app.app_context():
        admin = _usuario("admin@example.test", admin=True)
        cliente = db.session.get(Usuario, cliente_id)
        cliente.cpf = "52998224725"
        cliente.telefone = "11988887777"
        pedido = db.session.get(Pedido, pedido_id)
        pedido.tipo_frete = "Correios PAC"
        pedido.frete_servico_id = "1"
        db.session.commit()
        admin_id = admin.id
    app.config["WTF_CSRF_ENABLED"] = False
    with client.session_transaction() as session:
        session["admin_user_id"] = admin_id

    chamadas = []
    gerar_falha = {"ativo": True}

    def post(url, json=None, headers=None, timeout=None):
        chamadas.append(url)
        if url.endswith("/me/cart"):
            return _Resposta({"id": "etq-1", "status": "pending"})
        if url.endswith("/shipment/checkout"):
            return _Resposta({"purchase": {"id": "compra-1"}})
        if url.endswith("/shipment/generate"):
            if gerar_falha["ativo"]:
                return _Resposta({"error": "falha temporária"}, 422)
            return _Resposta({"etq-1": {"status": "generated"}})
        if url.endswith("/shipment/print"):
            return _Resposta({"url": "https://sandbox.example.test/etq.pdf"})
        if url.endswith("/shipment/tracking"):
            return _Resposta({"etq-1": {"status": "generated",
                                         "tracking": "AA123456789BR"}})
        raise AssertionError(url)

    monkeypatch.setattr(requests, "post", post)

    # 1º clique: compra debita, gerar falha -> etapa 'comprada' salva.
    assert client.post(f"/admin/pedidos/{pedido_id}/etiqueta").status_code == 302
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.etiqueta_id == "etq-1"
        assert pedido.etiqueta_status == "comprada"
        assert pedido.etiqueta_url is None

    # 2º clique: retoma do gerar, sem carrinho nem checkout de novo.
    # A geração é assíncrona: para em 'gerada', sem pedir o PDF ainda.
    gerar_falha["ativo"] = False
    assert client.post(f"/admin/pedidos/{pedido_id}/etiqueta").status_code == 302
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.etiqueta_status == "gerada"
        assert pedido.etiqueta_url is None

    # 3º clique: obtém o PDF e o rastreio, sem recomprar nem gerar de novo.
    assert client.post(f"/admin/pedidos/{pedido_id}/etiqueta").status_code == 302
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.etiqueta_url.endswith("etq.pdf")
        assert pedido.codigo_rastreio == "AA123456789BR"
    assert sum(u.endswith("/me/cart") for u in chamadas) == 1
    assert sum(u.endswith("/shipment/checkout") for u in chamadas) == 1
    # gerar: 1 tentativa que falhou + 1 retomada; o clique do PDF não regenera.
    assert sum(u.endswith("/shipment/generate") for u in chamadas) == 2


# ------------------------------------------------------------ cancelamento
def test_cancelamento_devolve_uma_vez_e_exclui_cobranca(app, monkeypatch):
    app.config["ASAAS_ENABLED"] = True
    pedido_id, produto_id, cliente_id, cupom_id = _pedido_com_estoque(
        app, transacao_id="pay_cancelar", com_cupom=True)
    excluidas = []
    monkeypatch.setattr(
        AsaasService, "excluir_cobranca",
        classmethod(lambda cls, payment_id: excluidas.append(payment_id)),
    )
    with app.app_context():
        sucesso, _ = PedidoService.cancelar_pedido(pedido_id, cliente_id)
        assert sucesso
        # Segunda tentativa não devolve de novo nem exclui de novo.
        sucesso, _ = PedidoService.cancelar_pedido(pedido_id, cliente_id)
        assert not sucesso
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.status == "cancelado"
        assert pedido.estoque_devolvido is True
        assert db.session.get(Produto, produto_id).estoque == 10
        assert db.session.get(Cupom, cupom_id).usado == 0
        assert LogUsoCupom.query.filter_by(pedido_id=pedido_id).count() == 0
    assert excluidas == ["pay_cancelar"]


def test_expiracao_libera_estoque_e_cupom(app, monkeypatch):
    app.config["ASAAS_ENABLED"] = True
    pedido_id, produto_id, _, cupom_id = _pedido_com_estoque(
        app, transacao_id="pay_expirar", com_cupom=True, idade_horas=25)
    excluidas = []
    monkeypatch.setattr(
        AsaasService, "excluir_cobranca",
        classmethod(lambda cls, payment_id: excluidas.append(payment_id)),
    )
    with app.app_context():
        assert PedidoService.expirar_pedidos(horas=24) == 1
        assert PedidoService.expirar_pedidos(horas=24) == 0
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.status == "cancelado"
        assert db.session.get(Produto, produto_id).estoque == 10
        assert db.session.get(Cupom, cupom_id).usado == 0
    assert excluidas == ["pay_expirar"]


def test_admin_nao_cancela_pedido_pago(app, client):
    pedido_id, produto_id, _, _ = _pedido_com_estoque(
        app, status="confirmado", status_pagamento="pago")
    with app.app_context():
        admin = _usuario("admin2@example.test", admin=True)
        db.session.commit()
        admin_id = admin.id
    app.config["WTF_CSRF_ENABLED"] = False
    with client.session_transaction() as session:
        session["admin_user_id"] = admin_id
    assert client.post(
        f"/admin/pedidos/{pedido_id}/status",
        data={"status": "cancelado"},
    ).status_code == 302
    with app.app_context():
        assert db.session.get(Pedido, pedido_id).status == "confirmado"
        assert db.session.get(Produto, produto_id).estoque == 7


# ------------------------------------------------------------------ webhook
def _webhook(client, app, event_id, event_type, payment):
    app.config["ASAAS_WEBHOOK_TOKEN"] = "token-de-webhook-com-mais-de-32-caracteres"
    return client.post(
        "/api/webhooks/asaas",
        json={"id": event_id, "event": event_type, "payment": payment},
        headers={"asaas-access-token": app.config["ASAAS_WEBHOOK_TOKEN"]},
    )


def test_webhook_valor_divergente_vai_para_revisao(app, client):
    pedido_id, _, _, _ = _pedido_com_estoque(app, transacao_id="pay_wh_1")
    resposta = _webhook(client, app, "evt_div", "PAYMENT_RECEIVED",
                        {"id": "pay_wh_1", "status": "RECEIVED", "value": 1.00})
    assert resposta.status_code == 200
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.status_pagamento == "revisao_pagamento"
        assert pedido.status == "pendente"


def test_webhook_nao_regride_entregue_nem_ressuscita_estornado(app, client):
    pedido_id, _, _, _ = _pedido_com_estoque(
        app, status="entregue", status_pagamento="pago",
        transacao_id="pay_wh_2")
    _webhook(client, app, "evt_tardio", "PAYMENT_RECEIVED",
             {"id": "pay_wh_2", "status": "RECEIVED", "value": 100.00})
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.status == "entregue"
        assert pedido.status_pagamento == "pago"
        pedido.status_pagamento = "estornado"
        db.session.commit()
    _webhook(client, app, "evt_ressuscita", "PAYMENT_RECEIVED",
             {"id": "pay_wh_2", "status": "RECEIVED", "value": 100.00})
    with app.app_context():
        assert db.session.get(Pedido, pedido_id).status_pagamento == "estornado"


def test_webhook_overdue_libera_estoque_uma_vez(app, client):
    pedido_id, produto_id, _, cupom_id = _pedido_com_estoque(
        app, transacao_id="pay_wh_3", com_cupom=True)
    _webhook(client, app, "evt_overdue", "PAYMENT_OVERDUE",
             {"id": "pay_wh_3", "status": "OVERDUE", "value": 100.00})
    _webhook(client, app, "evt_deleted", "PAYMENT_DELETED",
             {"id": "pay_wh_3", "status": "DELETED", "value": 100.00})
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.status_pagamento == "falhou"
        assert pedido.status == "cancelado"
        assert db.session.get(Produto, produto_id).estoque == 10
        assert db.session.get(Cupom, cupom_id).usado == 0


# ------------------------------------------------------------------ estorno
def test_estorno_respeita_saldo_restante(app, client, monkeypatch):
    pedido_id, _, cliente_id, _ = _pedido_com_estoque(
        app, status="confirmado", status_pagamento="estorno_parcial",
        transacao_id="pay_estorno")
    with app.app_context():
        admin = _usuario("admin3@example.test", admin=True)
        pedido = db.session.get(Pedido, pedido_id)
        pedido.valor_estornado = Decimal("60.00")  # total 100, saldo 40
        db.session.commit()
        token = create_access_token(identity=str(admin.id))
    chamadas = []
    monkeypatch.setattr(
        AsaasService, "solicitar_estorno",
        lambda payment_id, **kwargs: chamadas.append(kwargs)
        or {"id": "ref_1", "status": "PENDING"},
    )
    headers = {"Authorization": f"Bearer {token}"}
    acima = client.post(
        f"/api/admin/pedidos/{pedido_id}/estorno", headers=headers,
        json={"valor": "60.00", "descricao": "Segundo parcial acima do saldo"},
    )
    assert acima.status_code == 400
    assert chamadas == []

    dentro = client.post(
        f"/api/admin/pedidos/{pedido_id}/estorno", headers=headers,
        json={"valor": "40.00", "descricao": "Restante do estorno"},
    )
    assert dentro.status_code == 202
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        assert pedido.valor_estornado == Decimal("100.00")
        assert pedido.status_pagamento == "estorno_solicitado"
