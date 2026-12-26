# app/models/produto.py
from decimal import Decimal
from app.extensions import db
from app.models.base import BaseModel

class Produto(BaseModel):
    __tablename__ = 'produtos'

    nome = db.Column(db.String(200), nullable=False)
    sku = db.Column(db.String(50), unique=True, nullable=False, index=True)
    descricao = db.Column(db.Text)
    descricao_curta = db.Column(db.String(500))
    preco = db.Column(db.Numeric(10, 2), nullable=False)
    preco_promocional = db.Column(db.Numeric(10, 2))
    custo = db.Column(db.Numeric(10, 2))
    estoque = db.Column(db.Integer, default=0)
    estoque_minimo = db.Column(db.Integer, default=5)
    categoria_id = db.Column(db.Integer, db.ForeignKey('categorias.id'), nullable=False)
    peso = db.Column(db.Numeric(8, 3))
    dimensoes = db.Column(db.JSON)
    tags = db.Column(db.String(500))
    ativo = db.Column(db.Boolean, default=True, index=True)
    destaque = db.Column(db.Boolean, default=False, index=True)
    marca = db.Column(db.String(100))
    modelo = db.Column(db.String(100))
    slug = db.Column(db.String(200), unique=True, index=True)
    meta_titulo = db.Column(db.String(200))
    meta_descricao = db.Column(db.String(500))

    categoria = db.relationship('Categoria', back_populates='produtos')
    imagens = db.relationship('ImagemProduto', back_populates='produto', cascade='all, delete-orphan', lazy='dynamic')
    carrinho_itens = db.relationship('CarrinhoItem', back_populates='produto', lazy='dynamic')
    pedido_itens = db.relationship('PedidoItem', back_populates='produto', lazy='dynamic')
    avaliacoes = db.relationship('AvaliacaoProduto', back_populates='produto', lazy='dynamic', cascade='all, delete-orphan')
    movimentacoes_estoque = db.relationship('MovimentacaoEstoque', back_populates='produto', lazy='dynamic', cascade='all, delete-orphan')

    __table_args__ = (
        db.Index('idx_produto_categoria_ativo', 'categoria_id', 'ativo'),
        db.Index('idx_produto_destaque_ativo', 'destaque', 'ativo'),
    )

    @property
    def preco_final(self):
        preco = self.preco or Decimal('0.00')
        if self.preco_promocional and self.preco_promocional < preco:
            return self.preco_promocional
        return preco

    @property
    def em_promocao(self):
        return bool(
            self.preco_promocional and self.preco
            and self.preco_promocional < self.preco
        )

    @property
    def estoque_baixo(self):
        return (self.estoque or 0) <= (self.estoque_minimo or 0)

    @property
    def imagem_principal(self):
        """URL da imagem principal (ou da primeira por ordem), se houver."""
        from app.models.imagem_produto import ImagemProduto

        imagem = (
            self.imagens.order_by(
                ImagemProduto.principal.desc(),
                ImagemProduto.ordem.asc(),
                ImagemProduto.id.asc(),
            ).first()
        )
        return imagem.url if imagem else None

    @property
    def media_avaliacoes(self):
        if not self.avaliacoes.count():
            return 0.0
        total = sum(av.nota for av in self.avaliacoes)
        return round(total / self.avaliacoes.count(), 1)

    def verificar_disponibilidade(self, quantidade=1):
        # ativo/estoque NULL (legado SQL) = indisponível/sem estoque,
        # nunca TypeError.
        if not self.ativo:
            return False, "Produto indisponível"
        estoque = self.estoque or 0
        if estoque < (quantidade or 0):
            return False, f"Estoque insuficiente. Disponível: {estoque}"
        return True, "Disponível"

    def to_dict(self, include_details=False):
        from app.models.imagem_produto import ImagemProduto

        data = super().to_dict()
        data.update({
            'nome': self.nome,
            'sku': self.sku,
            'descricao_curta': self.descricao_curta or self.descricao,
            'imagem_principal': self.imagem_principal,
            'preco': float(self.preco or 0),
            'preco_final': float(self.preco_final),
            'em_promocao': self.em_promocao,
            'estoque': self.estoque or 0,
            'ativo': self.ativo,
            'destaque': self.destaque,
            'marca': self.marca,
            'slug': self.slug,
            'media_avaliacoes': self.media_avaliacoes,
            'total_avaliacoes': self.avaliacoes.count(),
            'categoria': self.categoria.to_dict() if self.categoria else None
        })
        if include_details:
            # 'custo' fica fora: to_dict alimenta a API pública e a
            # margem não pode vazar para concorrente. O admin lê o
            # atributo direto do model.
            data.update({
                'descricao': self.descricao,
                'peso': float(self.peso) if self.peso else None,
                'dimensoes': self.dimensoes,
                'meta_titulo': self.meta_titulo,
                'meta_descricao': self.meta_descricao,
                'imagens': [
                    imagem.to_dict()
                    for imagem in self.imagens.order_by(
                        ImagemProduto.ordem.asc(),
                        ImagemProduto.id.asc(),
                    ).all()
                ],
            })
        return data