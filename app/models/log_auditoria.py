# app/models/log_auditoria.py
from app.extensions import db
from app.models.base import BaseModel

class LogAuditoria(BaseModel):
    __tablename__ = 'logs_auditoria'

    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=True)
    acao = db.Column(db.String(100), nullable=False)
    tabela = db.Column(db.String(50))
    registro_id = db.Column(db.Integer)
    dados_anteriores = db.Column(db.JSON)
    dados_novos = db.Column(db.JSON)
    ip = db.Column(db.String(45))
    user_agent = db.Column(db.String(500))
    descricao = db.Column(db.Text)

    usuario = db.relationship('Usuario', foreign_keys=[usuario_id])

    __table_args__ = (
        db.Index('idx_log_auditoria_data', 'data_criacao'),
    )

    def to_dict(self):
        data = super().to_dict()
        data.update({
            'acao': self.acao,
            'tabela': self.tabela,
            'registro_id': self.registro_id,
            'descricao': self.descricao,
            'usuario': self.usuario.to_dict() if self.usuario else None
        })
        return data