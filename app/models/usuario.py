# app/models/usuario.py
import re
from datetime import datetime, timezone
from app.extensions import db
from app.models.base import BaseModel
from werkzeug.security import generate_password_hash, check_password_hash

class Usuario(BaseModel):
    __tablename__ = 'usuarios'

    nome = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    senha_hash = db.Column(db.String(255), nullable=False)
    telefone = db.Column(db.String(20))
    cpf = db.Column(db.String(14), unique=True, index=True)
    data_nascimento = db.Column(db.Date)
    ativo = db.Column(db.Boolean, default=True, index=True)
    email_verificado = db.Column(db.Boolean, default=False)
    admin = db.Column(db.Boolean, default=False)
    ultimo_acesso = db.Column(db.DateTime)

    # Relacionamentos
    enderecos = db.relationship('Endereco', back_populates='usuario', cascade='all, delete-orphan', lazy='dynamic')
    pedidos = db.relationship('Pedido', back_populates='usuario', lazy='dynamic')
    carrinho_itens = db.relationship('CarrinhoItem', back_populates='usuario', cascade='all, delete-orphan', lazy='dynamic')
    avaliacoes = db.relationship('AvaliacaoProduto', back_populates='usuario', lazy='dynamic')
    logs_acesso = db.relationship('LogAcesso', back_populates='usuario', lazy='dynamic')
    tokens_revocados = db.relationship('TokenBlacklist', back_populates='usuario', lazy='dynamic')

    __table_args__ = (
        db.Index('idx_usuario_ativo_email', 'ativo', 'email'),
    )

    @staticmethod
    def validate_email(email):
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return re.match(pattern, email) is not None

    def set_senha(self, senha):
        self.senha_hash = generate_password_hash(senha)

    def check_senha(self, senha):
        return check_password_hash(self.senha_hash, senha)

    def registrar_acesso(self):
        self.ultimo_acesso = datetime.now(timezone.utc)

    @property
    def idade(self):
        if not self.data_nascimento:
            return None
        hoje = datetime.now(timezone.utc).date()
        return hoje.year - self.data_nascimento.year - ((hoje.month, hoje.day) < (self.data_nascimento.month, self.data_nascimento.day))

    def pode_comprar(self):
        return self.ativo and self.email_verificado

    def to_dict(self, include_sensitive=False):
        data = super().to_dict()
        data.update({
            'nome': self.nome,
            'email': self.email,
            'telefone': self.telefone,
            'admin': self.admin,
            'ativo': self.ativo,
            'email_verificado': self.email_verificado,
            'ultimo_acesso': self.ultimo_acesso.isoformat() if self.ultimo_acesso else None,
            'idade': self.idade
        })
        if include_sensitive:
            data['cpf'] = self.cpf
            data['data_nascimento'] = self.data_nascimento.isoformat() if self.data_nascimento else None
        return data