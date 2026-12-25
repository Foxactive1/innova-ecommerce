# app/models/cupom.py
from decimal import Decimal
from datetime import datetime, timezone
from app.extensions import db
from app.models.base import BaseModel

class Cupom(BaseModel):
    __tablename__ = 'cupons'

    codigo = db.Column(db.String(50), unique=True, nullable=False, index=True)
    descricao = db.Column(db.String(200))
    tipo = db.Column(db.String(20), nullable=False)  # 'percentual', 'valor_fixo', 'frete_gratis'
    valor = db.Column(db.Numeric(10, 2), nullable=False)
    valor_minimo = db.Column(db.Numeric(10, 2), default=0)
    valor_maximo_desconto = db.Column(db.Numeric(10, 2))
    data_inicio = db.Column(db.DateTime, nullable=False)
    data_fim = db.Column(db.DateTime, nullable=False)
    limite_uso = db.Column(db.Integer)
    usado = db.Column(db.Integer, default=0)
    limite_por_usuario = db.Column(db.Integer, default=1)
    ativo = db.Column(db.Boolean, default=True, index=True)
    produtos_ids = db.Column(db.JSON)
    categorias_ids = db.Column(db.JSON)

    pedidos = db.relationship('Pedido', back_populates='cupom', lazy='dynamic')
    logs_uso = db.relationship('LogUsoCupom', back_populates='cupom', lazy='dynamic', cascade='all, delete-orphan')

    __table_args__ = (
        db.Index('idx_cupom_codigo_ativo', 'codigo', 'ativo'),
    )

    @staticmethod
    def _ids(valor):
        """Normaliza o JSON de IDs (ints ou strings) para set de ints."""
        ids = set()
        for item in valor or []:
            try:
                ids.add(int(item))
            except (TypeError, ValueError):
                continue
        return ids

    @property
    def tem_escopo(self):
        return bool(self._ids(self.produtos_ids) or self._ids(self.categorias_ids))

    def base_elegivel(self, itens):
        """Base de cálculo do desconto conforme o escopo do cupom.

        ``itens``: lista de (produto, quantidade, preco_unitario).
        Sem escopo, retorna None (desconto sobre o subtotal inteiro).
        Com escopo, soma só os itens elegíveis: produto em
        ``produtos_ids`` OU categoria em ``categorias_ids`` (união).
        """
        produtos_ids = self._ids(self.produtos_ids)
        categorias_ids = self._ids(self.categorias_ids)
        if not produtos_ids and not categorias_ids:
            return None
        base = Decimal('0.00')
        for produto, quantidade, preco_unitario in itens:
            if produto.id in produtos_ids or produto.categoria_id in categorias_ids:
                base += (preco_unitario or Decimal('0.00')) * (quantidade or 0)
        return base

    def esta_valido(self, valor_pedido=Decimal('0.00'), usuario_id=None):
        # valor_minimo é conferido sobre o subtotal TOTAL do pedido,
        # mesmo em cupom com escopo (o desconto é que incide só
        # sobre a base elegível).
        agora = datetime.now(timezone.utc)
        inicio = self.data_inicio
        fim = self.data_fim
        # PostgreSQL/SQLite podem devolver DateTime sem tzinfo, embora o modelo
        # compare sempre em UTC. Normalizar evita TypeError naive/aware.
        if inicio.tzinfo is None:
            inicio = inicio.replace(tzinfo=timezone.utc)
        if fim.tzinfo is None:
            fim = fim.replace(tzinfo=timezone.utc)

        if not self.ativo:
            return False, "Cupom inativo"
        if agora < inicio:
            return False, "Cupom ainda não disponível"
        if agora > fim:
            return False, "Cupom expirado"
        if self.limite_uso is not None and (self.usado or 0) >= self.limite_uso:
            return False, "Limite de uso atingido"
        if usuario_id is not None and self.limite_por_usuario:
            from app.models.log_uso_cupom import LogUsoCupom

            usos_usuario = LogUsoCupom.query.filter_by(
                cupom_id=self.id,
                usuario_id=usuario_id,
            ).count()
            if usos_usuario >= self.limite_por_usuario:
                return False, "Você já utilizou este cupom o número máximo de vezes."
        valor_minimo = self.valor_minimo or Decimal('0.00')
        if valor_pedido < valor_minimo:
            return False, f"Valor mínimo de R$ {valor_minimo:.2f} não atingido"
        return True, "Cupom válido"

    def calcular_desconto(self, valor_pedido):
        # valor_pedido é a base do desconto: subtotal inteiro ou, em
        # cupom com escopo, a base elegível (ver base_elegivel).
        valor_pedido = valor_pedido or Decimal('0.00')
        valor = self.valor or Decimal('0.00')
        if self.tipo == 'percentual':
            desconto = valor_pedido * (valor / 100)
            if self.valor_maximo_desconto:
                desconto = min(desconto, self.valor_maximo_desconto)
            return desconto
        elif self.tipo == 'valor_fixo':
            return min(valor, valor_pedido)
        elif self.tipo == 'frete_gratis':
            return Decimal('0.00')  # Aplicado no frete
        return Decimal('0.00')

    def to_dict(self):
        data = super().to_dict()
        data.update({
            'codigo': self.codigo,
            'descricao': self.descricao,
            'tipo': self.tipo,
            'valor': float(self.valor or 0),
            'valor_minimo': float(self.valor_minimo) if self.valor_minimo else None,
            'data_inicio': self.data_inicio.isoformat(),
            'data_fim': self.data_fim.isoformat(),
            'limite_uso': self.limite_uso,
            'usado': self.usado or 0,
            'produtos_ids': sorted(self._ids(self.produtos_ids)) or None,
            'categorias_ids': sorted(self._ids(self.categorias_ids)) or None,
            'ativo': self.ativo,
            'disponivel': self.esta_valido()[0]
        })
        return data