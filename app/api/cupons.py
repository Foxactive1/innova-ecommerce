# app/api/cupons.py
from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.api.helpers import api_response
from app.services.cupom_service import CupomService

cupons_bp = Blueprint("cupons", __name__)


@cupons_bp.route("/validar/<codigo>", methods=["GET"])
@jwt_required()
def validar_cupom(codigo):
    valor_pedido = request.args.get("valor", 0, type=float)
    if valor_pedido < 0:
        return api_response(False, "Valor do pedido inválido.", status_code=400)

    valido, mensagem, cupom = CupomService.validar_cupom(
        codigo,
        valor_pedido,
        usuario_id=get_jwt_identity(),
    )
    if valido:
        return api_response(True, mensagem, cupom.to_dict())
    return api_response(False, mensagem, status_code=400)
