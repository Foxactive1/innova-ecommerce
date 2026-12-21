# app/models/configuracao_sistema.py
import json
from app.extensions import db
from app.models.base import BaseModel

class ConfiguracaoSistema(BaseModel):
    __tablename__ = 'configuracoes_sistema'

    chave = db.Column(db.String(100), unique=True, nullable=False)
    valor = db.Column(db.Text)
    tipo = db.Column(db.String(20), default='string')
    descricao = db.Column(db.String(500))
    categoria = db.Column(db.String(50), default='geral')

    __table_args__ = (
        db.Index('idx_configuracao_chave', 'chave'),
    )

    def get_valor_formatado(self):
        if not self.valor:
            return None
        if self.tipo == 'integer':
            return int(self.valor)
        elif self.tipo == 'float':
            return float(self.valor)
        elif self.tipo == 'boolean':
            return self.valor.lower() in ('true', '1', 'yes', 'sim')
        elif self.tipo == 'json':
            try:
                return json.loads(self.valor)
            except json.JSONDecodeError:
                return {}
        else:
            return self.valor

    @classmethod
    def get(cls, chave, default=None):
        config = cls.query.filter_by(chave=chave).first()
        if config:
            return config.get_valor_formatado()
        return default

    def to_dict(self):
        data = super().to_dict()
        data.update({
            'chave': self.chave,
            'valor': self.get_valor_formatado(),
            'tipo': self.tipo,
            'descricao': self.descricao,
            'categoria': self.categoria
        })
        return data