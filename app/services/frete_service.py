# app/services/frete_service.py
from decimal import Decimal
from app.models.configuracao_sistema import ConfiguracaoSistema

class FreteService:
    @staticmethod
    def calcular_frete(cep_destino, peso_total=0, valor_pedido=0):
        """Calcula valor do frete (implementação simplificada)."""
        # Frete grátis se valor mínimo atingido
        frete_gratis_minimo = ConfiguracaoSistema.get('frete.gratis_acima_de', 200.00)
        if valor_pedido >= frete_gratis_minimo:
            return Decimal('0.00')
        
        # Valor fixo base
        valor_fixo = ConfiguracaoSistema.get('frete.valor_fixo', 15.00)
        frete = Decimal(str(valor_fixo))
        
        # Adicional por peso (R$ 1 por kg acima de 1kg)
        if peso_total > 1:
            adicional = Decimal(str(peso_total - 1)) * Decimal('1.00')
            frete += adicional
        
        return frete