# app/api/frete.py
"""Cotação de frete do checkout a partir do carrinho do usuário."""
import re

from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.api.helpers import api_response
from app.models.carrinho_item import CarrinhoItem
from app.models.produto import Produto
from app.services.frete_service import FreteService

frete_bp = Blueprint("frete", __name__)


@frete_bp.route("/cotar", methods=["POST"])
@jwt_required()
def cotar_frete():
    payload = request.get_json(silent=True) or {}
    cep = re.sub(r"\D", "", str(payload.get("cep") or ""))
    if len(cep) != 8:
        return api_response(False, "Informe um CEP válido para cotar o frete.", status_code=400)

    try:
        usuario_id = int(get_jwt_identity())
    except (TypeError, ValueError):
        return api_response(False, "Sessão inválida. Faça login novamente.", status_code=401)

    itens_carrinho = CarrinhoItem.query.filter_by(usuario_id=usuario_id).all()
    if not itens_carrinho:
        return api_response(False, "Carrinho vazio.", status_code=400)

    itens = []
    subtotal = 0
    for item in itens_carrinho:
        produto = Produto.query.filter_by(id=item.produto_id, ativo=True).first()
        if not produto:
            return api_response(
                False, "Um produto do carrinho não está mais disponível.", status_code=400
            )
        itens.append((produto, item.quantidade))
        subtotal += produto.preco_final * item.quantidade

    cotacao = FreteService.cotar_opcoes(cep, itens, subtotal)
    return api_response(True, "Opções de frete calculadas", {
        "fonte": cotacao["fonte"],
        "frete_gratis_aplicado": cotacao["frete_gratis_aplicado"],
        "subtotal": float(subtotal),
        "opcoes": [
            {
                "servico_id": str(opcao["servico_id"]),
                "nome": opcao["nome"],
                "transportadora": opcao.get("transportadora"),
                "preco": float(opcao["preco"]),
                "preco_original": float(opcao.get("preco_original", opcao["preco"])),
                "prazo_min": opcao.get("prazo_min"),
                "prazo_max": opcao.get("prazo_max"),
            }
            for opcao in cotacao["opcoes"]
        ],
    })
