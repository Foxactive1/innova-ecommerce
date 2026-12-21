# app/models/token_blacklist.py
from datetime import datetime, timezone
from app.extensions import db
from app.models.base import BaseModel

class TokenBlacklist(BaseModel):
    __tablename__ = 'token_blacklist'

    jti = db.Column(db.String(36), nullable=False, index=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False)
    expiracao = db.Column(db.DateTime, nullable=False)
    motivo = db.Column(db.String(100))

    usuario = db.relationship('Usuario', back_populates='tokens_revocados')

    __table_args__ = (
        db.Index('idx_token_blacklist_jti', 'jti'),
    )

    @property
    def expirado(self):
        return datetime.now(timezone.utc) > self.expiracao

    def to_dict(self):
        data = super().to_dict()
        data.update({
            'jti': self.jti,
            'usuario_id': self.usuario_id,
            'expiracao': self.expiracao.isoformat(),
            'motivo': self.motivo,
            'expirado': self.expirado
        })
        return data