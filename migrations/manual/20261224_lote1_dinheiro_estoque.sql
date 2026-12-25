-- Lote 1 (dinheiro/estoque): flag de devolução única, saldo de estorno
-- e unicidade da cobrança Asaas por pedido.
-- Rodar uma vez no Neon (após backup) ANTES do merge/deploy: o código novo
-- seleciona as colunas novas em toda consulta de pedidos.
-- Banco novo já nasce com colunas/índice via create_all.
ALTER TABLE pedidos ADD COLUMN IF NOT EXISTS estoque_devolvido BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE pedidos ADD COLUMN IF NOT EXISTS valor_estornado NUMERIC(10, 2) NOT NULL DEFAULT 0;

-- Pedidos já cancelados pelo fluxo antigo já tiveram o estoque devolvido:
-- marcar para nunca devolver de novo.
UPDATE pedidos SET estoque_devolvido = TRUE
 WHERE status = 'cancelado' AND estoque_devolvido = FALSE;

-- Se houver transacao_id duplicado (cobrança vinculada a 2 pedidos),
-- este CREATE INDEX falha: investigar e limpar os duplicados antes.
CREATE UNIQUE INDEX IF NOT EXISTS uq_pedido_transacao_id
    ON pedidos (transacao_id) WHERE transacao_id IS NOT NULL;
