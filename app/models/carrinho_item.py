# app/models/carrinho_item.py
from decimal import Decimal
from app.extensions import db
from app.models.base import BaseModel

class CarrinhoItem(BaseModel):
    __tablename__ = 'carrinho_itens'

    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False, index=True)
    produto_id = db.Column(db.Integer, db.ForeignKey('produtos.id'), nullable=False, index=True)
    quantidade = db.Column(db.Integer, nullable=False, default=1)
    preco_unitario = db.Column(db.Numeric(10, 2), nullable=False)

    usuario = db.relationship('Usuario', back_populates='carrinho_itens')
    produto = db.relationship('Produto', back_populates='carrinho_itens')

    __table_args__ = (
        db.UniqueConstraint('usuario_id', 'produto_id', name='uq_usuario_produto_carrinho'),
    )

    @property
    def subtotal(self):
        return (self.quantidade or 0) * (self.preco_unitario or Decimal('0.00'))

    def atualizar_preco(self):
        if self.produto:
            self.preco_unitario = self.produto.preco_final

    def to_dict(self):
        data = super().to_dict()
        data.update({
            'produto_id': self.produto_id,
            'produto': self.produto.to_dict() if self.produto else None,
            'quantidade': self.quantidade or 0,
            'preco_unitario': float(self.preco_unitario or 0),
            'subtotal': float(self.subtotal or 0)
        })
        return data