# app/models/imagem_produto.py
from app.extensions import db
from app.models.base import BaseModel

class ImagemProduto(BaseModel):
    __tablename__ = 'imagem_produtos'

    produto_id = db.Column(db.Integer, db.ForeignKey('produtos.id'), nullable=False)
    url = db.Column(db.String(500), nullable=False)
    alt_text = db.Column(db.String(200))
    ordem = db.Column(db.Integer, default=0)
    principal = db.Column(db.Boolean, default=False)

    produto = db.relationship('Produto', back_populates='imagens')

    __table_args__ = (
        db.Index('idx_imagem_produto_ordem', 'produto_id', 'ordem'),
    )

    def to_dict(self):
        data = super().to_dict()
        data.update({
            'url': self.url,
            'alt_text': self.alt_text,
            'ordem': self.ordem,
            'principal': self.principal
        })
        return data