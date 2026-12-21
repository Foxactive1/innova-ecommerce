# app/services/cupom_service.py
from decimal import Decimal

from app.models.cupom import Cupom


class CupomService:
    @staticmethod
    def validar_cupom(codigo, valor_pedido, usuario_id=None):
        """Valida o cupom para o usuário e valor informados."""
        cupom = Cupom.query.filter_by(codigo=codigo.strip().upper()).first()
        if not cupom:
            return False, "Cupom não encontrado", None

        valor = Decimal(str(valor_pedido))
        valido, mensagem = cupom.esta_valido(valor, usuario_id)
        if not valido:
            return False, mensagem, None
        return True, "Cupom válido", cupom

    @staticmethod
    def calcular_desconto(cupom, valor_pedido):
        return float(cupom.calcular_desconto(Decimal(str(valor_pedido))))
