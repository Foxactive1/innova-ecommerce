# app/models/avaliacao_produto.py
from app.extensions import db
from app.models.base import BaseModel

class AvaliacaoProduto(BaseModel):
    __tablename__ = 'avaliacoes_produtos'

    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False)
    produto_id = db.Column(db.Integer, db.ForeignKey('produtos.id'), nullable=False)
    pedido_item_id = db.Column(db.Integer, db.ForeignKey('pedido_itens.id'))
    nota = db.Column(db.Integer, nullable=False)
    titulo = db.Column(db.String(200))
    comentario = db.Column(db.Text)
    recomenda = db.Column(db.Boolean)
    verificada = db.Column(db.Boolean, default=False)
    util = db.Column(db.Integer, default=0)
    inutil = db.Column(db.Integer, default=0)
    moderada = db.Column(db.Boolean, default=False)

    usuario = db.relationship('Usuario', back_populates='avaliacoes')
    produto = db.relationship('Produto', back_populates='avaliacoes')
    pedido_item = db.relationship('PedidoItem', back_populates='avaliacoes')

    __table_args__ = (
        db.UniqueConstraint('usuario_id', 'produto_id', name='unique_usuario_produto_avaliacao'),
        db.Index('idx_avaliacao_produto_nota', 'produto_id', 'nota'),
    )

    @property
    def percentual_util(self):
        total = self.util + self.inutil
        if total == 0:
            return 0.0
        return (self.util / total) * 100

    def to_dict(self):
        data = super().to_dict()
        data.update({
            'usuario': self.usuario.to_dict() if self.usuario else None,
            'nota': self.nota,
            'titulo': self.titulo,
            'comentario': self.comentario,
            'recomenda': self.recomenda,
            'verificada': self.verificada,
            'util': self.util,
            'inutil': self.inutil,
            'percentual_util': round(self.percentual_util, 1)
        })
        return data