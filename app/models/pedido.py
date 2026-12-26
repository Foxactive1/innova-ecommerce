# app/models/pedido.py
import uuid
from decimal import Decimal
from datetime import datetime, timezone
from app.extensions import db
from app.models.base import BaseModel

class Pedido(BaseModel):
    __tablename__ = 'pedidos'

    numero_pedido = db.Column(db.String(50), unique=True, nullable=False, index=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False)
    status = db.Column(db.String(50), default='pendente', index=True)
    status_pagamento = db.Column(db.String(50), default='pendente', index=True)
    subtotal = db.Column(db.Numeric(10, 2), nullable=False)
    desconto = db.Column(db.Numeric(10, 2), default=0)
    frete = db.Column(db.Numeric(10, 2), default=0)
    # Auditoria: valor do frete que deixou de ser cobrado (cupom
    # frete_gratis ou limiar de frete grátis). Não entra no total —
    # o frete cobrado já é 0 nesses casos.
    desconto_frete = db.Column(
        db.Numeric(10, 2), default=Decimal('0.00'),
        server_default='0', nullable=False,
    )
    total = db.Column(db.Numeric(10, 2), nullable=False)
    endereco_entrega = db.Column(db.JSON, nullable=False)
    metodo_entrega = db.Column(db.String(50))
    tipo_frete = db.Column(db.String(100))
    frete_servico_id = db.Column(db.String(50))
    prazo_entrega_dias = db.Column(db.Integer)
    etiqueta_id = db.Column(db.String(100))
    codigo_rastreio = db.Column(db.String(100))
    etiqueta_status = db.Column(db.String(50))
    etiqueta_url = db.Column(db.String(500))
    prazo_entrega = db.Column(db.Integer)
    codigo_rastreamento = db.Column(db.String(100))
    data_envio = db.Column(db.DateTime)
    data_entrega = db.Column(db.DateTime)
    metodo_pagamento = db.Column(db.String(50))
    data_pagamento = db.Column(db.DateTime)
    transacao_id = db.Column(db.String(100))
    # Lote 1 (dinheiro/estoque): devolução de estoque/cupom uma única vez
    # e saldo de estornos já solicitados/confirmados.
    estoque_devolvido = db.Column(
        db.Boolean, default=False, server_default=db.false(), nullable=False
    )
    valor_estornado = db.Column(
        db.Numeric(10, 2), default=Decimal('0.00'),
        server_default='0', nullable=False,
    )
    # Idempotência do checkout: chave da tentativa enviada pelo cliente e
    # URL da cobrança hospedada, para repetir a requisição sem duplicar
    # pedido nem cobrança.
    checkout_idempotency_key = db.Column(db.String(80))
    checkout_invoice_url = db.Column(db.String(500))
    cupom_id = db.Column(db.Integer, db.ForeignKey('cupons.id'))
    cupom_codigo = db.Column(db.String(50))
    observacoes = db.Column(db.Text)

    usuario = db.relationship('Usuario', back_populates='pedidos')
    itens = db.relationship('PedidoItem', back_populates='pedido', cascade='all, delete-orphan', lazy='dynamic')
    cupom = db.relationship('Cupom', back_populates='pedidos')
    logs = db.relationship('LogPedido', back_populates='pedido', cascade='all, delete-orphan', lazy='dynamic')

    __table_args__ = (
        db.Index('idx_pedido_usuario_status', 'usuario_id', 'status'),
        db.Index(
            'uq_pedido_usuario_checkout_key',
            'usuario_id', 'checkout_idempotency_key',
            unique=True,
        ),
        # Uma cobrança Asaas pertence a um único pedido (parcial: vários
        # pedidos sem cobrança continuam permitidos).
        db.Index(
            'uq_pedido_transacao_id', 'transacao_id', unique=True,
            postgresql_where=db.text('transacao_id IS NOT NULL'),
            sqlite_where=db.text('transacao_id IS NOT NULL'),
        ),
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not self.numero_pedido:
            self.numero_pedido = f"PED{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:6].upper()}"

    @property
    def quantidade_itens(self):
        return sum(item.quantidade or 0 for item in self.itens)

    def calcular_totais(self):
        self.subtotal = sum(
            (item.subtotal or Decimal('0.00')) for item in self.itens
        )
        self.total = (
            self.subtotal + (self.frete or Decimal('0.00'))
            - (self.desconto or Decimal('0.00'))
        )
        if self.total < 0:
            self.total = Decimal('0.00')
        return self.total

    def to_dict(self, include_items=True):
        data = super().to_dict()
        data.update({
            'numero_pedido': self.numero_pedido,
            'status': self.status,
            'status_pagamento': self.status_pagamento,
            'subtotal': float(self.subtotal or 0),
            'desconto': float(self.desconto or 0),
            'frete': float(self.frete or 0),
            'desconto_frete': float(self.desconto_frete or 0),
            'tipo_frete': self.tipo_frete,
            'frete_servico_id': self.frete_servico_id,
            'prazo_entrega_dias': self.prazo_entrega_dias,
            'etiqueta_id': self.etiqueta_id,
            'codigo_rastreio': self.codigo_rastreio or self.codigo_rastreamento,
            'etiqueta_status': self.etiqueta_status,
            'etiqueta_url': self.etiqueta_url,
            'total': float(self.total or 0),
            'valor_estornado': float(self.valor_estornado or 0),
            'estoque_devolvido': bool(self.estoque_devolvido),
            'quantidade_itens': self.quantidade_itens,
            'data_envio': self.data_envio.isoformat() if self.data_envio else None,
            'data_entrega': self.data_entrega.isoformat() if self.data_entrega else None,
            'codigo_rastreamento': self.codigo_rastreamento,
            'metodo_pagamento': self.metodo_pagamento,
            'cupom_codigo': self.cupom_codigo,
            'usuario': self.usuario.to_dict() if self.usuario else None
        })
        if include_items:
            data['itens'] = [item.to_dict() for item in self.itens]
        return data