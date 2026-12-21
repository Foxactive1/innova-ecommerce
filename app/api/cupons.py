# app/api/cupons.py
from flask import Blueprint, request
from app.api.helpers import api_response
from app.services.cupom_service import CupomService

cupons_bp = Blueprint('cupons', __name__)

@cupons_bp.route('/validar/<codigo>', methods=['GET'])
def validar_cupom(codigo):
    valor_pedido = request.args.get('valor', 0, type=float)
    valido, mensagem, cupom = CupomService.validar_cupom(codigo, valor_pedido)
    if valido:
        return api_response(True, mensagem, cupom.to_dict())
    return api_response(False, mensagem, status_code=404)