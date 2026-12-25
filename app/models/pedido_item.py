# app/models/pedido_item.py
from app.extensions import db
from app.models.base import BaseModel

class PedidoItem(BaseModel):
    __tablename__ = 'pedido_itens'

    pedido_id = db.Column(db.Integer, db.ForeignKey('pedidos.id'), nullable=False)
    produto_id = db.Column(db.Integer, db.ForeignKey('produtos.id'), nullable=False)
    quantidade = db.Column(db.Integer, nullable=False)
    preco_unitario = db.Column(db.Numeric(10, 2), nullable=False)
    subtotal = db.Column(db.Numeric(10, 2), nullable=False)

    pedido = db.relationship('Pedido', back_populates='itens')
    produto = db.relationship('Produto', back_populates='pedido_itens')
    avaliacoes = db.relationship('AvaliacaoProduto', back_populates='pedido_item', lazy='dynamic', cascade='all, delete-orphan')

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if self.quantidade and self.preco_unitario and not self.subtotal:
            self.subtotal = self.quantidade * self.preco_unitario

    def to_dict(self):
        data = super().to_dict()
        data.update({
            'produto': self.produto.to_dict() if self.produto else None,
            'quantidade': self.quantidade or 0,
            'preco_unitario': float(self.preco_unitario or 0),
            'subtotal': float(self.subtotal or 0)
        })
        return data