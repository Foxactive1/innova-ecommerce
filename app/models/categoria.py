# app/models/categoria.py
from app.extensions import db
from app.models.base import BaseModel

class Categoria(BaseModel):
    __tablename__ = 'categorias'

    nome = db.Column(db.String(80), unique=True, nullable=False)
    descricao = db.Column(db.Text)
    imagem_url = db.Column(db.String(500))
    ativa = db.Column(db.Boolean, default=True, index=True)
    ordem = db.Column(db.Integer, default=0)
    slug = db.Column(db.String(100), unique=True, index=True)

    produtos = db.relationship('Produto', back_populates='categoria', lazy='dynamic')

    __table_args__ = (
        db.Index('idx_categoria_ativa_ordem', 'ativa', 'ordem'),
    )

    def to_dict(self):
        data = super().to_dict()
        data.update({
            'nome': self.nome,
            'descricao': self.descricao,
            'imagem_url': self.imagem_url,
            'ativa': self.ativa,
            'ordem': self.ordem,
            'slug': self.slug,
            'total_produtos': self.produtos.filter_by(ativo=True).count()
        })
        return data