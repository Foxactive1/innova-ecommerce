# app/api/pedidos.py
import re
from datetime import datetime, timezone
from decimal import Decimal

from flask import Blueprint, current_app, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from sqlalchemy.exc import IntegrityError

from app.api.helpers import api_response
from app.extensions import db
from app.models.pedido import Pedido
from app.models.usuario import Usuario
from app.services.asaas_service import (
    AsaasError,
    AsaasInconclusiveError,
    AsaasService,
    AsaasValidationError,
)
from app.services.pedido_service import FretePrecoDivergente, PedidoService
from app.utils.validators import somente_digitos, validate_documento, validate_phone

pedidos_bp = Blueprint("pedidos", __name__)

_IDEMPOTENCY_KEY_RE = re.compile(r"^[A-Za-z0-9._-]{8,80}$")


@pedidos_bp.route("/", methods=["GET"])
@jwt_required()
def listar_pedidos():
    user_id = get_jwt_identity()
    pagina = max(request.args.get("pagina", 1, type=int), 1)
    por_pagina = min(max(request.args.get("por_pagina", 10, type=int), 1), 100)
    paginacao = PedidoService.listar_pedidos_usuario(user_id, pagina, por_pagina)
    return api_response(True, "Pedidos carregados", {
        "pedidos": [pedido.to_dict(include_items=False) for pedido in paginacao.items],
        "total": paginacao.total,
        "pagina": paginacao.page,
        "paginas": paginacao.pages,
    })


@pedidos_bp.route("/", methods=["POST"])
@jwt_required()
def criar_pedido():
    return api_response(
        False,
        "Utilize o endpoint /checkout para iniciar um pagamento seguro.",
        status_code=503,
    )


def _resposta_checkout(pedido, *, replay, status_code):
    sem_cobranca = (
        pedido.status_pagamento in ("pago", "confirmado")
        and not pedido.transacao_id
    )
    return api_response(
        True,
        "Pedido confirmado. Não há valor a pagar."
        if sem_cobranca else
        "Pedido criado. Conclua o pagamento na página segura do Asaas.",
        {
            "pedido": pedido.to_dict(include_items=False),
            "checkout_url": pedido.checkout_invoice_url,
            "payment_id": pedido.transacao_id,
            "sem_cobranca": sem_cobranca,
            "idempotent_replay": replay,
        },
        status_code=status_code,
    )


def _vincular_cobranca(pedido, cobranca):
    pedido.transacao_id = cobranca["payment_id"]
    pedido.checkout_invoice_url = cobranca["invoice_url"]
    db.session.commit()


def _concluir_checkout(pedido, usuario, cpf_cnpj, *, novo):
    """Garante a cobrança do pedido sem duplicar pedido nem cobrança.

    A linha do pedido é travada (SELECT ... FOR UPDATE) durante a
    criação da cobrança: retries paralelos com a mesma chave serializam
    aqui em vez de gerar duas invoices. O lock segura uma conexão
    durante o HTTP ao Asaas (timeout limitado); aceitável no piloto e
    preferível a cobrança duplicada.
    """
    if pedido.status == "cancelado":
        return api_response(
            False,
            "Este pedido foi cancelado. Refaça a compra para gerar um novo pagamento.",
            status_code=409,
        )
    if pedido.transacao_id and pedido.checkout_invoice_url:
        return _resposta_checkout(pedido, replay=not novo, status_code=201 if novo else 200)
    if pedido.status_pagamento in ("pago", "confirmado") and not pedido.transacao_id:
        # Replay de pedido gratuito já confirmado (total zero).
        return _resposta_checkout(pedido, replay=not novo, status_code=201 if novo else 200)

    # Total zero (ex.: cupom 100% + retirada): confirma sem gateway,
    # em vez de chamar o Asaas com value=0.
    if Decimal(str(pedido.total or 0)) <= 0:
        documento = somente_digitos(cpf_cnpj)
        if validate_documento(documento) and usuario.cpf != documento:
            usuario.cpf = documento
        pedido.status_pagamento = "pago"
        pedido.status = "confirmado"
        pedido.data_pagamento = datetime.now(timezone.utc)
        db.session.commit()
        return _resposta_checkout(pedido, replay=not novo, status_code=201 if novo else 200)

    if not current_app.config.get("ASAAS_ENABLED", False):
        # Sem gateway e com valor a cobrar: pedido recém-criado é
        # cancelado liberando estoque/cupom; replay de pedido antigo
        # é mantido para nova tentativa quando o gateway voltar.
        if novo:
            PedidoService.cancelar_pedido(pedido.id, usuario.id)
        return api_response(
            False, "Pagamento online temporariamente indisponível.",
            status_code=503,
        )

    # O documento só é gravado no cadastro DEPOIS que o Asaas aceita a
    # cobrança: gravar antes (mesmo com 11/14 dígitos) prendia um CPF com
    # dígito verificador errado e travava as próximas tentativas.
    documento = re.sub(r"\D", "", str(cpf_cnpj or ""))

    pedido = (
        Pedido.query.filter_by(id=pedido.id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    if pedido.status == "cancelado":
        db.session.rollback()
        return api_response(
            False,
            "Este pedido foi cancelado. Refaça a compra para gerar um novo pagamento.",
            status_code=409,
        )
    if pedido.transacao_id and pedido.checkout_invoice_url:
        db.session.rollback()
        return _resposta_checkout(pedido, replay=True, status_code=200)

    try:
        cobranca = AsaasService.criar_cobranca_hospedada(
            pedido, usuario, cpf_cnpj=cpf_cnpj
        )
        if validate_documento(documento) and usuario.cpf != documento:
            usuario.cpf = documento
        _vincular_cobranca(pedido, cobranca)
    except AsaasInconclusiveError:
        # A cobrança pode ter sido criada e a resposta se perdido: concilia
        # pelo externalReference em vez de cancelar o pedido ou duplicar.
        db.session.rollback()
        try:
            cobranca = AsaasService.buscar_cobranca_por_referencia(
                pedido.numero_pedido
            )
        except AsaasError:
            cobranca = None
        if cobranca:
            _vincular_cobranca(pedido, cobranca)
            return _resposta_checkout(
                pedido, replay=not novo, status_code=201 if novo else 200
            )
        current_app.logger.warning(
            "Checkout inconclusivo para o pedido %s; aguardando nova tentativa "
            "com a mesma chave de idempotência.", pedido.numero_pedido,
        )
        return api_response(
            False,
            "Não foi possível confirmar o pagamento agora. Tente novamente "
            "em instantes; seu pedido foi mantido e não será duplicado.",
            {"pedido_id": pedido.id, "retryable": True},
            status_code=502,
        )
    except AsaasValidationError as exc:
        # Erro corrigível (ex.: CPF/CNPJ): mantém o pedido para nova tentativa.
        db.session.rollback()
        return api_response(False, str(exc), status_code=400)
    except AsaasError as exc:
        db.session.rollback()
        try:
            PedidoService.cancelar_pedido(pedido.id, usuario.id)
        except Exception:
            current_app.logger.exception(
                "Falha ao compensar pedido %s após erro no Asaas.", pedido.id
            )
        return api_response(False, str(exc), status_code=502)
    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Falha ao vincular cobrança Asaas ao pedido %s.", pedido.id
        )
        return api_response(
            False, "Não foi possível concluir a solicitação de pagamento.",
            {"pedido_id": pedido.id, "retryable": True},
            status_code=500,
        )

    return _resposta_checkout(pedido, replay=False, status_code=201 if novo else 200)


@pedidos_bp.route("/checkout", methods=["POST"])
@jwt_required()
def iniciar_checkout():
    """Cria o pedido e uma cobrança Asaas com página de pagamento hospedada.

    Aceita ``Idempotency-Key`` (header ou campo ``idempotency_key``): repetir
    a requisição com a mesma chave retorna o mesmo pedido/cobrança, mesmo
    após timeout ou clique duplo.
    """
    payload = request.get_json(silent=True) or {}
    endereco = payload.get("endereco_entrega")
    if not isinstance(endereco, dict) or not endereco.get("cep"):
        return api_response(False, "Informe um endereço de entrega válido.", status_code=400)

    idempotency_key = request.headers.get("Idempotency-Key") or payload.get(
        "idempotency_key"
    )
    if idempotency_key is not None:
        if not isinstance(idempotency_key, str) or not _IDEMPOTENCY_KEY_RE.match(
            idempotency_key
        ):
            return api_response(
                False, "Chave de idempotência inválida.", status_code=400
            )

    try:
        usuario_id = int(get_jwt_identity())
    except (TypeError, ValueError):
        return api_response(False, "Sessão inválida. Faça login novamente.", status_code=401)

    usuario = db.session.get(Usuario, usuario_id)
    if not usuario or not usuario.ativo:
        return api_response(False, "Usuário não encontrado ou inativo.", status_code=403)

    # Libera reservas vencidas do próprio usuário (estoque/cupom).
    PedidoService.expirar_oportunista(usuario_id=usuario.id, limite=5)

    # Contas antigas podem não ter telefone/documento: a entrega exige
    # os dois (etiqueta), a retirada dispensa telefone. Documento
    # informado inválido é recusado sempre; o válido fica no cadastro.
    servico = str(payload.get("frete_servico_id") or "")
    telefone = somente_digitos(payload.get("telefone")) or somente_digitos(usuario.telefone)
    documento = somente_digitos(payload.get("cpf_cnpj")) or somente_digitos(usuario.cpf)
    faltando = []
    if servico != "retirada" and not validate_phone(telefone):
        faltando.append("telefone/WhatsApp válido com DDD")
    if servico != "retirada" and not validate_documento(documento):
        faltando.append("CPF ou CNPJ válido")
    if faltando:
        return api_response(
            False,
            "Complete seu cadastro para a entrega: informe " + " e ".join(faltando) + ".",
            {"codigo": "cadastro_incompleto"},
            status_code=400,
        )
    if somente_digitos(payload.get("cpf_cnpj")) and not validate_documento(documento):
        return api_response(False, "Informe um CPF ou CNPJ válido.", status_code=400)
    if validate_documento(documento):
        dono = Usuario.query.filter_by(cpf=documento).first()
        if dono and dono.id != usuario.id:
            return api_response(
                False, "Este CPF/CNPJ já está cadastrado em outra conta.",
                status_code=400,
            )
    if validate_phone(telefone) and usuario.telefone != telefone:
        usuario.telefone = telefone
        db.session.commit()

    if idempotency_key:
        existente = Pedido.query.filter_by(
            usuario_id=usuario.id,
            checkout_idempotency_key=idempotency_key,
        ).first()
        if existente:
            return _concluir_checkout(
                existente, usuario, payload.get("cpf_cnpj"), novo=False
            )

    try:
        pedido, erro = PedidoService.criar_pedido(
            usuario_id=usuario.id,
            endereco_entrega=endereco,
            metodo_pagamento="asaas",
            cupom_codigo=payload.get("cupom_codigo"),
            checkout_idempotency_key=idempotency_key,
            frete_servico_id=payload.get("frete_servico_id"),
            frete_preco_esperado=payload.get("frete_preco_esperado"),
            aceitar_novo_preco=bool(payload.get("aceitar_novo_preco")),
        )
    except FretePrecoDivergente as exc:
        db.session.rollback()
        return api_response(
            False, str(exc),
            {
                "codigo": "frete_preco_divergente",
                "subtotal": float(exc.subtotal),
                "frete": float(exc.frete),
                "total": float(exc.total),
                "opcoes": [
                    {
                        "servico_id": str(opcao["servico_id"]),
                        "nome": opcao["nome"],
                        "transportadora": opcao.get("transportadora"),
                        "preco": float(opcao["preco"]),
                        "prazo_min": opcao.get("prazo_min"),
                        "prazo_max": opcao.get("prazo_max"),
                    }
                    for opcao in exc.cotacao["opcoes"]
                ],
            },
            status_code=409,
        )
    except IntegrityError:
        # Corrida entre duas requisições com a mesma chave: a outra venceu.
        db.session.rollback()
        existente = Pedido.query.filter_by(
            usuario_id=usuario.id,
            checkout_idempotency_key=idempotency_key,
        ).first()
        if existente:
            return _concluir_checkout(
                existente, usuario, payload.get("cpf_cnpj"), novo=False
            )
        raise
    if erro:
        return api_response(False, erro, status_code=400)

    return _concluir_checkout(pedido, usuario, payload.get("cpf_cnpj"), novo=True)


@pedidos_bp.route("/<int:pedido_id>", methods=["GET"])
@jwt_required()
def obter_pedido(pedido_id):
    pedido = PedidoService.obter_pedido(pedido_id, usuario_id=get_jwt_identity())
    if not pedido:
        return api_response(False, "Pedido não encontrado", status_code=404)
    return api_response(True, "Pedido carregado", pedido.to_dict(include_items=True))


@pedidos_bp.route("/por-transacao/<transacao_id>", methods=["GET"])
@jwt_required()
def obter_pedido_por_transacao(transacao_id):
    pedido = PedidoService.obter_por_transacao(transacao_id, get_jwt_identity())
    if not pedido:
        return api_response(False, "Pedido não encontrado", status_code=404)
    return api_response(True, "Pedido carregado", pedido.to_dict(include_items=True))


@pedidos_bp.route("/<int:pedido_id>/cancelar", methods=["POST"])
@jwt_required()
def cancelar_pedido(pedido_id):
    sucesso, mensagem = PedidoService.cancelar_pedido(
        pedido_id, usuario_id=get_jwt_identity()
    )
    if sucesso:
        return api_response(True, mensagem)
    status_code = 404 if mensagem == "Pedido não encontrado" else 400
    return api_response(False, mensagem, status_code=status_code)
