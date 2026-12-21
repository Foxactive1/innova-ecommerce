# app/models/log_pedido.py
from app.extensions import db
from app.models.base import BaseModel

class LogPedido(BaseModel):
    __tablename__ = 'logs_pedido'

    pedido_id = db.Column(db.Integer, db.ForeignKey('pedidos.id'), nullable=False)
    status_anterior = db.Column(db.String(50))
    status_novo = db.Column(db.String(50), nullable=False)
    observacao = db.Column(db.Text)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=True)

    pedido = db.relationship('Pedido', back_populates='logs')
    usuario = db.relationship('Usuario', foreign_keys=[usuario_id])

    __table_args__ = (
        db.Index('idx_log_pedido_pedido', 'pedido_id'),
    )

    def to_dict(self):
        data = super().to_dict()
        data.update({
            'pedido_id': self.pedido_id,
            'status_anterior': self.status_anterior,
            'status_novo': self.status_novo,
            'observacao': self.observacao,
            'usuario': self.usuario.to_dict() if self.usuario else None
        })
        return data