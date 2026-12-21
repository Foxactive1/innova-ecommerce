-- Migration aditiva: controle idempotente dos eventos de webhook Asaas.
-- Faça backup e execute uma única vez no banco PostgreSQL da aplicação.
-- Não altera nem remove registros existentes.
CREATE TABLE IF NOT EXISTS asaas_webhook_events (
    id BIGSERIAL PRIMARY KEY,
    event_id VARCHAR(160) NOT NULL UNIQUE,
    event_type VARCHAR(80) NOT NULL,
    payment_id VARCHAR(100),
    payment_status VARCHAR(40),
    data_criacao TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    data_atualizacao TIMESTAMP WITHOUT TIME ZONE
);
CREATE INDEX IF NOT EXISTS ix_asaas_webhook_events_event_id
    ON asaas_webhook_events (event_id);
CREATE INDEX IF NOT EXISTS ix_asaas_webhook_events_event_type
    ON asaas_webhook_events (event_type);
CREATE INDEX IF NOT EXISTS ix_asaas_webhook_events_payment_id
    ON asaas_webhook_events (payment_id);
