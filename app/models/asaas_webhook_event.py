"""Registro idempotente de eventos recebidos do Asaas."""
from app.extensions import db
from app.models.base import BaseModel


class AsaasWebhookEvent(BaseModel):
    __tablename__ = "asaas_webhook_events"

    event_id = db.Column(db.String(160), nullable=False, unique=True, index=True)
    event_type = db.Column(db.String(80), nullable=False, index=True)
    payment_id = db.Column(db.String(100), index=True)
    payment_status = db.Column(db.String(40))
