# app/models/endereco.py
import re
from app.extensions import db
from app.models.base import BaseModel

class Endereco(BaseModel):
    __tablename__ = 'enderecos'

    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False)
    nome = db.Column(db.String(100), nullable=False)  # ex: "Casa", "Trabalho"
    cep = db.Column(db.String(10), nullable=False)
    logradouro = db.Column(db.String(200), nullable=False)
    numero = db.Column(db.String(20), nullable=False)
    complemento = db.Column(db.String(100))
    bairro = db.Column(db.String(100), nullable=False)
    cidade = db.Column(db.String(100), nullable=False)
    estado = db.Column(db.String(2), nullable=False)
    principal = db.Column(db.Boolean, default=False)

    usuario = db.relationship('Usuario', back_populates='enderecos')

    __table_args__ = (
        db.Index('idx_endereco_usuario', 'usuario_id'),
    )

    @staticmethod
    def validate_cep(cep):
        cep_limpo = re.sub(r'\D', '', cep)
        return len(cep_limpo) == 8

    def to_dict(self):
        data = super().to_dict()
        data.update({
            'nome': self.nome,
            'cep': self.cep,
            'logradouro': self.logradouro,
            'numero': self.numero,
            'complemento': self.complemento,
            'bairro': self.bairro,
            'cidade': self.cidade,
            'estado': self.estado,
            'principal': self.principal
        })
        return data