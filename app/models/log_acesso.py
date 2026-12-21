# app/models/log_acesso.py
from app.extensions import db
from app.models.base import BaseModel
from flask import request

class LogAcesso(BaseModel):
    __tablename__ = 'logs_acesso'

    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=True)
    email = db.Column(db.String(120), nullable=False, index=True)
    sucesso = db.Column(db.Boolean, nullable=False)
    ip_address = db.Column(db.String(45), nullable=False)
    user_agent = db.Column(db.String(500))

    usuario = db.relationship('Usuario', back_populates='logs_acesso')

    __table_args__ = (
        db.Index('idx_log_acesso_email_data', 'email', 'data_criacao'),
    )

    @classmethod
    def registrar(cls, email, sucesso, usuario_id=None, ip=None):
        log = cls(
            usuario_id=usuario_id,
            email=email,
            sucesso=sucesso,
            ip_address=ip or request.remote_addr,
            user_agent=request.headers.get('User-Agent', '')
        )
        db.session.add(log)
        db.session.commit()
        return log

    def to_dict(self):
        data = super().to_dict()
        data.update({
            'usuario_id': self.usuario_id,
            'email': self.email,
            'sucesso': self.sucesso,
            'ip_address': self.ip_address,
            'user_agent': self.user_agent
        })
        return data