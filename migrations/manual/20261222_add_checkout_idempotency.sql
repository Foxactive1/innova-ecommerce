-- Migration aditiva: idempotência do checkout (chave da tentativa + URL da cobrança).
-- Faça backup e execute uma única vez no banco PostgreSQL da aplicação,
-- antes de habilitar o gateway com a versão que usa estas colunas.
-- Não altera nem remove registros existentes; pedidos antigos ficam com NULL
-- (o índice único ignora NULLs, então não há conflito com o histórico).
ALTER TABLE pedidos
    ADD COLUMN IF NOT EXISTS checkout_idempotency_key VARCHAR(80);
ALTER TABLE pedidos
    ADD COLUMN IF NOT EXISTS checkout_invoice_url VARCHAR(500);
CREATE UNIQUE INDEX IF NOT EXISTS uq_pedido_usuario_checkout_key
    ON pedidos (usuario_id, checkout_idempotency_key);
