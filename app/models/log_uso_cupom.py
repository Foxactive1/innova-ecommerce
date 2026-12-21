# app/models/log_uso_cupom.py
from app.extensions import db
from app.models.base import BaseModel

class LogUsoCupom(BaseModel):
    __tablename__ = 'logs_uso_cupom'

    cupom_id = db.Column(db.Integer, db.ForeignKey('cupons.id'), nullable=False)
    pedido_id = db.Column(db.Integer, db.ForeignKey('pedidos.id'), nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False)
    valor_desconto = db.Column(db.Numeric(10, 2))

    cupom = db.relationship('Cupom', back_populates='logs_uso')
    pedido = db.relationship('Pedido', foreign_keys=[pedido_id])
    usuario = db.relationship('Usuario', foreign_keys=[usuario_id])

    def to_dict(self):
        data = super().to_dict()
        data.update({
            'cupom_id': self.cupom_id,
            'pedido_id': self.pedido_id,
            'usuario_id': self.usuario_id,
            'valor_desconto': float(self.valor_desconto) if self.valor_desconto else None
        })
        return data