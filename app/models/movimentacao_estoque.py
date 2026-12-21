# app/models/movimentacao_estoque.py
from app.extensions import db
from app.models.base import BaseModel

class MovimentacaoEstoque(BaseModel):
    __tablename__ = 'movimentacoes_estoque'

    produto_id = db.Column(db.Integer, db.ForeignKey('produtos.id'), nullable=False)
    tipo = db.Column(db.String(20), nullable=False)  # entrada, saida, ajuste_entrada, ajuste_saida
    quantidade = db.Column(db.Integer, nullable=False)
    estoque_anterior = db.Column(db.Integer, nullable=False)
    estoque_atual = db.Column(db.Integer, nullable=False)
    motivo = db.Column(db.String(200), nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=True)
    pedido_item_id = db.Column(db.Integer, db.ForeignKey('pedido_itens.id'), nullable=True)

    produto = db.relationship('Produto', back_populates='movimentacoes_estoque')
    usuario = db.relationship('Usuario', foreign_keys=[usuario_id])
    pedido_item = db.relationship('PedidoItem', foreign_keys=[pedido_item_id])

    __table_args__ = (
        db.Index('idx_movimentacao_produto_data', 'produto_id', 'data_criacao'),
    )

    def to_dict(self):
        data = super().to_dict()
        data.update({
            'produto_id': self.produto_id,
            'tipo': self.tipo,
            'quantidade': self.quantidade,
            'estoque_anterior': self.estoque_anterior,
            'estoque_atual': self.estoque_atual,
            'motivo': self.motivo,
            'usuario': self.usuario.to_dict() if self.usuario else None
        })
        return data